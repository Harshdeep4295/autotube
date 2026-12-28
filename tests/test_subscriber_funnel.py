"""Subscriber funnel (2026-12-28): search words + repo link above '...more', a Short with its own title,
kids videos pointing to a tool video, no drawbacks on thumbnails, a mid-video subscribe line, retitle."""

import json

import pytest

from agents import explainer_agent as E
from agents import explainer_short as S


def test_description_opens_with_search_words_and_repo_link():
    d = E.description_with_chapters(
        "Docling is a free tool that turns PDFs into data. This video explains what it does and how to start, "
        "using only what the project itself documents.\n\nMore text.",
        [{"t": 0, "title": "Intro"}], [], "Run Docling Locally: PDFs to AI-Ready Markdown on Your PC",
        "docling-project/docling")
    first_two = d.split("\n")[:2]
    assert first_two[0] == "How to install and run Docling on your own computer: free, open source, no cloud."
    assert first_two[1] == "Docling on GitHub: https://github.com/docling-project/docling"
    assert "This video explains" not in d and "itself documents" not in d
    assert "sub_confirmation=1" in d


def test_no_repo_keeps_the_old_opening():
    d = E.description_with_chapters("A story.\n\nMore.", [], [], "SpaceX Catches a Whole Starship", "")
    assert d.startswith("A story.")


def test_thumbnail_subtext_never_shows_a_drawback():
    assert E.safe_subtext("NON-COMMERCIAL") == ""
    assert E.safe_subtext("Slow on CPU") == ""
    assert E.safe_subtext("NO CLOUD") == "NO CLOUD"
    assert E.safe_subtext("FREE") == "FREE"


def test_explainer_short_gets_its_own_title():
    m = S.short_meta({"title": "Run Docling Locally: PDFs to AI-Ready Markdown on Your PC", "description": "x",
                      "short_hook": "One tool reads emails, ebooks, even video?"}, "https://youtu.be/abc")
    assert m["title"] == "One tool reads emails, ebooks, even video? Docling #Shorts"
    assert m["description"].startswith("Watch the full video: https://youtu.be/abc")   # link_comments reads this
    assert S.short_title("Run Jan Offline: X", "") == "Run Jan Offline: X #Shorts"
    assert S.short_title("Run Jan Offline: X", "Is Jan the free ChatGPT?") == "Is Jan the free ChatGPT? #Shorts"


def test_kids_description_links_the_newest_tool_video(tmp_path, monkeypatch):
    from agents import kids_agent as K
    log = tmp_path / "posted.json"
    log.write_text(json.dumps([
        {"title": "Run Docling Locally: PDFs", "url": "https://youtu.be/tool1"},
        {"title": "Run Docling Locally: PDFs #Shorts", "url": "https://youtu.be/short"},
        {"title": "What is AI? (Explained Like You're 5)", "url": "https://youtu.be/kid"}]))
    monkeypatch.setattr(K.config, "POSTED_FILE", str(log))
    d = K.description_for({"title": "Why do batteries wear out? (Explained Like You're 5)", "description": "Body."})
    assert "Try AI on your own computer, free: Run Docling Locally: PDFs https://youtu.be/tool1" in d


def test_chapter_two_asks_once_to_subscribe():
    from templates import explainer_prompts as P
    assert "subscribe" in P.SUBSCRIBE_RULE and "likes" in P.SUBSCRIBE_RULE


def test_retitle_keeps_description_and_tags():
    from scripts import channel_admin as C
    sent = {}

    class Req:
        def __init__(self, out): self.out = out
        def execute(self): return self.out

    class Videos:
        def list(self, **k): return Req({"items": [{"snippet": {
            "channelId": "ME", "title": "PrivateGPT: Chat With Your Files Fully Offline", "categoryId": "28",
            "description": "desc", "tags": ["privategpt"]}}]})
        def update(self, part, body): sent.update(body); return Req({})

    class Channels:
        def list(self, **k): return Req({"items": [{"id": "ME"}]})

    class YT:
        def videos(self): return Videos()
        def channels(self): return Channels()
    C.retitle(YT(), "jQrxm-1Wwfg", "Chat With Your PDFs Offline: PrivateGPT, Free and Local", False)
    assert sent["snippet"] == {"title": "Chat With Your PDFs Offline: PrivateGPT, Free and Local",
                               "categoryId": "28", "description": "desc", "tags": ["privategpt"]}
    with pytest.raises(SystemExit):
        C.retitle(YT(), "x", "", False)
