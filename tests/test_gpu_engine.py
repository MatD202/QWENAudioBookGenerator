import io
import json
from types import SimpleNamespace
import numpy as np
import pytest
import soundfile as sf
import audiobook.gpu_engine as module
from audiobook.engine import settings


@pytest.fixture
def engine(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "ROOT", tmp_path)
    for name in ("runtime/koboldcpp/koboldcpp-nocuda.exe", "models/gpu/qwen3-tts-customvoice-0.6b-f16.gguf",
                 "models/gpu/qwen3-tts-tokenizer-f16.gguf"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"test fixture")
    return module.VulkanEngine()


def test_gpu_speech_protocol_and_language_mapping(engine, monkeypatch):
    monkeypatch.setattr(engine, "load", lambda: None)
    output = io.BytesIO()
    sf.write(output, np.zeros(2400), 24000, format="WAV")
    observed = {}
    def response(request, timeout):
        observed.update(json.loads(request.data))
        return io.BytesIO(output.getvalue())
    monkeypatch.setattr(module.urllib.request, "urlopen", response)
    wave, rate = engine.synthesize("[Chapter one] A new story.", settings("ryan", "german"))
    assert rate == 24000 and len(wave) == 2400
    assert observed["voice"] == "ryan" and observed["language"] == "de"
    assert observed["input"] == "(Chapter one) A new story."
    assert observed["instructions"] == ""
    assert observed["seed"] == 42
    assert observed["response_format"] == "wav"


def test_legacy_gpu_checkpoint_does_not_silently_change_settings(engine, monkeypatch):
    monkeypatch.setattr(engine, "load", lambda: None)
    output = io.BytesIO()
    sf.write(output, np.zeros(2400), 24000, format="WAV")
    observed = {}
    def response(request, timeout):
        observed.update(json.loads(request.data))
        return io.BytesIO(output.getvalue())
    monkeypatch.setattr(module.urllib.request, "urlopen", response)
    legacy = settings("ryan", "english")
    legacy.pop("seed")
    engine.synthesize("[Heading] A story.", legacy)
    assert observed["seed"] == -1
    assert observed["instructions"] == " "
    assert observed["input"] == "[Heading] A story."


@pytest.mark.parametrize("gpu_confirmed", [True, False])
def test_runtime_requires_gpu_confirmation_and_closes_owned_process(engine, monkeypatch, gpu_confirmed):
    calls = []
    # This is a mocked process test; an actual running app may own port 5002.
    class Probe:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def bind(self, address): pass
    monkeypatch.setattr(module, "socket", SimpleNamespace(socket=Probe))
    process = SimpleNamespace(pid=123456, poll=lambda:None, wait=lambda timeout=None:0,
                              terminate=lambda:calls.append("terminate"), kill=lambda:calls.append("kill"))
    def popen(command, **kwargs):
        calls.append(command)
        if gpu_confirmed:
            kwargs["stdout"].write("ggml_vulkan: 0 = AMD Radeon RX 5600 XT (AMD proprietary driver)\nInitializing dynamic library: koboldcpp_vulkan.dll\n")
            kwargs["stdout"].flush()
        return process
    monkeypatch.setattr(module.subprocess, "Popen", popen)
    monkeypatch.setattr(module, "ProcessJob", lambda process:SimpleNamespace(close=lambda:None))
    monkeypatch.setattr(module.subprocess, "run", lambda command, **kwargs:calls.append(command))
    monkeypatch.setattr(module.urllib.request, "urlopen", lambda *args, **kwargs:io.BytesIO(b'{"tts":true}'))
    if gpu_confirmed:
        engine.load()
        assert engine.device_name == "AMD Radeon RX 5600 XT"
        engine.close()
    else:
        with pytest.raises(RuntimeError, match="refusing a CPU fallback"):
            engine.load()
    assert "--ttsgpu" in calls[0] and "--usevulkan" in calls[0]
    assert "--host" in calls[0] and "127.0.0.1" in calls[0]
    assert engine.process is None
