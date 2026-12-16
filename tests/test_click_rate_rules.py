"""Rules from the channel's click-rate data: concrete thumbnails, click rates in the week plan, and no
two videos of the same kind (voice, coding...) in a week whatever list the topic came from."""

import json
from datetime import datetime, timedelta, timezone

from agents import trend_agent as T
from agents.packaging import packaging_problems

NOW = datetime.now(timezone.utc)


def test_privacy_thumbnails_are_sent_back_for_explainers_only():
    for thumb in ("DATA STAYS HOME", "CODE STAYS HOME", "NO CLOUD", "FULLY OFFLINE"):
        assert any("privacy" in p for p in packaging_problems("Run Tabby Locally: A Free Copilot", thumb, kind="tool"))
    for thumb in ("ZERO GPU", "HD VIDEO ANYWHERE", "ASK YOUR PDFS", "4 GB RAM"):
        assert packaging_problems("Run GPT4All: AI Chatbot on Your Laptop", thumb, kind="tool") == []
    assert packaging_problems("Is your data private?", "KEEP IT SAFE") == []   # kids track: no kind, unchanged


def test_click_rates_reach_the_week_planner():
    from agents import content_db
    videos = [{"id": str(i), "title": f"Run Tool{i} Locally: thing {i}", "privacy": "public"} for i in range(12)]
    videos.append({"id": "s", "title": "Run Tool0 Locally #Shorts", "privacy": "public"})
    report = {"youtube": {"videos": [{"id": str(i), "views": 10, "impressions": 500 + i, "ctr": i / 100}
                                     for i in range(12)] + [{"id": "s", "impressions": 9000, "ctr": 0.5}]}}
    text = content_db.summary(content_db.build(videos, report))
    assert "CLICK RATE" in text and "11.0% of 511 shown - Run Tool11 Locally: thing 11" in text
    assert "Least clicked:\n" in text and "0.0% of 500 shown" in text
    assert "#Shorts" not in text.split("CLICK RATE")[1]     # Shorts are judged on swipes, not clicks
    few = content_db.build(videos[:3], report)
    assert "CLICK RATE" not in content_db.summary(few)       # too little data: say nothing


def test_tool_topics_count_toward_the_same_kind_rule():
    hist = [{"topic": "faster-whisper: transcribe audio up to four times faster for free", "source": "bank",
             "used_at": (NOW - timedelta(days=1)).isoformat()},
            {"topic": "LibreChat: a free ChatGPT-style app you host yourself", "source": "bank",
             "used_at": NOW.isoformat()},
            {"topic": "Bee listens to every voice", "source": "story", "used_at": NOW.isoformat()}]
    got = T.recent_themes(hist, NOW)
    assert "voice" in got and "language" not in got
    old = [{**hist[0], "used_at": (NOW - timedelta(days=9)).isoformat()}]
    assert T.recent_themes(old, NOW) == set()


def test_bank_puts_off_a_same_kind_topic_but_uses_it_if_nothing_else_is_left(monkeypatch, tmp_path):
    from agents import research_agent as RA
    bank = tmp_path / "bank.json"
    whisper = {"topic": "WhisperX: free speech to text with word timings", "url": "https://github.com/a/whisperx"}
    video = {"topic": "Wan2GP: free AI video on low-VRAM GPUs", "url": "https://github.com/a/wan2gp"}
    monkeypatch.setattr(RA.config, "EXPLAINER_TOPICS_FILE", str(bank))
    monkeypatch.setattr("agents.published.channel_titles", lambda: [])
    hist = [{"topic": "cohere-transcribe-2.0: the new speech-to-text model", "source": "trend", "theme": "voice",
             "used_at": NOW.isoformat()}]
    agent = RA.ResearchAgent.__new__(RA.ResearchAgent)
    bank.write_text(json.dumps({"topics": [whisper, video]}))
    assert agent._from_bank(1, hist)[0]["topic"].startswith("Wan2GP")
    bank.write_text(json.dumps({"topics": [whisper]}))
    assert agent._from_bank(1, hist)[0]["topic"].startswith("WhisperX")
