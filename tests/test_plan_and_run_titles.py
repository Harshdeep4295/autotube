from agents.packaging import packaging_problems


def run_title_problem(title):
    return any("names no hardware" in p for p in packaging_problems(title, "ZERO GPU", kind="trend"))


def test_can_you_run_titles_must_answer_with_hardware():
    assert run_title_problem("Can You Run Ideogram 4.6 Dev at Home? The Honest Answer")
    assert run_title_problem("Can You Run Llama 405B at Home?")
    assert not run_title_problem("Can You Run NemoChonk Nano 95B at Home? Not on 16 GB")
    assert not run_title_problem("Can You Run Qwen5 at Home? Yes, on an 8 GB GPU")
    assert not run_title_problem("Can Your Laptop Run LongCat? Only on Data Center GPUs")
    assert not run_title_problem("Run Nanbeige4.3-3B Locally: 4 GB of RAM, No GPU?")   # not a 'can you run' title
    # kids titles pass no kind and are never checked
    assert not packaging_problems("Can you run a shop on AI?", "BIG IDEA")


def test_planner_rejects_concepts_and_counts_kept_days(monkeypatch):
    from scripts import plan_week as W

    class Check:
        def __init__(self):
            self.taken, self.kids = [], []

        def explainer_ok(self, t):
            return "already planned" if t["topic"] in self.taken else None

        def take_explainer(self, t):
            self.taken.append(t["topic"])

        def kids_ok(self, q):
            return None

        def take_kids(self, q):
            self.kids.append(q)

    c = Check()
    monkeypatch.setattr("agents.week_plan.load", lambda: {"days": [
        {"date": "2026-12-20", "explainer": {"topic": "Local Deep Research: a research assistant"}, "kids": {"topic": "Q1?"}},
        {"date": "2026-12-19", "explainer": {"topic": "made yesterday"}},
        {"date": "2026-12-22", "explainer": {"topic": "replanned"}}]})
    W.take_kept_days(c, ["2026-12-22"], "2026-12-20")
    assert c.taken == ["Local Deep Research: a research assistant"] and c.kids == ["Q1?"]

    bank = [{"ref": "bank:1", "topic": "LoRA explained", "kind": "concept", "entry": {"topic": "LoRA explained", "kind": "concept", "url": "u", "source_url": "s"}},
            {"ref": "bank:2", "topic": "Piper: offline voice", "kind": "tool", "entry": {"topic": "Piper: offline voice", "repo": "a/b"}}]
    monkeypatch.setattr(W.story_agent, "is_story_day", lambda d: False)
    days = W.build_plan(["2026-12-25"], {"days": [{"date": "2026-12-25", "explainer": {"ref": "bank:1", "why": "x"}}]},
                        {"checker": c, "bank": bank, "models": [], "areas": ["ai"], "kids_bank": []})
    assert days[0]["explainer"]["topic"] == "Piper: offline voice"
    assert "concept" in days[0]["explainer"]["why"]


def test_a_forced_bank_topic_keeps_its_source():
    from agents.research_agent import bank_entry, bank_topic
    e = bank_entry("llmfit:  find out which AI models your own PC can REALLY run")
    assert e and bank_topic(e)["source_url"].endswith("AlexsJones/llmfit/main/README.md")
    assert bank_entry("something not in the bank") is None
