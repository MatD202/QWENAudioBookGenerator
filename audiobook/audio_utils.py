"""Bounded-memory WAV assembly and one-pass FFmpeg MP3 encoding."""
import os
from pathlib import Path
import shutil
import subprocess

import numpy as np
import soundfile as sf


def ffmpeg_path():
    if os.getenv("FFMPEG_PATH"):
        return os.environ["FFMPEG_PATH"]
    executable = shutil.which("ffmpeg")
    if executable:
        return executable
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def assemble(paths, output, pause_ms=200):
    if not paths:
        raise ValueError("No completed segments to assemble")
    if not 0 <= pause_ms <= 1000:
        raise ValueError("Pause must be between 0 and 1,000 milliseconds")
    output = Path(output)
    temporary = output.with_suffix(".wav.tmp")
    with sf.SoundFile(paths[0]) as first:
        rate = first.samplerate
        if first.channels != 1:
            raise ValueError("Expected mono segment audio")
    silence = np.zeros(round(rate * pause_ms / 1000), dtype=np.int16)
    try:
        with sf.SoundFile(temporary, "w", samplerate=rate, channels=1, format="RF64", subtype="PCM_16") as target:
            for index, path in enumerate(paths):
                with sf.SoundFile(path) as source:
                    if source.samplerate != rate or source.channels != 1:
                        raise ValueError("All segment sample rates and channel counts must match")
                    if index and silence.size:
                        target.write(silence)
                    for block in source.blocks(blocksize=65536, dtype="int16"):
                        target.write(block)
        os.replace(temporary, output)
    finally:
        temporary.unlink(missing_ok=True)
    return sf.info(output).duration


def encode_mp3(wav, output):
    output = Path(output)
    temporary = output.with_suffix(".mp3.tmp")
    try:
        result = subprocess.run([ffmpeg_path(), "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                                 "-i", str(wav), "-vn", "-codec:a", "libmp3lame", "-b:a", "96k",
                                 "-f", "mp3", str(temporary)], capture_output=True, text=True,
                                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        if result.returncode:
            raise ValueError("FFmpeg MP3 encoding failed: " + result.stderr[-1000:])
        os.replace(temporary, output)
    finally:
        temporary.unlink(missing_ok=True)
