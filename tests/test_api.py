from fastapi.testclient import TestClient
import audiobook.app as module
from helpers import FakeEngine, wait
from test_extractor import make_pdf


def test_pdf_to_mp3_responsive_worker_and_http_ranges(tmp_path, monkeypatch):
    engine = FakeEngine()
    monkeypatch.setattr(module, "Engine", lambda: engine)
    monkeypatch.setenv("TTS_DATA_DIR", str(tmp_path / "data"))
    document = tmp_path / "book.pdf"; make_pdf(document)
    with TestClient(module.app) as client:
        assert client.get("/api/current").json() is None
        result = client.post("/api/upload", files={"file": ("book.pdf", document.read_bytes(), "application/pdf")})
        assert result.status_code == 200
        book = result.json()
        segment_response = client.post("/api/segments", json={"text": book["text"]})
        assert segment_response.status_code == 200
        engine.release.clear()
        result = client.post("/api/generate", json={"text":book["text"], "speaker":"ryan", "language":"english", "output_format":"mp3", "original_filename":book["original_filename"]})
        assert result.status_code == 200
        ident = result.json()["id"]
        assert engine.entered.wait(10)
        assert client.get("/api/voices").status_code == 200
        assert client.get(f"/api/progress/{ident}").status_code == 200
        assert client.post("/api/preview", json={"speaker":"ryan", "language":"english"}).status_code == 409
        assert client.get(f"/api/jobs/{ident}/segments/1/audio").status_code == 409
        engine.release.set(); wait(module.app.state.jobs)
        assert client.get(f"/api/progress/{ident}").json()["status"] == "completed"
        audio = client.get(f"/api/jobs/{ident}/audio", headers={"Range":"bytes=0-99"})
        assert audio.status_code == 206
        assert len(audio.content) == 100
        assert audio.headers["content-type"] == "audio/mpeg"
        assert client.get(f"/api/jobs/{ident}/download").status_code == 200
        assert client.get("/api/progress/invalid").status_code == 404
        assert client.post("/api/upload", files={"file": ("test.pdf", b"bad", "application/pdf")}).status_code == 400
        assert client.post("/api/segments", json={"text":"A sentence.","target_words":200}).status_code == 422
