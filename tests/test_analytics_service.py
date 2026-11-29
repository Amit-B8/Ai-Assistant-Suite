import pytest
from src.services.analytics_service import analyze_document, key_terms, sentences, words
from src.services.document_service import load_document
from src.services.pdf_service import Document


def test_exact_analytics():
    document = load_document(text="Orion launches Monday. Maya owns testing. Budget is 500 dollars.")
    assert analyze_document(document) == {
        "word_count": 10, "reading_time_minutes": 0.05, "average_sentence_length": 3.33,
        "key_terms": ["budget", "dollars", "launches", "maya", "monday", "orion", "owns", "testing"]}


def test_empty_metrics():
    assert analyze_document(Document("empty", ())) == {
        "word_count": 0, "reading_time_minutes": 0.0, "average_sentence_length": 0.0, "key_terms": []}


def test_ranking_stopwords_and_unicode():
    assert key_terms("The café is a café. Budget budget budget! 123") == ["budget", "café"]
    assert words("don't re-enter naïve") == ["don't", "re-enter", "naïve"]
    assert sentences("One! Two?\nThree") == ["One!", "Two?", "Three"]
    assert key_terms("the and is 500") == []


@pytest.mark.parametrize("speed", [0, -1, float("inf"), float("nan")])
def test_invalid_reading_speed(speed):
    with pytest.raises(ValueError):
        analyze_document(Document("empty", ()), speed)


@pytest.mark.parametrize("limit", [0, 9])
def test_invalid_term_limit(limit):
    with pytest.raises(ValueError):
        key_terms("text", limit)
