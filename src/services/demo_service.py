"""Local extractive provider. No model, random output, network, or invented facts."""
import re
from dataclasses import dataclass, field

from src.core.presets import get_preset
from src.services.analytics_service import STOPWORDS, key_terms, sentences, words
from src.services.chunking_service import Chunk


@dataclass(frozen=True)
class DemoRequest:
    task: str
    chunks: list[Chunk] = field(default_factory=list)
    mode: str = "brief"
    count: int = 5
    question: str = ""
    persona: str = "General Reader"


def _facts(chunks):
    seen = set()
    result = []
    for chunk in chunks:
        passages = [(page.text, (page.number,)) for page in chunk.passages] or [(chunk.text, chunk.pages)]
        for text, pages in passages:
            for sentence in sentences(text):
                if sentence not in seen and words(sentence):
                    seen.add(sentence)
                    result.append((sentence, pages))
    return result


def generate_demo(request: DemoRequest):
    preset = get_preset(request.persona)
    facts = _facts(request.chunks)
    if not facts:
        raise ValueError("Demo Mode needs document text.")
    if request.task == "summary":
        if request.mode not in {"brief", "detailed", "bullet_points"}:
            raise ValueError("Unknown summary mode.")
        # Sample across the entire document, including the end of long inputs.
        count = min(len(facts), 2 if request.mode == "brief" else 8)
        indices = [round(i * (len(facts) - 1) / max(count - 1, 1)) for i in range(count)]
        selected = [facts[i][0] for i in indices]
        if request.mode == "brief":
            return f"**{preset.heading}**\n\n" + " ".join(selected)
        bullets = "\n".join(f"- {sentence}" for sentence in selected)
        return (f"**{preset.heading}**\n\n" if request.mode == "bullet_points" else f"## {preset.heading}\n\n") + bullets
    if request.task == "qa":
        query = set(words(request.question)) - STOPWORDS
        ranked = [(len(query & (set(words(sentence)) - STOPWORDS)), index, sentence, pages)
                  for index, (sentence, pages) in enumerate(facts)]
        ranked.sort(key=lambda item: (-item[0], item[1]))
        score, _, sentence, pages = ranked[0]
        if not score or not pages:
            return {"answer": "I couldn't find that information in the document.", "pages": []}
        citations = " ".join(f"[Page {page}]" for page in pages)
        return {"answer": f"**{preset.heading}:** {sentence} {citations}", "pages": list(pages)}
    if request.task not in {"quiz", "flashcards"}:
        raise ValueError("Unknown Demo Mode task.")
    if type(request.count) is not int or not 1 <= request.count <= 50:
        raise ValueError("Choose a count between 1 and 50.")
    items = []
    for index in range(request.count):
        sentence, pages = facts[index % len(facts)]
        candidates = key_terms(sentence)
        term = candidates[(index // len(facts)) % len(candidates)] if candidates else words(sentence)[0]
        match = re.search(re.escape(term), sentence, re.IGNORECASE)
        answer = match.group() if match else term
        masked = sentence[:match.start()] + "_____" + sentence[match.end():] if match else sentence
        if request.task == "flashcards":
            items.append({"front": f"{index + 1}. Complete this {preset.question_focus}: {masked}",
                          "back": f"{answer} — {sentence}"})
        else:
            # Distractors are explicitly alternative phrases, not purported document claims.
            distractors = [f"Not {answer}", "Not stated in this excerpt", "None of these"]
            options = [answer] + [item for item in distractors if item != answer]
            while len(options) < 4:
                options.append(f"Alternative {len(options)}")
            shift = index % 4
            options = options[shift:] + options[:shift]
            source = f" (source {', '.join(map(str, pages))})" if pages else ""
            items.append({"question": f"{index + 1}. Complete this {preset.question_focus}: {masked}",
                          "options": options, "answer": answer,
                          "explanation": f"The document states: {sentence}{source}"})
    return {"questions" if request.task == "quiz" else "flashcards": items}
