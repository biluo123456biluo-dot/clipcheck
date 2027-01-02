# Changelog

## 0.3.0 - 2027-01-02

- Batch mode: pass several video files or a folder (`--recursive` for
  subfolders) and get one report per file plus a batch summary, in text
  or `--json`. An unreadable file is reported in place without stopping
  the batch (exit code 2). Single-file output and exit codes are unchanged.

## 0.2.0 - 2026-12-30

- Frozen-segment check (`freezedetect`, 2s+): WARN, FAIL at 4s+; a freeze
  running to the end of the clip is closed with the clip duration.

## 0.1.0 - 2026-12-29

- First release.
- Platform presets: `douyin`, `douyin-lite`, `xiaohongshu`, `bilibili`,
  `tiktok`, `shorts`, `reels`.
- Checks: aspect ratio and resolution, frame rate, video codec, pixel
  format, duration, file size, MP4 faststart (moov/mdat box order), audio
  stream presence, integrated loudness and true peak (ffmpeg `loudnorm`
  measurement, −14 LUFS target), long silence (`silencedetect`), black
  segments (`blackdetect`).
- Subtitle checks for `.srt` / `.ass`: cue duration, overlaps, line
  length, and CJK-aware reading speed (~12 CJK chars/s or ~20 Latin
  chars/s heuristic).
- Human text report with a 0–100 score, `--json` machine-readable report,
  `--strict` mode, exit codes 0/1/2.
- Composite GitHub Action (`action.yml`) wrapping the CLI.
