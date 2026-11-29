"""Extract page-aware text without writing uploads to disk."""
import re
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO
from pypdf import PdfReader
from pypdf.errors import DependencyError, PyPdfError


class PDFError(ValueError):
    """A PDF cannot be read or contains no extractable text."""


@dataclass(frozen=True)
class Page:
    number: int
    text: str


@dataclass(frozen=True)
class Document:
    name: str
    pages: tuple[Page, ...]
    source_type: str = "pdf"

    @property
    def title(self):
        return self.name

    @property
    def section_count(self):
        return len(self.pages)

    @property
    def word_count(self):
        return len(re.findall(r"\b\w+(?:['’-]\w+)*\b", self.text))

    @property
    def text(self):
        return "\n\n".join(page.text for page in self.pages)

    @property
    def page_count(self):
        return len(self.pages)

    @property
    def character_count(self):
        return sum(len(page.text) for page in self.pages)


def clean_text(text: str) -> str:
    text = text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"[^\S\n]+", " ", line).strip() for line in text.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def extract_document(source: str | Path | BinaryIO) -> Document:
    try:
        if hasattr(source, "seek"):
            source.seek(0)
        reader = PdfReader(source)
        if reader.is_encrypted and not reader.decrypt(""):
            raise PDFError("This PDF is password-protected. Upload an unlocked copy.")
        pages = tuple(Page(index, clean_text(page.extract_text() or ""))
                      for index, page in enumerate(reader.pages, 1))
        if not any(page.text for page in pages):
            raise PDFError("No readable text found. Scanned PDFs need OCR before upload.")
        name = Path(source).name if isinstance(source, (str, Path)) else Path(getattr(source, "name", "document.pdf")).name
        return Document(name, pages)
    except PDFError:
        raise
    except DependencyError as exc:
        raise PDFError("This PDF needs an optional decryption library. Upload an unlocked copy.") from exc
    except (OSError, PyPdfError, ValueError, TypeError, KeyError) as exc:
        raise PDFError("Could not read this PDF. Check that it is a valid, unlocked PDF.") from exc


def extract_text_from_pdf(source: str | Path | BinaryIO) -> str:
    """Compatibility wrapper; errors are exceptions, never document text."""
    return extract_document(source).text
