"""Local Vulkan Qwen inference via a pinned, owned KoboldCpp process."""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import time
import urllib.error
import urllib.request

import soundfile as sf

from .engine import ROOT
from .windows_process import ProcessJob

VERSION = "v1.125.1"
LANGUAGES = {"auto": "auto", "chinese": "zh", "english": "en", "french": "fr", "german": "de",
             "italian": "it", "japanese": "ja", "korean": "ko", "portuguese": "pt", "russian": "ru", "spanish": "es"}


class VulkanEngine:
    def __init__(self):
        self.speakers = sorted(["aiden", "serena", "ono_anna", "ryan", "sohee", "eric", "dylan", "vivian", "uncle_fu"])
        self.languages = list(LANGUAGES)
        self.executable = ROOT / "runtime/koboldcpp/koboldcpp-nocuda.exe"
        self.model_path = ROOT / "models/gpu/qwen3-tts-customvoice-0.6b-f16.gguf"
        self.tokenizer_path = ROOT / "models/gpu/qwen3-tts-tokenizer-f16.gguf"
        for path in (self.executable, self.model_path, self.tokenizer_path):
            if not path.is_file():
                raise ValueError("GPU setup is missing. Run Setup QWEN GPU.bat first: " + path.name)
        signature = [(p.name, p.stat().st_size, p.stat().st_mtime_ns)
                     for p in (self.executable, self.model_path, self.tokenizer_path)]
        self.identity = hashlib.sha256(json.dumps(["vulkan", VERSION, signature]).encode()).hexdigest()
        self.port = int(os.getenv("QWEN_VULKAN_PORT", "5002"))
        if not 1024 <= self.port <= 65535:
            raise ValueError("QWEN_VULKAN_PORT must be between 1024 and 65535")
        self.url = f"http://127.0.0.1:{self.port}"
        self.process = None
        self.process_job = None
        self.log = None
        self.log_path = ROOT / "data-gpu/runtime.log"
        self.device_name = "Vulkan GPU (starting)"

    def load(self):
        if self.process and self.process.poll() is None:
            return
        # Do not attach to an unrelated service or silently fall back to CPU.
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", self.port))
            except OSError as exc:
                raise RuntimeError(f"Vulkan service port {self.port} is already in use") from exc
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.log = self.log_path.open("w", encoding="utf-8")
        device = str(int(os.getenv("QWEN_VULKAN_DEVICE", "0")))
        maximum = max(1, min(8, (os.cpu_count() or 2) - 1))
        threads = str(max(1, min(int(os.getenv("TTS_CPU_THREADS", "4")), maximum)))
        self.process = subprocess.Popen([
            str(self.executable), "--usevulkan", device, "--ttsgpu", "--skiplauncher",
            "--host", "127.0.0.1", "--port", str(self.port),
            "--ttsmodel", str(self.model_path), "--ttswavtokenizer", str(self.tokenizer_path),
            "--threads", threads, "--ttsthreads", threads, "--noflashattention",
        ], cwd=ROOT, stdout=self.log, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        try:
            # The OS also cleans up the runtime if the console/Python process is killed.
            self.process_job = ProcessJob(self.process)
            deadline = time.monotonic() + 120
            while time.monotonic() < deadline:
                if self.process.poll() is not None:
                    raise RuntimeError("Vulkan runtime stopped during startup. See data-gpu/runtime.log")
                try:
                    with urllib.request.urlopen(self.url + "/api/extra/version", timeout=1) as response:
                        info = json.load(response)
                    if info.get("tts"):
                        text = self.log_path.read_text(encoding="utf-8", errors="replace")
                        match = re.search(r"ggml_vulkan: " + re.escape(device) + r" = (.*?) \(", text)
                        if not match or "koboldcpp_vulkan.dll" not in text:
                            raise RuntimeError("GPU selection was not confirmed in the runtime log; refusing a CPU fallback")
                        self.device_name = match.group(1)
                        return
                except (urllib.error.URLError, TimeoutError, OSError):
                    pass
                time.sleep(.25)
            raise RuntimeError("Vulkan model startup timed out. See data-gpu/runtime.log")
        except BaseException:
            self.close()
            raise

    def synthesize(self, text, settings):
        self.load()
        if settings["speaker"] not in self.speakers or settings["language"] not in LANGUAGES:
            raise ValueError("Unsupported GPU narrator or language")
        seeded = settings.get("seed") is not None
        # A whitespace instruction is NOT empty to the native model. New seeded
        # books use no instruction conditioning, matching official 0.6B behavior.
        # Parentheses keep a leading [heading] from becoming a runtime directive;
        # all heading words are retained. The stored book text is untouched.
        prompt = re.sub(r"^\[([^\]]+)\](?=\s*\S)", r"(\1)", text, count=1) if seeded else text
        payload = {"input": prompt, "voice": settings["speaker"], "language": LANGUAGES[settings["language"]],
                   "response_format": "wav", "instructions": "" if seeded else " ",
                   "seed": settings["seed"] if seeded else -1}
        request = urllib.request.Request(self.url + "/v1/audio/speech", data=json.dumps(payload).encode(),
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=1800) as response:
                wav = response.read()
            return sf.read(io.BytesIO(wav), dtype="float32")
        except (OSError, ValueError, RuntimeError) as exc:
            raise RuntimeError("Vulkan TTS failed. See data-gpu/runtime.log: " + str(exc)) from exc

    def close(self):
        if self.process is not None:
            if self.process.poll() is None:
                if os.name == "nt":
                    # PyInstaller's one-file executable owns a child process.
                    # Stop only this application's process tree after its worker exits.
                    subprocess.run(["taskkill", "/PID", str(self.process.pid), "/T", "/F"],
                                   capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
                else:
                    self.process.terminate()
                try:
                    self.process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()
            self.process = None
        if self.process_job is not None:
            self.process_job.close()
            self.process_job = None
        if self.log is not None:
            self.log.close()
            self.log = None
