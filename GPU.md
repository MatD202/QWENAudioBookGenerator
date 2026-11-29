# AMD Vulkan version

This branch adds a tested RX 5600 XT backend. The committed CPU version remains on `main`. Both launchers are present on `gpu-vulkan` and the default launcher still chooses CPU.

![GPU interface](docs/interface-gpu.jpg)

## Start

Double-click **Start QWEN GPU.bat**. Initial setup is already completed on this machine. The launcher starts the local Vulkan model service and FastAPI together, then opens [http://127.0.0.1:8001](http://127.0.0.1:8001). Keep its console window open; Ctrl+C stops generation after the current segment and closes its owned GPU service.

The blue **AMD GPU · Vulkan** badge and **Audio Books · GPU** title identify this version. The badge tooltip and footer show the actual detected GPU and FP16 GGUF precision. The backend refuses startup if the selected Vulkan device is not confirmed; there is no automatic CPU fallback. Windows process ownership also terminates the native runtime tree when its Python owner exits unexpectedly.

GPU books, previews, timings and settings live in `data-gpu/`. CPU jobs in `data/` are not changed or automatically reused. Upload your book in the GPU version to generate it there. Each version permits one active operation at a time; the GPU runtime is loaded once and reused across previews and sequential segments. One separate local runtime process is owned by the GPU app; it is not a distributed queue or external service.

## First-time setup on another machine

1. Install the base application as described in README.md, including its local official `Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice` model.
2. Run **Setup QWEN GPU.bat**, or let **Start QWEN GPU.bat** invoke it when the conversion manifest is missing.
3. Setup installs the small `gguf==0.19.0` conversion utility, downloads the pinned 93 MB KoboldCpp `v1.125.1` no-CUDA executable and two conversion scripts, verifies their SHA-256 hashes, and converts the existing official weights locally. No alternate Qwen model is downloaded.
4. Model weights are converted to FP16 GGUF, not integer-quantized. All 402 CustomVoice tensors are retained. The speech tokenizer converter retains the decoder used for speech output and omits its unused encoder tensors. Original safetensors remain intact.
5. After setup, no Internet connection is needed. Runtime and converted weights are excluded from Git. The conversion manifest records source snapshot, converter/runtime version and output checksums. Repeating setup verifies existing outputs instead of converting again.

The setup needs roughly 2.2 GB for the converted model and tokenizer, in addition to the existing model and the runtime. The AMD Vulkan driver must already be installed. This implementation does not install or alter graphics drivers, ROCm, CUDA, DirectML or PyTorch GPU wheels. CPU PyTorch remains installed for the CPU version and one-time conversion; GPU inference runs in the native Vulkan runtime.

Optional settings are in `.env.gpu.example`; copy to `.env.gpu` to customize:

- `QWEN_APP_PORT=8001`: web interface.
- `QWEN_VULKAN_PORT=5002`: loopback-only model service.
- `QWEN_VULKAN_DEVICE=0`: selected Vulkan adapter index.
- `TTS_CPU_THREADS=4`: bounded helper CPU threads.
- `QWEN_GPU_DATA_DIR`: optional separate GPU storage directory.

Do not point GPU storage at the CPU data directory. The CPU `.env` storage setting does not override the GPU directory. Errors from the native runtime are saved in `data-gpu/runtime.log`.

## What changes in inference

ROCm's supported Windows PyTorch GPU list does not include the RX 5600 XT. KoboldCpp's Qwen3-TTS implementation supports Vulkan and GPU TTS offload, so this version uses that backend instead of the official Python inference wrapper. Model weights originate from the same official 0.6B CustomVoice snapshot; runtime implementation and floating-point precision differ.

Built-in narrator IDs and language choices are preserved. Language names are mapped to the runtime's ISO language codes. The GPU backend uses the native runtime's sampling behavior; the Python wrapper's full generation dictionary is not claimed to be interchangeable. It sends scalar text only, with voice instructions explicitly disabled so a leading `[bracketed heading]` is read as text. No voice cloning or voice-design UI is added. Audio length and expressive delivery can differ from CPU output.

The rest of the PDF/EPUB, sentence segmentation, worker, pause/cancel/resume, regeneration, WAV/MP3 and polling pipeline is shared. Assembly still runs on the CPU; neural TTS inference uses Vulkan. No browser assets or model service are exposed beyond localhost.

## Measured on this RX 5600 XT

| Test | Generation time | Audio duration | Real-time factor |
|---|---:|---:|---:|
| GPU Vulkan FP16, 90-word passage | 24.54 s | 36.46 s | 0.67 |
| Earlier CPU float32, same passage/narrator | 140.70 s | 37.60 s | 3.74 |

The GPU wall time was approximately **5.7× lower** for that passage. This is a measured comparison between different runtime/precision implementations, not a guarantee for a whole book or identical waveforms. The GPU benchmark used the warmed persistent model. Initial startup is separate.

A complete GPU application smoke test uploaded a PDF, generated its 17-word text in approximately 4.08 seconds including assembly/MP3 encoding, and produced 6.46 seconds of audio. The MP3 download returned HTTP 206 for range playback. The UI badge, native player and runtime device were verified in the browser. The combined CPU/GPU adapter/process-ownership suite passed 22 tests, and the production frontend build passed. Raw measurements and sample audio remain in ignored `data-gpu/validation/`.

## Sources and reproducibility

- [AMD supported Windows PyTorch GPUs](https://rocm.docs.amd.com/projects/radeon-ryzen/en/docs-7.1/docs/compatibility/compatibilityrad/windows/windows_compatibility.html).
- [KoboldCpp Qwen3-TTS/Vulkan documentation](https://koboldcpp.net/docs/features/text-to-speech/) and [pinned release](https://github.com/LostRuins/koboldcpp/releases/tag/v1.125.1).
- [Pinned CustomVoice converter](https://github.com/LostRuins/koboldcpp/blob/v1.125.1/otherarch/qwen3tts/q3tts_convert_tts_to_gguf.py), [tokenizer converter](https://github.com/LostRuins/koboldcpp/blob/v1.125.1/otherarch/qwen3tts/q3tts_convert_tokenizer_to_gguf.py), and [upstream Qwen implementation license](https://github.com/LostRuins/koboldcpp/blob/v1.125.1/otherarch/qwen3tts/QWEN3TTS_LICENSE).
- `scripts/setup_gpu.py` pins download URLs and hashes. `requirements-gpu.txt` includes the base Python requirements plus the conversion utility. No native binaries or model weights are committed to this branch.
