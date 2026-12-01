from __future__ import annotations

import io
import math
import struct
import wave
from typing import Any


def build_elevator_pitch(results: dict[str, Any]) -> str:
    """Build a crisp 30-second investor elevator pitch from War Room results."""
    product = results.get("product", {})
    financials = results.get("financials", {})
    market = results.get("market", {})
    critic = results.get("critic", {})

    brand = str(product.get("brand_name", "Our startup"))
    idea = str(results.get("idea", "an India-first solution")).strip().rstrip(".")
    audience = str(market.get("target_audience", "Indian customers")).split(";")[0]
    tam = float(financials.get("tam_inr_crore", 0))
    margin = float(financials.get("gross_margin_percent", 0))
    accuracy = int(critic.get("idea_accuracy_score", critic.get("readiness_score", 0)))

    return (
        f"Namaste Investors. Meet {brand}, {idea}. "
        f"We serve {audience} in a {tam:.1f} crore rupee Indian market. "
        f"Our model delivers a {margin:.1f} percent gross margin with an overall idea accuracy of {accuracy} percent. "
        f"Join us to scale {brand} across Bharat."
    )


def _offline_fallback_wav(duration_seconds: float = 1.8) -> bytes:
    """Generate a clean offline WAV audio cue when gTTS is unavailable."""
    sample_rate = 22050
    num_samples = int(sample_rate * duration_seconds)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        frames = bytearray()
        for i in range(num_samples):
            t = i / sample_rate
            freq = 523.25 if t < 0.6 else (659.25 if t < 1.2 else 783.99)
            envelope = min(1.0, (i % int(sample_rate * 0.6)) / 800.0) * 0.25
            sample = int(32767 * envelope * math.sin(2 * math.pi * freq * t))
            frames.extend(struct.pack("<h", sample))
        wav_file.writeframes(bytes(frames))
    return buffer.getvalue()


def synthesize_pitch_audio(pitch_text: str) -> tuple[bytes, str, str]:
    """Return (audio_bytes, mime_format, status_note) using gTTS with offline WAV fallback."""
    try:
        from gtts import gTTS

        mp3_buffer = io.BytesIO()
        tts = gTTS(text=pitch_text, lang="en", tld="co.in", slow=False)
        tts.write_to_fp(mp3_buffer)
        data = mp3_buffer.getvalue()
        if data:
            return data, "audio/mp3", "Generated with gTTS (Indian English voice)."
    except Exception:
        pass

    return (
        _offline_fallback_wav(),
        "audio/wav",
        "Offline mode active — playing synthesized audio cue alongside the 30-second pitch script.",
    )


def transcribe_voice_idea(wav_bytes: bytes) -> tuple[str, str]:
    """Extract spoken idea text from recorded WAV bytes if SpeechRecognition is available."""
    if not wav_bytes:
        return "", "No audio recorded yet."

    duration_sec = 0.0
    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
            frames = wf.getnframes()
            rate = wf.getframerate() or 16000
            duration_sec = round(frames / float(rate), 1)
    except Exception:
        pass

    try:
        import speech_recognition as sr  # type: ignore[import-not-found]

        recognizer = sr.Recognizer()
        with sr.AudioFile(io.BytesIO(wav_bytes)) as source:
            audio_data = recognizer.record(source)
        text = recognizer.recognize_google(audio_data, language="en-IN")
        if text:
            return text.strip(), f"Transcribed {duration_sec:.1f}s voice clip."
    except Exception:
        pass

    return (
        "",
        f"Captured {duration_sec:.1f}s voice recording (offline mode — type or edit your idea below to launch).",
    )


def synthesize_launch_briefing(brand_name: str, idea: str) -> tuple[bytes, str]:
    """Generate a short spoken launch confirmation audio clip with offline WAV fallback."""
    script = f"Autonomous AI War Room activated for {brand_name}. Analyzing {idea}."
    audio_bytes, mime, _note = synthesize_pitch_audio(script)
    return audio_bytes, mime
