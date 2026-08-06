"""Self-check de la logica no trivial (VAD por energia, parseo SSE y la
validacion de nombres de tema, que llegan del cliente).
Correr: python3 test_susurro.py. Sin frameworks, solo asserts."""

import tempfile
from pathlib import Path

import numpy as np

from susurro import temas
from susurro.audio import SAMPLE_RATE, _segment
from susurro.llm import parse_sse_line


def blocks(*parts):
    """Genera bloques PCM s16le de 30 ms: parts = (amplitud, segundos)."""
    n = int(SAMPLE_RATE * 0.03)
    for amp, secs in parts:
        for _ in range(int(secs / 0.03)):
            yield np.full(n, amp, dtype=np.int16).tobytes()


# una frase de 1 s entre silencios sale como una sola frase
out = list(_segment(blocks((0, 1), (3000, 1), (0, 1.5))))
assert len(out) == 1, f"esperaba 1 frase, salieron {len(out)}"
# incluye la voz + el silencio de cierre (~1.8 s)
assert abs(len(out[0]) / SAMPLE_RATE - 1.8) < 0.3
assert out[0].dtype == np.float32 and np.abs(out[0]).max() <= 1.0

# un chasquido de 0.1 s se descarta
assert list(_segment(blocks((0, 1), (3000, 0.1), (0, 1.5)))) == []

# dos frases separadas por silencio salen separadas
out = list(_segment(blocks((3000, 1), (0, 1.5), (3000, 1), (0, 1.5))))
assert len(out) == 2, f"esperaba 2 frases, salieron {len(out)}"

# un monologo de 20 s se corta (tope de 15 s por frase)
out = list(_segment(blocks((3000, 20), (0, 1.5))))
assert len(out) == 2 and len(out[0]) / SAMPLE_RATE <= 15.1

# parseo SSE de chat/completions
assert parse_sse_line('data: {"choices":[{"delta":{"content":"hola"}}]}') == "hola"
assert parse_sse_line("data: [DONE]") == ""
assert parse_sse_line("") == ""
assert parse_sse_line(": keep-alive") == ""
assert parse_sse_line('data: {"choices":[]}') == ""
assert parse_sse_line('data: {"choices":[{"delta":{}}]}') == ""

# temas: listado por nombre de archivo y rechazo de nombres que no son temas
with tempfile.TemporaryDirectory() as d:
    (Path(d) / "tesis.md").write_text("contenido tesis")
    (Path(d) / "cv.md").write_text("contenido cv")
    (Path(d) / "notas.txt").write_text("no es un tema")
    assert temas.names(d) == ["cv", "tesis"]
    assert temas.load(d, "cv") == "contenido cv"
    for malo in ("../.env", "/etc/passwd", "notas", "cv.md", ""):
        try:
            temas.load(d, malo)
        except ValueError:
            continue
        raise AssertionError(f"deberia rechazar el tema {malo!r}")
    assert temas.names(d + "/no-existe") == []

print("OK: VAD, parseo SSE y temas pasan todos los checks")
