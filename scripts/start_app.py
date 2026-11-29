"""Windows double-click launcher: one server serves both the React UI and API."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
PORT = int(os.getenv("QWEN_APP_PORT", "8000"))
URL = f"http://127.0.0.1:{PORT}"


def is_running():
    try:
        with urllib.request.urlopen(URL + "/openapi.json", timeout=2) as response:
            if json.load(response).get("info", {}).get("title") != "QWEN Audio Books":
                return False
        try:
            with urllib.request.urlopen(URL + "/api/runtime", timeout=2) as response:
                return json.load(response).get("backend") == os.getenv("QWEN_BACKEND", "cpu")
        except urllib.error.HTTPError as exc:
            return exc.code == 404 and os.getenv("QWEN_BACKEND", "cpu") == "cpu"
    except (OSError, ValueError, urllib.error.URLError):
        return False


def check_setup():
    required = ["uvicorn", "fastapi", "dotenv", "torch", "qwen_tts", "spacy",
                "pymupdf", "ebooklib", "bs4", "soundfile", "imageio_ffmpeg"]
    missing = [name for name in required if importlib.util.find_spec(name) is None]
    if missing:
        raise RuntimeError("Missing dependencies: " + ", ".join(missing) +
                           "\nRun .venv\\Scripts\\python.exe -m pip install -r requirements.txt")
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    if os.getenv("QWEN_BACKEND") == "vulkan":
        from audiobook.gpu_engine import VulkanEngine
        VulkanEngine()  # Verify GPU files without starting a second runtime.
    else:
        from audiobook.engine import model_path
        model_path()


def build_frontend():
    frontend = ROOT / "frontend"
    index = frontend / "dist" / "index.html"
    sources = list((frontend / "src").rglob("*")) + [
        frontend / name for name in ("index.html", "package.json", "package-lock.json", "vite.config.ts", "tsconfig.json")]
    if index.exists() and all(p.stat().st_mtime <= index.stat().st_mtime for p in sources if p.is_file()):
        return
    npm = shutil.which("npm.cmd" if sys.platform == "win32" else "npm")
    if not npm or not (frontend / "node_modules").is_dir():
        raise RuntimeError("The frontend needs building. Install Node.js, then run:\n"
                           "  cd frontend\n  npm ci\n  npm run build")
    print("Building the web interface...", flush=True)
    subprocess.run([npm, "run", "build"], cwd=frontend, check=True)


def open_when_ready():
    for _ in range(120):
        if is_running():
            webbrowser.open(URL)
            return
        time.sleep(.5)
    print("The browser did not open automatically. Visit " + URL, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-browser", action="store_true", help="Start without opening a browser")
    parser.add_argument("--check", action="store_true", help="Check setup without starting or opening anything")
    args = parser.parse_args()
    try:
        if args.check:
            check_setup()
            build_frontend()
            print("Setup is ready.")
            return 0
        if is_running():
            print("QWEN Audio Books is already running: " + URL)
            if not args.no_browser:
                webbrowser.open(URL)
            return 0
        check_setup()
        build_frontend()
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", PORT))
            except OSError as exc:
                raise RuntimeError(f"Port {PORT} is already in use by another application. Close it and try again.") from exc
        if not args.no_browser:
            threading.Thread(target=open_when_ready, daemon=True).start()
        print("Starting QWEN Audio Books at " + URL, flush=True)
        print("Keep this window open. Press Ctrl+C to stop safely after the current segment.", flush=True)
        import uvicorn
        uvicorn.run("audiobook.app:app", host="127.0.0.1", port=PORT, workers=1,
                    timeout_graceful_shutdown=None)
        return 0
    except (RuntimeError, OSError, subprocess.CalledProcessError) as exc:
        print("\n" + str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
