# QWEN Audio Books

**GPU branch:** this checkout also contains a tested RX 5600 XT Vulkan version. Double-click **Start QWEN GPU.bat** to run it at port 8001. The normal launcher remains CPU-only at port 8000. See [GPU setup, measurements and implementation details](GPU.md). GPU jobs use separate storage, and the original CPU commit remains on `main`.

Convert PDF and EPUB books into audiobooks using local AI. Review the extracted text, choose a built-in narrator, and let a single CPU worker read the book one segment at a time.

Built for personal use and as a small software engineering portfolio project. Books, model inference, settings and generated audio stay on your computer. There are no accounts, external APIs, databases, containers or task brokers.

![QWEN Audio Books interface](docs/interface-desktop.jpg)

[Mobile interface screenshot](docs/interface-mobile.jpg)

## Features

- PDF extraction with PyMuPDF in sorted reading order; EPUB extraction in spine order with EbookLib and BeautifulSoup.
- Editable text with whitespace cleanup, line-wrap and simple hyphenation repair, standalone page-number removal, and HTML navigation/script/style removal.
- Word count, estimated listening duration at 150 words/minute, and expandable segment preview.
- Sentence-aware spaCy segmentation: target 90 words and maximum 100 by default. Configurable target of 40–150 words; maximum is target + 10. Complete sentences are kept together when possible; long sentences split at clause punctuation, falling back to whitespace. Text order and all content are preserved.
- Official Qwen3-TTS 0.6B CustomVoice on CPU with float32, SDPA where supported, inference mode, and a reusable model instance.
- Nine built-in narrators, ten supported languages plus automatic language detection, and a short voice preview.
- Sequential background inference, measured progress, two-second HTTP polling, pause/cancel after the current segment, resume after restart, and individual segment regeneration.
- Incremental WAV assembly with configurable 0–1,000 ms gaps (default 200 ms); local FFmpeg MP3 encoding at 96 kbps.
- Native browser playback with speed controls, range requests, downloads, and rebuilding without regenerating speech.
- One current book restored on restart. There is no historical book library. Completed audio from the earlier prototype is retained and can be resumed.

## Stack and architecture

Python 3.13, FastAPI, Uvicorn, CPU-only PyTorch, official `qwen-tts`, PyMuPDF, EbookLib, BeautifulSoup4, spaCy, NumPy, SoundFile and FFmpeg. React, TypeScript, Vite, Tailwind CSS and Lucide on the frontend.

```mermaid
flowchart LR
    UI[React single-page interface] -->|Upload and edit| API[FastAPI on localhost]
    API --> Extract[PDF / EPUB extraction]
    Extract --> Text[Editable text]
    Text --> Chunk[spaCy sentence segments]
    API --> Worker[Single background worker]
    Chunk --> Worker
    Worker --> TTS[Qwen CPU model kept in memory]
    TTS --> WAV[Individual WAV segments]
    WAV --> Assemble[Incremental assembly + silence]
    Assemble --> Output[WAV or FFmpeg MP3]
    Worker --> JSON[Atomic local JSON checkpoints]
    UI -->|Poll every 2 seconds| JSON
```

## Requirements

- 64-bit Python 3.13 (tested here). The official Qwen package declares Python >=3.9 and lists Python 3.13 support; use a Python version compatible with the pinned PyTorch wheels. No spaCy language-model download is required.
- Node.js 20.19+ or 22.12+; Node 24 is tested here.
- Enough RAM for the float32 model and speech tokenizer, plus sufficient disk space for every WAV segment and the combined output. MP3 export also needs an intermediate WAV. WAV output uses RF64 so files can exceed 4 GB.
- The official `Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice` model, including its `speech_tokenizer` directory.

## Install (Windows PowerShell)

From the project root:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
# Explicit CPU-only installation; never select CUDA or ROCm wheels.
.\.venv\Scripts\python.exe -m pip install torch==2.10.0+cpu torchaudio==2.10.0+cpu --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
cd frontend
npm ci
npm run build
cd ..
```

For the exact tested Python versions, use `requirements-lock.txt` with `--extra-index-url https://download.pytorch.org/whl/cpu`. The JavaScript dependencies are locked in `frontend/package-lock.json`.

### Model setup

The model is already installed in this machine's Hugging Face cache. The engine resolves an explicit `QWEN_MODEL_PATH`, then `models/Qwen3-TTS-12Hz-0.6B-CustomVoice`, then the existing official cached snapshot. Runtime loading is local-only. To install the model on another computer:

```powershell
.\.venv\Scripts\hf.exe download Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice --local-dir models/Qwen3-TTS-12Hz-0.6B-CustomVoice
```

### FFmpeg

MP3 encoding uses a system FFmpeg when available, otherwise the local executable bundled by the `imageio-ffmpeg` wheel. That fallback is installed with the Python requirements; it does not download anything during generation. To use a system installation on Windows, install FFmpeg from its official download links or use:

```powershell
winget install Gyan.FFmpeg
ffmpeg -version
```

Alternatively set `FFMPEG_PATH` to an existing executable. FFmpeg runs locally, with no shell invocation and no visible console window.

## Run

After installation, double-click **Start QWEN Audio Books.bat** in the project folder. It starts the backend and built React interface together, loads `.env` when present, and opens your browser after the server is ready. If the app is already running, it opens that instance instead of starting a second worker. The launcher rebuilds changed frontend source when Node.js and the installed frontend dependencies are available.

Keep the launcher window open while using the app. Press **Ctrl+C** to stop safely after the current segment; avoid closing the window during generation. No separate frontend server is needed for normal use. Missing setup or a conflicting port produces an explanation in the console.

For manual startup:

```powershell
# Optional configuration: edit the paths for your computer.
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn audiobook.app:app --host 127.0.0.1 --port 8000 --workers 1 --env-file .env
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). FastAPI serves the built frontend and API together. Use one Uvicorn worker. A process-level lock prevents the app and optional benchmark from running inference simultaneously. Do not use automatic backend reload during generation.

For frontend development, leave the backend running and open another terminal:

```powershell
cd frontend
npm run dev
```

Open the Vite localhost URL shown in the terminal (usually port 5173); `/api` requests are proxied to port 8000. After frontend changes, run `npm run build` to update the interface served by FastAPI. Restart FastAPI if this is the first build, so its static assets mount is registered.

### CPU configuration

`.env.example` documents `TTS_CPU_THREADS`, `TTS_DATA_DIR`, `QWEN_MODEL_PATH` and `FFMPEG_PATH`. `TTS_DATA_DIR` is the base directory containing `jobs/` and `uploads/`.

Default intra-op threads: at most four. The supported maximum is eight or logical CPU count minus one, whichever is smaller (minimum one). Inter-op threads: one. The CPU float32 model loads lazily on the first preview or generation and remains in memory. The installed Qwen implementation declares SDPA support; otherwise the engine chooses eager attention. No GPU, FlashAttention, quantization or alternative inference engine is used.

## Usage

1. Upload a PDF or EPUB, or paste text. Inspect the extracted text and remove unwanted material.
2. Select the narrator, language, target segment length, pause between segments, and WAV or MP3 output. Expand **Preview text segments** to inspect the chunks.
3. Use **Listen to voice preview**. CPU synthesis may take longer than the resulting audio's duration.
4. Click **Generate Audiobook**. Settings and segment text are saved before background inference starts.
5. Pause or cancel to finish and save the current segment. Resume uses the saved text and narration settings, even if the editor has been changed. Click Generate to apply edited text/settings as a new revision.
6. When paused or finished, expand **Audio segments** to listen to a segment or regenerate it. Regeneration replaces only that segment and marks the combined audio for rebuilding.
7. Click **Rebuild audiobook** to apply the selected pause/output format without rerunning TTS. For an unfinished book, **Combine completed segments** creates a partial file in book order. Pause first; assembly shares the same simple worker.
8. Listen to the finished or partial output, adjust playback speed, or download it. Speech and finished audio playback are unavailable during generation; there is no live playback.

## Storage and recovery

```text
audiobook/                 # Small modular Python backend
  app.py                  # REST API and frontend serving
  extractor.py            # PDF/EPUB extraction and cleaning
  chunker.py              # Sentence-aware segmentation
  engine.py               # Official Qwen CPU integration
  audio_utils.py          # WAV assembly and MP3 encoding
  jobs.py                 # Single worker and recovery
  schemas.py              # Pydantic validation
frontend/src/             # React components, API client and types
tests/                    # Focused extraction/chunk/audio/recovery/API tests
data/
  uploads/<safe-id>.pdf    # Or EPUB; original filename stored as metadata
  jobs/
    current.json          # Pointer to the current book, no library index
    <job-id>/
      settings.json
      segments.json
      progress.json
      <content-revision>/
        chunks/000001.wav
        chunks/000001.json
        chunks/000002.wav
        audiobook-<id>.wav # Or MP3 alongside the intermediate WAV
```

Revision subdirectories preserve completed audio when the text, voice, language, segmentation target or model metadata changes. Changing just the pause/output format reuses all speech. Old revision files remain on disk but are not exposed as a book library.

Each WAV and JSON file is committed by temporary-file rename, and progress is checkpointed after every completed segment. Receipts bind files to their text/settings revision. Resume checks basic file size, sample rate and frame metadata and skips matching valid files. Interrupted jobs retain their audio; no automatic retries or narration-quality analysis are performed. A failed segment can be retried with Resume. A failed MP3 encode can be retried with Rebuild; speech is not repeated.

ETA uses the actual mean generation time of completed segments. It is unavailable before the first measured segment and excludes final assembly/encoding. Elapsed time includes loading and processing in the active session; pauses are excluded. Forced termination can lose elapsed time since the last checkpoint. RTF is measured generation seconds divided by generated audio seconds; values above 1 mean slower than real time. A 90-word CPU benchmark on this machine previously produced 37.6 seconds of audio in 140.7 seconds (RTF 3.74). That is a single-passage measurement, not a throughput guarantee.

## Validation

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pip check
cd frontend
npm run build
```

The automated suite covers sentence boundaries, maximum lengths, long clauses, text preservation, PDF cleanup, EPUB spine order, ordered audio concatenation and inserted silence, MP3 output, pause/cancel/resume, legacy-audio migration, single-segment regeneration, worker exclusion, HTTP responsiveness and audio range requests. Real CPU Qwen inference has also been exercised locally; use short passages for development.

Validation on 2026-11-29: all 18 automated tests passed; the production React build and Python dependency check passed. A separate real-model smoke test imported both PDF and EPUB versions of a 17-word passage, generated 6.88 seconds of audio, exported MP3, and verified HTTP 206 range playback. The complete job took 37.0 seconds including model loading. Desktop and mobile layouts were inspected in the browser with no console errors or horizontal overflow at the mobile breakpoint. This smoke test uses separate data and does not replace the current book.

To rerun that opt-in end-to-end check, stop the server and run `.\.venv\Scripts\python.exe scripts\smoke_local.py`. Its report and sample MP3 are saved under `data/validation/`.

An optional `benchmark.py` diagnostic remains available from the initial implementation. Stop the server before running it; it uses the same process lock.

## Known limitations

- No OCR, DRM removal, advanced layout analysis or chapter detection. Scanned PDFs need OCR before upload. Complex columns, tables, running headers and footnotes can need manual editing. Limits: 50 MB uploads, 2,000 PDF pages, 2 million extracted characters, 200 MB expanded EPUB content.
- Rule-based sentence boundaries are imperfect for abbreviations and unusual punctuation. Word limits use whitespace-separated words; continuous-script languages may require manual segmentation or added spacing for long passages.
- A fixed narrator and settings help consistency but do not guarantee identical expressive delivery between segments. The 0.6B model does not support instruction-based voice control; no instruction or voice-cloning UI is exposed.
- Generation can take hours. Cancellation is cooperative and cannot interrupt the model inside a segment. Assembly and encoding finish before another operation begins.
- Some browsers do not play very large RF64 WAV files; use MP3 or download and open the WAV in a compatible local player.
- The upstream Qwen package may print notices about missing SoX or FlashAttention. CustomVoice inference here works without either; do not install FlashAttention for this CPU app.

## Official references

- [Qwen3-TTS repository and installation](https://github.com/QwenLM/Qwen3-TTS), [package requirements](https://github.com/QwenLM/Qwen3-TTS/blob/main/pyproject.toml).
- [Qwen wrapper API](https://github.com/QwenLM/Qwen3-TTS/blob/main/qwen_tts/inference/qwen3_tts_model.py): loading kwargs are forwarded to Transformers; custom voice generation accepts scalar text, speaker and language.
- [Qwen model implementation](https://github.com/QwenLM/Qwen3-TTS/blob/main/qwen_tts/core/models/modeling_qwen3_tts.py): declares SDPA support. The engine explicitly passes `device_map="cpu"`, `dtype=torch.float32`, `attn_implementation="sdpa"` when supported, and `local_files_only=True`.
- [PyTorch CPU installation](https://pytorch.org/get-started/locally/), [PyMuPDF extraction](https://pymupdf.readthedocs.io/en/latest/app1.html), [EbookLib](https://docs.sourcefabric.org/projects/ebooklib/en/latest/tutorial.html), [spaCy sentencizer](https://spacy.io/api/sentencizer), [FFmpeg downloads](https://ffmpeg.org/download.html).
