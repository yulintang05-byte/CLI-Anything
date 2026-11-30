"""Trend packs: dated snapshots of viral sounds, hashtags and formats.

A trend pack is a JSON file (see ``data/trends_YYYY-MM-DD.json``). This module
loads the newest pack (or one given explicitly) and builds per-platform
posting kits: hashtag sets, sound suggestions, format ideas and a caption.
"""

from __future__ import annotations

import datetime as _dt
import glob
import json
import os
from typing import Optional

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
PLATFORMS = ("tiktok", "shorts", "reels")


def list_packs(data_dir: str = DATA_DIR) -> list[str]:
    return sorted(glob.glob(os.path.join(data_dir, "trends_*.json")))


def load_pack(path: Optional[str] = None, data_dir: str = DATA_DIR) -> dict:
    if path is None:
        packs = list_packs(data_dir)
        if not packs:
            raise FileNotFoundError(f"No trend packs found in {data_dir}")
        path = packs[-1]
    with open(path, "r", encoding="utf-8") as f:
        pack = json.load(f)
    for key in ("date", "sounds", "hashtags", "formats", "platform_rules"):
        if key not in pack:
            raise ValueError(f"Trend pack {path} missing '{key}'")
    pack["_path"] = path
    return pack


def is_stale(pack: dict, today: Optional[_dt.date] = None) -> bool:
    today = today or _dt.date.today()
    until = pack.get("valid_until") or pack["date"]
    return _dt.date.fromisoformat(until) < today


def niches(pack: dict) -> list[str]:
    return sorted(pack["hashtags"].get("by_niche", {}).keys())


def _dedupe(tags: list[str]) -> list[str]:
    seen, out = set(), []
    for t in tags:
        t = t if t.startswith("#") else f"#{t}"
        if t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
    return out


def hashtags_for(pack: dict, platform: str, niche: Optional[str] = None,
                 seasonal: bool = True) -> list[str]:
    """Build a hashtag set: niche tags first, then 1 trending/seasonal, then a broad tag."""
    if platform not in PLATFORMS:
        raise ValueError(f"Unknown platform '{platform}'. Choose: {', '.join(PLATFORMS)}")
    rules = pack["platform_rules"][platform]
    tags = pack["hashtags"]
    niche_tags = tags.get("by_niche", {}).get(niche, []) if niche else []
    if niche and not niche_tags:
        raise ValueError(f"Unknown niche '{niche}'. Choose: {', '.join(niches(pack))}")
    rising = [t for t in tags.get("rising", []) if t in niche_tags]
    if not niche:  # only borrow an off-niche rising tag when no niche is set
        rising = tags.get("rising", [])[:1]
    pool = niche_tags[:2] + rising[:1]
    if seasonal:
        pool += tags.get("seasonal", [])[:1]
    broad = "#shorts" if platform == "shorts" else "#fyp"
    if platform != "reels":
        pool.append(broad)
    pool += niche_tags[2:]
    return _dedupe(pool)[: rules["hashtags_max"]]


def sounds_for(pack: dict, platform: str, niche: Optional[str] = None,
               limit: int = 3) -> list[dict]:
    sounds = [s for s in pack["sounds"]
              if s.get("platform") in (platform, None) or platform == "reels"]
    if niche:
        matched = [s for s in sounds if niche in s.get("fit", [])]
        sounds = matched + [s for s in sounds if s not in matched]
    order = {"rising": 0, "peaking": 1}
    sounds.sort(key=lambda s: order.get(s.get("momentum"), 2))
    if niche:  # keep niche matches first after momentum sort
        sounds.sort(key=lambda s: 0 if niche in s.get("fit", []) else 1)
    return sounds[:limit]


def formats_for(pack: dict, platform: str, niche: Optional[str] = None) -> list[dict]:
    fmts = [f for f in pack["formats"] if platform in f.get("platforms", [])]
    if niche:
        fmts.sort(key=lambda f: 0 if niche in f.get("niches", []) else 1)
    return fmts


def caption(hook: str, tags: list[str], platform: str, pack: dict,
            cta: str = "Follow for more") -> str:
    limit = pack["platform_rules"][platform]["caption_chars"]
    tag_str = " ".join(tags)
    body = f"{hook.strip()} {cta}".strip()
    room = limit - len(tag_str) - 1
    if room < 10:
        return tag_str[:limit]
    if len(body) > room:
        body = body[: room - 1].rstrip() + "…"
    return f"{body} {tag_str}"


def kit(pack: dict, platform: str, niche: Optional[str] = None,
        hook: str = "", cta: str = "Follow for more") -> dict:
    tags = hashtags_for(pack, platform, niche)
    rules = pack["platform_rules"][platform]
    return {
        "pack_date": pack["date"],
        "stale": is_stale(pack),
        "platform": platform,
        "niche": niche,
        "hashtags": tags,
        "sounds": [f"{s['title']} — {s['artist']}" for s in sounds_for(pack, platform, niche)],
        "formats": [f["name"] for f in formats_for(pack, platform, niche)[:3]],
        "ideal_seconds": rules["ideal_seconds"],
        "caption": caption(hook, tags, platform, pack, cta) if hook else None,
        "notes": rules.get("notes", ""),
    }
