"""Modular speech providers. Server STT/TTS are optional; the browser falls back to on-device voices.

STT  : onnx_whisper   — Whisper exported to ONNX, run by onnx-asr (MIT) on onnxruntime (MIT). Pure CPU,
                        no CTranslate2. Default model "whisper-base" (≈290 MB, downloaded on first use).
       faster_whisper — faster-whisper (MIT, CTranslate2). Faster on GPU; its native DLL may be refused by
                        Windows Smart App Control, in which case available() reports False.
       For Tunisian Derja, STT_MODEL may point to a Derja fine-tune in the provider's model format.
TTS  : any OpenAI-compatible /v1/audio/speech server (e.g. Kokoro-FastAPI, Apache-2.0 weights) or a
       Piper HTTP server. Engines run out-of-process so GPL components stay isolated.
"""
from __future__ import annotations

import io
import logging
import tempfile
import threading
from functools import lru_cache

import httpx

from ..config import get_settings

log = logging.getLogger("medverse.voice")


class VoiceUnavailable(RuntimeError):
    pass


class STTProvider:
    name = "none"

    def available(self) -> bool:
        return False

    def transcribe(self, audio: bytes, language: str | None = None) -> dict:
        raise VoiceUnavailable("server speech-to-text is not configured")


_WHISPER_LANG = {"fr": "fr", "en": "en", "ar": "ar", "tn": "ar"}  # Derja is decoded with the Arabic token


class _ImportCheck:
    """Caches whether an optional engine imports; native DLLs can be blocked by OS policy."""

    module = ""

    def __init__(self) -> None:
        self._ok: bool | None = None

    def available(self) -> bool:
        if self._ok is None:
            try:
                __import__(self.module)
                self._ok = True
            except Exception as e:  # noqa: BLE001 - ImportError or OSError from a refused DLL
                log.warning("stt engine %s unavailable: %s", self.module, type(e).__name__)
                self._ok = False
        return self._ok


def decode_wav(audio: bytes):
    """16-bit PCM WAV → mono float32 numpy array at 16 kHz (the browser client sends exactly this)."""
    import wave

    import numpy as np

    try:
        with wave.open(io.BytesIO(audio), "rb") as w:
            if w.getsampwidth() != 2:
                raise VoiceUnavailable("unsupported_audio: 16-bit PCM WAV expected")
            rate, ch, frames = w.getframerate(), w.getnchannels(), w.readframes(w.getnframes())
    except (wave.Error, EOFError) as e:
        raise VoiceUnavailable("unsupported_audio: 16-bit PCM WAV expected") from e
    x = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    if rate != 16000:  # linear resample; adequate for speech recognition input
        n = int(round(len(x) * 16000 / rate))
        x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
    return x


class OnnxWhisperSTT(_ImportCheck, STTProvider):
    name = "onnx_whisper"
    module = "onnx_asr"

    def __init__(self, model: str) -> None:
        super().__init__()
        self.model_name = model
        self._model = None
        self._lock = threading.Lock()

    def _load(self):
        if self._model is None:
            with self._lock:
                if self._model is None:
                    import onnx_asr

                    self._model = onnx_asr.load_model(self.model_name)
        return self._model

    def transcribe(self, audio: bytes, language: str | None = None) -> dict:
        if not self.available():
            raise VoiceUnavailable("onnx-asr is not installed")
        pcm = decode_wav(audio)
        seconds = len(pcm) / 16000
        if seconds < 0.2:
            return {"text": "", "language": language, "provider": self.name, "seconds": round(seconds, 2)}
        lang = _WHISPER_LANG.get(language or "")
        model = self._load()
        with self._lock:  # one inference at a time on CPU
            text = model.recognize(pcm, sample_rate=16000, **({"language": lang} if lang else {}))
        return {"text": str(text).strip(), "language": lang, "provider": self.name, "seconds": round(seconds, 2)}


class FasterWhisperSTT(_ImportCheck, STTProvider):
    name = "faster_whisper"
    module = "faster_whisper"

    def __init__(self, model: str, device: str) -> None:
        super().__init__()
        self.model_name, self.device = model, device
        self._model = None
        self._lock = threading.Lock()

    def _load(self):
        if self._model is None:
            with self._lock:
                if self._model is None:
                    from faster_whisper import WhisperModel

                    device = self.device
                    if device == "auto":
                        try:
                            import ctranslate2

                            device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
                        except Exception:  # noqa: BLE001
                            device = "cpu"
                    compute = "int8_float16" if device == "cuda" else "int8"
                    self._model = WhisperModel(self.model_name, device=device, compute_type=compute)
        return self._model

    def transcribe(self, audio: bytes, language: str | None = None) -> dict:
        if not self.available():
            raise VoiceUnavailable("faster-whisper is not installed")
        model = self._load()
        lang = _WHISPER_LANG.get(language or "")
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            f.write(audio)
            path = f.name
        try:
            segments, info = model.transcribe(path, language=lang, vad_filter=True, beam_size=1)
            text = " ".join(s.text.strip() for s in segments).strip()
        finally:
            import os

            os.unlink(path)
        return {"text": text, "language": info.language, "language_probability": round(info.language_probability, 3), "provider": self.name}


class TTSProvider:
    name = "none"

    def available(self) -> bool:
        return False

    def synthesize(self, text: str, voice: str | None = None, language: str = "fr") -> tuple[bytes, str]:
        raise VoiceUnavailable("server text-to-speech is not configured")


class HttpTTS(TTSProvider):
    """OpenAI-compatible speech endpoint (Kokoro-FastAPI, many Piper wrappers)."""

    def __init__(self, name: str, url: str) -> None:
        self.name, self.url = name, url.rstrip("/")

    def available(self) -> bool:
        if not self.url:
            return False
        try:
            return httpx.get(self.url + "/health", timeout=1.0).status_code < 500
        except httpx.HTTPError:
            return False

    def synthesize(self, text, voice=None, language="fr"):
        try:
            r = httpx.post(self.url + "/v1/audio/speech", json={
                "model": "kokoro" if self.name == "kokoro" else "tts-1",
                "input": text[:1200], "voice": voice or ("ff_siwis" if language == "fr" else "af_heart"),
                "response_format": "mp3",
            }, timeout=30)
            r.raise_for_status()
        except httpx.HTTPError as e:
            raise VoiceUnavailable(str(e)) from e
        return r.content, r.headers.get("content-type", "audio/mpeg")


@lru_cache
def get_stt() -> STTProvider:
    s = get_settings()
    if s.stt_provider == "onnx_whisper":
        return OnnxWhisperSTT(s.stt_model)
    if s.stt_provider == "faster_whisper":
        return FasterWhisperSTT(s.stt_model, s.stt_device)
    return STTProvider()


@lru_cache
def get_tts() -> TTSProvider:
    s = get_settings()
    return HttpTTS(s.tts_provider, s.tts_url) if s.tts_provider in ("kokoro", "piper") else TTSProvider()

