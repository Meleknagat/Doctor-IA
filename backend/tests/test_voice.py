"""Voice endpoints: consent gate, audio decoding, and (when the local model is present) real transcription."""
import io
import os
import wave
from pathlib import Path

import numpy as np
import pytest

FIXTURE = Path(__file__).parent / "fixtures" / "fr_headache.wav"


def _wav(seconds=0.5, rate=48000, channels=2) -> bytes:
    t = np.linspace(0, seconds, int(seconds * rate), endpoint=False)
    x = (np.sin(2 * np.pi * 220 * t) * 8000).astype("<i2")
    if channels == 2:
        x = np.repeat(x[:, None], 2, axis=1)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(channels), w.setsampwidth(2), w.setframerate(rate)
        w.writeframes(x.tobytes())
    return buf.getvalue()


def test_decode_wav_resamples_to_16k_mono():
    from app.voice.providers import decode_wav

    pcm = decode_wav(_wav(0.5, 48000, 2))
    assert pcm.dtype == np.float32 and pcm.ndim == 1
    assert abs(len(pcm) - 8000) <= 1
    assert float(np.abs(pcm).max()) < 1.0


def test_decode_wav_rejects_non_wav():
    from app.voice.providers import VoiceUnavailable, decode_wav

    with pytest.raises(VoiceUnavailable):
        decode_wav(b"\x1aE\xdf\xa3 not a wav")


def test_transcribe_requires_voice_consent(new_user):
    c, _ = new_user()
    r = c.post("/api/voice/transcribe", files={"file": ("a.wav", _wav(), "audio/wav")}, data={"language": "fr"})
    assert r.status_code == 403 and r.json()["detail"] == "voice_consent_required"


def _model_cached() -> bool:
    hub = Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface")) / "hub"
    return any(hub.glob("models--*whisper-base-onnx*"))


@pytest.mark.skipif(not FIXTURE.exists() or not _model_cached(), reason="whisper-base ONNX weights not downloaded")
def test_onnx_whisper_transcribes_french_fixture():
    from app.voice.providers import OnnxWhisperSTT

    stt = OnnxWhisperSTT("whisper-base")
    if not stt.available():
        pytest.skip("onnx-asr not installed")
    out = stt.transcribe(FIXTURE.read_bytes(), "fr")
    text = out["text"].lower()
    assert "mal" in text and "tête" in text and "trois jours" in text, out
    assert out["provider"] == "onnx_whisper" and out["language"] == "fr"
