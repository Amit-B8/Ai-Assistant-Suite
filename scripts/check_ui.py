"""Optional offline Streamlit interaction check, separate from fast unit tests.

Run from the repository root: python scripts/check_ui.py
PDF extraction and AI outputs are mocked here; unit tests cover those services.
"""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from streamlit.testing.v1 import AppTest
from src.config import Settings
from src.services.pdf_service import Document, Page


def button(app, label):
    return next(item for item in app.button if item.label == label)


def check(app):
    assert not app.exception, [error.message for error in app.exception]


def main():
    document = Document("guide.pdf", (Page(1, "Photosynthesis uses sunlight."), Page(2, "Gravity attracts mass.")))
    upload = SimpleNamespace(name="guide.pdf", getvalue=lambda: b"first-pdf")
    questions = [{"question": f"Question {index}?", "options": ["A", "B", "C", "D"],
                  "answer": "A", "explanation": "The evidence supports A."} for index in range(3)]
    cards = [{"front": f"Term {index}", "back": f"Meaning {index}"} for index in range(3)]
    with (patch("src.config.Settings.from_env", return_value=Settings()),
          patch("requests.sessions.Session.request", side_effect=AssertionError("Offline UI check attempted HTTP")),
          patch("streamlit.file_uploader", return_value=None) as uploader,
          patch("src.services.pdf_service.extract_document", return_value=document) as extract,
          patch("src.services.assistant_service.AssistantService.summarize", return_value="A useful summary."),
          patch("src.services.assistant_service.AssistantService.generate_quiz", return_value=questions),
          patch("src.services.assistant_service.AssistantService.generate_flashcards", return_value=cards),
          patch("src.services.assistant_service.AssistantService.answer_question",
                return_value={"answer": "Sunlight [Page 1].", "pages": [1]})):
        root = Path(__file__).resolve().parents[1]
        app = AppTest.from_file(str(root / "app.py"), default_timeout=10).run()
        check(app)
        assert "Upload a text-based PDF" in app.info[0].value
        uploader.return_value = upload
        app.run()
        check(app)
        assert len(app.tabs) == 4
        assert [metric.value for metric in app.metric] == ["2", "51", "1"]
        button(app, "Generate summary").click().run()
        check(app)
        assert app.session_state["study_summary"] == "A useful summary."
        app.number_input(key="quiz_count").set_value(3).run()
        button(app, "Generate quiz").click().run()
        check(app)
        assert len(app.radio) == 3 and all(radio.value is None for radio in app.radio)
        button(app, "Submit answers").click().run()
        assert any("Answer every question" in warning.value for warning in app.warning)
        for radio in app.radio:
            radio.set_value("A")
        button(app, "Submit answers").click().run()
        assert any("Score: 3/3 (100%)" in message.value for message in app.success)
        app.number_input(key="card_count").set_value(3).run()
        button(app, "Generate flashcards").click().run()
        button(app, "Reveal answer").click().run()
        assert app.session_state["study_card_revealed"] is True
        button(app, "Next").click().run()
        assert app.session_state["study_card_index"] == 1
        assert app.session_state["study_card_revealed"] is False
        app.chat_input[0].set_value("What does photosynthesis use?").run()
        check(app)
        assert len(app.session_state["study_history"]) == 2
        assert app.session_state["study_history"][1]["pages"] == [1]
        assert app.session_state["study_summary"] == "A useful summary."
        assert len(app.get("download_button")) == 4
        assert extract.call_count == 1, "Reruns must not re-extract the same upload"
        button(app, "Generate quiz").click().run()
        assert all(radio.value is None for radio in app.radio)
        assert "study_quiz_answers" not in app.session_state
        uploader.return_value = SimpleNamespace(name="other.pdf", getvalue=lambda: b"other-pdf")
        app.run()
        check(app)
        assert "study_summary" not in app.session_state
        assert "study_quiz" not in app.session_state
        assert "study_cards" not in app.session_state
        assert app.session_state["study_history"] == []
        uploader.return_value = None
        app.run()
        assert "study_document" not in app.session_state
        legacy = AppTest.from_file(str(root / "src/main.py"), default_timeout=10).run()
        check(legacy)
    print("UI checks passed: upload state, summary, quiz, cards, chat, downloads, reset, legacy launcher.")


if __name__ == "__main__":
    main()
