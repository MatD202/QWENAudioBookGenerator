import threading
import time
import numpy as np


class FakeEngine:
    speakers = ["ryan", "aiden"]
    languages = ["english"]
    identity = "test-model"

    def __init__(self):
        self.calls = 0
        self.entered = threading.Event()
        self.release = threading.Event()
        self.release.set()
        self.fail = None

    def synthesize(self, text, settings):
        self.calls += 1
        self.entered.set()
        assert self.release.wait(10)
        if self.calls == self.fail:
            raise RuntimeError("Test failure")
        return np.full(2400, self.calls / 10, dtype=np.float32), 24000


def wait(jobs):
    deadline = time.monotonic() + 15
    while jobs.active:
        assert time.monotonic() < deadline
        time.sleep(.01)


def book_text():
    return " ".join(" ".join(f"word{i}_{j}" for j in range(14)) + "." for i in range(18))
