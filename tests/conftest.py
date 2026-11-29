import pytest
import audiobook.jobs as module


@pytest.fixture(autouse=True)
def isolate_inference_lock(tmp_path, monkeypatch):
    # Fake-engine tests must not compete with a real running application.
    monkeypatch.setattr(module, "INFERENCE_LOCK_PATH", tmp_path / "inference.lock")
