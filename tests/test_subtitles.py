import unittest

from clipcheck.core import Status, check_subtitles
from clipcheck.subtitles import (
    Cue,
    count_cjk,
    count_latin,
    parse_ass,
    parse_srt,
    reading_seconds_needed,
    reading_speed_ratio,
)

SRT = """1
00:00:00,000 --> 00:00:02,000
你好世界

2
00:00:02,500 --> 00:00:04,000
Hello there, this is a test
"""


class TestParsing(unittest.TestCase):
    def test_parse_srt(self):
        cues = parse_srt(SRT)
        self.assertEqual(len(cues), 2)
        self.assertEqual(cues[0].start, 0.0)
        self.assertEqual(cues[0].end, 2.0)
        self.assertEqual(cues[0].text, "你好世界")
        self.assertAlmostEqual(cues[1].duration, 1.5)

    def test_parse_srt_skips_garbage(self):
        self.assertEqual(parse_srt("not subtitles\nat all"), [])

    def test_parse_ass(self):
        ass = (
            "[Script Info]\nTitle: t\n\n[Events]\n"
            "Format: Layer, Start, End, Style, Text\n"
            "Dialogue: 0,0:00:01.00,0:00:03.50,Default,你好\\N世界, again\n"
        )
        cues = parse_ass(ass)
        self.assertEqual(len(cues), 1)
        self.assertEqual(cues[0].start, 1.0)
        self.assertEqual(cues[0].end, 3.5)
        self.assertIn("你好", cues[0].text)
        self.assertIn("again", cues[0].text)


class TestCounting(unittest.TestCase):
    def test_count_cjk(self):
        self.assertEqual(count_cjk("你好世界"), 4)
        self.assertEqual(count_cjk("hello 世界"), 2)
        self.assertEqual(count_cjk("こんにちは"), 5)

    def test_count_latin(self):
        self.assertEqual(count_latin("hello world"), 10)
        self.assertEqual(count_latin("你好 hi"), 2)

    def test_reading_seconds(self):
        # 12 CJK chars = 1 second at the documented heuristic.
        self.assertAlmostEqual(reading_seconds_needed("你" * 12), 1.0)
        # 20 Latin chars = 1 second.
        self.assertAlmostEqual(reading_seconds_needed("a" * 20), 1.0)
        # Tags do not count.
        self.assertAlmostEqual(reading_seconds_needed("<b>" + "你" * 12 + "</b>"), 1.0)

    def test_reading_speed_ratio(self):
        fast = Cue(0.0, 1.0, "你" * 24)  # needs 2s, gets 1s
        self.assertAlmostEqual(reading_speed_ratio(fast), 2.0)
        ok = Cue(0.0, 2.0, "你" * 12)
        self.assertAlmostEqual(reading_speed_ratio(ok), 0.5)


class TestSubtitleChecks(unittest.TestCase):
    def statuses(self, cues):
        return {r.id: r.status for r in check_subtitles(cues)}

    def test_empty_cues_fail(self):
        results = check_subtitles([])
        self.assertEqual(results[0].status, Status.FAIL)

    def test_good_cues_pass(self):
        cues = [Cue(0, 2, "你好世界"), Cue(2.5, 4.5, "第二句字幕")]
        statuses = self.statuses(cues)
        self.assertTrue(all(s is Status.PASS for s in statuses.values()))

    def test_fast_cue_fails_reading_speed(self):
        cues = [Cue(0, 0.5, "这是一句非常非常长的字幕观众根本来不及看完它")]
        statuses = self.statuses(cues)
        self.assertEqual(statuses["subtitle_reading_speed"], Status.FAIL)
        self.assertEqual(statuses["subtitle_duration"], Status.WARN)

    def test_overlap_warns(self):
        cues = [Cue(0, 2, "第一句"), Cue(1.5, 3.5, "第二句")]
        self.assertEqual(self.statuses(cues)["subtitle_overlap"], Status.WARN)

    def test_long_line_warns(self):
        cues = [Cue(0, 5, "你" * 30)]
        self.assertEqual(self.statuses(cues)["subtitle_line_length"], Status.WARN)


if __name__ == "__main__":
    unittest.main()
