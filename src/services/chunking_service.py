"""Bounded overlapping text windows with original page references."""
from dataclasses import dataclass
from src.services.pdf_service import Document, Page


@dataclass(frozen=True)
class Chunk:
    text: str
    pages: tuple[int, ...]
    passages: tuple[Page, ...] = ()

    @property
    def context(self):
        return f"[Pages {', '.join(map(str, self.pages))}]\n{self.text}"


def chunk_text(text: str, chunk_size: int = 6000, overlap: int = 600) -> list[str]:
    if chunk_size <= 0 or not 0 <= overlap < chunk_size:
        raise ValueError("Require chunk_size > 0 and 0 <= overlap < chunk_size.")
    if not text.strip():
        return []
    result = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        result.append(text[start:end])
        if end == len(text):
            break
        start = end - overlap
    return result


def chunk_document(document: Document, chunk_size: int = 6000, overlap: int = 600) -> list[Chunk]:
    text = ""
    spans = []
    for page in document.pages:
        if not page.text:
            continue
        if text:
            text += "\n\n"
        start = len(text)
        text += page.text
        spans.append((start, len(text), page.number))
    windows = chunk_text(text, chunk_size, overlap)
    chunks = []
    for index, window in enumerate(windows):
        start = index * (chunk_size - overlap)
        end = start + len(window)
        pages = tuple(number for left, right, number in spans if left < end and right > start)
        passages = tuple(Page(number, text[max(start, left):min(end, right)])
                         for left, right, number in spans if left < end and right > start)
        chunks.append(Chunk(window, pages, passages))
    return chunks
