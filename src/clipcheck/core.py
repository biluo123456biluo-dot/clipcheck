"""Probe + preflight checks. Everything runs locally via ffmpeg/ffprobe."""

from __future__ import annotations

import json
import math
import re
import shutil
import struct
import subprocess
from dataclasses import dataclass, field
from enum import Enum
from fractions import Fraction
from pathlib import Path

from .platforms import Platform
from .subtitles import (
    MAX_CJK_LINE,
    MAX_LATIN_LINE,
    MIN_CUE_SECONDS,
    Cue,
    count_cjk,
    count_latin,
    reading_speed_ratio,
)


class Status(str, Enum):
    PASS = "pass"
    WARN = "warn"
    FAIL = "fail"
    NOT_RUN = "not_run"


@dataclass
class CheckResult:
    id: str
    title: str
    status: Status
    message: str
    hint: str = ""
    details: dict = field(default_factory=dict)


@dataclass
class Probe:
    duration: float
    size_bytes: int
    width: int | None
    height: int | None
    fps: float | None
    video_codec: str | None
    pix_fmt: str | None
    audio_codec: str | None

    @property
    def has_audio(self) -> bool:
        return self.audio_codec is not None


class ClipcheckError(RuntimeError):
    """Usage-level problem (missing file/tool): exit code 2."""


def require_tools() -> tuple[str, str]:
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if ffmpeg and ffprobe:
        return ffmpeg, ffprobe
    missing = "ffmpeg" if not ffmpeg else "ffprobe"
    raise ClipcheckError(
        f"{missing} not found on PATH. Install ffmpeg first "
        "(https://ffmpeg.org/download.html)."
    )


def _run(cmd: list[str], timeout: float = 300) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def probe(path: Path, ffprobe: str) -> Probe:
    proc = _run([
        ffprobe, "-v", "error", "-show_streams", "-show_format",
        "-of", "json", str(path),
    ])
    if proc.returncode != 0:
        raise ClipcheckError(
            f"ffprobe could not read {path}: {(proc.stderr or '').strip()[:200]}"
        )
    data = json.loads(proc.stdout or "{}")
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), {})
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    fps = None
    for key in ("avg_frame_rate", "r_frame_rate"):
        raw = video.get(key)
        if raw:
            try:
                value = float(Fraction(raw))
            except (ValueError, ZeroDivisionError):
                continue
            if value > 0:
                fps = value
                break
    fmt = data.get("format", {})
    return Probe(
        duration=float(fmt.get("duration") or video.get("duration") or 0),
        size_bytes=path.stat().st_size,
        width=video.get("width"),
        height=video.get("height"),
        fps=fps,
        video_codec=video.get("codec_name"),
        pix_fmt=video.get("pix_fmt"),
        audio_codec=audio.get("codec_name") if audio else None,
    )


# ---------------------------------------------------------------- faststart

def mp4_box_order(path: Path) -> list[str]:
    """Top-level box types of an MP4/MOV file, in file order."""
    boxes: list[str] = []
    with path.open("rb") as fh:
        file_size = path.stat().st_size
        offset = 0
        while offset + 8 <= file_size:
            fh.seek(offset)
            header = fh.read(8)
            if len(header) < 8:
                break
            size, box_type = struct.unpack(">I4s", header)
            try:
                name = box_type.decode("ascii")
            except UnicodeDecodeError:
                break
            boxes.append(name)
            if size == 1:  # 64-bit largesize
                raw = fh.read(8)
                if len(raw) < 8:
                    break
                size = struct.unpack(">Q", raw)[0]
            elif size == 0:  # box extends to EOF
                break
            if size < 8:
                break
            offset += size
    return boxes


def check_faststart(path: Path) -> CheckResult:
    if path.suffix.lower() not in {".mp4", ".mov", ".m4v"}:
        return CheckResult(
            "faststart", "MP4 faststart (moov before mdat)", Status.NOT_RUN,
            f"Not an MP4/MOV file ({path.suffix or 'no extension'}); check skipped.",
            "Export as .mp4 with faststart for the widest platform support.",
        )
    try:
        boxes = mp4_box_order(path)
    except OSError as exc:
        return CheckResult(
            "faststart", "MP4 faststart (moov before mdat)", Status.NOT_RUN,
            f"Could not parse MP4 boxes: {exc}",
        )
    if "moov" not in boxes or "mdat" not in boxes:
        return CheckResult(
            "faststart", "MP4 faststart (moov before mdat)", Status.FAIL,
            f"Missing moov/mdat box (found: {', '.join(boxes) or 'none'}); "
            "the file may be corrupt or not a real MP4.",
            "Re-export as MP4 (H.264 + AAC).",
            {"boxes": boxes},
        )
    if boxes.index("moov") < boxes.index("mdat"):
        return CheckResult(
            "faststart", "MP4 faststart (moov before mdat)", Status.PASS,
            "moov box is before mdat; playback can start before full download.",
            details={"boxes": boxes},
        )
    return CheckResult(
        "faststart", "MP4 faststart (moov before mdat)", Status.FAIL,
        "moov box is after mdat; players must download the whole file first "
        "and some platforms reject or delay such uploads.",
        "Remux with faststart: ffmpeg -i in.mp4 -c copy -movflags +faststart out.mp4",
        {"boxes": boxes},
    )


# ------------------------------------------------------------------- checks

def aspect_matches(width: int, height: int, platform: Platform,
                   tolerance: float = 0.02) -> bool:
    if not width or not height:
        return False
    return abs((width / height) / platform.aspect - 1.0) <= tolerance


def check_resolution(info: Probe, platform: Platform) -> list[CheckResult]:
    results: list[CheckResult] = []
    if not info.width or not info.height:
        return [CheckResult(
            "resolution", "Resolution & aspect", Status.FAIL,
            "No video stream dimensions found.",
            "Export a real video file (MP4, H.264).",
        )]
    actual_aspect = info.width / info.height
    if aspect_matches(info.width, info.height, platform):
        results.append(CheckResult(
            "aspect", "Aspect ratio", Status.PASS,
            f"{info.width}x{info.height} matches the {platform.name} canvas "
            f"aspect ({platform.width}x{platform.height}).",
            details={"width": info.width, "height": info.height},
        ))
    else:
        results.append(CheckResult(
            "aspect", "Aspect ratio", Status.FAIL,
            f"{info.width}x{info.height} (aspect {actual_aspect:.3f}) does not "
            f"match {platform.name} ({platform.width}x{platform.height}, "
            f"aspect {platform.aspect:.3f}); the platform will crop or pad it.",
            f"Re-export on a {platform.width}x{platform.height} canvas "
            "(blur-fill, crop or pad) before publishing.",
            {"width": info.width, "height": info.height},
        ))
    if (info.width, info.height) == (platform.width, platform.height):
        results.append(CheckResult(
            "resolution", "Resolution", Status.PASS,
            f"Exactly {platform.width}x{platform.height}.",
        ))
    elif info.width < platform.width or info.height < platform.height:
        results.append(CheckResult(
            "resolution", "Resolution", Status.WARN,
            f"{info.width}x{info.height} is below the recommended "
            f"{platform.width}x{platform.height}; the platform will upscale "
            "and it will look soft.",
            f"Export at {platform.width}x{platform.height} if your source allows.",
        ))
    else:
        results.append(CheckResult(
            "resolution", "Resolution", Status.WARN,
            f"{info.width}x{info.height} is above {platform.width}x{platform.height}; "
            "the platform will re-encode it down anyway.",
            f"Exporting at {platform.width}x{platform.height} uploads faster "
            "with the same displayed quality.",
        ))
    return results


def check_fps(info: Probe) -> CheckResult:
    if not info.fps:
        return CheckResult("fps", "Frame rate", Status.NOT_RUN,
                           "Frame rate could not be determined.")
    fps = info.fps
    if 23.5 <= fps <= 60.5:
        return CheckResult("fps", "Frame rate", Status.PASS,
                           f"{fps:.2f} fps.", details={"fps": fps})
    if fps > 60.5:
        return CheckResult(
            "fps", "Frame rate", Status.WARN,
            f"{fps:.2f} fps; most short-video platforms cap playback at 60 fps "
            "and will drop frames.",
            "Export at 30 or 60 fps to control the conversion yourself.",
            {"fps": fps},
        )
    return CheckResult(
        "fps", "Frame rate", Status.WARN,
        f"{fps:.2f} fps is below 24; motion will look choppy.",
        "Export at 24, 25, 30 or 60 fps unless the low rate is intentional.",
        {"fps": fps},
    )


def check_codec(info: Probe) -> list[CheckResult]:
    results = []
    codec = (info.video_codec or "").lower()
    if codec == "h264":
        results.append(CheckResult("video_codec", "Video codec", Status.PASS,
                                   "H.264, accepted everywhere."))
    elif codec in {"hevc", "h265"}:
        results.append(CheckResult(
            "video_codec", "Video codec", Status.WARN,
            "HEVC/H.265; some platforms and browsers re-encode or reject it.",
            "Export H.264 for maximum compatibility.",
        ))
    elif codec:
        results.append(CheckResult(
            "video_codec", "Video codec", Status.FAIL,
            f"Video codec is {codec}; short-video platforms expect H.264 "
            "(HEVC sometimes).",
            "Re-encode: ffmpeg -i in -c:v libx264 -pix_fmt yuv420p -c:a aac out.mp4",
        ))
    else:
        results.append(CheckResult("video_codec", "Video codec", Status.FAIL,
                                   "No video codec found."))
    pix = (info.pix_fmt or "").lower()
    if pix == "yuv420p":
        results.append(CheckResult("pix_fmt", "Pixel format", Status.PASS,
                                   "yuv420p."))
    elif pix:
        status = Status.WARN if pix.startswith("yuv420") else Status.FAIL
        results.append(CheckResult(
            "pix_fmt", "Pixel format", status,
            f"Pixel format is {pix}, not yuv420p; players may show wrong "
            "colors or refuse the file.",
            "Re-encode with -pix_fmt yuv420p.",
        ))
    else:
        results.append(CheckResult("pix_fmt", "Pixel format", Status.NOT_RUN,
                                   "Pixel format could not be determined."))
    return results


def check_duration_size(info: Probe, platform: Platform) -> list[CheckResult]:
    results = []
    if info.duration <= 0:
        results.append(CheckResult("duration", "Duration", Status.NOT_RUN,
                                   "Duration could not be determined."))
    elif info.duration < 1.0:
        results.append(CheckResult(
            "duration", "Duration", Status.FAIL,
            f"Only {info.duration:.2f}s long; likely a broken export.",
            "Check the export range in your editor.",
            {"duration_s": info.duration},
        ))
    elif info.duration > platform.max_duration_s:
        results.append(CheckResult(
            "duration", "Duration", Status.WARN,
            f"{info.duration:.0f}s exceeds the approximate {platform.name} "
            f"limit of {platform.max_duration_s:.0f}s (limits vary by account).",
            "Trim it, or confirm your account allows longer uploads.",
            {"duration_s": info.duration},
        ))
    else:
        results.append(CheckResult(
            "duration", "Duration", Status.PASS,
            f"{info.duration:.1f}s.", details={"duration_s": info.duration},
        ))
    size_mb = info.size_bytes / 1_000_000
    if size_mb > platform.max_size_mb:
        results.append(CheckResult(
            "file_size", "File size", Status.WARN,
            f"{size_mb:.0f} MB exceeds the approximate {platform.name} upload "
            f"limit of {platform.max_size_mb:.0f} MB.",
            "Lower the bitrate or resolution before uploading.",
            {"size_mb": round(size_mb, 2)},
        ))
    elif size_mb > 500:
        results.append(CheckResult(
            "file_size", "File size", Status.WARN,
            f"{size_mb:.0f} MB is large for a short video; upload will be slow "
            "and the platform will re-encode it anyway.",
            "Aim for a lower bitrate (e.g. CRF 20-23) unless quality demands it.",
            {"size_mb": round(size_mb, 2)},
        ))
    else:
        results.append(CheckResult(
            "file_size", "File size", Status.PASS, f"{size_mb:.1f} MB.",
            details={"size_mb": round(size_mb, 2)},
        ))
    return results


def measure_loudness(path: Path, ffmpeg: str,
                     target_lufs: float) -> dict | None:
    proc = _run([
        ffmpeg, "-hide_banner", "-nostats", "-i", str(path), "-vn",
        "-af", f"loudnorm=I={target_lufs:g}:TP=-1.5:LRA=11:print_format=json",
        "-f", "null", "-",
    ])
    match = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", proc.stderr or "", re.DOTALL)
    if proc.returncode != 0 or not match:
        return None
    try:
        measured = json.loads(match.group(0))
        if not math.isfinite(float(measured["input_i"])):
            return None
    except (ValueError, KeyError):
        return None
    return measured


def check_audio(path: Path, info: Probe, platform: Platform,
                ffmpeg: str) -> list[CheckResult]:
    if not info.has_audio:
        return [
            CheckResult(
                "audio_stream", "Audio stream", Status.WARN,
                "No audio stream. Fine for a silent clip, a problem if you "
                "expected music or voice.",
                "Check the export included audio, or ignore if intentional.",
            ),
            CheckResult("loudness", "Loudness", Status.NOT_RUN,
                        "Skipped: no audio stream."),
            CheckResult("true_peak", "True peak", Status.NOT_RUN,
                        "Skipped: no audio stream."),
            CheckResult("silence", "Long silence", Status.NOT_RUN,
                        "Skipped: no audio stream."),
        ]
    results = [CheckResult("audio_stream", "Audio stream", Status.PASS,
                           f"Audio codec: {info.audio_codec}.")]
    target = platform.loudness_target_lufs
    measured = measure_loudness(path, ffmpeg, target)
    if measured is None:
        results.append(CheckResult(
            "loudness", "Loudness", Status.WARN,
            "Audio measured as silent or unmeasurable.",
            "Check the audio track actually contains sound.",
        ))
        results.append(CheckResult("true_peak", "True peak", Status.NOT_RUN,
                                   "Skipped: loudness measurement failed."))
    else:
        integrated = float(measured["input_i"])
        true_peak = float(measured["input_tp"])
        diff = integrated - target
        details = {"integrated_lufs": integrated, "target_lufs": target,
                   "true_peak_dbtp": true_peak}
        if abs(diff) <= 2:
            results.append(CheckResult(
                "loudness", "Loudness", Status.PASS,
                f"{integrated:.1f} LUFS (target {target:g}, within ±2 LU).",
                details=details,
            ))
        elif abs(diff) <= 6:
            direction = "louder" if diff > 0 else "quieter"
            results.append(CheckResult(
                "loudness", "Loudness", Status.WARN,
                f"{integrated:.1f} LUFS is {abs(diff):.1f} LU {direction} than "
                f"the {target:g} LUFS target; the platform will turn it "
                f"{'down' if diff > 0 else 'up'}, possibly unevenly.",
                "Normalize to about -14 LUFS before publishing "
                "(ffmpeg loudnorm, two-pass).",
                details,
            ))
        else:
            results.append(CheckResult(
                "loudness", "Loudness", Status.FAIL,
                f"{integrated:.1f} LUFS is {abs(diff):.1f} LU away from the "
                f"{target:g} LUFS target; it will sound drastically "
                f"{'louder' if diff > 0 else 'quieter'} than neighboring videos.",
                "Normalize to about -14 LUFS before publishing "
                "(ffmpeg loudnorm, two-pass).",
                details,
            ))
        if true_peak > -1.0:
            results.append(CheckResult(
                "true_peak", "True peak", Status.FAIL,
                f"True peak {true_peak:.1f} dBTP is above -1 dBTP; encoding "
                "to AAC/Opus will clip and distort.",
                "Lower the master volume / add a limiter so peaks stay "
                "below -1 dBTP.",
                details,
            ))
        elif true_peak > -1.5:
            results.append(CheckResult(
                "true_peak", "True peak", Status.WARN,
                f"True peak {true_peak:.1f} dBTP is close to clipping.",
                "Leave at least 1 dB of headroom.",
                details,
            ))
        else:
            results.append(CheckResult(
                "true_peak", "True peak", Status.PASS,
                f"True peak {true_peak:.1f} dBTP.", details=details,
            ))
    results.append(check_silence(path, ffmpeg))
    return results


def _segments(stderr: str, start_key: str, end_key: str) -> list[tuple[float, float]]:
    starts = [float(v) for v in re.findall(rf"{start_key}:\s*([\d.]+)", stderr)]
    ends = [float(v) for v in re.findall(rf"{end_key}:\s*([\d.]+)", stderr)]
    segments = []
    for i, start in enumerate(starts):
        end = ends[i] if i < len(ends) else start
        segments.append((start, max(end, start)))
    return segments


def check_silence(path: Path, ffmpeg: str) -> CheckResult:
    proc = _run([
        ffmpeg, "-hide_banner", "-nostats", "-i", str(path), "-vn",
        "-af", "silencedetect=noise=-50dB:d=2", "-f", "null", "-",
    ])
    if proc.returncode != 0:
        return CheckResult("silence", "Long silence", Status.NOT_RUN,
                           "silencedetect failed; check skipped.")
    segments = _segments(proc.stderr or "", "silence_start", "silence_end")
    if not segments:
        return CheckResult("silence", "Long silence", Status.PASS,
                           "No silence segment of 2s or longer.")
    longest = max(end - start for start, end in segments)
    details = {"segments": [[round(s, 2), round(e, 2)] for s, e in segments],
               "longest_s": round(longest, 2)}
    where = ", ".join(f"{s:.1f}-{e:.1f}s" for s, e in segments[:5])
    if longest >= 6:
        return CheckResult(
            "silence", "Long silence", Status.FAIL,
            f"{len(segments)} long silence segment(s), longest {longest:.1f}s "
            f"({where}); viewers will think the sound broke.",
            "Trim the silent part or check the audio track for dropouts.",
            details,
        )
    return CheckResult(
        "silence", "Long silence", Status.WARN,
        f"{len(segments)} silence segment(s) of 2s+, longest {longest:.1f}s "
        f"({where}).",
        "Trim it unless the pause is intentional.",
        details,
    )


def check_black(path: Path, ffmpeg: str) -> CheckResult:
    proc = _run([
        ffmpeg, "-hide_banner", "-nostats", "-i", str(path), "-an",
        "-vf", "blackdetect=d=0.5:pix_th=0.10", "-f", "null", "-",
    ])
    if proc.returncode != 0:
        return CheckResult("black_frames", "Black segments", Status.NOT_RUN,
                           "blackdetect failed; check skipped.")
    found = re.findall(
        r"black_start:([\d.]+)\s+black_end:([\d.]+)\s+black_duration:([\d.]+)",
        proc.stderr or "",
    )
    segments = [(float(s), float(e)) for s, e, _ in found]
    if not segments:
        return CheckResult("black_frames", "Black segments", Status.PASS,
                           "No black segment of 0.5s or longer.")
    longest = max(end - start for start, end in segments)
    details = {"segments": [[round(s, 2), round(e, 2)] for s, e in segments],
               "longest_s": round(longest, 2)}
    where = ", ".join(f"{s:.1f}-{e:.1f}s" for s, e in segments[:5])
    if longest >= 3:
        return CheckResult(
            "black_frames", "Black segments", Status.FAIL,
            f"{len(segments)} black segment(s), longest {longest:.1f}s ({where}); "
            "viewers will swipe away.",
            "Trim black heads/tails or check for a missing video track segment.",
            details,
        )
    return CheckResult(
        "black_frames", "Black segments", Status.WARN,
        f"{len(segments)} black segment(s) of 0.5s+, longest {longest:.1f}s ({where}).",
        "Trim it unless the black beat is intentional.",
        details,
    )


def parse_freeze_segments(stderr: str,
                          duration: float | None = None
                          ) -> list[tuple[float, float]]:
    """Parse ffmpeg freezedetect output into (start, end) segments.

    A freeze that runs to the end of the clip emits only ``freeze_start``
    (no duration/end), so the clip duration closes that segment.
    """
    events = re.findall(
        r"freeze_(start|duration|end):\s*([\d.]+)", stderr)
    segments: list[tuple[float, float]] = []
    start: float | None = None
    for kind, value in events:
        number = float(value)
        if kind == "start":
            start = number
        elif kind == "end" and start is not None:
            segments.append((start, max(number, start)))
            start = None
    if start is not None:
        end = duration if duration and duration > start else start
        segments.append((start, end))
    return segments


def check_frozen(path: Path, ffmpeg: str,
                 duration: float | None = None) -> CheckResult:
    proc = _run([
        ffmpeg, "-hide_banner", "-nostats", "-i", str(path), "-an",
        "-vf", "freezedetect=n=0.003:d=2", "-f", "null", "-",
    ])
    if proc.returncode != 0:
        return CheckResult("frozen_frames", "Frozen segments",
                           Status.NOT_RUN,
                           "freezedetect failed; check skipped.")
    segments = parse_freeze_segments(proc.stderr or "", duration)
    if not segments:
        return CheckResult("frozen_frames", "Frozen segments", Status.PASS,
                           "No frozen segment of 2s or longer.")
    longest = max(end - start for start, end in segments)
    details = {"segments": [[round(s, 2), round(e, 2)] for s, e in segments],
               "longest_s": round(longest, 2)}
    where = ", ".join(f"{s:.1f}-{e:.1f}s" for s, e in segments[:5])
    if longest >= 4:
        return CheckResult(
            "frozen_frames", "Frozen segments", Status.FAIL,
            f"{len(segments)} frozen segment(s), longest {longest:.1f}s "
            f"({where}); the picture looks stuck.",
            "Re-export the clip or trim the frozen part; check the source "
            "for a dropped segment.",
            details,
        )
    return CheckResult(
        "frozen_frames", "Frozen segments", Status.WARN,
        f"{len(segments)} frozen segment(s) of 2s+, longest {longest:.1f}s "
        f"({where}).",
        "Trim it unless the still frame is intentional (e.g. a title card).",
        details,
    )


# --------------------------------------------------------------- subtitles

def check_subtitles(cues: list[Cue]) -> list[CheckResult]:
    if not cues:
        return [CheckResult(
            "subtitles_parse", "Subtitles", Status.FAIL,
            "No cues could be parsed from the subtitle file.",
            "Check the file is a valid .srt or .ass with timed cues.",
        )]
    results = [CheckResult(
        "subtitles_parse", "Subtitles", Status.PASS,
        f"{len(cues)} cue(s) parsed.", details={"cues": len(cues)},
    )]
    short = [c for c in cues if c.duration < MIN_CUE_SECONDS]
    if short:
        results.append(CheckResult(
            "subtitle_duration", "Subtitle cue duration", Status.WARN,
            f"{len(short)} cue(s) shorter than {MIN_CUE_SECONDS}s "
            f"(e.g. at {short[0].start:.1f}s); viewers cannot finish reading.",
            "Give each cue at least 0.8s, ideally 1.5s+.",
            {"short_cues": len(short)},
        ))
    else:
        results.append(CheckResult(
            "subtitle_duration", "Subtitle cue duration", Status.PASS,
            f"Every cue lasts at least {MIN_CUE_SECONDS}s.",
        ))
    overlaps = sum(
        1 for prev, cur in zip(cues, cues[1:]) if cur.start < prev.end - 0.001
    )
    if overlaps:
        results.append(CheckResult(
            "subtitle_overlap", "Subtitle overlaps", Status.WARN,
            f"{overlaps} cue(s) start before the previous cue ends.",
            "Fix cue timings so they do not overlap.",
            {"overlaps": overlaps},
        ))
    else:
        results.append(CheckResult(
            "subtitle_overlap", "Subtitle overlaps", Status.PASS,
            "No overlapping cues.",
        ))
    long_lines = 0
    for cue in cues:
        for line in cue.lines:
            if count_cjk(line) > MAX_CJK_LINE or (
                count_cjk(line) == 0 and count_latin(line) > MAX_LATIN_LINE
            ):
                long_lines += 1
    if long_lines:
        results.append(CheckResult(
            "subtitle_line_length", "Subtitle line length", Status.WARN,
            f"{long_lines} line(s) longer than {MAX_CJK_LINE} CJK or "
            f"{MAX_LATIN_LINE} Latin characters; they may overflow the "
            "safe area on a phone.",
            "Split long lines into two shorter lines or two cues.",
            {"long_lines": long_lines},
        ))
    else:
        results.append(CheckResult(
            "subtitle_line_length", "Subtitle line length", Status.PASS,
            "All lines fit the length heuristic.",
        ))
    ratios = [(reading_speed_ratio(c), c) for c in cues]
    worst_ratio, worst_cue = max(ratios, key=lambda item: item[0])
    fast = sum(1 for ratio, _ in ratios if ratio > 1.0)
    details = {"fast_cues": fast, "worst_ratio": round(worst_ratio, 2),
               "worst_at_s": round(worst_cue.start, 2)}
    heuristic = ("Heuristic: ~12 CJK chars/s or ~20 Latin chars/s is "
                 "comfortable reading speed.")
    if worst_ratio > 1.5:
        results.append(CheckResult(
            "subtitle_reading_speed", "Subtitle reading speed", Status.FAIL,
            f"{fast} cue(s) are too fast to read; the worst (at "
            f"{worst_cue.start:.1f}s) needs {worst_ratio:.1f}x its on-screen "
            f"time. {heuristic}",
            "Shorten the text or keep the cue on screen longer.",
            details,
        ))
    elif fast:
        results.append(CheckResult(
            "subtitle_reading_speed", "Subtitle reading speed", Status.WARN,
            f"{fast} cue(s) exceed comfortable reading speed; worst is "
            f"{worst_ratio:.1f}x the limit (at {worst_cue.start:.1f}s). {heuristic}",
            "Shorten the text or keep the cue on screen longer.",
            details,
        ))
    else:
        results.append(CheckResult(
            "subtitle_reading_speed", "Subtitle reading speed", Status.PASS,
            f"All cues are within comfortable reading speed. {heuristic}",
            details=details,
        ))
    return results


def run_checks(path: Path, platform: Platform, ffmpeg: str, ffprobe: str,
               cues: list[Cue] | None = None) -> list[CheckResult]:
    info = probe(path, ffprobe)
    results: list[CheckResult] = []
    results += check_resolution(info, platform)
    results.append(check_fps(info))
    results += check_codec(info)
    results += check_duration_size(info, platform)
    results.append(check_faststart(path))
    results += check_audio(path, info, platform, ffmpeg)
    results.append(check_black(path, ffmpeg))
    results.append(check_frozen(path, ffmpeg, info.duration))
    if cues is not None:
        results += check_subtitles(cues)
    return results
