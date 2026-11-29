from unittest.mock import Mock
import pytest
from src.config import Settings
from src.services.assistant_service import AssistantService, retrieve_chunks
from src.services.chunking_service import Chunk
from src.services.llm_service import LLMError


@pytest.fixture
def service():
    return AssistantService(Mock(), Settings())


@pytest.fixture
def chunks():
    return [Chunk("Photosynthesis converts sunlight to energy.", (2,)),
            Chunk("Gravity attracts objects with mass.", (7,))]


@pytest.mark.parametrize("mode", ["brief", "detailed", "bullet_points"])
def test_summary_modes_and_all_chunks(service, chunks, mode):
    service.llm.generate.side_effect = ["Plants use sunlight", "Gravity acts", "Combined summary"]
    assert service.summarize(chunks, mode) == "Combined summary"
    calls = service.llm.generate.call_args_list
    assert chunks[0].text in calls[0].args[0]
    assert chunks[1].text in calls[1].args[0]
    assert "Plants use sunlight" in calls[2].args[0]


def test_hierarchical_summary_and_nonshrinking_guard():
    service = AssistantService(Mock(), Settings(chunk_size=500, chunk_overlap=50))
    service.llm.generate.side_effect = ["a" * 400, "b" * 400, "short a", "short b", "final"]
    assert service.summarize([Chunk("a", (1,)), Chunk("b", (2,))]) == "final"
    service.llm.generate.side_effect = None
    service.llm.generate.return_value = "x" * 1000
    with pytest.raises(LLMError, match="did not compress"):
        service.summarize([Chunk("a", (1,)), Chunk("b", (2,))])


def test_quiz_schema(service, chunks):
    question = {"question": "Energy source?", "options": ["Sun", "Moon", "Wind", "Rain"],
                "answer": "Sun", "explanation": "The document describes sunlight."}
    service.llm.generate_json.return_value = {"questions": [question]}
    assert service.generate_quiz(chunks[:1], 1) == [question]
    question["answer"] = "Other"
    with pytest.raises(LLMError, match="schema"):
        service.generate_quiz(chunks[:1], 1)


@pytest.mark.parametrize("data", [{"questions": []}, {"questions": [None]},
    {"questions": [{"question": "x", "options": ["a"]}]}])
def test_invalid_quiz(service, chunks, data):
    service.llm.generate_json.return_value = data
    with pytest.raises(LLMError):
        service.generate_quiz(chunks[:1], 1)


def test_flashcards(service, chunks):
    cards = [{"front": "Source of energy?", "back": "Sunlight"}]
    service.llm.generate_json.return_value = {"flashcards": cards}
    assert service.generate_flashcards(chunks[:1], 1) == cards
    service.llm.generate_json.return_value = {"flashcards": [{"front": "x", "back": ""}]}
    with pytest.raises(LLMError, match="schema"):
        service.generate_flashcards(chunks[:1], 1)


@pytest.mark.parametrize("count", [0, 51, True, 1.5])
def test_invalid_counts(service, chunks, count):
    with pytest.raises(ValueError):
        service.generate_quiz(chunks, count)
    with pytest.raises(ValueError):
        service.generate_flashcards(chunks, count)
    service.llm.generate_json.assert_not_called()


def test_retrieval_and_grounded_answer(service, chunks):
    assert retrieve_chunks(chunks, "What is photosynthesis?", 1) == chunks[:1]
    service.llm.generate_json.return_value = {"answer": "Sunlight provides energy [Page 2].", "pages": [2]}
    assert service.answer_question(chunks, "photosynthesis")["pages"] == [2]
    prompt = service.llm.generate_json.call_args.args[0]
    assert "Gravity" not in prompt
    assert "Pages 2" in prompt


def test_no_retrieval_match_never_calls_model(service, chunks):
    result = service.answer_question(chunks, "neutrino")
    assert result == {"answer": "I couldn't find that information in the document.", "pages": []}
    service.llm.generate_json.assert_not_called()


@pytest.mark.parametrize("answer, pages", [("Unsupported [Page 99]", [99]),
    ("Unsupported [Page 7]", [2]), ("x", [True]), ("x", "2")])
def test_invalid_citations(service, chunks, answer, pages):
    service.llm.generate_json.return_value = {"answer": answer, "pages": pages}
    with pytest.raises(LLMError):
        service.answer_question(chunks, "photosynthesis")


def test_insufficient_evidence(service, chunks):
    service.llm.generate_json.return_value = {"answer": "Unsupported claim", "pages": []}
    assert service.answer_question(chunks, "photosynthesis")["pages"] == []
    assert "couldn't find" in service.answer_question(chunks, "photosynthesis")["answer"]


def test_empty_inputs(service, chunks):
    with pytest.raises(ValueError):
        service.summarize([])
    with pytest.raises(ValueError):
        service.summarize(chunks, "invalid")
    with pytest.raises(ValueError):
        service.answer_question(chunks, " ")
