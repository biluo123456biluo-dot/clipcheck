# Platform specs used by clipcheck

**Read this first:** canvas sizes below are the commonly recommended upload
sizes for each platform. Duration and file-size limits change often, differ
by account type/region, and are not always published as stable official
numbers — the values here are **approximate guardrails** chosen to catch
obvious mistakes, not official specifications. clipcheck only ever WARNs
on duration/file size, never FAILs, for exactly this reason. If a platform
has raised a limit for your account, trust the platform over this table
(and please open an issue so the table can be updated).

| Preset | Canvas | Aspect | Approx. max duration | Approx. max size | Loudness target |
| --- | --- | --- | --- | --- | --- |
| `douyin` | 1080x1920 | 9:16 | 15 min | 2 GB | −14 LUFS |
| `douyin-lite` | 720x1280 | 9:16 | 15 min | 2 GB | −14 LUFS |
| `xiaohongshu` | 1080x1440 | 3:4 | 15 min | 2 GB | −14 LUFS |
| `bilibili` | 1920x1080 | 16:9 | 4 h | 8 GB | −14 LUFS |
| `tiktok` | 1080x1920 | 9:16 | 60 min | 2 GB | −14 LUFS |
| `shorts` | 1080x1920 | 9:16 | 3 min | 2 GB | −14 LUFS |
| `reels` | 1080x1920 | 9:16 | 3 min | 4 GB | −14 LUFS |

Notes:

- **Loudness:** −14 LUFS integrated is the level most short-video platforms
  normalize playback to; it is used as the target for every preset.
  clipcheck warns beyond ±2 LU and fails beyond ±6 LU. True peak above
  −1 dBTP fails, because lossy re-encoding (AAC/Opus) will clip.
- **Safe zones:** platforms overlay titles, captions and buttons on parts
  of the frame (especially the bottom and right edges on vertical video).
  The exact overlay areas differ per platform/app version and are not
  stable published specs, so clipcheck does not hard-code safe-zone
  rectangles yet. Keep subtitles and faces away from the bottom ~20% and
  right edge of vertical canvases as a rule of thumb.
- **Subtitle reading speed:** ~12 CJK characters/second or ~20 Latin
  characters/second is clipcheck's documented heuristic for comfortable
  reading, not a platform rule.
