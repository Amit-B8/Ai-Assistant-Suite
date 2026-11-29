import io
import pytest
from src.services.document_service import DocumentError, document_from_dict, document_to_dict, load_document
from src.services.pdf_service import Document, Page, PDFError


def test_pasted_text_metadata_and_sections():
    document = load_document(text="  First  note.\n\n Second note. ", title="Meeting")
    assert document.title == "Meeting" and document.source_type == "text"
    assert document.section_count == 2 and document.page_count == 2
    assert document.word_count == 4 and document.character_count == 23
    assert [page.text for page in document.pages] == ["First note.", "Second note."]
    assert load_document(text="x", title=" ").title == "Pasted text"


@pytest.mark.parametrize("extension", ["txt", "md", "TXT"])
def test_text_path_and_bytes_upload(tmp_path, extension):
    path = tmp_path / f"notes.{extension}"
    path.write_bytes(b"\xef\xbb\xbfHello caf\xc3\xa9.\n\nNext section.")
    document = load_document(path)
    assert document.source_type == extension.lower()
    assert document.section_count == 2
    assert "café" in document.text and "\ufeff" not in document.text
    source = io.BytesIO(path.read_bytes())
    source.seek(5)
    assert load_document(source, filename=path.name) == document


def test_text_stream():
    assert load_document(io.StringIO("A note."), filename="a.txt").text == "A note."


def test_pdf_wrapper(monkeypatch):
    document = Document("original", (Page(1, "Evidence"),))
    monkeypatch.setattr("src.services.document_service.extract_document", lambda source: document)
    assert load_document(io.BytesIO(b"pdf"), filename="Report.pdf").title == "Report.pdf"
    def broken(source):
        raise PDFError("OCR required")
    monkeypatch.setattr("src.services.document_service.extract_document", broken)
    with pytest.raises(DocumentError, match="OCR"):
        load_document(io.BytesIO(b"pdf"), filename="a.pdf")


@pytest.mark.parametrize("kwargs", [{}, {"source": "x.txt", "text": "both"}, {"text": "  "}, {"text": 1}])
def test_invalid_input(kwargs):
    with pytest.raises(DocumentError):
        load_document(**kwargs)


@pytest.mark.parametrize("name, data", [("a.docx", b"text"), ("a.txt", b"\xff"), ("a.md", b"")])
def test_bad_upload(name, data):
    with pytest.raises(DocumentError):
        load_document(io.BytesIO(data), filename=name)


def test_missing_file(tmp_path):
    with pytest.raises(DocumentError):
        load_document(tmp_path / "missing.txt")


def test_document_round_trip_recomputes_metadata():
    document = load_document(text="Real content.")
    saved = document_to_dict(document)
    saved["word_count"] = 999
    assert document_from_dict(saved) == document
    assert document_from_dict(saved).word_count == 2


@pytest.mark.parametrize("mutation", [{"title": ""}, {"source_type": []}, {"sections": []},
    {"sections": [{"number": True, "text": "x"}]}, {"sections": [{"number": 2, "text": "x"}]},
    {"sections": [{"number": 1, "text": " "}]}])
def test_invalid_saved_documents(mutation):
    saved = document_to_dict(load_document(text="Valid."))
    saved.update(mutation)
    with pytest.raises(DocumentError):
        document_from_dict(saved)
