import pytest
from filelock import Timeout
from audiobook.jobs import Jobs, Busy
from audiobook.schemas import BookRequest, AssemblyRequest
from helpers import FakeEngine, wait, book_text
from audiobook.jobs import atomic_json
import soundfile as sf
import numpy as np


def create(jobs):
    return jobs.create(BookRequest(text=book_text(), speaker="ryan", language="english"))["id"]


def test_pause_restart_resume_regenerate_and_rebuild(tmp_path):
    engine = FakeEngine()
    jobs = Jobs(tmp_path, engine)
    ident = create(jobs)
    try:
        engine.release.clear()
        jobs.launch(ident)
        assert engine.entered.wait(10)
        with pytest.raises(Busy):
            jobs.start_preview("ryan", "english")
        jobs.interrupt(ident)
        engine.release.set()
        wait(jobs)
        assert jobs.view(ident)["status"] == "paused"
        assert jobs.view(ident)["completed_segments"] == 1
    finally:
        jobs.close()
    jobs = Jobs(tmp_path, engine)
    try:
        jobs.launch(ident)
        wait(jobs)
        assert engine.calls == jobs.view(ident)["total_segments"]
        assert jobs.view(ident)["status"] == "completed"
        calls = engine.calls
        jobs.launch(ident, "regenerate", 1)
        wait(jobs)
        assert engine.calls == calls + 1
        assert jobs.view(ident)["assembly"] is None
        jobs.launch(ident, "assemble", assembly=AssemblyRequest(output_format="mp3", pause_ms=0))
        wait(jobs)
        assert engine.calls == calls + 1
        assert jobs.view(ident)["assembly"]["format"] == "mp3"
        assert jobs.segment_path(jobs.read(ident), 0).name == "000001.wav"
    finally:
        jobs.close()


def test_failure_retry_receipt_recovery_and_changed_text(tmp_path):
    engine = FakeEngine(); engine.fail = 2
    jobs = Jobs(tmp_path, engine)
    try:
        ident = create(jobs)
        jobs.launch(ident); wait(jobs)
        assert jobs.view(ident)["status"] == "failed"
        assert jobs.view(ident)["completed_segments"] == 1
        engine.fail = None
        # Simulate termination after a WAV receipt but before progress checkpoint.
        book = jobs.read(ident); book["completed"] = {}; jobs.save(book)
        jobs.launch(ident); wait(jobs)
        assert engine.calls == jobs.view(ident)["total_segments"] + 1
        old = jobs.read(ident)
        jobs.segment_path(old, 0).write_bytes(b"broken")
        jobs.launch(ident); wait(jobs)
        assert engine.calls == jobs.view(ident)["total_segments"] + 2
        new = jobs.create(BookRequest(text=old["text"] + " A new sentence.", speaker="ryan", language="english"))
        assert new["signature"] != old["signature"]
        assert new["completed_segments"] == 0
        assert jobs.segment_path(old, 1).exists()
    finally:
        jobs.close()


def test_cancel_and_partial_assembly(tmp_path):
    engine = FakeEngine(); jobs = Jobs(tmp_path, engine)
    try:
        ident = create(jobs); engine.release.clear()
        jobs.launch(ident); assert engine.entered.wait(10)
        jobs.interrupt(ident, True); engine.release.set(); wait(jobs)
        assert jobs.view(ident)["status"] == "cancelled"
        jobs.launch(ident, "assemble"); wait(jobs)
        assert jobs.view(ident)["assembly"]["segment_count"] == 1
        assert engine.calls == 1
    finally:
        engine.release.set(); jobs.close()


def test_process_exclusion_and_interrupted_checkpoint(tmp_path):
    engine = FakeEngine(); jobs = Jobs(tmp_path, engine)
    ident = create(jobs)
    with pytest.raises(Timeout):
        Jobs(tmp_path / "other", engine)
    book = jobs.read(ident); book["status"] = "running"; jobs.save(book); jobs.close()
    jobs = Jobs(tmp_path, engine)
    try:
        assert jobs.current()["status"] == "interrupted"
    finally:
        jobs.close()


def test_legacy_audio_is_preserved_and_resumed(tmp_path):
    ident = "a" * 32
    signature = "b" * 64
    folder = tmp_path / ident / signature
    folder.mkdir(parents=True)
    path = folder / "000000.wav"
    sf.write(path, np.zeros(2400), 24000)
    receipt = {"signature":signature,"text":"An existing segment.","frames":2400,"rate":24000,
               "bytes":path.stat().st_size,"generation_seconds":1}
    atomic_json(path.with_suffix(".json"),receipt)
    atomic_json(tmp_path / ident / "progress.json", {"id":ident,"title":"Existing book","text":"An existing segment.",
        "segments":["An existing segment."],"signature":signature,"model_identity":"test-model",
        "settings":{"speaker":"ryan","language":"english"},"status":"cancelled","completed":{"0":receipt},
        "elapsed_seconds":1,"current_segment":1,"error":None})
    engine = FakeEngine(); jobs = Jobs(tmp_path, engine)
    try:
        assert jobs.current()["id"] == ident
        jobs.launch(ident); wait(jobs)
        assert jobs.view(ident)["status"] == "completed"
        assert engine.calls == 0
        assert path.exists()
    finally:
        jobs.close()
