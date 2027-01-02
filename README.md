# clipcheck

[![PyPI](https://img.shields.io/pypi/v/clipcheck.svg)](https://pypi.org/project/clipcheck/) [![CI](https://github.com/biluo123456biluo-dot/clipcheck/actions/workflows/ci.yml/badge.svg)](https://github.com/biluo123456biluo-dot/clipcheck/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

[中文说明](README.zh-CN.md)

**Pre-publish preflight checks for short videos.** Before you upload to
Douyin, Xiaohongshu, Bilibili, TikTok, YouTube Shorts or Instagram Reels,
run one command and find out whether the platform is about to crop your
canvas, turn your audio down, clip your peaks, or show subtitles nobody
can finish reading.

Everything runs locally with your own ffmpeg. Nothing is uploaded, no
platform account is touched, and there are zero Python dependencies.

```bash
clipcheck clip.mp4 --platform douyin
clipcheck clip.mp4 --platform xiaohongshu --subtitles subs.srt
clipcheck clip.mp4 --platform shorts --json --strict   # for CI
```

## What it checks

Each check reports `PASS` / `WARN` / `FAIL` (or `SKIP` when it cannot run —
a skipped check never counts as a pass) with a concrete fix hint:

- **Canvas** — aspect ratio and resolution against the platform preset
  (`douyin`, `douyin-lite`, `xiaohongshu`, `bilibili`, `tiktok`, `shorts`,
  `reels`; run `clipcheck --list-platforms`).
- **Encoding** — frame rate, video codec (H.264 preferred), pixel format
  (`yuv420p`), duration and file size against approximate platform limits.
- **Faststart** — parses the MP4 box order and fails if `moov` sits after
  `mdat` (players must download the whole file before starting).
- **Audio** — stream presence, integrated loudness and true peak measured
  with ffmpeg's `loudnorm` (target −14 LUFS, warn beyond ±2 LU, fail if
  true peak is above −1 dBTP), and long silence segments
  (`silencedetect`).
- **Picture** — black segments (`blackdetect`), e.g. a black head/tail;
  frozen segments of 2s+ (`freezedetect`), e.g. a stuck export frame
  from a bad export.
- **Subtitles** (`.srt` / `.ass`, optional) — cue duration, overlaps,
  line length, and **CJK-aware reading speed**: the heuristic is that a
  viewer comfortably reads ~12 CJK characters/second or ~20 Latin
  characters/second, with CJK characters counted individually and mixed
  lines combining both budgets. It is a heuristic, not a platform rule.

The report ends with a score out of 100 (FAIL −15, WARN −5) and a verdict.

### Sample output

Real output from the deliberately broken demo clip
(`examples/make-demo.sh` generates it: landscape canvas, 15 fps, MPEG-4,
no faststart, black head, long silence, clipping audio, unreadable
subtitles):

```
clipcheck 0.1.0 - broken.mp4 (platform: douyin)

[FAIL] Aspect ratio: 640x360 (aspect 1.778) does not match douyin (1080x1920, aspect 0.562); the platform will crop or pad it.
       fix: Re-export on a 1080x1920 canvas (blur-fill, crop or pad) before publishing.
[WARN] Resolution: 640x360 is below the recommended 1080x1920; the platform will upscale and it will look soft.
       fix: Export at 1080x1920 if your source allows.
[WARN] Frame rate: 15.00 fps is below 24; motion will look choppy.
       fix: Export at 24, 25, 30 or 60 fps unless the low rate is intentional.
[FAIL] Video codec: Video codec is mpeg4; short-video platforms expect H.264 (HEVC sometimes).
       fix: Re-encode: ffmpeg -i in -c:v libx264 -pix_fmt yuv420p -c:a aac out.mp4
[PASS] Pixel format: yuv420p.
[PASS] Duration: 8.0s.
[PASS] File size: 0.5 MB.
[FAIL] MP4 faststart (moov before mdat): moov box is after mdat; players must download the whole file first and some platforms reject or delay such uploads.
       fix: Remux with faststart: ffmpeg -i in.mp4 -c copy -movflags +faststart out.mp4
[PASS] Audio stream: Audio codec: aac.
[FAIL] Loudness: 2.1 LUFS is 16.1 LU away from the -14 LUFS target; it will sound drastically louder than neighboring videos.
       fix: Normalize to about -14 LUFS before publishing (ffmpeg loudnorm, two-pass).
[FAIL] True peak: True peak 6.4 dBTP is above -1 dBTP; encoding to AAC/Opus will clip and distort.
       fix: Lower the master volume / add a limiter so peaks stay below -1 dBTP.
[WARN] Long silence: 1 silence segment(s) of 2s+, longest 4.0s (0.0-4.0s).
       fix: Trim it unless the pause is intentional.
[WARN] Black segments: 1 black segment(s) of 0.5s+, longest 2.0s (0.0-2.0s).
       fix: Trim it unless the black beat is intentional.
[PASS] Subtitles: 3 cue(s) parsed.
[WARN] Subtitle cue duration: 1 cue(s) shorter than 0.8s (e.g. at 0.0s); viewers cannot finish reading.
       fix: Give each cue at least 0.8s, ideally 1.5s+.
[WARN] Subtitle overlaps: 1 cue(s) start before the previous cue ends.
       fix: Fix cue timings so they do not overlap.
[WARN] Subtitle line length: 1 line(s) longer than 20 CJK or 42 Latin characters; they may overflow the safe area on a phone.
       fix: Split long lines into two shorter lines or two cues.
[FAIL] Subtitle reading speed: 1 cue(s) are too fast to read; the worst (at 0.0s) needs 4.3x its on-screen time. Heuristic: ~12 CJK chars/s or ~20 Latin chars/s is comfortable reading speed.
       fix: Shorten the text or keep the cue on screen longer.

Score: 0/100  (5 pass, 7 warn, 6 fail, 0 skipped)
Verdict: DO NOT PUBLISH YET - fix the FAIL items above.
```

## Install

Requires Python 3.10+ and [ffmpeg](https://ffmpeg.org/download.html)
(`ffmpeg` + `ffprobe` on your PATH).

```bash
pip install clipcheck
clipcheck --help
```

## Usage

```bash
# Douyin preflight
clipcheck clip.mp4 --platform douyin

# Xiaohongshu 3:4 with subtitle readability checks
clipcheck clip.mp4 --platform xiaohongshu --subtitles subs.srt

# Bilibili landscape
clipcheck clip.mp4 --platform bilibili

# Machine-readable report; warnings also fail (CI)
clipcheck clip.mp4 --platform shorts --json --strict

clipcheck --list-platforms

# Batch: several files, or a whole folder (--recursive for subfolders)
clipcheck a.mp4 b.mp4 --platform douyin
clipcheck ./queue --recursive --platform douyin --json
```

Exit codes: `0` pass, `1` at least one FAIL (or WARN with `--strict`),
`2` usage error / missing file / missing ffmpeg. In batch mode an
unreadable file does not stop the run: it is reported in place, the rest
are still checked, and the exit code is `2`. `--subtitles` applies to a
single video only.

### JSON report schema

`--json` prints one object:

```json
{
  "tool": "clipcheck",
  "version": "0.1.0",
  "file": "clip.mp4",
  "platform": "douyin",
  "score": 85,
  "summary": {"pass": 11, "warn": 1, "fail": 1, "not_run": 0},
  "checks": [
    {
      "id": "loudness",
      "title": "Loudness",
      "status": "warn",
      "message": "...",
      "hint": "...",
      "details": {"integrated_lufs": -19.2, "target_lufs": -14.0,
                  "true_peak_dbtp": -3.1}
    }
  ]
}
```

`status` is one of `pass`, `warn`, `fail`, `not_run`. Check `id`s are
stable within a major version; `details` carries check-specific numbers.

Batch `--json` wraps one such object per file:
`{"tool", "version", "platform", "summary": {"files", "ready", "warn",
"fail", "error"}, "results": [...]}` where an unreadable file appears as
`{"file": ..., "error": ...}` instead of a report.

## GitHub Action

```yaml
- uses: biluo123456biluo-dot/clipcheck@v0.1.0
  with:
    video: out/clip.mp4
    platform: douyin
    subtitles: out/subs.srt   # optional
    strict: "true"            # optional
```

## Notes and limits

- Platform duration/file-size limits and safe areas change often and vary
  by account; the numbers here are approximate guardrails, documented in
  [docs/platform-specs.md](docs/platform-specs.md). Canvas sizes are the
  commonly recommended upload sizes.
- clipcheck only *checks*. To *fix* a clip (vertical canvas, loudness
  normalization, cover frame), see the companion tool
  [shortvideo-pack](https://github.com/biluo123456biluo-dot/shortvideo-pack):
  shortvideo-pack packs, clipcheck verifies.
- No login, upload or posting automation, by design. You review the
  report, you publish it yourself.

## Roadmap

- [ ] Safe-zone overlay check (title/caption areas per platform)
- [x] Frozen-frame detection
- [x] Batch mode for a folder of clips
- [ ] `--fix` suggestions as ready-to-run ffmpeg commands

Issues and pull requests are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
