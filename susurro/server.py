"""FastAPI + WebSocket: sirve static/index.html, empuja al telefono la
pregunta transcrita y la respuesta en streaming, y recibe comandos del
cliente (pausa, captura de pantalla, cambio de tema)."""

import asyncio
import json
import threading
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

from susurro import temas

app = FastAPI()
loop: asyncio.AbstractEventLoop | None = None  # lo setea main.py al arrancar
paused = False
notes: list[str] = []  # contexto agregado desde la pagina durante la sesion
temas_dir = ""  # lo setea main.py desde .env
tema = ""  # tema activo; el hilo de respuesta lo lee en cada turno
on_screenshot = None  # callback (sincrono) que setea main.py
_clients: set[WebSocket] = set()

_INDEX = Path(__file__).resolve().parent.parent / "static" / "index.html"


@app.get("/")
async def index():
    return FileResponse(_INDEX)


@app.websocket("/ws")
async def ws(sock: WebSocket):
    global paused, tema
    await sock.accept()
    _clients.add(sock)
    await sock.send_json({"type": "paused", "on": paused})
    await sock.send_json(
        {"type": "temas", "list": temas.names(temas_dir), "current": tema}
    )
    try:
        while True:
            raw = await sock.receive_text()
            try:
                msg = json.loads(raw)
                cmd = msg.get("type")
            except (ValueError, AttributeError):
                continue  # comando malformado: se ignora
            if cmd == "context":
                text = str(msg.get("text", "")).strip()
                if text:
                    notes.append(text)
                    print(f"[susurro] contexto agregado: {text}", flush=True)
                    await _send_all({"type": "context", "text": text})
            elif cmd == "pause":
                paused = not paused
                print(f"[susurro] {'pausado' if paused else 'reanudado'}",
                      flush=True)
                await _send_all({"type": "paused", "on": paused})
            elif cmd == "tema":
                name = str(msg.get("name", ""))
                if name in temas.names(temas_dir) and name != tema:
                    tema = name
                    print(f"[susurro] tema activo: {name}", flush=True)
                    await _send_all({"type": "tema", "name": name})
            elif cmd == "screenshot" and on_screenshot:
                # hilo aparte: captura + OCR bloquean y esto es el event loop
                threading.Thread(target=on_screenshot, daemon=True).start()
    except WebSocketDisconnect:
        _clients.discard(sock)


def broadcast(event: dict):
    """Envia un evento a todos los telefonos conectados. Thread-safe:
    se llama desde los hilos del pipeline."""
    asyncio.run_coroutine_threadsafe(_send_all(event), loop)


async def _send_all(event: dict):
    for sock in list(_clients):
        try:
            await sock.send_json(event)
        except Exception:
            _clients.discard(sock)
