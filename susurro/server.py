"""FastAPI + WebSocket: sirve static/index.html y empuja al telefono la
pregunta transcrita y la respuesta en streaming."""

import asyncio
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

app = FastAPI()
loop: asyncio.AbstractEventLoop | None = None  # lo setea main.py al arrancar
_clients: set[WebSocket] = set()

_INDEX = Path(__file__).resolve().parent.parent / "static" / "index.html"


@app.get("/")
async def index():
    return FileResponse(_INDEX)


@app.websocket("/ws")
async def ws(sock: WebSocket):
    await sock.accept()
    _clients.add(sock)
    try:
        while True:
            await sock.receive_text()  # no se espera input; mantiene la conexion
    except WebSocketDisconnect:
        _clients.discard(sock)


def broadcast(event: dict):
    """Envia un evento a todos los telefonos conectados. Thread-safe:
    se llama desde el hilo del pipeline."""
    asyncio.run_coroutine_threadsafe(_send_all(event), loop)


async def _send_all(event: dict):
    for sock in list(_clients):
        try:
            await sock.send_json(event)
        except Exception:
            _clients.discard(sock)
