import json

import httpx
import pytest

from rigBuilder import ai
from rigBuilder.ai import engine
from rigBuilder.core import llmProfiles
from rigBuilder.core.settings import Settings, settings


def testCommandsUseTheCapturedProfile(tmp_path, monkeypatch):
    """Changing profiles switches the provider, model, and response language."""
    requests = []

    def reply(request):
        """Return a compatible response while recording the outgoing request."""
        requests.append((str(request.url), request.headers["Authorization"], json.loads(request.content)))
        return httpx.Response(200, json={"choices": [{"message": {"content": "Describe changes"}}]})

    profiles = {
        "DeepSeek": {
            "baseUrl": "https://api.deepseek.com", "model": "deepseek-flash",
            "keyEnv": "TEST_DEEPSEEK_KEY", "language": "Russian",
        },
        "Router": {"baseUrl": "https://openrouter.ai/api/v1", "model": "some/new-model", "keyEnv": "TEST_ROUTER_KEY"},
    }
    monkeypatch.setattr(llmProfiles, "LLM_PROFILES_PATH", str(tmp_path / "llmProfiles.json"))
    llmProfiles.saveLlmProfiles(profiles)
    monkeypatch.setattr(settings, "llmProfile", "DeepSeek")
    monkeypatch.setenv("TEST_DEEPSEEK_KEY", "test-deepseek")
    monkeypatch.setenv("TEST_ROUTER_KEY", "test-router")

    with httpx.Client(transport=httpx.MockTransport(reply)) as client:
        monkeypatch.setattr(engine.httpx, "post", client.post)
        firstJob = ai.task("diff_summary", "+change")
        settings.llmProfile = "Router"
        assert firstJob() == ai.task("diff_description", "+next change")() == "Describe changes"

    first, second = requests
    assert first[:2] == ("https://api.deepseek.com/chat/completions", "Bearer test-deepseek")
    assert second[:2] == ("https://openrouter.ai/api/v1/chat/completions", "Bearer test-router")
    assert first[2]["model"] == "deepseek-flash"
    assert second[2]["model"] == "some/new-model"
    assert "suitable for a git commit message" in first[2]["messages"][0]["content"]
    assert "high-level description of the changes" in second[2]["messages"][0]["content"]
    assert "Write the response in Russian." in first[2]["messages"][0]["content"]
    assert "Write the response in English." in second[2]["messages"][0]["content"]
    assert "+change" in first[2]["messages"][-1]["content"]


def testMissingKeyProducesSetupInstructions(monkeypatch):
    """A missing environment variable fails before the network call."""
    monkeypatch.delenv("TEST_MISSING_KEY", raising=False)
    connection = engine.Connection("https://example.com/v1", "test", "TEST_MISSING_KEY")

    with pytest.raises(engine.AiError, match="TEST_MISSING_KEY.*restart Rig Builder"):
        connection.test()


def testMalformedProfileFailsWhenTaskRuns(tmp_path, monkeypatch):
    """Deliver malformed profile errors through the background job."""
    monkeypatch.setattr(llmProfiles, "LLM_PROFILES_PATH", str(tmp_path / "llmProfiles.json"))
    monkeypatch.setattr(settings, "llmProfile", "Custom")
    llmProfiles.saveLlmProfiles({"Custom": {"model": None}})

    job = ai.task("diff_description", "+change")

    with pytest.raises(engine.AiError, match="Could not read the shared LLM profiles"):
        job()


def testEmptyFencedDocumentationIsAnError():
    """Keep an empty fenced response from replacing existing documentation."""
    with pytest.raises(engine.AiError, match="empty documentation"):
        ai.doc_generator.run("print(1)", lambda prompt, text: "```markdown\n```")


def testWorkspaceSettingsKeepOnlyTheLlmProfileSelection(tmp_path):
    """The workspace stores the active name while profile fields live in the shared catalog."""
    workspaceSettings = Settings()
    workspaceSettings.fromDict({"llmProfile": "DeepSeek", "llmProfiles": {}, "language": "Russian"})

    settingsPath = str(tmp_path / "settings.json")
    llmProfiles.saveWorkspaceProfile(settingsPath, workspaceSettings.toDict(), "Router")
    loadedSettings = Settings()
    loadedSettings.load(settingsPath)

    assert {key: value for key, value in loadedSettings.toDict().items() if key.startswith("llm")} == {
        "llmProfile": "Router",
    }
