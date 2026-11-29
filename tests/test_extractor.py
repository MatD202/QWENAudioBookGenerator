import pymupdf
from ebooklib import epub
import pytest
from audiobook.extractor import extract_book, clean_text


def make_pdf(path, text="The morning light filled the room.\nA new story was waiting to be told."):
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    doc.save(path)
    doc.close()


def test_pdf_and_cleaning(tmp_path):
    path = tmp_path / "book.pdf"
    make_pdf(path, "A story about narra-\ntion.\n\nA second paragraph.\n12")
    result = extract_book(path, path.name)
    assert "narration" in result["text"]
    assert "12" not in result["text"]
    assert "A second paragraph." in result["text"]
    assert clean_text("First line\ncontinues.\n\nSecond paragraph!\n23") == "First line continues.\n\nSecond paragraph!"


def test_epub_spine_order_and_html_cleaning(tmp_path):
    book = epub.EpubBook()
    book.set_identifier("test"); book.set_title("Sample"); book.set_language("en")
    second = epub.EpubHtml(title="Second", file_name="second.xhtml", lang="en")
    second.content = "<html><body><p>Second story.</p></body></html>"
    first = epub.EpubHtml(title="First", file_name="first.xhtml", lang="en")
    first.content = "<html><body><nav>Skip navigation</nav><script>skip script</script><style>skip style</style><p>First <em>story</em>.</p><p>Another paragraph.</p></body></html>"
    book.add_item(second); book.add_item(first)
    book.spine = [first, second]
    book.add_item(epub.EpubNcx()); book.add_item(epub.EpubNav())
    path = tmp_path / "book.epub"
    epub.write_epub(str(path), book)
    text = extract_book(path, path.name)["text"]
    assert text.index("First story.") < text.index("Second story.")
    assert "skip" not in text.lower()
    assert "\n\nAnother paragraph." in text


def test_scanned_or_empty_pdf_feedback(tmp_path):
    path = tmp_path / "empty.pdf"
    make_pdf(path, "")
    with pytest.raises(ValueError, match="OCR"):
        extract_book(path, path.name)
