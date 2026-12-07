"""One local worker, atomic checkpoints and resumable generation. No task queue."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import re
import threading
import time
import uuid
import soundfile as sf
from filelock import FileLock
from .audio_utils import assemble, encode_mp3
from .chunker import split_text
from .engine import settings as narration_settings

INFERENCE_LOCK_PATH = Path(__file__).resolve().parent.parent / (
    "data-gpu" if os.getenv("QWEN_BACKEND") == "vulkan" else "data"
) / "inference.lock"
RUNNING = {"running", "pausing", "cancelling", "assembling", "regenerating"}


def atomic_json(path, value):
    path = Path(path)
    temporary = path.with_suffix(".json.tmp")
    with temporary.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


class Busy(Exception):
    pass


class Jobs:
    def __init__(self, root, engine):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        INFERENCE_LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
        self.process_lock = FileLock(str(INFERENCE_LOCK_PATH), timeout=0, thread_local=False)
        self.process_lock.acquire()
        self.engine = engine
        self.lock = threading.RLock()
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="audiobook")
        self.active = None
        self.stop = threading.Event()
        self.stop_status = "paused"
        self.started = self.base_elapsed = 0
        self.preview = {"status": "idle", "error": None}
        pointer = self.root / "current.json"
        if not pointer.exists():
            previous = sorted(self.root.glob("*/progress.json"), key=lambda p: p.stat().st_mtime)
            if previous:
                atomic_json(pointer, {"id": previous[-1].parent.name})
        if pointer.exists():
            job = self.read(json.loads(pointer.read_text())["id"])
            if job["status"] in RUNNING or job["status"] == "stitching":
                job["status"] = "interrupted"
                self.save(job)

    def close(self):
        with self.lock:
            self.stop_status = "paused"
            self.stop.set()
        self.pool.shutdown(wait=True)
        self.process_lock.release()

    def path(self, ident):
        if not re.fullmatch(r"[a-f0-9]{32}", ident):
            raise FileNotFoundError("Job not found")
        return self.root / ident

    def read(self, ident):
        job = json.loads((self.path(ident) / "progress.json").read_text(encoding="utf-8"))
        for key, default in {"version": 1, "target_words": 90, "pause_ms": 200, "output_format": "wav",
                             "original_filename": job.get("title", "Pasted text"), "upload_id": None,
                             "assembly": None, "audio_version": 0, "upload_size": 0}.items():
            job.setdefault(key, default)
        return job

    def save(self, job):
        atomic_json(self.path(job["id"]) / "progress.json", job)

    def current(self, details=True):
        with self.lock:
            pointer = self.root / "current.json"
            return self.view(json.loads(pointer.read_text())["id"], details) if pointer.exists() else None

    def idle(self):
        if self.active:
            raise Busy("Another operation is active. Pause or wait for it to finish.")

    def validate_voice(self, speaker, language):
        if speaker not in self.engine.speakers or language not in self.engine.languages:
            raise ValueError("Choose a supported narrator and language")

    def create(self, request):
        with self.lock:
            self.idle()
            self.validate_voice(request.speaker, request.language)
            text = request.text.strip()
            segments = split_text(text, request.target_words)
            narration = narration_settings(request.speaker, request.language, seed=request.seed)
            signature = hashlib.sha256(json.dumps([text, narration, request.target_words,
                self.engine.identity, "sentence-segments-v1"], sort_keys=True).encode()).hexdigest()
            old = self.current()
            if old and old["signature"] == signature:
                job = self.read(old["id"])
                if (job["pause_ms"], job["output_format"]) != (request.pause_ms, request.output_format):
                    job["assembly"] = None
            else:
                ident = old["id"] if old else uuid.uuid4().hex
                self.path(ident).mkdir(exist_ok=True)
                job = {"id": ident, "version": 3, "signature": signature, "text": text,
                       "segments": segments, "settings": narration, "target_words": request.target_words,
                       "model_identity": self.engine.identity, "status": "ready", "current_segment": None,
                       "completed": {}, "elapsed_seconds": 0, "error": None, "assembly": None, "audio_version": 0}
                (self.path(ident) / signature / "chunks").mkdir(parents=True, exist_ok=True)
            job.update(pause_ms=request.pause_ms, output_format=request.output_format,
                       original_filename=Path(request.original_filename).name, upload_id=request.upload_id, upload_size=request.upload_size)
            self.save_settings(job)
            atomic_json(self.path(job["id"]) / "segments.json", job["segments"])
            self.save(job)
            atomic_json(self.root / "current.json", {"id": job["id"]})
            return self.view(job["id"])

    def save_settings(self, job):
        atomic_json(self.path(job["id"]) / "settings.json", {k: job[k] for k in
                    ("settings", "target_words", "pause_ms", "output_format", "original_filename", "upload_id", "upload_size")})

    def segment_path(self, job, index):
        directory = self.path(job["id"]) / job["signature"]
        return directory / "chunks" / f"{index + 1:06d}.wav" if job["version"] >= 3 else directory / f"{index:06d}.wav"

    def receipt(self, job, index):
        path = self.segment_path(job, index)
        try:
            item = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
            info = sf.info(path)
            if (item["signature"] != job["signature"] or item["text"] != job["segments"][index]
                    or info.frames <= 0 or info.frames != item["frames"] or info.samplerate != item["rate"]
                    or info.channels != 1 or path.stat().st_size != item["bytes"]):
                return None
            return item
        except (OSError, ValueError, KeyError, RuntimeError):
            return None

    def launch(self, ident, mode="generate", index=None, assembly=None):
        with self.lock:
            self.idle()
            job = self.read(ident)
            if mode != "assemble" and job["model_identity"] != self.engine.identity:
                raise ValueError("The model has changed. Generate again from the edited text.")
            if index is not None and not 0 <= index < len(job["segments"]):
                raise ValueError("Segment number is out of range")
            if mode == "regenerate" and str(index) not in job["completed"]:
                raise ValueError("Generate this segment before regenerating it")
            job["completed"] = {str(i): r for i in range(len(job["segments"])) if (r := self.receipt(job, i))}
            if mode == "assemble" and not job["completed"]:
                raise ValueError("There are no completed audio segments to assemble")
            if assembly:
                job.update(pause_ms=assembly.pause_ms, output_format=assembly.output_format)
                self.save_settings(job)
            job.update(status={"generate": "running", "regenerate": "regenerating", "assemble": "assembling"}[mode], error=None)
            self.save(job)
            self.active = ident
            self.stop.clear()
            self.stop_status = "paused"
            self.started = time.monotonic()
            self.base_elapsed = job["elapsed_seconds"]
            self.pool.submit(self.run, ident, mode, index)
            return self.view(ident, False)

    def interrupt(self, ident, cancel=False):
        with self.lock:
            job = self.read(ident)
            if cancel and self.active is None:
                job["status"] = "cancelled"
                self.save(job)
                return self.view(ident, False)
            if self.active != ident or job["status"] == "assembling":
                raise ValueError("Only active speech generation can be paused or cancelled")
            self.stop_status = "cancelled" if cancel else "paused"
            self.stop.set()
            job["status"] = "cancelling" if cancel else "pausing"
            self.save(job)
            return self.view(ident, False)

    def view(self, ident, details=True):
        with self.lock:
            job = self.read(ident)
            items = list(job["completed"].values())
            done, total = len(items), len(job["segments"])
            seconds = sum(i["generation_seconds"] for i in items)
            duration = sum(i["frames"] / i["rate"] for i in items)
            if self.active == ident:
                job["elapsed_seconds"] = self.base_elapsed + time.monotonic() - self.started
            job.update(total_segments=total, completed_segments=done, percentage=100 * done / total,
                       average_segment_seconds=seconds / done if done else None,
                       estimated_remaining_seconds=seconds / done * (total - done) if done else None,
                       audio_seconds=duration, real_time_factor=seconds / duration if duration else None)
            job["completed_numbers"] = sorted(int(i) + 1 for i in job["completed"])
            if details:
                job["segment_list"] = [{"number": i + 1, "text": text,
                    "status": "generating" if job["current_segment"] == i + 1 and job["status"] in RUNNING else
                              "completed" if str(i) in job["completed"] else "pending"}
                    for i, text in enumerate(job["segments"])]
            else:
                for key in ("text", "segments", "completed"):
                    job.pop(key, None)
            return deepcopy(job)

    def generate_segment(self, job, index):
        with self.lock:
            job["current_segment"] = index + 1
            self.save(job)
        started = time.monotonic()
        wav, rate = self.engine.synthesize(job["segments"][index], job["settings"])
        seconds = time.monotonic() - started
        path = self.segment_path(job, index)
        temporary = path.with_suffix(".tmp")
        sf.write(temporary, wav, rate, format="WAV", subtype="PCM_16")
        with temporary.open("r+b") as stream:
            os.fsync(stream.fileno())
        receipt = {"signature": job["signature"], "text": job["segments"][index], "frames": len(wav),
                   "rate": rate, "bytes": temporary.stat().st_size, "generation_seconds": seconds}
        atomic_json(path.with_suffix(".json"), receipt)
        os.replace(temporary, path)
        with self.lock:
            job["completed"][str(index)] = receipt
            job["audio_version"] += 1
            job["assembly"] = None
            job["elapsed_seconds"] = self.base_elapsed + time.monotonic() - self.started
            if self.stop.is_set():
                job["status"] = "cancelling" if self.stop_status == "cancelled" else "pausing"
            self.save(job)

    def build_audio(self, job):
        with self.lock:
            job["status"] = "assembling"
            self.save(job)
        indices = sorted(int(i) for i in job["completed"])
        for index in indices:
            if not self.receipt(job, index):
                raise ValueError(f"Segment {index + 1} is missing or damaged; resume to regenerate it")
        token = uuid.uuid4().hex
        directory = self.path(job["id"]) / job["signature"]
        wav = directory / f"audiobook-{token}.wav"
        duration = assemble([self.segment_path(job, i) for i in indices], wav, job["pause_ms"])
        output = wav
        if job["output_format"] == "mp3":
            output = wav.with_suffix(".mp3")
            encode_mp3(wav, output)
        job["assembly"] = {"filename": output.name, "format": job["output_format"], "duration": duration,
                           "segment_count": len(indices), "total_segments": len(job["segments"]),
                           "audio_version": job["audio_version"], "token": token}

    def run(self, ident, mode, index):
        job = self.read(ident)
        try:
            if mode == "regenerate":
                self.generate_segment(job, index)
                job["status"] = self.stop_status if self.stop.is_set() else "ready_to_assemble"
            elif mode == "assemble":
                self.build_audio(job)
                job["status"] = "completed" if len(job["completed"]) == len(job["segments"]) else "paused"
            else:
                for i in range(len(job["segments"])):
                    if self.stop.is_set():
                        break
                    if str(i) not in job["completed"]:
                        self.generate_segment(job, i)
                if self.stop.is_set():
                    job["status"] = self.stop_status
                else:
                    self.build_audio(job)
                    job["status"] = "completed"
        except Exception as exc:
            job.update(status="failed", error=f"{type(exc).__name__}: {exc}")
        finally:
            with self.lock:
                job["elapsed_seconds"] = self.base_elapsed + time.monotonic() - self.started
                self.save(job)
                self.active = None

    def start_preview(self, speaker, language, seed=42):
        with self.lock:
            self.idle()
            self.validate_voice(speaker, language)
            self.active = "preview"
            self.preview = {"status": "running", "error": None}
            self.pool.submit(self.run_preview, speaker, language, seed)
            return deepcopy(self.preview)

    def run_preview(self, speaker, language, seed=42):
        try:
            text = "The morning light filled the quiet room. A new story was waiting, and there was time to listen."
            wav, rate = self.engine.synthesize(text, narration_settings(speaker, language, seed=seed))
            path = self.root / "voice-preview.wav"
            temporary = path.with_suffix(".tmp")
            sf.write(temporary, wav, rate, format="WAV", subtype="PCM_16")
            os.replace(temporary, path)
            with self.lock:
                self.preview = {"status": "completed", "error": None, "token": uuid.uuid4().hex}
        except Exception as exc:
            with self.lock:
                self.preview = {"status": "failed", "error": str(exc)}
        finally:
            with self.lock:
                self.active = None
