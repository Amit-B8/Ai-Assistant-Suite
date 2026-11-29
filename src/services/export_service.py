"""In-memory UTF-8 download formats; no temporary files required."""
import csv
import html
import io
import json


def summary_to_markdown(summary: str, title="Document summary") -> str:
    return f"# {title}\n\n{summary.strip()}\n"


def flashcards_to_csv(cards: list[dict]) -> str:
    output = io.StringIO(newline="")
    output.write("#separator:Comma\n#html:true\n#columns:Front,Back\n")
    writer = csv.writer(output)
    for card in cards:
        writer.writerow([html.escape(card[key]).replace("\n", "<br>") for key in ("front", "back")])
    return output.getvalue()


def flashcards_to_json(cards: list[dict]) -> str:
    return json.dumps(cards, ensure_ascii=False, indent=2)


def quiz_to_json(questions: list[dict]) -> str:
    return json.dumps(questions, ensure_ascii=False, indent=2)
