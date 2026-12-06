"""Tests for the trends module and CLI."""
import json
from datetime import date

import pytest
from click.testing import CliRunner

from cli_anything.clipper.core import trends
from cli_anything.clipper.clipper_cli import cli


@pytest.fixture
def snap():
    return trends.load_snapshot()


def test_snapshot_loads(snap):
    assert snap["tiktok"]["hashtags"]
    assert snap["youtube_shorts"]["hashtags"]


def test_niche_filter_keeps_general(snap):
    tags = trends.list_hashtags(snap, "tiktok", "gaming")
    names = [t["tag"] for t in tags]
    assert "#freefirexben10" in names
    assert "#booktok" not in names


def test_pack_respects_caps(snap):
    for plat, rules in trends.PLATFORM_RULES.items():
        p = trends.build_pack(snap, plat, "Clutch 1v4", niche="gaming", niche_tags=["valorant", "#clutch"])
        assert len(p["hashtags"]) <= rules["max_hashtags"]
        assert len(p["caption"]) <= rules["caption_max_chars"]
        assert p["hashtags"][0] == rules["core_tags"][0]


def test_pack_trims_long_caption_not_tags(snap):
    p = trends.build_pack(snap, "youtube_shorts", "x" * 300)
    assert len(p["caption"]) <= 100
    assert p["caption"].endswith(" ".join(p["hashtags"]))


def test_stale_flag(snap):
    p = trends.build_pack(snap, "tiktok", "t", today=date(2030, 1, 1))
    assert p["stale"] is True


def test_unknown_platform(snap):
    with pytest.raises(ValueError):
        trends.build_pack(snap, "myspace", "t")


def test_cli_pack_json():
    r = CliRunner().invoke(cli, ["--json", "trends", "pack", "--topic", "Year recap", "--niche", "recap", "--cta", "link in bio"])
    assert r.exit_code == 0, r.output
    packs = json.loads(r.output)
    assert {p["platform"] for p in packs} == {"tiktok", "youtube_shorts"}


def test_pack_excludes_off_niche_trends(snap):
    p = trends.build_pack(snap, "tiktok", "t", niche="gaming")
    assert "#spotifywrapped" not in p["hashtags"]
    assert "#freefirexben10" in p["hashtags"]
    assert p["suggested_format"] == "Tries to Act Nonchalant"
