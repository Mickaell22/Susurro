"""Transcripcion local con faster-whisper: frase de audio -> texto."""

from faster_whisper import WhisperModel


def load_model(name: str) -> WhisperModel:
    # int8 en CPU: lo mas rapido razonable sin GPU
    return WhisperModel(name, device="cpu", compute_type="int8")


def transcribe(model: WhisperModel, audio, language: str) -> str:
    segments, _ = model.transcribe(
        audio, language=language or None, vad_filter=True
    )
    return " ".join(s.text.strip() for s in segments).strip()
