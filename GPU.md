# AMD Vulkan version

The AMD version runs the same audiobook interface using KoboldCpp's Vulkan backend. It has been tested on an RX 5600 XT. The CPU launcher remains available alongside it.

![GPU interface](docs/interface-gpu.jpg)

## Start

After completing setup below, double-click **Start QWEN GPU.bat**. The launcher starts the local Vulkan model service and FastAPI together, then opens [http://127.0.0.1:8001](http://127.0.0.1:8001). Keep its console window open; Ctrl+C stops generation after the current segment and closes its owned GPU service.

The blue **AMD GPU · Vulkan** badge and **Audio Books · GPU** title identify this version. The badge tooltip and footer show the actual detected GPU and FP16 GGUF precision. The backend refuses startup if the selected Vulkan device is not confirmed; there is no automatic CPU fallback. Windows process ownership also terminates the native runtime tree when its Python owner exits unexpectedly.

GPU books, previews, timings and settings live in `data-gpu/`. CPU jobs in `data/` are not changed or automatically reused. Upload your book in the GPU version to generate it there. Each version permits one active operation at a time; the GPU runtime is loaded once and reused across previews and sequential segments. One separate local runtime process is owned by the GPU app; it is not a distributed queue or external service.

## Setup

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

Built-in narrator IDs and language choices are preserved. Language names are mapped to the runtime's ISO language codes. The GPU backend uses the native runtime's sampling behavior; the Python wrapper's full generation dictionary is not claimed to be interchangeable. It sends scalar text only. No voice cloning or voice-design UI is added. Audio length and expressive delivery can differ from CPU output.

### Voice consistency and seeds

New books and previews use a saved positive **Voice seed**, default 42. The same seed is reset on every segment, including retries, resume and regeneration. CPU inference resets the PyTorch CPU RNG for that call and restores its previous state afterward. Vulkan requests pass the stored seed to the native sampler. Zero and negative seeds are rejected because this Vulkan runtime treats them as random/time-based seeds.

Seeded GPU books also omit the whitespace instruction sent by the earlier adapter: the native backend tokenizes even a whitespace instruction, while the official 0.6B wrapper does not support instruction conditioning. If a segment starts with a bracketed heading, its opening `[heading]` is rendered as `(heading)` only in the inference request, retaining every heading word and preventing KoboldCpp from interpreting it as a voice-style directive. The saved source text is unchanged.

A fixed seed controls random sampling, not pitch or emotion directly. It improves repeatability for the same text, voice, runtime and settings; different text can still change pace, pitch, emphasis and style. It is not a guarantee against whispering or expressive changes. A fixed language and longer sentence-aware segments may reduce disruptive boundaries, but the 0.6B model provides no hard narration-style lock.

Old checkpoints without a stored seed keep their original random-seed/conditioning policy on resume. This avoids silently mixing a new generation policy into saved work. Click Generate with a selected seed to create a new revision; older audio remains retained on disk. Existing WAV files cannot be retroactively seeded.

The rest of the PDF/EPUB, sentence segmentation, worker, pause/cancel/resume, regeneration, WAV/MP3 and polling pipeline is shared. Assembly still runs on the CPU; neural TTS inference uses Vulkan. No browser assets or model service are exposed beyond localhost.

## Measured on this RX 5600 XT

| Test | Generation time | Audio duration | Real-time factor |
|---|---:|---:|---:|
| GPU Vulkan FP16, 90-word passage | 24.54 s | 36.46 s | 0.67 |
| Earlier CPU float32, same passage/narrator | 140.70 s | 37.60 s | 3.74 |

The GPU wall time was approximately **5.7× lower** for that passage. This is a measured comparison between different runtime/precision implementations, not a guarantee for a whole book or identical waveforms. The GPU benchmark used the warmed persistent model. Initial startup is separate.

The end-to-end check also covered PDF upload, generation, assembly, MP3 range playback, and the displayed runtime device. Validation outputs are local files in ignored `data-gpu/validation/`, not part of the repository.

## Sources and reproducibility

- [AMD supported Windows PyTorch GPUs](https://rocm.docs.amd.com/projects/radeon-ryzen/en/docs-7.1/docs/compatibility/compatibilityrad/windows/windows_compatibility.html).
- [KoboldCpp Qwen3-TTS/Vulkan documentation](https://koboldcpp.net/docs/features/text-to-speech/) and [pinned release](https://github.com/LostRuins/koboldcpp/releases/tag/v1.125.1).
- [Pinned CustomVoice converter](https://github.com/LostRuins/koboldcpp/blob/v1.125.1/otherarch/qwen3tts/q3tts_convert_tts_to_gguf.py), [tokenizer converter](https://github.com/LostRuins/koboldcpp/blob/v1.125.1/otherarch/qwen3tts/q3tts_convert_tokenizer_to_gguf.py), and [upstream Qwen implementation license](https://github.com/LostRuins/koboldcpp/blob/v1.125.1/otherarch/qwen3tts/QWEN3TTS_LICENSE).
- `scripts/setup_gpu.py` pins download URLs and hashes. `requirements-gpu.txt` includes the base Python requirements plus the conversion utility. No native binaries or model weights are committed to this branch.
