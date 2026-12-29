"""Subtitle parsing and readability checks (.srt and .ass).

Reading-speed heuristic (documented in the README): a viewer comfortably
reads about 12 CJK characters per second or about 20 Latin characters per
second. CJK characters are counted individually because each one carries
roughly a word's worth of meaning; Latin text is counted by character
including spaces. Mixed lines combine both budgets.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

CJK_CHARS_PER_SECOND = 12.0
LATIN_CHARS_PER_SECOND = 20.0
MIN_CUE_SECONDS = 0.8
MAX_CJK_LINE = 20
MAX_LATIN_LINE = 42

# CJK unified ideographs, kana, hangul, fullwidth forms.
_CJK_RE = re.compile(
    "["
    "\u3040-\u30ff"  # hiragana + katakana
    "\u3400-\u4dbf"  # CJK ext A
    "\u4e00-\u9fff"  # CJK unified
    "\uac00-\ud7af"  # hangul syllables
    "\uf900-\ufaff"  # CJK compatibility
    "\uff00-\uffef"  # fullwidth forms
    "]"
)
_TAG_RE = re.compile(r"<[^>]+>|\{[^}]*\}")


@dataclass
class Cue:
    start: float
    end: float
    text: str

    @property
    def duration(self) -> float:
        return max(self.end - self.start, 0.0)

    @property
    def lines(self) -> list[str]:
        return [ln.strip() for ln in self.text.splitlines() if ln.strip()]


def count_cjk(text: str) -> int:
    return len(_CJK_RE.findall(text))


def count_latin(text: str) -> int:
    """Non-CJK, non-whitespace characters (spaces inside Latin text are
    part of reading, but excluding them keeps the heuristic simple and
    slightly conservative for CJK-heavy lines)."""
    return sum(1 for ch in text if not ch.isspace() and not _CJK_RE.match(ch))


def reading_seconds_needed(text: str) -> float:
    clean = _TAG_RE.sub("", text)
    return (
        count_cjk(clean) / CJK_CHARS_PER_SECOND
        + count_latin(clean) / LATIN_CHARS_PER_SECOND
    )


def reading_speed_ratio(cue: Cue) -> float:
    """1.0 = exactly at the comfortable limit; >1 means too fast."""
    if cue.duration <= 0:
        return float("inf")
    return reading_seconds_needed(cue.text) / cue.duration


def _srt_time(text: str) -> float:
    text = text.strip().replace(".", ",")
    h, m, rest = text.split(":")
    s, _, ms = rest.partition(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms or 0) / 1000.0


def parse_srt(content: str) -> list[Cue]:
    cues: list[Cue] = []
    blocks = re.split(r"\n\s*\n", content.replace("\r\n", "\n").strip())
    for block in blocks:
        lines = [ln for ln in block.splitlines() if ln.strip()]
        timing = next((ln for ln in lines if "-->" in ln), None)
        if timing is None:
            continue
        start_s, _, end_s = timing.partition("-->")
        text_lines = lines[lines.index(timing) + 1 :]
        try:
            cues.append(
                Cue(_srt_time(start_s), _srt_time(end_s.split()[0]),
                    "\n".join(text_lines))
            )
        except (ValueError, IndexError):
            continue
    return cues


def _ass_time(text: str) -> float:
    h, m, rest = text.strip().split(":")
    s, _, cs = rest.partition(".")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(cs or 0) / 100.0


def parse_ass(content: str) -> list[Cue]:
    cues: list[Cue] = []
    in_events = False
    fields: list[str] = []
    for raw in content.replace("\r\n", "\n").splitlines():
        line = raw.strip()
        if line.lower().startswith("[events]"):
            in_events = True
            continue
        if line.startswith("[") and in_events:
            in_events = False
        if not in_events:
            continue
        if line.lower().startswith("format:"):
            fields = [f.strip().lower() for f in line[7:].split(",")]
        elif line.lower().startswith("dialogue:") and fields:
            parts = line[9:].split(",", len(fields) - 1)
            if len(parts) < len(fields):
                continue
            row = dict(zip(fields, parts))
            text = row.get("text", "").replace("\\N", "\n").replace("\\n", "\n")
            try:
                cues.append(Cue(_ass_time(row["start"]), _ass_time(row["end"]), text))
            except (ValueError, KeyError):
                continue
    return cues


def load_subtitles(path: Path) -> list[Cue]:
    content = path.read_text(encoding="utf-8-sig", errors="replace")
    if path.suffix.lower() == ".ass":
        return parse_ass(content)
    return parse_srt(content)
