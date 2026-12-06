import datetime as dt
import json
import subprocess
import sys

import pytest

from cli_anything.clipper.core import trends


@pytest.fixture
def pack():
    return trends.load_pack()


def test_newest_pack_loads(pack):
    assert pack["sounds"] and pack["formats"]


@pytest.mark.parametrize("platform", trends.PLATFORMS)
def test_hashtag_limits(pack, platform):
    for niche in [None] + trends.niches(pack):
        tags = trends.hashtags_for(pack, platform, niche)
        assert 0 < len(tags) <= pack["platform_rules"][platform]["hashtags_max"]
        assert len({t.lower() for t in tags}) == len(tags)
        assert all(t.startswith("#") for t in tags)


def test_niche_tags_first(pack):
    tags = trends.hashtags_for(pack, "tiktok", "gaming")
    assert tags[0] in pack["hashtags"]["by_niche"]["gaming"]


def test_unknown_inputs(pack):
    with pytest.raises(ValueError):
        trends.hashtags_for(pack, "myspace")
    with pytest.raises(ValueError):
        trends.hashtags_for(pack, "tiktok", "knitting")


def test_caption_fits(pack):
    for p in trends.PLATFORMS:
        tags = trends.hashtags_for(pack, p, "comedy")
        cap = trends.caption("x" * 400, tags, p, pack)
        assert len(cap) <= pack["platform_rules"][p]["caption_chars"]
        assert cap.endswith(tags[-1])


def test_stale(pack):
    assert trends.is_stale(pack, dt.date(2099, 1, 1))
    assert not trends.is_stale(pack, dt.date.fromisoformat(pack["date"]))


def test_cli_kit():
    out = subprocess.run(
        [sys.executable, "-m", "cli_anything.clipper", "--json", "trends", "kit",
         "--platform", "shorts", "--niche", "gaming", "--hook", "Top 5 clutch plays"],
        capture_output=True, text=True, check=True).stdout
    data = json.loads(out)
    assert data["platform"] == "shorts" and data["caption"]


def test_no_off_niche_rising_tag(pack):
    tags = trends.hashtags_for(pack, "tiktok", "holiday")
    allowed = set(pack["hashtags"]["by_niche"]["holiday"]) | set(pack["hashtags"]["seasonal"]) | {"#fyp"}
    assert set(tags) <= allowed
