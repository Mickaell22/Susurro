"""Captura del audio del sistema (monitor source de PipeWire/PulseAudio)
via parec y VAD por energia: entrega frases completas, no ruido continuo."""

import subprocess

import numpy as np

SAMPLE_RATE = 16000  # lo que espera faster-whisper

# ponytail: VAD por umbral de energia RMS. Alcanza porque el monitor source
# trae el audio digital de la llamada (silencio = ceros, sin ruido ambiente).
# Techo conocido: musica o ruido de fondo continuo en la llamada lo confunde;
# upgrade: silero-vad.
_BLOCK_SECONDS = 0.03
_SILENCE_RMS = 300          # sobre int16 (max 32767)
_END_SILENCE_SECONDS = 0.8  # silencio que cierra una frase
_MIN_SPEECH_SECONDS = 0.4   # menos que esto es un chasquido, se descarta
_MAX_PHRASE_SECONDS = 15    # corta monologos largos para no acumular latencia


def default_monitor() -> str:
    """Monitor del sink por defecto: captura lo que suena por los parlantes."""
    sink = subprocess.run(
        ["pactl", "get-default-sink"], capture_output=True, text=True, check=True
    ).stdout.strip()
    return sink + ".monitor"


def phrases(device: str):
    """Generador infinito de frases habladas como np.float32 mono 16 kHz."""
    proc = subprocess.Popen(
        ["parec", f"--device={device}", f"--rate={SAMPLE_RATE}",
         "--channels=1", "--format=s16le", "--raw"],
        stdout=subprocess.PIPE,
    )
    block_bytes = int(SAMPLE_RATE * _BLOCK_SECONDS) * 2  # s16le = 2 bytes/muestra
    yield from _segment(iter(lambda: proc.stdout.read(block_bytes), b""))
    raise RuntimeError(
        f"parec termino (codigo {proc.wait()}); revisa AUDIO_DEVICE "
        "con: pactl list sources short"
    )


def _segment(blocks):
    """Corta un stream de bloques PCM s16le en frases separadas por silencio."""
    end_silence = int(_END_SILENCE_SECONDS / _BLOCK_SECONDS)
    min_speech = int(_MIN_SPEECH_SECONDS / _BLOCK_SECONDS)
    max_blocks = int(_MAX_PHRASE_SECONDS / _BLOCK_SECONDS)
    speech, silent = [], 0
    for block in blocks:
        pcm = np.frombuffer(block, dtype=np.int16)
        rms = np.sqrt(np.mean(pcm.astype(np.float32) ** 2)) if len(pcm) else 0.0
        if rms >= _SILENCE_RMS:
            speech.append(pcm)
            silent = 0
        elif speech:  # silencio dentro/despues de una frase
            speech.append(pcm)
            silent += 1
        if speech and (silent >= end_silence or len(speech) >= max_blocks):
            if len(speech) - silent >= min_speech:
                yield np.concatenate(speech).astype(np.float32) / 32768.0
            speech, silent = [], 0
