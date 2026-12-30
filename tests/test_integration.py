import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from clipcheck.cli import main
from clipcheck.core import Status, run_checks
from clipcheck.platforms import PLATFORMS

FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")


@unittest.skipUnless(FFMPEG and FFPROBE, "ffmpeg/ffprobe not installed")
class TestIntegration(unittest.TestCase):
    def make_clip(self, directory: Path, name: str, extra: list[str],
                  duration: int = 3) -> Path:
        path = directory / name
        cmd = [
            FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i",
            f"testsrc2=size=720x1280:rate=30:duration={duration}",
            "-f", "lavfi", "-i",
            f"sine=frequency=440:sample_rate=48000:duration={duration}",
            *extra, str(path),
        ]
        subprocess.run(cmd, check=True, capture_output=True, text=True)
        return path

    def test_clean_clip_has_no_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            clip = self.make_clip(Path(tmp), "clean.mp4", [
                "-af", "volume=8dB", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-shortest", "-movflags", "+faststart",
            ])
            results = run_checks(clip, PLATFORMS["douyin-lite"],
                                 FFMPEG, FFPROBE)
            by_id = {r.id: r for r in results}
            failures = [r for r in results if r.status is Status.FAIL]
            self.assertEqual(failures, [],
                             f"unexpected FAILs: {[r.id for r in failures]}")
            self.assertEqual(by_id["faststart"].status, Status.PASS)
            self.assertEqual(by_id["aspect"].status, Status.PASS)
            self.assertEqual(by_id["black_frames"].status, Status.PASS)
            self.assertEqual(by_id["silence"].status, Status.PASS)
            self.assertEqual(by_id["frozen_frames"].status, Status.PASS)

    def test_broken_clip_is_caught(self):
        with tempfile.TemporaryDirectory() as tmp:
            clip = self.make_clip(Path(tmp), "broken.mp4", [
                # No faststart, wrong codec family settings, loud audio.
                "-af", "volume=6dB", "-c:v", "mpeg4", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-shortest",
            ])
            results = run_checks(clip, PLATFORMS["bilibili"], FFMPEG, FFPROBE)
            by_id = {r.id: r for r in results}
            # 720x1280 portrait does not match bilibili 16:9.
            self.assertEqual(by_id["aspect"].status, Status.FAIL)
            self.assertEqual(by_id["video_codec"].status, Status.FAIL)
            self.assertEqual(by_id["faststart"].status, Status.FAIL)

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            clip = self.make_clip(Path(tmp), "clean.mp4", [
                "-af", "volume=8dB", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-shortest", "-movflags", "+faststart",
            ])
            self.assertEqual(
                main([str(clip), "--platform", "douyin-lite"]), 0)
            self.assertEqual(main([str(Path(tmp) / "missing.mp4")]), 2)
            self.assertEqual(main(["--list-platforms"]), 0)


if __name__ == "__main__":
    unittest.main()
