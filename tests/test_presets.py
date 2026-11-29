from unittest.mock import Mock
import pytest
from src.config import Settings
from src.core.presets import PRESETS, get_preset
from src.services.assistant_service import AssistantService
from src.services.chunking_service import Chunk


@pytest.mark.parametrize("name", PRESETS)
def test_all_workflows_include_persona(name):
    llm = Mock()
    service = AssistantService(llm, Settings(), persona=name)
    chunks = [Chunk("Maya owns testing.", (1,))]
    service.summarize(chunks)
    assert get_preset(name).instruction in llm.generate.call_args.args[0]
    llm.generate_json.return_value = {"questions": [{"question": "Who?", "options": ["Maya", "A", "B", "C"],
        "answer": "Maya", "explanation": "Maya owns testing."}]}
    service.generate_quiz(chunks, 1)
    assert get_preset(name).instruction in llm.generate_json.call_args.args[0]
    llm.generate_json.return_value = {"flashcards": [{"front": "Who?", "back": "Maya"}]}
    service.generate_flashcards(chunks, 1)
    assert get_preset(name).instruction in llm.generate_json.call_args.args[0]
    llm.generate_json.return_value = {"answer": "Maya [Page 1].", "pages": [1]}
    service.answer_question(chunks, "testing")
    assert get_preset(name).instruction in llm.generate_json.call_args.args[0]


@pytest.mark.parametrize("name", ["Unknown", None, []])
def test_unknown_persona(name):
    with pytest.raises(ValueError, match="Unknown persona"):
        get_preset(name)
