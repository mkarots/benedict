"""ClaudeLLM default model and response blocks."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from anthropic.types import TextBlock, ThinkingBlock, ToolUseBlock

from benedict.llm.llm_claude import DEFAULT_ANTHROPIC_MODEL, ClaudeLLM

REPO_ROOT = Path(__file__).resolve().parents[2]
RETIRED_MODEL = "claude-3-5-sonnet-20241022"


def _claude(monkeypatch: pytest.MonkeyPatch, model: str | None = None) -> ClaudeLLM:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.delenv("ANTHROPIC_MODEL", raising=False)
    return ClaudeLLM(model=model)


def _reply(llm: ClaudeLLM, content: list) -> str | dict:
    llm.client.messages.create = lambda **kwargs: SimpleNamespace(content=content)  # type: ignore[method-assign]
    result = llm.generate(messages=[{"role": "user", "content": "What language is this?"}])
    assert isinstance(result, (str, dict))
    return result


class TestClaudeLLMDefaults:
    def test_default_model_is_current_sonnet(self, monkeypatch):
        llm = _claude(monkeypatch)
        assert llm.model == "claude-sonnet-5-6"
        assert llm.model == DEFAULT_ANTHROPIC_MODEL

    def test_environment_overrides_default(self, monkeypatch):
        _claude(monkeypatch)
        monkeypatch.setenv("ANTHROPIC_MODEL", "claude-haiku-5-5")
        assert ClaudeLLM().model == "claude-haiku-5-5"

    def test_constructor_argument_overrides_environment(self, monkeypatch):
        monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
        monkeypatch.setenv("ANTHROPIC_MODEL", "claude-haiku-5-5")
        assert ClaudeLLM(model="claude-opus-5-6").model == "claude-opus-5-6"

    def test_missing_api_key_raises(self, monkeypatch):
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        with pytest.raises(ValueError, match="ANTHROPIC_API_KEY"):
            ClaudeLLM()


class TestClaudeLLMResponses:
    def test_text_block_is_the_reply(self, monkeypatch):
        llm = _claude(monkeypatch)
        reply = _reply(llm, [TextBlock(type="text", text="Python.")])
        assert reply == "Python."

    def test_thinking_block_before_text_is_not_the_reply(self, monkeypatch):
        llm = _claude(monkeypatch)
        reply = _reply(
            llm,
            [
                ThinkingBlock(type="thinking", thinking="", signature="sig-1"),
                TextBlock(type="text", text="Python."),
            ],
        )
        assert reply == "Python."

    def test_thinking_only_response_is_empty(self, monkeypatch):
        llm = _claude(monkeypatch)
        reply = _reply(llm, [ThinkingBlock(type="thinking", thinking="", signature="sig-1")])
        assert reply == ""

    def test_tool_turn_sends_thinking_block_back(self, monkeypatch):
        llm = _claude(monkeypatch)
        reply = _reply(
            llm,
            [
                ThinkingBlock(type="thinking", thinking="", signature="sig-1"),
                TextBlock(type="text", text="Looking."),
                ToolUseBlock(
                    type="tool_use", id="toolu_1", name="search_code", input={"query": "main"}
                ),
            ],
        )
        assert reply == {
            "tool_calls": [{"id": "toolu_1", "name": "search_code", "input": {"query": "main"}}],
            "assistant_content": [
                {"type": "thinking", "thinking": "", "signature": "sig-1"},
                {"type": "text", "text": "Looking."},
                {
                    "type": "tool_use",
                    "id": "toolu_1",
                    "name": "search_code",
                    "input": {"query": "main"},
                },
            ],
        }

    def test_plain_thinking_object_without_model_dump(self, monkeypatch):
        llm = _claude(monkeypatch)
        thinking = SimpleNamespace(type="thinking", thinking="", signature="sig-2")
        text = SimpleNamespace(type="text", text="Still Python.")
        reply = _reply(llm, [thinking, text])
        assert reply == "Still Python."

    def test_api_error_is_raised(self, monkeypatch):
        llm = _claude(monkeypatch)

        def _fail(**kwargs):
            raise RuntimeError("model retired")

        llm.client.messages.create = _fail  # type: ignore[method-assign]
        with pytest.raises(RuntimeError, match="model retired"):
            llm.generate(messages=[{"role": "user", "content": "Hi"}])


def test_llm_package_does_not_export_the_provider_default():
    import benedict.llm as llm

    assert "DEFAULT_ANTHROPIC_MODEL" not in llm.__all__
    assert not hasattr(llm, "DEFAULT_ANTHROPIC_MODEL")


def test_default_model_is_documented_once():
    configuration = (REPO_ROOT / "docs" / "configuration.md").read_text(encoding="utf-8")
    assert DEFAULT_ANTHROPIC_MODEL in configuration
    assert RETIRED_MODEL not in configuration
    for rel in (
        "src/benedict/llm/llm_claude.py",
        "src/benedict/main.py",
        "src/benedict/llm/__init__.py",
    ):
        assert RETIRED_MODEL not in (REPO_ROOT / rel).read_text(encoding="utf-8")
