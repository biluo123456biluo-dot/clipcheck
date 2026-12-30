import struct
import tempfile
import unittest
from pathlib import Path

from clipcheck.core import (
    CheckResult,
    Probe,
    Status,
    aspect_matches,
    check_faststart,
    check_resolution,
    mp4_box_order,
    parse_freeze_segments,
)
from clipcheck.platforms import PLATFORMS
from clipcheck.report import exit_code, summarize, to_json_dict


def make_mp4(path: Path, boxes: list[str]) -> None:
    with path.open("wb") as fh:
        for name in boxes:
            payload = b"\x00" * 8
            fh.write(struct.pack(">I4s", 8 + len(payload), name.encode()))
            fh.write(payload)


def probe(width=1080, height=1920):
    return Probe(duration=10, size_bytes=1_000_000, width=width, height=height,
                 fps=30, video_codec="h264", pix_fmt="yuv420p",
                 audio_codec="aac")


class TestFaststart(unittest.TestCase):
    def test_box_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.mp4"
            make_mp4(path, ["ftyp", "moov", "mdat"])
            self.assertEqual(mp4_box_order(path), ["ftyp", "moov", "mdat"])

    def test_faststart_pass_and_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "good.mp4"
            make_mp4(good, ["ftyp", "moov", "mdat"])
            self.assertEqual(check_faststart(good).status, Status.PASS)
            bad = Path(tmp) / "bad.mp4"
            make_mp4(bad, ["ftyp", "mdat", "moov"])
            self.assertEqual(check_faststart(bad).status, Status.FAIL)

    def test_non_mp4_not_run(self):
        result = check_faststart(Path("clip.webm"))
        self.assertEqual(result.status, Status.NOT_RUN)


class TestAspect(unittest.TestCase):
    def test_aspect_matches(self):
        douyin = PLATFORMS["douyin"]
        self.assertTrue(aspect_matches(1080, 1920, douyin))
        self.assertTrue(aspect_matches(720, 1280, douyin))
        self.assertFalse(aspect_matches(1920, 1080, douyin))
        self.assertTrue(aspect_matches(1080, 1440, PLATFORMS["xiaohongshu"]))

    def test_resolution_checks(self):
        douyin = PLATFORMS["douyin"]
        exact = {r.id: r.status for r in check_resolution(probe(), douyin)}
        self.assertEqual(exact, {"aspect": Status.PASS,
                                 "resolution": Status.PASS})
        landscape = {r.id: r.status
                     for r in check_resolution(probe(1920, 1080), douyin)}
        self.assertEqual(landscape["aspect"], Status.FAIL)
        small = {r.id: r.status
                 for r in check_resolution(probe(720, 1280), douyin)}
        self.assertEqual(small["aspect"], Status.PASS)
        self.assertEqual(small["resolution"], Status.WARN)


class TestScoring(unittest.TestCase):
    def result(self, status):
        return CheckResult("x", "X", status, "msg")

    def test_score(self):
        results = [self.result(Status.PASS), self.result(Status.WARN),
                   self.result(Status.FAIL), self.result(Status.NOT_RUN)]
        summary = summarize(results)
        self.assertEqual(summary["score"], 80)
        self.assertEqual(summary["counts"]["not_run"], 1)

    def test_score_floor(self):
        results = [self.result(Status.FAIL)] * 20
        self.assertEqual(summarize(results)["score"], 0)

    def test_exit_codes(self):
        self.assertEqual(exit_code([self.result(Status.PASS)]), 0)
        self.assertEqual(exit_code([self.result(Status.WARN)]), 0)
        self.assertEqual(exit_code([self.result(Status.WARN)], strict=True), 1)
        self.assertEqual(exit_code([self.result(Status.FAIL)]), 1)
        self.assertEqual(exit_code([self.result(Status.NOT_RUN)]), 0)

    def test_json_schema(self):
        payload = to_json_dict("a.mp4", "douyin", [self.result(Status.PASS)])
        for key in ("tool", "version", "file", "platform", "score",
                    "summary", "checks"):
            self.assertIn(key, payload)
        self.assertEqual(payload["summary"]["pass"], 1)
        check = payload["checks"][0]
        for key in ("id", "title", "status", "message", "hint", "details"):
            self.assertIn(key, check)


class TestPlatforms(unittest.TestCase):
    def test_expected_presets(self):
        expected = {
            "douyin": (1080, 1920), "douyin-lite": (720, 1280),
            "xiaohongshu": (1080, 1440), "bilibili": (1920, 1080),
            "tiktok": (1080, 1920), "shorts": (1080, 1920),
            "reels": (1080, 1920),
        }
        for name, size in expected.items():
            platform = PLATFORMS[name]
            self.assertEqual((platform.width, platform.height), size)


class TestFreezeParsing(unittest.TestCase):
    def test_closed_segment(self):
        stderr = ("lavfi.freezedetect.freeze_start: 0\n"
                  "lavfi.freezedetect.freeze_duration: 3\n"
                  "lavfi.freezedetect.freeze_end: 3\n")
        self.assertEqual(parse_freeze_segments(stderr, 5.0), [(0.0, 3.0)])

    def test_freeze_to_end_uses_clip_duration(self):
        stderr = "lavfi.freezedetect.freeze_start: 2\n"
        self.assertEqual(parse_freeze_segments(stderr, 5.0), [(2.0, 5.0)])

    def test_no_freeze(self):
        self.assertEqual(parse_freeze_segments("", 5.0), [])


if __name__ == "__main__":
    unittest.main()
