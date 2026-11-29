import pytest
from src.services.chunking_service import chunk_document, chunk_text
from src.services.pdf_service import Document, Page


def test_windows_preserve_all_text_and_overlap():
    text = "abcdefghijklmnopqrstuvwxyz"
    windows = chunk_text(text, 10, 3)
    assert all(len(window) <= 10 for window in windows)
    assert windows[0] + "".join(window[3:] for window in windows[1:]) == text
    assert all(a[-3:] == b[:3] for a, b in zip(windows, windows[1:]))


@pytest.mark.parametrize("size, overlap", [(0, 0), (4, 4), (4, -1)])
def test_invalid_window_settings(size, overlap):
    with pytest.raises(ValueError):
        chunk_text("abc", size, overlap)


def test_empty_exact_and_single_character_windows():
    assert chunk_text("") == []
    assert chunk_text("abc", 3, 0) == ["abc"]
    assert chunk_text("abc", 1, 0) == ["a", "b", "c"]


def test_cross_page_references_and_blank_page():
    document = Document("x", (Page(1, "abcdef"), Page(2, ""), Page(3, "ghijkl")))
    chunks = chunk_document(document, 10, 2)
    assert chunks[0].pages == (1, 3)
    assert chunks[1].pages == (3,)
    assert [(page.number, page.text) for page in chunks[0].passages] == [(1, "abcdef"), (3, "gh")]
    assert "Pages 1, 3" in chunks[0].context
