from contextlib import asynccontextmanager
from copy import deepcopy
import asyncio
import os
from pathlib import Path
import re
import shutil
import uuid

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .chunker import split_text
from .engine import Engine, ROOT
from .extractor import extract_book, MAX_UPLOAD
from .jobs import Jobs, Busy, atomic_json
from .schemas import AssemblyRequest, BookRequest, PreviewRequest, TextRequest, SegmentResponse, ProgressResponse, PreviewResponse


@asynccontextmanager
async def lifespan(app):
    gpu = os.getenv("QWEN_BACKEND", "cpu") == "vulkan"
    if os.getenv("QWEN_BACKEND", "cpu") not in ("cpu", "vulkan"):
        raise RuntimeError("QWEN_BACKEND must be cpu or vulkan")
    app.state.data = Path(os.getenv("TTS_DATA_DIR", str(ROOT / ("data-gpu" if gpu else "data"))))
    app.state.data.mkdir(parents=True, exist_ok=True)
    if gpu:
        from .gpu_engine import VulkanEngine
        engine = VulkanEngine()
    else:
        engine = Engine()
    app.state.jobs = Jobs(app.state.data / "jobs", engine)
    try:
        if gpu:
            await asyncio.to_thread(engine.load)
        yield
    finally:
        await asyncio.to_thread(app.state.jobs.close)
        if gpu:
            await asyncio.to_thread(engine.close)


app = FastAPI(title="QWEN Audio Books", lifespan=lifespan)


@app.get("/api/runtime")
def runtime_info():
    engine = app.state.jobs.engine
    gpu = os.getenv("QWEN_BACKEND", "cpu") == "vulkan"
    return {"backend": "vulkan" if gpu else "cpu", "label": "AMD GPU · Vulkan" if gpu else "Local · CPU only",
            "device": getattr(engine, "device_name", "CPU"),
            "precision": "FP16 GGUF" if gpu else "float32 PyTorch"}


def call(method, *args, **kwargs):
    try:
        return method(*args, **kwargs)
    except Busy as exc:
        raise HTTPException(409, str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(404, "Requested local file or job was not found") from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/upload")
def upload(file: UploadFile):
    filename = re.sub(r"[^\w. ()-]", "_", Path((file.filename or "book").replace("\\", "/")).name)[:180]
    suffix = Path(filename).suffix.lower()
    directory = app.state.data / "uploads"
    directory.mkdir(exist_ok=True)
    token = uuid.uuid4().hex
    path = directory / f"{token}{suffix}"
    try:
        if suffix not in (".pdf", ".epub"):
            raise HTTPException(400, "Choose a PDF or EPUB book")
        file.file.seek(0, 2)
        size = file.file.tell()
        if size > MAX_UPLOAD:
            raise HTTPException(413, "Book must be no larger than 50 MB")
        file.file.seek(0)
        magic = file.file.read(5)
        if (suffix == ".pdf" and magic != b"%PDF-") or (suffix == ".epub" and magic[:2] != b"PK"):
            raise HTTPException(400, "The file contents do not match its PDF or EPUB extension")
        file.file.seek(0)
        with path.open("wb") as target:
            shutil.copyfileobj(file.file, target, length=1024 * 1024)
        result = call(extract_book, path, filename)
        result.update(upload_id=token, original_filename=filename, size=size)
        atomic_json(directory / f"{token}.json", result)
        return result
    except Exception:
        path.unlink(missing_ok=True)
        raise
    finally:
        file.file.close()


@app.post("/api/segments", response_model=SegmentResponse)
def segments(body: TextRequest):
    chunks = call(split_text, body.text, body.target_words)
    return {"segments": chunks, "word_count": len(body.text.split()),
            "estimated_audio_seconds": len(body.text.split()) / 150 * 60, "maximum_words": body.target_words + 10}


@app.get("/api/voices")
def voices():
    engine = app.state.jobs.engine
    return {"speakers": engine.speakers, "languages": engine.languages}


@app.get("/api/current", response_model=ProgressResponse | None)
def current():
    return app.state.jobs.current()


@app.post("/api/generate", response_model=ProgressResponse)
def generate(body: BookRequest):
    manager = app.state.jobs
    with manager.lock:
        job = call(manager.create, body)
        return call(manager.launch, job["id"])


@app.get("/api/progress/{ident}", response_model=ProgressResponse)
def progress(ident: str):
    return call(app.state.jobs.view, ident, False)


@app.post("/api/preview", response_model=PreviewResponse)
def preview(body: PreviewRequest):
    return call(app.state.jobs.start_preview, body.speaker, body.language, body.seed)


@app.get("/api/preview", response_model=PreviewResponse)
def preview_status():
    with app.state.jobs.lock:
        return deepcopy(app.state.jobs.preview)


@app.get("/api/preview/audio")
def preview_audio():
    manager = app.state.jobs
    with manager.lock:
        if manager.preview["status"] != "completed":
            raise HTTPException(409, "Voice preview is not ready")
    return FileResponse(manager.root / "voice-preview.wav", media_type="audio/wav")


@app.post("/api/jobs/{ident}/pause")
def pause(ident: str):
    return call(app.state.jobs.interrupt, ident)


@app.post("/api/jobs/{ident}/resume")
def resume(ident: str):
    return call(app.state.jobs.launch, ident)


@app.post("/api/jobs/{ident}/cancel")
def cancel(ident: str):
    return call(app.state.jobs.interrupt, ident, True)


@app.get("/api/jobs/{ident}/segments")
def segment_list(ident: str):
    return call(app.state.jobs.view, ident)["segment_list"]


def ensure_not_running(manager):
    if manager.active:
        raise HTTPException(409, "Playback is available when the current operation has finished or paused")


@app.get("/api/jobs/{ident}/segments/{number}/audio")
def segment_audio(ident: str, number: int):
    manager = app.state.jobs
    with manager.lock:
        ensure_not_running(manager)
        job = call(manager.read, ident)
        if str(number - 1) not in job["completed"]:
            raise HTTPException(404, "Segment audio is not generated yet")
        path = manager.segment_path(job, number - 1)
    return FileResponse(path, media_type="audio/wav")


@app.post("/api/jobs/{ident}/segments/{number}/regenerate")
def regenerate(ident: str, number: int):
    return call(app.state.jobs.launch, ident, "regenerate", number - 1)


@app.post("/api/jobs/{ident}/assemble")
def assemble_audio(ident: str, body: AssemblyRequest):
    return call(app.state.jobs.launch, ident, "assemble", assembly=body)


def finished_audio(ident, download=False):
    manager = app.state.jobs
    with manager.lock:
        ensure_not_running(manager)
        job = call(manager.read, ident)
        assembly = job["assembly"]
        if not assembly:
            raise HTTPException(409, "Rebuild the audiobook to make the combined audio available")
        path = manager.path(ident) / job["signature"] / assembly["filename"]
        filename = f"audiobook.{assembly['format']}" if download else None
    return FileResponse(path, media_type="audio/mpeg" if assembly["format"] == "mp3" else "audio/wav", filename=filename)


@app.get("/api/jobs/{ident}/audio")
def audio(ident: str):
    return finished_audio(ident)


@app.get("/api/jobs/{ident}/download")
def download(ident: str):
    return finished_audio(ident, True)


DIST = ROOT / "frontend" / "dist"
if (DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")


@app.get("/")
def home():
    if not (DIST / "index.html").exists():
        raise HTTPException(503, "Build the frontend first: cd frontend; npm install; npm run build")
    return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})
