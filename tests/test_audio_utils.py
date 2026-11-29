import numpy as np
import pytest
import soundfile as sf
from audiobook.audio_utils import assemble, encode_mp3


def test_incremental_audio_order_silence_and_mp3(tmp_path):
    one, two, output = [tmp_path / p for p in ("one.wav", "two.wav", "book.wav")]
    sf.write(one, np.full(2400, .25), 24000)
    sf.write(two, np.full(2400, .5), 24000)
    assert assemble([one, two], output, 200) == pytest.approx(.4)
    wav, rate = sf.read(output)
    assert rate == 24000
    assert len(wav) == 9600
    assert np.allclose(wav[:2400], .25, atol=.0001)
    assert np.count_nonzero(wav[2400:7200]) == 0
    assert np.allclose(wav[7200:], .5, atol=.0001)
    mp3 = tmp_path / "book.mp3"
    encode_mp3(output, mp3)
    assert mp3.stat().st_size > 500
    assert sf.info(mp3).duration == pytest.approx(.4, abs=.1)


def test_mismatched_formats_and_no_partial_output(tmp_path):
    one, two, output = [tmp_path / p for p in ("one.wav", "two.wav", "book.wav")]
    sf.write(one, np.zeros(100), 24000)
    sf.write(two, np.zeros(100), 16000)
    with pytest.raises(ValueError, match="sample rates"):
        assemble([one, two], output)
    assert not output.exists()
