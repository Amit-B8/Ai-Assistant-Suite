import io
import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject, DictionaryObject
from src.services.pdf_service import PDFError, clean_text, extract_document, extract_text_from_pdf


def pdf_bytes(texts=("Alpha", "Beta")):
    writer = PdfWriter()
    for text in texts:
        page = writer.add_blank_page(width=200, height=200)
        if text:
            font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")})
            page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"):
                DictionaryObject({NameObject("/F1"): writer._add_object(font)})})
            content = DecodedStreamObject()
            content.set_data(f"BT /F1 12 Tf 10 100 Td ({text}) Tj ET".encode("ascii"))
            page[NameObject("/Contents")] = writer._add_object(content)
    output = io.BytesIO()
    writer.write(output)
    output.seek(0)
    return output


def test_real_pdf_upload_and_path(tmp_path):
    source = pdf_bytes(("Alpha", "", "Beta"))
    source.seek(10)
    document = extract_document(source)
    assert document.page_count == 3
    assert [page.number for page in document.pages] == [1, 2, 3]
    assert [page.text for page in document.pages] == ["Alpha", "", "Beta"]
    assert document.character_count == 9
    path = tmp_path / "guide.pdf"
    path.write_bytes(source.getvalue())
    assert extract_document(path).name == "guide.pdf"
    assert extract_text_from_pdf(path) == document.text


def test_clean_whitespace():
    assert clean_text(" a\t b\r\n\n\n c  \x00") == "a b\n\nc"


@pytest.mark.parametrize("source", [io.BytesIO(b"not a PDF"), "missing-file.pdf"])
def test_invalid_pdf(source):
    with pytest.raises(PDFError, match="Could not read"):
        extract_document(source)


def test_scan_without_text():
    with pytest.raises(PDFError, match="OCR"):
        extract_document(pdf_bytes(("",)))


def test_encrypted_pdf():
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.encrypt("secret")
    source = io.BytesIO()
    writer.write(source)
    with pytest.raises(PDFError, match="password-protected"):
        extract_document(source)
