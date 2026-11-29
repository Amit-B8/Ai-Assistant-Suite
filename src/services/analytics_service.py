"""Deterministic text statistics using only the standard library."""
import math
import re
from collections import Counter

STOPWORDS = frozenset("""a an the and or but if then so as at by for from in into of on onto to with
is are was were be been being am do does did have has had can could will would should may might must
i me my we us our you your he him his she her it its they them their this that these those there here
what which who whom whose when where why how not no yes also than too very more most some any all
each other such only just about through during between under over again further once out up down
""".split())


def words(text: str) -> list[str]:
    return re.findall(r"\b\w+(?:['’-]\w+)*\b", text.lower())


def sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+|\n+", text) if part.strip()]


def key_terms(text: str, limit=8) -> list[str]:
    if not 1 <= limit <= 8:
        raise ValueError("Term limit must be between 1 and 8.")
    counts = Counter(word for word in words(text) if word not in STOPWORDS and len(word) > 2 and not word.isdigit())
    return [word for word, _ in sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:limit]]


def analyze_document(document, reading_speed=200) -> dict:
    if reading_speed <= 0 or not math.isfinite(reading_speed):
        raise ValueError("Reading speed must be positive and finite.")
    count = len(words(document.text))
    sentence_count = len(sentences(document.text))
    return {"word_count": count, "reading_time_minutes": round(count / reading_speed, 2),
            "average_sentence_length": round(count / sentence_count, 2) if sentence_count else 0.0,
            "key_terms": key_terms(document.text)}
