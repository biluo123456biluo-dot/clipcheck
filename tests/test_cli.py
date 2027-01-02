import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from clipcheck import cli
from clipcheck.core import CheckResult, ClipcheckError, Status


def result(status):
    return [CheckResult("aspect", "Aspect ratio", status, "msg")]


class TestExpandVideos(unittest.TestCase):
    def test_folder_sorted_deduped_and_filtered(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "b.MP4").touch()
            (root / "a.mp4").touch()
            (root / "notes.txt").touch()
            sub = root / "sub"
            sub.mkdir()
            (sub / "c.mov").touch()
            self.assertEqual(
                [p.name for p in cli.expand_videos([root, root / "a.mp4"])],
                ["a.mp4", "b.MP4"])
            self.assertEqual(
                [p.name for p in cli.expand_videos([root], recursive=True)],
                ["a.mp4", "b.MP4", "c.mov"])

    def test_missing_and_empty_folder_raise(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ClipcheckError):
                cli.expand_videos([Path(tmp) / "missing.mp4"])
            with self.assertRaises(ClipcheckError):
                cli.expand_videos([Path(tmp)])


class TestBatchMain(unittest.TestCase):
    def run_main(self, argv, fake_results):
        def fake_run_checks(video, platform, ffmpeg, ffprobe, cues=None):
            outcome = fake_results[Path(video).name]
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(cli, "require_tools",
                               return_value=("ffmpeg", "ffprobe")), \
                mock.patch.object(cli, "run_checks", side_effect=fake_run_checks), \
                redirect_stdout(out), redirect_stderr(err):
            code = cli.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_batch_json_summary_and_unreadable_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("good.mp4", "bad.mp4", "broken.mp4"):
                (root / name).touch()
            code, out, _ = self.run_main(
                [str(root), "--json"],
                {"good.mp4": result(Status.PASS),
                 "bad.mp4": result(Status.FAIL),
                 "broken.mp4": ClipcheckError("ffprobe could not read it")})
            payload = json.loads(out)
            self.assertEqual(code, 2)  # an unreadable file dominates
            self.assertEqual(payload["summary"],
                             {"files": 3, "ready": 1, "warn": 0,
                              "fail": 1, "error": 1})
            self.assertEqual(len(payload["results"]), 3)

    def test_batch_text_and_strict_warn_exit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.mp4").touch()
            (root / "b.mp4").touch()
            code, out, _ = self.run_main(
                [str(root), "--strict"],
                {"a.mp4": result(Status.PASS),
                 "b.mp4": result(Status.WARN)})
            self.assertEqual(code, 1)
            self.assertIn("Batch summary: 2 file(s), 1 ready, "
                          "1 with warnings, 0 failing, 0 unreadable.", out)

    def test_subtitles_rejected_for_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.mp4").touch()
            (root / "b.mp4").touch()
            subs = root / "subs.srt"
            subs.touch()
            code, _, err = self.run_main(
                [str(root), "--subtitles", str(subs)], {})
            self.assertEqual(code, 2)
            self.assertIn("--subtitles can only be used", err)


if __name__ == "__main__":
    unittest.main()
