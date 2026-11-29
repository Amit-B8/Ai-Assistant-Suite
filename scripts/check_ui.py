"""Offline browser-state checks using real Demo Mode and temporary local storage.
Run from the repository root: python scripts/check_ui.py
"""
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from streamlit.testing.v1 import AppTest
from src.config import Settings
from src.services.storage_service import list_sessions, load_session
from src.ui.state import K

TEXT = "Orion launches Monday. Maya owns testing. Budget is 500 dollars."


def button(app, label):
    return next(item for item in app.button if item.label == label)


def check(app):
    assert not app.exception, [error.message for error in app.exception]
    assert not app.error, [error.value for error in app.error]


def main():
    root = Path(__file__).resolve().parents[1]
    for filename in ("state.py", "sidebar.py", "tabs.py"):
        assert (root / "src" / "ui" / filename).is_file()
    with (tempfile.TemporaryDirectory() as folder,
          patch("src.services.storage_service.SESSIONS_DIR", Path(folder)),
          patch("src.config.Settings.from_env", return_value=Settings()),
          patch("requests.sessions.Session.request", side_effect=AssertionError("UI attempted HTTP")),
          patch("streamlit.file_uploader", return_value=None) as uploader):
        app = AppTest.from_file(str(root / "app.py"), default_timeout=10).run()
        check(app)
        assert any("paste text" in item.value for item in app.info)
        assert app.selectbox(key="ui_provider").value == "demo"
        app.selectbox(key="ui_provider").select("ollama").run()
        app.selectbox(key="ui_provider").select("demo").run()
        app.radio(key="ui_input_mode").set_value("Paste text").run()
        app.text_input(key="ui_paste_title").set_value("Launch notes")
        app.text_area(key="ui_pasted_text").set_value(TEXT)
        button(app, "Load text").click().run()
        check(app)
        assert len(app.tabs) == 4
        assert app.session_state[K.DOCUMENT].title == "Launch notes"
        metrics = {item.label: item.value for item in app.metric}
        assert metrics["Words"] == "10" and metrics["Sections"] == "1"
        assert metrics["Reading time (minutes)"] == "0.05"
        button(app, "Generate summary").click().run()
        assert "Orion launches Monday." in app.session_state[K.SUMMARY]
        app.selectbox(key="ui_persona").select("Professional").run()
        assert K.SUMMARY not in app.session_state
        button(app, "Generate summary").click().run()
        assert "Executive takeaways" in app.session_state[K.SUMMARY]
        app.number_input(key="quiz_count").set_value(3).run()
        button(app, "Generate quiz").click().run()
        check(app)
        assert len(app.radio) == 4  # Three questions plus the input-mode control.
        button(app, "Submit answers").click().run()
        assert any("Answer every question" in warning.value for warning in app.warning)
        version = app.session_state[K.QUIZ_VERSION]
        for index, question in enumerate(app.session_state[K.QUIZ]):
            app.radio(key=f"study_answer_{version}_{index}").set_value(question["answer"])
        button(app, "Submit answers").click().run()
        assert any("Score: 3/3 (100%)" in item.value for item in app.success)
        app.number_input(key="card_count").set_value(3).run()
        button(app, "Generate flashcards").click().run()
        button(app, "Reveal answer").click().run()
        assert app.session_state[K.CARD_REVEALED] is True
        button(app, "Next").click().run()
        assert app.session_state[K.CARD_INDEX] == 1
        assert app.session_state[K.CARD_REVEALED] is False
        app.chat_input[0].set_value("Who owns testing?").run()
        check(app)
        assert "Maya owns testing." in app.session_state[K.HISTORY][-1]["content"]
        assert app.session_state[K.HISTORY][-1]["pages"] == [1]
        assert len(app.get("download_button")) == 4
        summary = app.session_state[K.SUMMARY]
        app.text_input(key="ui_session_name").set_value("Demo acceptance")
        button(app, "Save session").click().run()
        check(app)
        saved = list_sessions()
        assert len(saved) == 1 and saved[0]["label"] == "Demo acceptance"
        assert load_session(saved[0]["id"])["workspace"]["document"]["word_count"] == 10
        button(app, "Clear workspace").click().run()
        assert K.DOCUMENT not in app.session_state
        button(app, "Load session").click().run()
        check(app)
        assert app.session_state[K.SUMMARY] == summary
        assert app.session_state[K.CARD_INDEX] == 1
        assert len(app.session_state[K.HISTORY]) == 2
        assert app.selectbox(key="ui_persona").value == "Professional"
        assert any("Score: 3/3 (100%)" in item.value for item in app.success)
        fresh = AppTest.from_file(str(root / "app.py"), default_timeout=10).run()
        button(fresh, "Load session").click().run()
        check(fresh)
        assert fresh.session_state[K.SUMMARY] == summary
        assert len(fresh.session_state[K.HISTORY]) == 2
        assert fresh.number_input(key="quiz_count").value == 3
        assert fresh.text_area(key="ui_pasted_text").value == TEXT
        button(app, "Delete session").click().run()
        assert list_sessions() == []
        assert app.session_state[K.SUMMARY] == summary
        app.radio(key="ui_input_mode").set_value("Upload file").run()
        for extension in ("txt", "md"):
            uploader.return_value = SimpleNamespace(name=f"notes.{extension}", getvalue=lambda: TEXT.encode())
            app.run()
            check(app)
            assert app.session_state[K.DOCUMENT].source_type == extension
            assert app.session_state[K.DOCUMENT].word_count == 10
            assert K.SUMMARY not in app.session_state
            button(app, "Generate summary").click().run()
            assert "Orion launches Monday." in app.session_state[K.SUMMARY]
        # Loading a saved workspace must beat an unchanged uploader on later reruns.
        button(app, "Save session").click().run()
        button(app, "Clear workspace").click().run()
        button(app, "Load session").click().run()
        button(app, "Generate quiz").click().run()
        check(app)
        assert K.SUMMARY in app.session_state and K.QUIZ in app.session_state
        legacy = AppTest.from_file(str(root / "src/main.py"), default_timeout=10).run()
        check(legacy)
    print("UI checks passed: modular UI, Demo Mode, pasted text, TXT/MD, analytics, personas, quiz, cards, chat, exports, save/load/delete, legacy launcher.")


if __name__ == "__main__":
    main()
