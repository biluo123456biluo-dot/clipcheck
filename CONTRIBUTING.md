# Contributing

Thanks for helping improve clipcheck.

## Development setup

```bash
git clone https://github.com/biluo123456biluo-dot/clipcheck.git
cd clipcheck
pip install -e .
```

You also need `ffmpeg` and `ffprobe` on your PATH for the integration tests
(they skip themselves when ffmpeg is missing).

## Running tests

```bash
python -m unittest discover -s tests -v
```

Try the deliberately broken demo clip:

```bash
./examples/make-demo.sh
clipcheck demo-out/broken.mp4 --platform douyin --subtitles demo-out/broken.srt
```

## Guidelines

- Keep the zero-dependency rule: standard library + the user's ffmpeg only.
- A check that cannot run must report `not_run`, never `pass`.
- New platform presets need a real, commonly recommended canvas behind
  them; duration/size limits must be documented as approximate in
  `docs/platform-specs.md`, with no invented official citations.
- Anything that touches a platform account (login, upload, posting) is out
  of scope by design. This tool only checks files locally.
- Add or update tests for behavior changes, and note user-visible changes
  in `CHANGELOG.md` under "Unreleased".
