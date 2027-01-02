"""Command-line interface for clipcheck."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .core import ClipcheckError, require_tools, run_checks
from .platforms import PLATFORMS
from .report import exit_code, render_text, to_json_dict
from .subtitles import load_subtitles


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="clipcheck",
        description=(
            "Pre-publish preflight checks for short videos: canvas, codec, "
            "faststart, loudness, silence, black/frozen frames and subtitle "
            "readability. Runs locally with your ffmpeg; nothing is uploaded."
        ),
        epilog=(
            "Examples:\n"
            "  clipcheck clip.mp4 --platform douyin\n"
            "  clipcheck clip.mp4 --platform xiaohongshu --subtitles subs.srt\n"
            "  clipcheck clip.mp4 --platform shorts --json --strict\n"
            "  clipcheck ./queue --recursive --platform douyin\n"
            "\nExit codes: 0 pass, 1 fail (or warn with --strict), "
            "2 usage / missing file / missing ffmpeg."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("videos", nargs="*", type=Path, metavar="VIDEO",
                        help="Video file(s) to check, or folder(s) of videos")
    parser.add_argument("--platform", default="douyin", choices=sorted(PLATFORMS),
                        help="Target platform preset (default: douyin)")
    parser.add_argument("--subtitles", type=Path, metavar="FILE",
                        help="Also check this .srt/.ass subtitle file")
    parser.add_argument("--json", action="store_true",
                        help="Print a machine-readable JSON report")
    parser.add_argument("--strict", action="store_true",
                        help="Treat WARN as failure (exit 1)")
    parser.add_argument("--recursive", action="store_true",
                        help="When a folder is given, also check its subfolders")
    parser.add_argument("--list-platforms", action="store_true",
                        help="List platform presets and exit")
    parser.add_argument("--version", action="version",
                        version=f"clipcheck {__version__}")
    return parser



VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi"}


def expand_videos(paths: list[Path], recursive: bool = False) -> list[Path]:
    """Expand files/folders into a de-duplicated, sorted-per-folder list."""
    videos: list[Path] = []
    seen: set[Path] = set()
    for path in paths:
        if path.is_dir():
            candidates = sorted(
                (p for p in (path.rglob("*") if recursive else path.iterdir())
                 if p.is_file() and p.suffix.lower() in VIDEO_EXTENSIONS),
                key=lambda p: str(p).lower(),
            )
            if not candidates:
                raise ClipcheckError(f"no video files found in folder: {path}")
        elif path.is_file():
            candidates = [path]
        else:
            raise ClipcheckError(f"video file not found: {path}")
        for candidate in candidates:
            key = candidate.resolve()
            if key not in seen:
                seen.add(key)
                videos.append(candidate)
    return videos


def _batch_summary(entries: list[dict]) -> dict:
    summary = {"files": len(entries), "ready": 0, "warn": 0,
               "fail": 0, "error": 0}
    for entry in entries:
        if "error" in entry:
            summary["error"] += 1
        elif entry["summary"]["fail"]:
            summary["fail"] += 1
        elif entry["summary"]["warn"]:
            summary["warn"] += 1
        else:
            summary["ready"] += 1
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list_platforms:
        for platform in PLATFORMS.values():
            print(f"{platform.name:<14} {platform.width}x{platform.height:<6} "
                  f"{platform.description}")
        return 0
    if not args.videos:
        parser.print_usage(sys.stderr)
        print("clipcheck: give a video file to check (see --help)",
              file=sys.stderr)
        return 2
    if args.subtitles and not args.subtitles.is_file():
        print(f"clipcheck: subtitle file not found: {args.subtitles}",
              file=sys.stderr)
        return 2

    try:
        videos = expand_videos(args.videos, recursive=args.recursive)
        if args.subtitles and len(videos) != 1:
            raise ClipcheckError(
                "--subtitles can only be used when checking a single video")
        ffmpeg, ffprobe = require_tools()
        cues = load_subtitles(args.subtitles) if args.subtitles else None
    except ClipcheckError as exc:
        print(f"clipcheck: {exc}", file=sys.stderr)
        return 2

    platform = PLATFORMS[args.platform]
    entries: list[dict] = []
    checked: list = []  # (video, results) for text rendering
    worst = 0
    for video in videos:
        try:
            results = run_checks(video, platform, ffmpeg, ffprobe, cues)
        except ClipcheckError as exc:
            if len(videos) == 1:
                print(f"clipcheck: {exc}", file=sys.stderr)
                return 2
            entries.append({"file": str(video), "error": str(exc)})
            worst = 2
            continue
        entries.append(to_json_dict(str(video), args.platform, results))
        checked.append((video, results))
        code = exit_code(results, strict=args.strict)
        if worst != 2:
            worst = max(worst, code)

    if len(videos) == 1:
        entry = entries[0]
        if args.json:
            print(json.dumps(entry, ensure_ascii=False, indent=2))
        else:
            print(render_text(str(videos[0]), args.platform, checked[0][1]))
        return worst

    summary = _batch_summary(entries)
    if args.json:
        print(json.dumps({
            "tool": "clipcheck",
            "version": __version__,
            "platform": args.platform,
            "summary": summary,
            "results": entries,
        }, ensure_ascii=False, indent=2))
    else:
        blocks = []
        checked_iter = iter(checked)
        for entry in entries:
            if "error" in entry:
                blocks.append(f"clipcheck {__version__} - {entry['file']} "
                              f"(platform: {args.platform})\n\n"
                              f"[ERROR] {entry['error']}")
            else:
                video, results = next(checked_iter)
                blocks.append(render_text(str(video), args.platform, results))
        blocks.append(
            f"Batch summary: {summary['files']} file(s), "
            f"{summary['ready']} ready, {summary['warn']} with warnings, "
            f"{summary['fail']} failing, {summary['error']} unreadable.")
        print("\n\n".join(blocks))
    return worst

if __name__ == "__main__":
    raise SystemExit(main())
