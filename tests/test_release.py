"""Guard against accidentally publishing local book data or other audio."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import check_release as release


@pytest.mark.parametrize("path", [
    "data/jobs/book/progress.json", "data-gpu/current.json", "uploads/book.txt",
    "Models/weights.safetensors", "book.PdF", "somewhere/chapter.WaV",
    "docs/audio/another-preview.mp3", ".env.gpu", ".env.local", "runtime/manifest.json",
])
def test_private_files_are_rejected(path):
    assert release.forbidden(path)


def test_only_the_named_demo_and_env_examples_are_allowed():
    assert not release.forbidden(release.DEMO)
    assert not release.forbidden(".env.example")
    assert not release.forbidden(".env.gpu.example")
    assert not release.forbidden("audiobook/jobs.py")


def test_release_check_catches_forced_files_history_and_staged_secrets(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(release, "ROOT", tmp_path)
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path, stderr=subprocess.STDOUT)
    git("init", "-q")
    git("config", "user.name", "Release Test")
    git("config", "user.email", "test@example.invalid")
    demo = tmp_path / release.DEMO
    demo.parent.mkdir(parents=True)
    demo.write_bytes(b"short sample fixture")
    (demo.parent / "voice-preview.json").write_text(json.dumps({
        "duration_seconds": 16, "sha256": hashlib.sha256(demo.read_bytes()).hexdigest(),
    }))
    (tmp_path / ".gitignore").write_text("*.wav\n")
    git("add", ".")
    git("commit", "-qm", "Initial test files")
    assert release.check() == 0
    private = tmp_path / "chapter.wav"
    private.write_bytes(b"not real audio")
    assert release.check() == 0  # Ignored local files do not become upload candidates.
    git("add", "-f", "chapter.wav")
    assert release.check() == 1
    assert "Private/generated upload candidate: chapter.wav" in capsys.readouterr().err
    git("commit", "-qm", "Accidental audio")
    git("rm", "chapter.wav")
    git("commit", "-qm", "Remove audio")
    assert release.check() == 1  # Deleting it later does not remove it from history.
    assert "Private/generated file in Git history: chapter.wav" in capsys.readouterr().err
    source = tmp_path / "config.py"
    source.write_text("token = '" + "ghp_" + "a" * 30 + "'\n")
    git("add", "config.py")
    source.write_text("token = None\n")
    assert release.check() == 1
    assert "Possible embedded credential: config.py" in capsys.readouterr().err


def test_demo_provenance_is_checked():
    assert release.demo_errors(b"substituted audio", json.dumps({
        "duration_seconds": 16, "sha256": "incorrect",
    }))
    assert release.demo_errors(b"audio", "not json")
    assert release.demo_errors(b"audio", json.dumps({"duration_seconds": 3600}))
