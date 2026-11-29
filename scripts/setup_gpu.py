"""Install a pinned Vulkan runtime and convert the installed official model locally."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
VERSION = "v1.125.1"
sys.path.insert(0, str(ROOT))
FILES = [
    (ROOT / "runtime/koboldcpp/koboldcpp-nocuda.exe",
     f"https://github.com/LostRuins/koboldcpp/releases/download/{VERSION}/koboldcpp-nocuda.exe",
     "eb2bf8f8ef81745592c8a3d6032676871ffe708e17c6cd3e6698484b8605c5f4"),
    (ROOT / "runtime/koboldcpp/q3tts_convert_tts_to_gguf.py",
     f"https://raw.githubusercontent.com/LostRuins/koboldcpp/{VERSION}/otherarch/qwen3tts/q3tts_convert_tts_to_gguf.py",
     "1da0d5268988d1db02ffb7ed502bfd9d90f222cec22f83ff5f97ad9f444eb934"),
    (ROOT / "runtime/koboldcpp/q3tts_convert_tokenizer_to_gguf.py",
     f"https://raw.githubusercontent.com/LostRuins/koboldcpp/{VERSION}/otherarch/qwen3tts/q3tts_convert_tokenizer_to_gguf.py",
     "b68bf718ff5c334c25cc2c75133fae7f239689ff1da174d6bbbe465ec64c0948"),
]


def checksum(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(8 * 1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def download(item):
    path, url, expected = item
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and checksum(path) == expected:
        print("Already verified:", path.name, flush=True)
        return
    temporary = path.with_suffix(path.suffix + ".part")
    print("Downloading:", path.name, flush=True)
    with urllib.request.urlopen(url, timeout=120) as source, temporary.open("wb") as target:
        total = 0
        milestone = 0
        while block := source.read(64 * 1024):
            target.write(block)
            total += len(block)
            if total // (200 * 1024 * 1024) > milestone:
                milestone = total // (200 * 1024 * 1024)
                print(path.name, round(total / 1024 / 1024), "MiB", flush=True)
    if checksum(temporary) != expected:
        temporary.unlink(missing_ok=True)
        raise RuntimeError("Checksum mismatch for " + path.name)
    temporary.replace(path)
    print("Verified:", path.name, flush=True)


def main():
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    from audiobook.engine import model_path
    from audiobook.jobs import atomic_json
    source = model_path()
    print("Installing the 93 MB Vulkan runtime; converting local model weights.", flush=True)
    for item in FILES:
        download(item)
    directory = ROOT / "models/gpu"
    directory.mkdir(parents=True, exist_ok=True)
    manifest = directory / "conversion.json"
    if manifest.exists():
        existing = json.loads(manifest.read_text())
        if existing.get("source") == str(source) and all(
            (directory / name).exists() and checksum(directory / name) == value
            for name, value in existing["sha256"].items()
        ):
            print("Verified existing converted CustomVoice model and tokenizer.")
            return
    env = dict(os.environ, OMP_NUM_THREADS="4", MKL_NUM_THREADS="4")
    outputs = [
        ("q3tts_convert_tts_to_gguf.py", source, "qwen3-tts-customvoice-0.6b-f16.gguf"),
        ("q3tts_convert_tokenizer_to_gguf.py", source / "speech_tokenizer", "qwen3-tts-tokenizer-f16.gguf"),
    ]
    for converter, input_path, name in outputs:
        final = directory / name
        temporary = final.with_suffix(".gguf.part")
        subprocess.run([sys.executable, str(ROOT / "runtime/koboldcpp" / converter),
                        "--input", str(input_path), "--output", str(temporary), "--type", "f16"],
                       env=env, check=True)
        temporary.replace(final)
    atomic_json(manifest, {"model": "Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice", "source": str(source),
                          "runtime": VERSION, "precision": "FP16 GGUF", "sha256": {
                              name: checksum(directory / name) for _, _, name in outputs}})
    print("GPU setup completed. Original CPU weights are unchanged.", flush=True)


if __name__ == "__main__":
    main()
