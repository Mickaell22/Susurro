"""Temas: cada .md de la carpeta de temas es un contexto distinto (tu CV, tu
tesis, la materia de un examen, el proyecto de una reunion). Se elige uno por
sesion y se puede cambiar en vivo desde la pagina."""

from pathlib import Path


def names(directory) -> list[str]:
    """Temas disponibles: los .md del directorio, sin extension."""
    return sorted(p.stem for p in Path(directory).glob("*.md"))


def load(directory, name: str) -> str:
    """Texto de un tema. El nombre llega del cliente (WebSocket sin auth), asi
    que se valida contra la lista real en vez de armar la ruta a ciegas: eso
    corta rutas absolutas y `../`."""
    if name not in names(directory):
        raise ValueError(f"tema desconocido: {name}")
    return (Path(directory) / (name + ".md")).read_text()
