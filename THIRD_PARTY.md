# Third-party software

The application installs its dependencies separately. Model weights, converted weights, native runtimes, FFmpeg executables, and uploaded books are not included in this repository.

| Component | Used for | Upstream license information |
|---|---|---|
| Qwen3-TTS | Official Python inference implementation | [Apache 2.0](https://github.com/QwenLM/Qwen3-TTS/blob/main/LICENSE) |
| Qwen3-TTS 0.6B CustomVoice | Speech model and tokenizer | [Official model card](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice) |
| KoboldCpp v1.125.1 | Optional AMD Vulkan inference service and conversion tools | [AGPL v3](https://github.com/LostRuins/koboldcpp/blob/v1.125.1/LICENSE.md), [Qwen implementation notice](https://github.com/LostRuins/koboldcpp/blob/v1.125.1/otherarch/qwen3tts/QWEN3TTS_LICENSE) |
| PyMuPDF | PDF extraction | [AGPL / commercial licensing](https://pymupdf.readthedocs.io/en/latest/about.html#license-and-copyright) |
| EbookLib | EPUB extraction | [AGPL v3](https://github.com/aerkalov/ebooklib/blob/master/LICENSE.txt) |
| FFmpeg | MP3 encoding | [LGPL / GPL depending on build](https://www.ffmpeg.org/legal.html) |

Other Python and frontend dependencies are listed in the requirements files and `frontend/package-lock.json`; their individual licenses still apply. The GPU setup script pins upstream downloads and verifies checksums rather than redistributing binaries.

There is currently no project-level license grant for the application code. These dependency credits do not replace the upstream licenses or choose a license for this project.

The checked-in voice demo is AI-generated from original demonstration text. It contains no excerpt from an uploaded book. Its transcript, settings, and checksum are stored beside the MP3.
