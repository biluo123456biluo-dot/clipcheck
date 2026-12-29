# Security Policy

clipcheck runs entirely locally: it reads the video/subtitle files you point
it at and shells out to your own `ffmpeg`/`ffprobe`. It makes no network
requests and collects no telemetry.

## Reporting a vulnerability

Please report security issues privately via GitHub's private vulnerability
reporting on this repository (Security tab → "Report a vulnerability")
instead of opening a public issue. Include the clipcheck version
(`clipcheck --version`), your OS, and steps to reproduce.

Note that clipcheck passes file paths to ffmpeg; only run it on files from
sources you trust, the same as with ffmpeg itself.
