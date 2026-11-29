"""Opt-in real-model test. Stop the server first; uses separate validation data."""
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["TTS_DATA_DIR"] = str(ROOT / "data" / "validation" / "session")

import pymupdf
from ebooklib import epub
from fastapi.testclient import TestClient
from audiobook.app import app
from audiobook.jobs import atomic_json


def main():
    directory = ROOT / "data" / "validation"
    directory.mkdir(parents=True, exist_ok=True)
    passage = "The morning light filled the room. A new story was waiting, and there was time to listen."
    pdf = directory / "short-book.pdf"
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), passage)
    doc.save(pdf)
    doc.close()
    book = epub.EpubBook()
    book.set_identifier("qwen-smoke"); book.set_title("Short book"); book.set_language("en")
    item = epub.EpubHtml(title="Story", file_name="story.xhtml", lang="en")
    item.content = f"<html><body><p>{passage}</p></body></html>"
    book.add_item(item); book.spine = [item]
    book.add_item(epub.EpubNcx()); book.add_item(epub.EpubNav())
    epub_path = directory / "short-book.epub"
    epub.write_epub(str(epub_path), book)
    with TestClient(app) as client:
        uploads = []
        for path in (pdf, epub_path):
            response = client.post("/api/upload", files={"file": (path.name, path.read_bytes())})
            response.raise_for_status()
            extracted = response.json()
            assert extracted["text"] == passage
            uploads.append(extracted)
        chunked = client.post("/api/segments", json={"text": passage}).json()
        assert len(chunked["segments"]) == 1
        request = {"text": passage, "speaker": "ryan", "language": "english", "output_format": "mp3",
                   "original_filename": "short-book.pdf", "upload_id": uploads[0]["upload_id"]}
        started = time.monotonic()
        response = client.post("/api/generate", json=request)
        response.raise_for_status()
        ident = response.json()["id"]
        last_log = 0
        while True:
            progress = client.get(f"/api/progress/{ident}").json()
            if time.monotonic() - last_log > 15:
                print(progress["status"], "elapsed", round(time.monotonic() - started), flush=True)
                last_log = time.monotonic()
            if progress["status"] not in {"running", "assembling"}:
                break
            assert time.monotonic() - started < 1200
            assert client.get("/api/voices").status_code == 200
            time.sleep(2)
        assert progress["status"] == "completed", progress.get("error")
        ranged = client.get(f"/api/jobs/{ident}/audio", headers={"Range": "bytes=0-99"})
        assert ranged.status_code == 206 and len(ranged.content) == 100
        audio = client.get(f"/api/jobs/{ident}/download")
        audio.raise_for_status()
        (directory / "short-book.mp3").write_bytes(audio.content)
        report = {"pdf_extraction": True, "epub_extraction": True, "words": len(passage.split()),
                  "job_id": ident, "status": progress["status"], "audio_seconds": progress["audio_seconds"],
                  "elapsed_seconds": progress["elapsed_seconds"], "real_time_factor": progress["real_time_factor"],
                  "mp3_bytes": len(audio.content), "http_range_status": ranged.status_code}
        atomic_json(directory / "smoke-report.json", report)
        print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
