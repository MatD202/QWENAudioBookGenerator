"""Official Qwen wrapper. Only the single worker calls load/synthesize."""
import hashlib
import json
import os
from contextlib import nullcontext
from pathlib import Path

MODEL_ID = "Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice"
ROOT = Path(__file__).resolve().parent.parent


def model_path():
    configured = os.getenv("QWEN_MODEL_PATH")
    if configured:
        path = Path(configured).expanduser().resolve()
    elif (ROOT / "models" / MODEL_ID.split("/")[1]).is_dir():
        path = ROOT / "models" / MODEL_ID.split("/")[1]
    else:
        # Resolve only the already installed official snapshot; never download silently.
        from huggingface_hub import snapshot_download
        path = Path(snapshot_download(MODEL_ID, local_files_only=True))
    config = json.loads((path / "config.json").read_text())
    if (config.get("tts_model_type"), config.get("tts_model_size")) != ("custom_voice", "0b6"):
        raise ValueError("Expected the official 0.6B CustomVoice model")
    return path


class Engine:
    def __init__(self):
        self.path = model_path()
        config = json.loads((self.path / "config.json").read_text())
        self.speakers = sorted(config["talker_config"]["spk_id"])
        self.languages = sorted(config["talker_config"]["codec_language_id"])
        self.languages = ["auto"] + [x for x in self.languages if "dialect" not in x]
        self.model = None
        self.threads_configured = False
        # Fingerprint weights by metadata, resolving HF symlinks, without reading GBs.
        signature = []
        for p in sorted(self.path.rglob("*")):
            if p.is_file():
                st = p.resolve().stat()
                signature.append((str(p.relative_to(self.path)), st.st_size, st.st_mtime_ns))
        self.identity = hashlib.sha256(json.dumps(signature).encode()).hexdigest()

    def load(self):
        if self.model is not None:
            return
        import torch
        from qwen_tts import Qwen3TTSModel
        from qwen_tts.core.models.modeling_qwen3_tts import Qwen3TTSForConditionalGeneration
        if torch.version.cuda is not None:
            raise RuntimeError("Install the CPU-only torch build from requirements.txt")
        maximum = max(1, min(8, (os.cpu_count() or 2) - 1))
        threads = int(os.getenv("TTS_CPU_THREADS", str(min(4, maximum))))
        if not 1 <= threads <= maximum:
            raise ValueError(f"TTS_CPU_THREADS must be between 1 and {maximum}")
        if not self.threads_configured:
            torch.set_num_threads(threads)
            torch.set_num_interop_threads(1)
            self.threads_configured = True
        attention = "sdpa" if getattr(Qwen3TTSForConditionalGeneration, "_supports_sdpa", False) else "eager"
        model = Qwen3TTSModel.from_pretrained(
            str(self.path), device_map="cpu", dtype=torch.float32,
            attn_implementation=attention, local_files_only=True,
        )
        model.model.eval()
        if any(p.device.type != "cpu" or (p.is_floating_point() and p.dtype != torch.float32)
               for p in model.model.parameters()):
            raise RuntimeError("The loaded model must use CPU and float32")
        self.model = model

    def synthesize(self, text, settings):
        import torch
        self.load()
        # Reset the CPU RNG for each segment, then restore the caller's RNG state.
        # Old checkpoints without a seed retain their original unseeded behavior.
        rng = torch.random.fork_rng(devices=[]) if settings.get("seed") is not None else nullcontext()
        with rng, torch.inference_mode():
            if settings.get("seed") is not None:
                torch.manual_seed(settings["seed"])
            wavs, rate = self.model.generate_custom_voice(
                text=text, speaker=settings["speaker"], language=settings["language"],
                non_streaming_mode=True, **settings["generation"],
            )
        return wavs[0], rate


def settings(speaker, language, temperature=0.9, seed=42):
    return {"speaker": speaker, "language": language, "seed": seed,
            "generation": {"do_sample": True, "temperature": temperature,
                           "top_k": 50, "top_p": 1.0, "repetition_penalty": 1.05,
                           "subtalker_dosample": True, "subtalker_top_k": 50,
                           "subtalker_top_p": 1.0, "subtalker_temperature": 0.9,
                           "max_new_tokens": 2048}}
