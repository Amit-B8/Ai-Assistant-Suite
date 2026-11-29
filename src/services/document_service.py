"""One document interface for PDFs, UTF-8 text/Markdown, and pasted text."""
import re
from pathlib import Path

from src.services.pdf_service import Document, Page, PDFError, clean_text, extract_document


class DocumentError(ValueError):
    """An input document cannot be loaded."""


def load_document(source=None, *, text: str | None = None, title="Pasted text", filename=None) -> Document:
    if (source is None) == (text is None):
        raise DocumentError("Provide either a file or pasted text.")
    if text is not None:
        if not isinstance(text, str):
            raise DocumentError("Pasted text must be a string.")
        if not isinstance(title, str):
            raise DocumentError("Document title must be a string.")
        content, name, source_type = text, title.strip() or "Pasted text", "text"
    else:
        name = Path(filename or (source if isinstance(source, (str, Path)) else getattr(source, "name", ""))).name
        source_type = Path(name).suffix.lower().lstrip(".")
        if source_type not in {"pdf", "txt", "md"}:
            raise DocumentError("Choose a .pdf, .txt, or .md file.")
        try:
            if source_type == "pdf":
                document = extract_document(source)
                return Document(name, document.pages, "pdf")
            if isinstance(source, (str, Path)):
                data = Path(source).read_bytes()
            else:
                source.seek(0)
                data = source.read()
            content = data.decode("utf-8-sig") if isinstance(data, bytes) else data
        except (OSError, UnicodeError, PDFError, AttributeError) as exc:
            raise DocumentError(f"Could not load document: {exc}") from exc
    if not isinstance(content, str):
        raise DocumentError("The document must contain UTF-8 text.")
    content = clean_text(content)
    if not content:
        raise DocumentError("The document is empty. Add some readable text.")
    sections = re.split(r"\n\s*\n", content)
    return Document(name, tuple(Page(i, section) for i, section in enumerate(sections, 1)), source_type)


def document_to_dict(document: Document) -> dict:
    return {"title": document.title, "source_type": document.source_type,
            "section_count": document.section_count, "character_count": document.character_count,
            "word_count": document.word_count,
            "sections": [{"number": page.number, "text": page.text} for page in document.pages]}


def document_from_dict(data: dict) -> Document:
    """Validate stored text rather than trusting saved counts or arbitrary objects."""
    if (not isinstance(data, dict) or not isinstance(data.get("title"), str) or not data["title"].strip()
        or not isinstance(data.get("source_type"), str) or data["source_type"] not in {"pdf", "txt", "md", "text"}
        or not isinstance(data.get("sections"), list) or not data["sections"]):
        raise DocumentError("Invalid saved document metadata.")
    pages = []
    for number, section in enumerate(data["sections"], 1):
        if (not isinstance(section, dict) or type(section.get("number")) is not int
            or section["number"] != number or not isinstance(section.get("text"), str)):
            raise DocumentError("Invalid saved document section.")
        pages.append(Page(number, section["text"]))
    if not any(page.text.strip() for page in pages):
        raise DocumentError("Saved document contains no text.")
    return Document(data["title"], tuple(pages), data["source_type"])
