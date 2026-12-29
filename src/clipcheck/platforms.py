"""Platform presets.

Canvas sizes are the commonly recommended upload sizes. Duration and
file-size limits change often and differ by account type, so the values
here are approximate guardrails, not official platform specifications.
See docs/platform-specs.md.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Platform:
    name: str
    width: int
    height: int
    description: str
    max_duration_s: float  # approximate
    max_size_mb: float  # approximate
    loudness_target_lufs: float = -14.0

    @property
    def aspect(self) -> float:
        return self.width / self.height


PLATFORMS: dict[str, Platform] = {
    p.name: p
    for p in [
        Platform("douyin", 1080, 1920, "Douyin vertical 9:16", 900, 2048),
        Platform("douyin-lite", 720, 1280, "Douyin vertical 9:16, smaller file", 900, 2048),
        Platform("xiaohongshu", 1080, 1440, "Xiaohongshu / RED 3:4", 900, 2048),
        Platform("bilibili", 1920, 1080, "Bilibili landscape 16:9", 4 * 3600, 8192),
        Platform("tiktok", 1080, 1920, "TikTok vertical 9:16", 3600, 2048),
        Platform("shorts", 1080, 1920, "YouTube Shorts vertical 9:16", 180, 2048),
        Platform("reels", 1080, 1920, "Instagram Reels vertical 9:16", 180, 4096),
    ]
}
