"""Local PDF/EPUB extraction and conservative prose cleanup."""
from pathlib import Path
import re
import unicodedata
import zipfile

import pymupdf
from bs4 import BeautifulSoup
from ebooklib import epub, ITEM_DOCUMENT

MAX_UPLOAD = 50 * 1024 * 1024
MAX_TEXT = 2_000_000


def clean_text(text):
    text = unicodedata.normalize("NFC", text).replace("\u00ad", "")
    text = re.sub(r"(?<=\w)-[ \t]*\r?\n[ \t]*(?=\w)", "", text)
    lines = [line.strip() for line in text.splitlines()]
    # Standalone page numbers only; leave inline numbers and punctuation alone.
    lines = ["" if re.fullmatch(r"[-–—]?\s*\d{1,5}\s*[-–—]?", line) else line for line in lines]
    paragraphs = re.split(r"\n\s*\n", "\n".join(lines))
    return "\n\n".join(" ".join(p.split()) for p in paragraphs if p.strip())


def html_text(content):
    soup = BeautifulSoup(content, "html.parser")
    for node in soup.select("script, style, nav, noscript, [role='navigation'], [epub\\:type='toc']"):
        node.decompose()
    for br in soup.find_all("br"):
        br.replace_with("\n")
    for block in soup.find_all(["p", "div", "h1", "h2", "h3", "h4", "li", "blockquote", "section"]):
        block.insert_before("\n\n")
        block.insert_after("\n\n")
    return clean_text((soup.body or soup).get_text())


def extract_book(path, filename):
    suffix = Path(filename).suffix.lower()
    warnings, parts = [], []
    try:
        if suffix == ".pdf":
            with pymupdf.open(path) as doc:
                if doc.needs_pass:
                    raise ValueError("Upload an unlocked PDF; this file is password-protected")
                if len(doc) > 2000:
                    raise ValueError("Split PDFs longer than 2,000 pages before importing")
                empty = 0
                length = 0
                for page in doc:
                    part = clean_text(page.get_text("text", sort=True))
                    empty += not bool(part)
                    parts.append(part)
                    length += len(part)
                    if length > MAX_TEXT:
                        raise ValueError("Extracted text exceeds 2 million characters")
                if empty:
                    warnings.append(f"{empty} page(s) have no readable text. Scanned pages require OCR before import.")
        elif suffix == ".epub":
            with zipfile.ZipFile(path) as archive:
                if sum(info.file_size for info in archive.infolist()) > 200 * 1024 * 1024:
                    raise ValueError("EPUB expands beyond the 200 MB import limit")
            book = epub.read_epub(str(path), options={"ignore_ncx": True})
            length = 0
            for ident, linear in book.spine:
                if linear == "no":
                    continue
                item = book.get_item_with_id(ident)
                if item and item.get_type() == ITEM_DOCUMENT and "nav" not in getattr(item, "properties", []):
                    part = html_text(item.get_content())
                    parts.append(part)
                    length += len(part)
                    if length > MAX_TEXT:
                        raise ValueError("Extracted text exceeds 2 million characters")
        else:
            raise ValueError("Choose a PDF or EPUB file")
        text = "\n\n".join(p for p in parts if p)
        if not text:
            raise ValueError("No readable book text found. Scanned PDFs need OCR before import.")
        if len(text) > MAX_TEXT:
            raise ValueError("Extracted text exceeds 2 million characters")
        return {"text": text, "word_count": len(text.split()),
                "estimated_audio_seconds": len(text.split()) / 150 * 60,
                "warnings": warnings + ["Review the extracted text for headers, footnotes and reading order before generating."]}
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Could not read this book. Check that it is an undamaged, unlocked PDF or EPUB.") from exc
