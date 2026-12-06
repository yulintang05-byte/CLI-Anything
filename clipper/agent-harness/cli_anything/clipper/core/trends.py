"""Trend intelligence for Clipper exports.

Loads a dated snapshot of TikTok / YouTube Shorts trending hashtags, sounds
and formats, and builds platform-optimized caption + hashtag packs for a clip.

The snapshot is plain JSON so an agent can refresh it (``trends refresh``
writes a new file) without code changes. Trends decay in days, so every
result carries the snapshot date and a staleness flag.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Optional

DEFAULT_SNAPSHOT = Path(__file__).resolve().parent.parent / "data" / "trends_snapshot.json"
STALE_AFTER_DAYS = 7

PLATFORMS = ("tiktok", "youtube_shorts")

# Platform packaging rules (best practice, not hard API limits).
PLATFORM_RULES = {
    "tiktok": {"max_hashtags": 5, "caption_max_chars": 2200, "core_tags": ["#fyp"]},
    "youtube_shorts": {"max_hashtags": 3, "caption_max_chars": 100, "core_tags": ["#shorts"]},
}


def load_snapshot(path: Optional[str] = None) -> dict:
    p = Path(path) if path else DEFAULT_SNAPSHOT
    if not p.exists():
        raise FileNotFoundError(f"Trend snapshot not found: {p}")
    with open(p) as f:
        data = json.load(f)
    for key in ("snapshot_date", "tiktok", "youtube_shorts"):
        if key not in data:
            raise ValueError(f"Snapshot missing required key: {key}")
    return data


def snapshot_age_days(snapshot: dict, today: Optional[date] = None) -> int:
    today = today or date.today()
    return (today - date.fromisoformat(snapshot["snapshot_date"])).days


def _platform(snapshot: dict, platform: str) -> dict:
    if platform not in PLATFORMS:
        raise ValueError(f"Unknown platform '{platform}'. Choose from: {', '.join(PLATFORMS)}")
    return snapshot[platform]


def list_hashtags(snapshot: dict, platform: str, niche: Optional[str] = None) -> list[dict]:
    tags = _platform(snapshot, platform).get("hashtags", [])
    if niche:
        tags = [t for t in tags if niche in t.get("niches", []) or "general" in t.get("niches", [])]
    return tags


def list_sounds(snapshot: dict) -> list[dict]:
    return snapshot["tiktok"].get("sounds", [])


def list_formats(snapshot: dict, niche: Optional[str] = None) -> list[dict]:
    fmts = snapshot["tiktok"].get("formats", [])
    if niche:
        fmts = [f for f in fmts if niche in f.get("niches", []) or "general" in f.get("niches", [])]
    return fmts


def build_pack(
    snapshot: dict,
    platform: str,
    topic: str,
    niche: Optional[str] = None,
    niche_tags: Optional[list[str]] = None,
    cta: Optional[str] = None,
    today: Optional[date] = None,
) -> dict:
    """Build a caption + hashtag pack for one clip on one platform.

    Mix = platform core tag + niche-specific tags (owned, evergreen) + the
    fastest-rising trending tags that match the niche, capped per platform.
    """
    rules = PLATFORM_RULES[platform] if platform in PLATFORM_RULES else None
    if rules is None:
        raise ValueError(f"Unknown platform '{platform}'. Choose from: {', '.join(PLATFORMS)}")

    def norm(t: str) -> str:
        t = t.strip().replace(" ", "")
        return t if t.startswith("#") else f"#{t}"

    picked: list[str] = []
    for t in rules["core_tags"] + [norm(t) for t in (niche_tags or [])]:
        if t.lower() not in [p.lower() for p in picked]:
            picked.append(t)

    # Only ride trends that match the niche: off-topic trend tags push the
    # clip to the wrong audience and tank retention. Generic tags only when
    # no niche is given.
    trending = [
        t for t in _platform(snapshot, platform).get("hashtags", [])
        if (niche in t.get("niches", []) if niche else "general" in t.get("niches", []))
    ]
    for t in trending:
        if len(picked) >= rules["max_hashtags"]:
            break
        if t["tag"].lower() not in [p.lower() for p in picked] and t["tag"] not in ("#viral", "#trending", "#fyp"):
            picked.append(t["tag"])
    picked = picked[: rules["max_hashtags"]]

    caption = topic.strip()
    if cta:
        caption = f"{caption} — {cta.strip()}"
    full = f"{caption} {' '.join(picked)}".strip()
    if len(full) > rules["caption_max_chars"]:
        # Trim caption text, never the tags.
        room = rules["caption_max_chars"] - len(" ".join(picked)) - 2
        full = f"{caption[:max(room, 0)].rstrip()}… {' '.join(picked)}"

    result = {
        "platform": platform,
        "caption": full,
        "hashtags": picked,
        "snapshot_date": snapshot["snapshot_date"],
        "stale": snapshot_age_days(snapshot, today) > STALE_AFTER_DAYS,
    }
    if platform == "tiktok":
        fmts = list_formats(snapshot, niche)
        fmts.sort(key=lambda f: 0 if niche and niche in f.get("niches", []) else 1)
        result["suggested_format"] = fmts[0]["name"] if fmts else None
        sounds = list_sounds(snapshot)
        result["suggested_sound"] = f"{sounds[0]['title']} — {sounds[0]['artist']}" if sounds else None
    return result
