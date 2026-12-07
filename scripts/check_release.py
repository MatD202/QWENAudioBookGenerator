"""Check Git's upload candidates and history for private/generated artifacts."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
DEMO = "docs/audio/voice-preview.mp3"
PRIVATE_DIRS = {"data", "data-gpu", "models", "runtime", "tmp", ".venv", "node_modules", "uploads", "chunks", ".aws"}
PRIVATE_EXTENSIONS = {".pdf", ".epub", ".mobi", ".azw", ".azw3", ".wav", ".mp3", ".flac", ".ogg", ".opus",
                      ".m4a", ".m4b", ".aac", ".mp4", ".webm", ".gguf", ".safetensors", ".pt", ".pth",
                      ".onnx", ".bin", ".exe", ".dll"}


def forbidden(path):
    if path == DEMO:
        return False
    name = PurePosixPath(path)
    return (any(part.lower() in PRIVATE_DIRS for part in name.parts) or
            name.suffix.lower() in PRIVATE_EXTENSIONS or
            (name.name.startswith(".env") and name.name not in {".env.example", ".env.gpu.example"}))


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def demo_errors(audio, metadata_bytes):
    try:
        metadata = json.loads(metadata_bytes)
        if not 1 <= metadata["duration_seconds"] <= 45 or len(audio) > 1024 * 1024:
            return ["Voice demo exceeds the short-sample limit"]
        if hashlib.sha256(audio).hexdigest() != metadata["sha256"]:
            return ["Voice demo does not match its provenance checksum"]
    except (ValueError, KeyError, TypeError):
        return ["Voice demo metadata is missing or invalid"]
    return []


def check():
    cached = set(git("ls-files", "--cached", "-z").decode().split("\0")) - {""}
    candidates = cached | (set(git("ls-files", "--others", "--exclude-standard", "-z").decode().split("\0")) - {""})
    failures = [f"Private/generated upload candidate: {p}" for p in sorted(candidates) if forbidden(p)]
    objects = git("rev-list", "--objects", "--all").decode().splitlines()
    historical = {line.partition(" ")[2] for line in objects if " " in line}
    failures += [f"Private/generated file in Git history: {p}" for p in sorted(historical) if p and forbidden(p)]
    # Report filenames, never credential values. This is a basic check, not a full secret scanner.
    pattern = re.compile(rb"(?:sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)")
    for path in sorted(candidates):
        file = ROOT / path
        # Inspect staged bytes too: a clean working copy can differ from the index.
        versions = []
        if file.is_file():
            if file.stat().st_size > 5 * 1024 * 1024:
                failures.append("Unexpected large repository file: " + path)
            else:
                versions.append(file.read_bytes())
        if path in cached:
            if int(git("cat-file", "-s", ":" + path)) > 5 * 1024 * 1024:
                failures.append("Unexpected large staged file: " + path)
            else:
                versions.append(git("show", ":" + path))
        if path != DEMO and file.suffix.lower() not in {".jpg", ".jpeg", ".png", ".gif", ".ico"}:
            if any(pattern.search(data) for data in versions):
                failures.append("Possible embedded credential: " + path)
    demo = ROOT / DEMO
    metadata_path = "docs/audio/voice-preview.json"
    try:
        failures += demo_errors(demo.read_bytes(), (ROOT / metadata_path).read_bytes())
    except OSError:
        failures.append("Public voice demo or metadata is missing")
    if DEMO in cached:
        if metadata_path not in cached:
            failures.append("Voice demo metadata must be staged alongside the audio")
        else:
            failures += ["Staged " + error for error in demo_errors(git("show", ":" + DEMO),
                                                                  git("show", ":" + metadata_path))]
    if failures:
        print("\n".join(failures), file=sys.stderr)
        return 1
    print(f"Checked {len(candidates)} upload candidates and {len(historical)} historical paths.")
    print("No books, audiobook audio, model files or private data directories found.")
    print("The only allowed audio is docs/audio/voice-preview.mp3 (checksum verified).")
    return 0


if __name__ == "__main__":
    raise SystemExit(check())
