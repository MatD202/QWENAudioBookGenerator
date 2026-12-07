# QWEN Audio Books

A local app for turning PDF and EPUB books into audiobooks with Qwen3-TTS. Upload a book, clean up the extracted text, pick a narrator, and export a WAV or MP3.

I built this for personal use, with long books in mind. Generation runs in the background and saves each segment as it finishes, so you can pause, close the app, and continue later. There are CPU and AMD Vulkan versions; both use the same React interface.

![GPU interface](docs/interface-gpu.jpg)

[CPU screenshot](docs/interface-desktop.jpg) · [Mobile screenshot](docs/interface-mobile.jpg)

## Voice demo

[Listen to or download the voice preview](docs/audio/voice-preview.mp3) · [Transcript](docs/audio/voice-preview.txt)

This is a short AI-generated sample using Ryan, English, and seed 42. The passage was written for the demo; it is not taken from an uploaded book. [Generation details](docs/audio/voice-preview.json) are included alongside the MP3. This is the only audio file included in the repository.

## What it does

- Imports PDF and EPUB files and lets you edit the extracted text.
- Splits text at sentence boundaries, targeting 90 words per segment by default. The target is adjustable from 40 to 150 words.
- Offers nine built-in voices, ten languages, automatic language detection, and a voice preview.
- Saves a voice seed with each book and reuses it across segments. A seed helps repeatability, but does not guarantee identical pitch or delivery for different text.
- Shows actual generation progress and an ETA based on completed segments.
- Supports pause, cancel, resume after restart, and regeneration of individual segments.
- Combines completed segments with adjustable gaps and exports WAV or 96 kbps MP3.
- Plays the finished audio in the browser, with speed controls and downloads.

Book files, model inference, and generated audiobooks stay on your machine. Internet access is needed for the initial installation and model/runtime downloads.

## Setup

The tested setup is **Windows, 64-bit Python 3.13, and Node.js 24**. The batch launchers and AMD runtime setup are Windows-specific. The app needs enough RAM for the model and disk space for both the individual segments and the combined WAV, even when exporting MP3.

From the project directory, in PowerShell:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
cd frontend
npm ci
npm run build
cd ..
```

The Python requirements pin **CPU-only PyTorch and torchaudio** from the official CPU wheel index. If installing them separately:

```powershell
.\.venv\Scripts\python.exe -m pip install torch==2.10.0+cpu torchaudio==2.10.0+cpu --index-url https://download.pytorch.org/whl/cpu
```

Download the official model, including its speech tokenizer:

```powershell
.\.venv\Scripts\hf.exe download Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice --local-dir models/Qwen3-TTS-12Hz-0.6B-CustomVoice
```

You can also set `QWEN_MODEL_PATH` or use an existing Hugging Face cache. Model loading is local-only; the app will report missing files rather than download them during generation.

FFmpeg is used for MP3 export. The requirements include a bundled executable through `imageio-ffmpeg`; an existing system FFmpeg or `FFMPEG_PATH` takes precedence. No separate FFmpeg installation is required for the bundled option.

## Run

| Version | Launcher | Address | Local files |
|---|---|---|---|
| CPU | `Start QWEN Audio Books.bat` | http://127.0.0.1:8000 | `data/` |
| AMD Vulkan | `Start QWEN GPU.bat` | http://127.0.0.1:8001 | `data-gpu/` |

The launcher opens your browser once the server is ready. Keep its console open, and use **Ctrl+C** to stop. If the interface source has changed, it rebuilds the frontend when Node and its dependencies are installed.

For the GPU version, run **Setup QWEN GPU.bat** first. It downloads a pinned, checksum-verified KoboldCpp runtime and converts the installed official model to FP16 GGUF locally. It leaves the original model and CPU PyTorch installation intact. See [GPU.md](GPU.md) for hardware details, configuration, and measured performance.

Optional settings are listed in [.env.example](.env.example) and [.env.gpu.example](.env.gpu.example). CPU helper threads default to at most four and are capped to leave resources available for the rest of the computer.

## Using the app

1. Upload a book or paste text. Check the extraction for headers, contents pages, footnotes, and broken words.
2. Choose a voice, language, segment length, seed, gap between segments, and output format. Preview the text segments and voice before starting.
3. Click **Generate Audiobook**. You can pause or cancel after the current segment; completed audio is retained.
4. Use **Resume** to continue with the saved text and settings. Click Generate to apply changed text, voice, or seed as a new revision.
5. When paused or finished, listen to individual segments and regenerate any you want to replace. Then rebuild the combined audio.

**Rebuild audiobook** reuses existing speech and applies the selected gap/output format. **Combine completed segments** exports the available portion of an unfinished book. Default gaps are 200 ms, adjustable from 0 to 1,000 ms.

Old jobs created before voice seeds were added retain their original settings on resume. Generate a new revision to apply a fixed seed throughout an older book. Existing audio cannot be retroactively seeded.

## How it is put together

React, TypeScript, Vite, Tailwind CSS, and Lucide make up the frontend. The backend uses FastAPI and Pydantic, PyMuPDF for PDFs, EbookLib and BeautifulSoup for EPUBs, spaCy for sentence boundaries, and SoundFile/FFmpeg for audio.

```mermaid
flowchart LR
    Book[PDF or EPUB] --> Text[Extract and edit text]
    Text --> Segments[Sentence-aware segments]
    Segments --> TTS[Single TTS worker]
    TTS --> WAV[Saved WAV segments]
    WAV --> Output[Assemble WAV or MP3]
```

The model stays loaded, and one background worker generates one segment at a time. The frontend polls every two seconds. Settings, segment text, and progress are stored as local JSON files, with temporary-file renames for checkpoints and completed audio. Resume checks matching segment files before reusing them.

CPU inference uses the official Qwen package with float32, inference mode, and SDPA where supported. The AMD version uses KoboldCpp's Vulkan implementation and locally converted FP16 weights. Assembly writes audio in blocks so it does not need the whole book's waveform in RAM.

The main code is in `audiobook/`, the React components are in `frontend/src/`, and focused tests are in `tests/`. Runtime data is kept outside the source directories. Only the current job is restored in the interface; there is no book library.

## Development and checks

Start the backend:

```powershell
.\.venv\Scripts\python.exe -m uvicorn audiobook.app:app --host 127.0.0.1 --port 8000 --workers 1
```

In another terminal, run `npm run dev` from `frontend/`. Vite proxies `/api` to port 8000. Use the batch launcher for the GPU version. Avoid backend auto-reload during generation.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe scripts/check_release.py
cd frontend
npm run build
```

Tests cover extraction order, sentence boundaries, maximum lengths, text preservation, audio assembly, MP3 encoding, recovery, seeding, regeneration, HTTP range playback, and GPU process cleanup. Real CPU and RX 5600 XT generation have also been tested. `requirements-lock.txt` records the tested base Python environment; `frontend/package-lock.json` locks the frontend dependencies.

## Before uploading changes

Run `scripts/check_release.py` and review `git status`. The check examines upload candidates and reachable Git history for private data directories, books, generated audio, and model/runtime files. It also checks the demo's size and checksum. The only permitted audio path is `docs/audio/voice-preview.mp3`.

`.gitignore` excludes `data/`, `data-gpu/`, models, runtimes, environment files, and book/audio file types even when copied elsewhere. These rules do not remove files already committed, and the release check is a useful extra check rather than a complete secret scanner. Local books and audiobooks should never be added with `git add -f`.

The public preview includes its original transcript and generation settings under `docs/audio/`. Local voice previews and audiobook exports remain excluded from Git.

## Limitations

- Scanned PDFs need OCR before import. Complex layouts, repeated headers, and footnotes may need manual cleanup. EPUB DRM is not supported.
- Segmentation is rule-based and can make mistakes with abbreviations. Word limits use whitespace-separated words, so continuous-script text may need manual preparation.
- A fixed voice and seed do not lock emotion or pitch. The 0.6B model does not provide instruction-based style control.
- CPU generation can be slow. Pause/cancel waits for the current segment, and ETA excludes final assembly and encoding.
- Large WAV files use RF64; some browsers cannot play them. Download them or use MP3.
- Upload limits are 50 MB, 2,000 PDF pages, 2 million extracted characters, and 200 MB of expanded EPUB content.

This project uses [Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS) and, for GPU inference, [KoboldCpp](https://github.com/LostRuins/koboldcpp). See [THIRD_PARTY.md](THIRD_PARTY.md) for dependency and licensing notes.
