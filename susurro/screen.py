"""Captura de pantalla + OCR local con tesseract: devuelve el texto visible.

deepseek-flash NO acepta imagenes; por eso la pantalla se convierte a texto
antes de mandarla al LLM (mismo patron que Respondon con ML Kit)."""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

# ponytail: se usa el primer capturador X11 disponible. Techo conocido: OCR
# solo entiende texto, un diagrama o imagen no se "ve"; upgrade seria un
# modelo con vision.
_CAPTURE = [
    ["import", "-window", "root"],  # imagemagick
    ["scrot", "-o"],
    ["maim"],
]


def grab_text() -> str:
    """Captura la pantalla completa y devuelve el texto extraido por OCR."""
    if not shutil.which("tesseract"):
        raise RuntimeError(
            "falta tesseract: sudo apt install tesseract-ocr tesseract-ocr-spa"
        )
    fd, tmp = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    try:
        for cmd in _CAPTURE:
            if shutil.which(cmd[0]):
                subprocess.run(cmd + [tmp], check=True, capture_output=True)
                break
        else:
            raise RuntimeError(
                "sin herramienta de captura X11: instala imagemagick o scrot"
            )
        ocr = subprocess.run(
            ["tesseract", tmp, "stdout", "-l", "spa+eng"],
            check=True, capture_output=True, text=True,
        )
        return ocr.stdout.strip()
    finally:
        Path(tmp).unlink(missing_ok=True)
