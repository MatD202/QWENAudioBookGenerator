from copy import deepcopy
from types import SimpleNamespace
import numpy as np
import pytest
import torch
from pydantic import ValidationError

from audiobook.engine import Engine, settings
from audiobook.jobs import Jobs
from audiobook.schemas import BookRequest, PreviewRequest
from helpers import FakeEngine, book_text, wait


def test_cpu_seed_resets_each_call_and_restores_rng():
    engine = Engine.__new__(Engine)
    engine.load = lambda: None
    observed = []
    def generate(**kwargs):
        observed.append(torch.is_inference_mode_enabled())
        return [torch.rand(20).numpy()], 24000
    engine.model = SimpleNamespace(generate_custom_voice=generate)
    before = torch.random.get_rng_state().clone()
    first, _ = engine.synthesize("A story.", settings("ryan", "english", seed=42))
    second, _ = engine.synthesize("A story.", settings("ryan", "english", seed=42))
    other, _ = engine.synthesize("A story.", settings("ryan", "english", seed=43))
    assert np.array_equal(first, second)
    assert not np.array_equal(first, other)
    assert torch.equal(before, torch.random.get_rng_state())
    assert all(observed)
    legacy = settings("ryan", "english")
    legacy.pop("seed")
    try:
        engine.synthesize("An old checkpoint.", legacy)
        assert not torch.equal(before, torch.random.get_rng_state())
    finally:
        torch.random.set_rng_state(before)


def test_saved_seed_reused_for_preview_segments_resume_and_regeneration(tmp_path):
    class ObservedEngine(FakeEngine):
        def __init__(self):
            super().__init__()
            self.settings_seen = []
        def synthesize(self, text, settings):
            self.settings_seen.append(deepcopy(settings))
            return super().synthesize(text, settings)
    engine = ObservedEngine()
    jobs = Jobs(tmp_path, engine)
    try:
        jobs.start_preview("ryan", "english", 123)
        wait(jobs)
        request = BookRequest(text=book_text(), speaker="ryan", language="english", seed=123)
        job = jobs.create(request)
        jobs.launch(job["id"]); wait(jobs)
        jobs.launch(job["id"], "regenerate", 0); wait(jobs)
        assert all(s["seed"] == 123 for s in engine.settings_seen)
        assert jobs.read(job["id"])["settings"]["seed"] == 123
        calls = engine.calls
        jobs.launch(job["id"]); wait(jobs)
        assert engine.calls == calls
        changed = jobs.create(request.model_copy(update={"seed":124}))
        assert changed["signature"] != job["signature"]
        assert changed["completed_segments"] == 0
        assert jobs.segment_path(job, 0).exists()
    finally:
        jobs.close()


@pytest.mark.parametrize("seed", [0,-1,2_147_483_648])
def test_random_or_overflow_seeds_are_rejected(seed):
    with pytest.raises(ValidationError):
        PreviewRequest(speaker="ryan", language="english", seed=seed)
