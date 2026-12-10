from unittest import mock

from agents import upload_agent as U


def test_explainers_join_their_topic_playlists():
    assert U.topic_playlists("Run Aider: AI Pair Programming Directly in Your Terminal") == ["Free AI Coding Assistants"]
    assert "New AI Models: Can You Run Them at Home?" in U.topic_playlists("Can You Run Kimi K3.1 Pro at Home?")
    assert "Run Big AI Models on Small Hardware" in U.topic_playlists("Run the Right Local LLM on 8, 16 or 24 GB GPUs")
    assert U.topic_playlists("Gemini 4 Argon: How Google's AI Transforms Coding") == []
    assert U.topic_playlists("Run Ollama Locally #Shorts") == []


def test_kids_and_shorts_get_no_topic_playlists():
    agent = U.UploadAgent.__new__(U.UploadAgent)
    added = []
    with mock.patch.object(agent, "_find_playlist", side_effect=lambda n: n, create=True), \
            mock.patch.object(agent, "_add_to_playlist", side_effect=lambda v, p: added.append(p), create=True):
        agent._post_upload("k", "Explained Like You're 5", "What is AI? (Explained Like You're 5)")
        agent._post_upload("s", "", "Run Aider in Your Terminal #Shorts")
        agent._post_upload("e", "Run AI Locally", "Run Aider: AI Pair Programming Directly in Your Terminal")
    assert added == ["Explained Like You're 5", "Run AI Locally", "Free AI Coding Assistants"]
