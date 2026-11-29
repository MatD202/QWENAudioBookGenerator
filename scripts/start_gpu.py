"""Start the separate Vulkan version with the shared audiobook interface."""
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv

load_dotenv(ROOT / ".env.gpu")
os.environ["QWEN_BACKEND"] = "vulkan"
os.environ.setdefault("QWEN_APP_PORT", "8001")
# Intentionally ignore the CPU .env data directory; it is a separate application.
os.environ["TTS_DATA_DIR"] = os.getenv("QWEN_GPU_DATA_DIR", str(ROOT / "data-gpu"))

from start_app import main

if __name__ == "__main__":
    raise SystemExit(main())
