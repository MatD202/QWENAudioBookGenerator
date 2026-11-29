"""Optional real CPU benchmark; never overlaps with the application."""
import argparse
import json
import time
from audiobook.engine import Engine, ROOT
from audiobook.schemas import BookRequest
from audiobook.jobs import Jobs, atomic_json

PASSAGE = """The morning train arrived beside a quiet platform, carrying a handful of travelers toward the coast. Beyond the station, fields shimmered under a pale sky, and narrow roads wound between small villages. Anna opened her notebook and began to describe the changing landscape. She had planned this journey for months, yet the simple rhythm of the wheels surprised her. Each passing mile seemed to loosen another worry. By the time the sea appeared, bright and distant, she felt ready to discover whatever waited in the unfamiliar town ahead of her."""

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--book-words", type=int, default=80000)
    parser.add_argument("--speaker", default="ryan")
    parser.add_argument("--language", default="english")
    args = parser.parse_args()
    engine = Engine()
    jobs = Jobs(ROOT / "data" / "benchmarks", engine)
    try:
        started = time.monotonic()
        engine.load()
        load_seconds = time.monotonic() - started
        job = jobs.create(BookRequest(text=PASSAGE, speaker=args.speaker, language=args.language))
        jobs.launch(job["id"])
        while jobs.active:
            time.sleep(0.5)
        result = jobs.view(job["id"])
        if result["status"] != "completed":
            raise RuntimeError(result["error"])
        seconds = sum(x["generation_seconds"] for x in result["completed"].values())
        report = {"words": len(PASSAGE.split()), "model_load_seconds": load_seconds,
                          "generation_seconds": seconds, "audio_seconds": result["audio_seconds"],
                          "real_time_factor": result["real_time_factor"], "book_words": args.book_words,
                          "estimated_book_hours": seconds * args.book_words / len(PASSAGE.split()) / 3600,
                          "note": "Linear estimate from one passage; actual books vary."}
        atomic_json(ROOT / "data" / "benchmarks" / "latest-report.json", report)
        print(json.dumps(report, indent=2))
    finally:
        jobs.close()
