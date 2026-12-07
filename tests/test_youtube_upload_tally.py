"""The Admin tile's daily YouTube upload count (owner, 2026-12-07: "a daily
counter to track youtube uploads ... so I can make sure we dont go over the
100"). Counted per Pacific day, when YouTube accepts videos.insert; quota
refusals counted apart."""
import inspect
from datetime import datetime
from zoneinfo import ZoneInfo

from src.publish import youtube_quota as yq

PT = ZoneInfo("America/Los_Angeles")


def _t(y, m, d, h, mi=0):
    return datetime(y, m, d, h, mi, tzinfo=PT).timestamp()


def test_it_counts_uploads_and_refusals_per_pacific_day():
    now = _t(2026, 12, 7, 23, 30)
    yq.record("upload", now); yq.record("upload", now); yq.record("refused", now)
    t = yq.today(now)
    assert (t["day"], t["uploads"], t["refused"], t["limit"]) == ("2026-12-07", 2, 1, 100)


def test_the_day_turns_at_midnight_pacific_not_utc():
    yq.record("upload", _t(2026, 12, 7, 23, 59))
    after = _t(2026, 12, 8, 0, 1)        # already Dec 8 in UTC hours before this
    t = yq.today(after)
    assert t["day"] == "2026-12-08" and t["uploads"] == 0 and t["yesterday"] == 1
    assert yq.resets_at(_t(2026, 12, 7, 15)) == _t(2026, 12, 8, 0)


def test_old_days_are_dropped():
    for d in range(1, 41):
        yq.record("upload", _t(2026, 10, 1, 12) + d * 86400)
    assert len(yq._read()) == yq.KEEP_DAYS


def test_a_broken_file_never_breaks_a_post():
    yq._INDEX.write_text("{not json")
    yq.record("upload")                   # logs and carries on
    assert yq.today()["uploads"] in (0, 1)


def test_the_uploader_counts_the_insert_and_the_quota_refusal():
    from src.publish.providers import youtube
    assert 'youtube_quota.record("upload")' in inspect.getsource(youtube.YouTube.post)
    assert 'youtube_quota.record("refused")' in inspect.getsource(youtube)


def test_the_admin_page_shows_it():
    from src.dashboard import api
    assert '"youtube": youtube_quota.today()' in inspect.getsource(api.admin_overview)
    assert 'id="ov-yt"' in api.ADMIN_HTML and "set('ov-yt'," in api.ADMIN_HTML
