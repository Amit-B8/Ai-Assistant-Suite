import pytest
from src.config import Settings
from src.core.presets import PRESETS, get_preset
from src.services.assistant_service import AssistantService
from src.services.chunking_service import Chunk, chunk_document
from src.services.demo_service import DemoRequest
from src.services.document_service import load_document
from src.services.llm_service import LLMError, LLMService

TEXT = "Orion launches Monday.\n\nMaya owns testing.\n\nBudget is 500 dollars."


@pytest.fixture
def demo():
    return AssistantService(settings=Settings(provider="demo"))


@pytest.mark.parametrize("mode", ["brief", "detailed", "bullet_points"])
@pytest.mark.parametrize("persona", PRESETS)
def test_deterministic_document_summary(mode, persona):
    service = AssistantService(settings=Settings(provider="demo"), persona=persona)
    chunks = chunk_document(load_document(text=TEXT))
    result = service.summarize(chunks, mode)
    assert result == service.summarize(chunks, mode)
    assert get_preset(persona).heading in result
    assert "Orion launches Monday." in result
    assert "Budget is 500 dollars." in result
    if mode != "brief":
        assert "Maya owns testing." in result


def test_grounded_qa_has_exact_section_not_entire_chunk(demo):
    chunks = chunk_document(load_document(text=TEXT))
    assert chunks[0].pages == (1, 2, 3)
    result = demo.answer_question(chunks, "Who owns testing?")
    assert "Maya owns testing." in result["answer"]
    assert result["pages"] == [2] and "[Page 2]" in result["answer"]
    assert demo.answer_question(chunks, "neutrinos")["pages"] == []


@pytest.mark.parametrize("count", [1, 3, 50])
def test_valid_quizzes_and_flashcards(demo, count):
    chunks = chunk_document(load_document(text=TEXT))
    quiz = demo.generate_quiz(chunks, count)
    cards = demo.generate_flashcards(chunks, count)
    assert len(quiz) == len(cards) == count
    assert quiz == demo.generate_quiz(chunks, count)
    for question in quiz:
        assert len(set(question["options"])) == 4
        assert question["answer"] in question["options"]
        assert question["answer"].lower() in TEXT.lower()
        assert "document states" in question["explanation"]
    assert all(card["front"] and card["back"] for card in cards)


@pytest.mark.parametrize("text", ["the", "500", "café", "x"])
def test_sparse_document_still_supports_count(demo, text):
    chunks = chunk_document(load_document(text=text))
    assert len(demo.generate_quiz(chunks, 5)) == 5
    assert len(demo.generate_flashcards(chunks, 5)) == 5


def test_demo_streaming_and_json():
    llm = LLMService(Settings(provider="demo", base_url="", model=""))
    request = DemoRequest("summary", [Chunk("Actual document sentence.", (1,))])
    assert "".join(llm.stream("", demo_request=request)) == llm.generate("", demo_request=request)
    data = llm.generate_json("", demo_request=DemoRequest("quiz", request.chunks, count=1))
    assert len(data["questions"]) == 1
    assert "Plain text input." in llm.generate("Plain text input.")


@pytest.mark.parametrize("demo_request", [DemoRequest("summary"), DemoRequest("unknown", [Chunk("x", (1,))]),
    DemoRequest("quiz", [Chunk("x", (1,))], count=0)])
def test_invalid_demo_requests(demo_request):
    with pytest.raises(LLMError):
        LLMService(Settings(provider="demo")).generate("", demo_request=demo_request)


def test_demo_environment(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "demo")
    assert Settings.from_env().provider == "demo"
