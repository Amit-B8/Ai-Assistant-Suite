import csv
import io
import json
from src.services.export_service import (
    flashcards_to_csv, flashcards_to_json, quiz_to_json, summary_to_markdown,
)


def test_markdown():
    assert summary_to_markdown(" Text \n") == "# Document summary\n\nText\n"


def test_anki_csv_quotes_newlines_and_unicode():
    cards = [{"front": 'What, "café"?', "back": "<script>\nAnswer"}]
    exported = flashcards_to_csv(cards)
    assert exported.startswith("#separator:Comma\n#html:true\n#columns:Front,Back\n")
    rows = list(csv.reader(io.StringIO("\n".join(exported.splitlines()[3:]))))
    assert rows == [["What, &quot;café&quot;?", "&lt;script&gt;<br>Answer"]]


def test_json_round_trips():
    cards = [{"front": "α", "back": "β\nsecond line"}]
    quiz = [{"question": "x", "options": ["a", "b", "c", "d"], "answer": "a", "explanation": "why"}]
    assert json.loads(flashcards_to_json(cards)) == cards
    assert json.loads(quiz_to_json(quiz)) == quiz
    assert "α" in flashcards_to_json(cards)
