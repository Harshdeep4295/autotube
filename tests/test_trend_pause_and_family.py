"""Dec 2026: three 'Can You Run … at Home? Not on 16 GB' videos in 9 days, two of one family.
Trends are paused for 30 days, a family gets one video a month, a planned day gives way at most once a
week, hand-set plan days are locked, and videos can be deleted only with the count typed again."""

import json
from datetime import date, datetime, timezone

import pytest

from agents import trend_agent as T


def test_pause_until(monkeypatch):
    monkeypatch.setattr(T.config, "TREND_PAUSE_UNTIL", "2027-01-28")
    assert T.paused(date(2026, 12, 29))
    assert not T.paused(date(2027, 1, 28))
    monkeypatch.setattr(T.config, "TREND_PAUSE_UNTIL", "")
    assert not T.paused(date(2026, 12, 29))


def test_trending_topic_is_none_while_paused(monkeypatch):
    monkeypatch.setattr(T, "paused", lambda today=None: True)
    monkeypatch.setattr(T.requests, "get", lambda *a, **k: pytest.fail("no network call while paused"))
    assert T.trending_topic([]) is None


def test_same_family_within_30_days_is_skipped():
    now = datetime(2026, 12, 27, tzinfo=timezone.utc)
    hist = [{"topic": "NemoChonk-Nano-95B: the new AI model from mistralai, and can you run it at home?",
             "source": "trend", "used_at": "2026-12-19T03:40:00"}]
    assert T.brand("mistralai/NemoChonk-Flash-422B-A24B-Preview") == "nemochonk"
    assert T.recent_family("mistralai/NemoChonk-Flash-422B-A24B-Preview", hist, now)
    assert not T.recent_family("Qwen/Qwen5-7B", hist, now)
    old = [dict(hist[0], used_at="2026-10-01T03:40:00")]
    assert not T.recent_family("mistralai/NemoChonk-Flash-422B", old, now)


def test_plan_beats_a_second_trend_in_a_week(monkeypatch, tmp_path):
    from agents import research_agent as RA
    monkeypatch.setattr(RA.config, "EXPLAINER_TOPIC_MODE", "bank")
    monkeypatch.setattr(RA.config, "EXPLAINER_TRENDS", True)
    from agents import story_agent
    monkeypatch.setattr(story_agent, "is_story_day", lambda *a, **k: False)
    recent = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
    hist = [{"topic": "X-9B: new model", "source": "trend", "used_at": recent},
            {"topic": "Some tool", "source": "bank", "used_at": recent}]
    agent = RA.ResearchAgent.__new__(RA.ResearchAgent)
    monkeypatch.setattr(agent, "_load_history", lambda: hist, raising=False)
    planned = {"topic": "WebLLM: run an AI chatbot in your browser", "source": "plan", "kind": "tool"}
    monkeypatch.setattr(agent, "_planned_today", lambda h: dict(planned), raising=False)
    monkeypatch.setattr(agent, "_save_to_history", lambda *a, **k: None, raising=False)
    monkeypatch.setattr(T, "trending_topic", lambda *a, **k: pytest.fail("trend must not be asked"))
    got = agent.get_topics(count=1, record=False)
    assert got[0]["topic"].startswith("WebLLM")


def test_locked_days_are_not_replanned(monkeypatch):
    from scripts import plan_week as P
    from agents import week_plan
    monkeypatch.setattr(week_plan, "load", lambda: {"days": [
        {"date": "2027-01-04", "locked": True, "explainer": {"topic": "A"}},
        {"date": "2027-01-05", "explainer": {"topic": "B"}}]})
    assert P.locked_days() == {"2027-01-04"}


def test_delete_needs_the_count_typed_again():
    from scripts import channel_admin as C

    class Boom:
        def __getattr__(self, name):
            pytest.fail("no API call without confirmation")
    with pytest.raises(SystemExit):
        C.delete(Boom(), ["a", "b"], confirm=1, dry_run=False)


def test_delete_skips_videos_of_other_channels(capsys):
    from scripts import channel_admin as C
    deleted = []

    class Req:
        def __init__(self, out): self.out = out
        def execute(self): return self.out

    class Videos:
        def list(self, **k): return Req({"items": [
            {"id": "a", "snippet": {"channelId": "ME", "title": "Mine"}},
            {"id": "b", "snippet": {"channelId": "OTHER", "title": "Theirs"}}]})
        def delete(self, id): deleted.append(id); return Req({})

    class Channels:
        def list(self, **k): return Req({"items": [{"id": "ME"}]})

    class YT:
        def videos(self): return Videos()
        def channels(self): return Channels()
    C.delete(YT(), ["a", "b", "c"], confirm=3, dry_run=False)
    assert deleted == ["a"]
    out = capsys.readouterr().out
    assert "not on this channel" in out and "not found" in out


def test_locked_plan_skips_the_grey_zone_judge(monkeypatch):
    from agents import topic_judge as J
    monkeypatch.setattr(J.config, "TOPIC_JUDGE", True)
    monkeypatch.setattr(J.topic_index, "similar", lambda new, past, k=5: [(0.86, "GPT4All: a private chatbot")])
    monkeypatch.setattr(J, "judge", lambda *a, **k: "GPT4All: a private chatbot")
    assert J.same_as("llamafile: one file", ["x"], "explainer")                        # judge says same
    assert J.same_as("llamafile: one file", ["x"], "explainer", use_judge=False) is None
    monkeypatch.setattr(J.topic_index, "similar", lambda new, past, k=5: [(0.97, "llamafile again")])
    assert J.same_as("llamafile: one file", ["x"], "explainer", use_judge=False)        # hard rule still holds


def test_the_30_day_plan_is_complete_and_has_no_repeats():
    from pathlib import Path
    plan = json.loads((Path(__file__).resolve().parent.parent / "data/week_plan.json").read_text())
    days = [d for d in plan["days"] if "2026-12-29" <= d["date"] <= "2027-01-27"]
    assert len(days) == 30 and all(d.get("locked") for d in days)
    tools = [d["explainer"] for d in days if d["explainer"]["kind"] == "tool"]
    assert all(t["url"].startswith("https://github.com/") and t["source_url"].startswith("https://raw.") for t in tools)
    assert not any(d["explainer"]["kind"] == "trend" for d in days)
    assert len({t["topic"] for t in tools}) == len(tools)
    assert len({d["kids"]["topic"] for d in days}) == 30


def test_for_today_carries_the_days_lock(monkeypatch):
    from agents import week_plan
    monkeypatch.setattr(week_plan.config, "WEEK_PLAN", True)
    monkeypatch.setattr(week_plan, "load", lambda: {"days": [
        {"date": "2027-01-09", "locked": True, "explainer": {"topic": "ebook2audiobook"}, "kids": {"topic": "Q?"}}]})
    assert week_plan.for_today("explainer", today="2027-01-09")["locked"] is True
    assert week_plan.for_today("kids", today="2027-01-09")["locked"] is True
