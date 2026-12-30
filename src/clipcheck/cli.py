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
            "\nExit codes: 0 pass, 1 fail (or warn with --strict), "
            "2 usage / missing file / missing ffmpeg."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("video", nargs="?", type=Path,
                        help="Video file to check")
    parser.add_argument("--platform", default="douyin", choices=sorted(PLATFORMS),
                        help="Target platform preset (default: douyin)")
    parser.add_argument("--subtitles", type=Path, metavar="FILE",
                        help="Also check this .srt/.ass subtitle file")
    parser.add_argument("--json", action="store_true",
                        help="Print a machine-readable JSON report")
    parser.add_argument("--strict", action="store_true",
                        help="Treat WARN as failure (exit 1)")
    parser.add_argument("--list-platforms", action="store_true",
                        help="List platform presets and exit")
    parser.add_argument("--version", action="version",
                        version=f"clipcheck {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list_platforms:
        for platform in PLATFORMS.values():
            print(f"{platform.name:<14} {platform.width}x{platform.height:<6} "
                  f"{platform.description}")
        return 0
    if args.video is None:
        parser.print_usage(sys.stderr)
        print("clipcheck: give a video file to check (see --help)",
              file=sys.stderr)
        return 2
    if not args.video.is_file():
        print(f"clipcheck: video file not found: {args.video}", file=sys.stderr)
        return 2
    if args.subtitles and not args.subtitles.is_file():
        print(f"clipcheck: subtitle file not found: {args.subtitles}",
              file=sys.stderr)
        return 2

    try:
        ffmpeg, ffprobe = require_tools()
        cues = load_subtitles(args.subtitles) if args.subtitles else None
        platform = PLATFORMS[args.platform]
        results = run_checks(args.video, platform, ffmpeg, ffprobe, cues)
    except ClipcheckError as exc:
        print(f"clipcheck: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(
            to_json_dict(str(args.video), args.platform, results),
            ensure_ascii=False, indent=2,
        ))
    else:
        print(render_text(str(args.video), args.platform, results))
    return exit_code(results, strict=args.strict)


if __name__ == "__main__":
    raise SystemExit(main())
