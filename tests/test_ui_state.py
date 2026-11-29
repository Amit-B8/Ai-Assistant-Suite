from dataclasses import replace
import pytest
from src.config import Settings
from src.services.document_service import load_document
from src.ui import state


class FakeState(dict):
    def __getattr__(self, name):
        return self[name]

    def __setattr__(self, name, value):
        self[name] = value


@pytest.fixture
def workspace_state(monkeypatch):
    memory = FakeState()
    monkeypatch.setattr(state, "_session_state", lambda: memory)
    state.initialize()
    return memory


def test_reset_preserves_preferences_and_version(workspace_state):
    memory = workspace_state
    settings = Settings(provider="demo")
    document = load_document(text="Real content.")
    state.set_document(document, settings, "identity")
    memory[state.K.SUMMARY] = "old"
    memory[state.K.QUIZ_VERSION] = 5
    memory[state.answer_key(5, 0)] = "old answer"
    memory.ui_persona = "Researcher"
    state.clear_workspace()
    assert state.K.DOCUMENT not in memory and state.K.SUMMARY not in memory
    assert state.answer_key(5, 0) not in memory
    assert memory.ui_persona == "Researcher" and memory[state.K.QUIZ_VERSION] == 5


def test_context_changes_clear_outputs_but_preserve_document(workspace_state):
    memory = workspace_state
    settings = Settings(provider="demo")
    state.set_document(load_document(text="Real content."), settings, "id")
    state.sync_context(settings, "General Reader")
    memory[state.K.SUMMARY] = "kept"
    state.sync_context(settings, "General Reader")
    assert memory[state.K.SUMMARY] == "kept"
    state.sync_context(settings, "Professional")
    assert state.K.SUMMARY not in memory and state.K.DOCUMENT in memory
    memory[state.K.SUMMARY] = "cleared on provider change"
    state.sync_context(replace(settings, provider="ollama"), "Professional")
    assert state.K.SUMMARY not in memory


def test_snapshot_and_restore(workspace_state):
    memory = workspace_state
    settings = Settings(provider="demo", api_key="secret-credential")
    state.set_document(load_document(text="Real content."), settings, "id")
    state.sync_context(settings, "General Reader")
    memory[state.K.SUMMARY] = "Real content."
    memory[state.K.SUMMARY_MODE] = "brief"
    saved = state.snapshot()
    assert "secret-credential" not in repr(saved)
    state.clear_workspace()
    state.restore(saved, settings, "restored-id")
    assert memory[state.K.SUMMARY] == "Real content."
    assert memory[state.K.DOCUMENT_KEY] == "restored-id"
    state.sync_context(settings, "General Reader")
    assert memory[state.K.SUMMARY] == "Real content."
