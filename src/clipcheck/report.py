"""Scoring and report rendering (text + JSON)."""

from __future__ import annotations

from . import __version__
from .core import CheckResult, Status

FAIL_PENALTY = 15
WARN_PENALTY = 5


def summarize(results: list[CheckResult]) -> dict:
    counts = {status.value: 0 for status in Status}
    for result in results:
        counts[result.status.value] += 1
    score = max(
        0,
        100 - FAIL_PENALTY * counts["fail"] - WARN_PENALTY * counts["warn"],
    )
    return {"score": score, "counts": counts}


def exit_code(results: list[CheckResult], strict: bool = False) -> int:
    statuses = {r.status for r in results}
    if Status.FAIL in statuses:
        return 1
    if strict and Status.WARN in statuses:
        return 1
    return 0


def to_json_dict(file: str, platform: str,
                 results: list[CheckResult]) -> dict:
    summary = summarize(results)
    return {
        "tool": "clipcheck",
        "version": __version__,
        "file": file,
        "platform": platform,
        "score": summary["score"],
        "summary": {
            "pass": summary["counts"]["pass"],
            "warn": summary["counts"]["warn"],
            "fail": summary["counts"]["fail"],
            "not_run": summary["counts"]["not_run"],
        },
        "checks": [
            {
                "id": r.id,
                "title": r.title,
                "status": r.status.value,
                "message": r.message,
                "hint": r.hint,
                "details": r.details,
            }
            for r in results
        ],
    }


_LABELS = {
    Status.PASS: "PASS",
    Status.WARN: "WARN",
    Status.FAIL: "FAIL",
    Status.NOT_RUN: "SKIP",
}


def render_text(file: str, platform: str, results: list[CheckResult]) -> str:
    summary = summarize(results)
    counts = summary["counts"]
    lines = [
        f"clipcheck {__version__} - {file} (platform: {platform})",
        "",
    ]
    for r in results:
        lines.append(f"[{_LABELS[r.status]}] {r.title}: {r.message}")
        if r.hint and r.status in (Status.WARN, Status.FAIL):
            lines.append(f"       fix: {r.hint}")
    lines += [
        "",
        f"Score: {summary['score']}/100  "
        f"({counts['pass']} pass, {counts['warn']} warn, "
        f"{counts['fail']} fail, {counts['not_run']} skipped)",
    ]
    if counts["fail"]:
        lines.append("Verdict: DO NOT PUBLISH YET - fix the FAIL items above.")
    elif counts["warn"]:
        lines.append("Verdict: publishable, but review the WARN items above.")
    else:
        lines.append("Verdict: ready to publish.")
    return "\n".join(lines)
