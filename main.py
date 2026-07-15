"""Arranque de Susurro: carga config desde .env, lanza los hilos del
pipeline (escucha y respuesta) y el servidor web para el telefono."""

import asyncio
import os
import queue
import socket
import sys
import threading
import time
from collections import deque
from pathlib import Path

import uvicorn
from dotenv import load_dotenv

from susurro import audio, llm, screen, server, stt

REQUIRED = [
    "DEEPSEEK_API_KEY", "DEEPSEEK_BASE_URL", "DEEPSEEK_MODEL",
    "WHISPER_MODEL", "SERVER_HOST", "SERVER_PORT", "PROFILE_PATH",
    "HISTORY_MAX_TURNS",
]


def config() -> dict:
    load_dotenv()
    missing = [k for k in REQUIRED if not os.environ.get(k)]
    if missing:
        sys.exit(
            f"Faltan variables en .env: {', '.join(missing)}. "
            "Copia .env.example a .env y completala."
        )
    cfg = {k.lower(): os.environ[k] for k in REQUIRED}
    cfg["audio_device"] = os.environ.get("AUDIO_DEVICE", "")
    cfg["whisper_language"] = os.environ.get("WHISPER_LANGUAGE", "")
    return cfg


def local_ip() -> str:
    """IP local para armar la URL del telefono. El connect de un socket UDP
    no envia nada: solo hace que el kernel elija la interfaz de salida."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def listen(cfg: dict, jobs: queue.Queue):
    """Hilo de escucha: audio -> frases -> whisper -> cola de trabajos."""
    device = cfg["audio_device"] or audio.default_monitor()
    print(f"[susurro] capturando audio de: {device}", flush=True)
    model = stt.load_model(cfg["whisper_model"])
    print("[susurro] whisper cargado, escuchando", flush=True)
    for phrase in audio.phrases(device):
        if server.paused:
            continue  # se descarta sin transcribir: pausa = cero CPU y API
        t = time.monotonic()
        question = stt.transcribe(model, phrase, cfg["whisper_language"])
        print(f"[susurro] transcrito en {time.monotonic()-t:.1f}s: "
              f"{question or '(nada)'}", flush=True)
        if question:
            jobs.put(("voz", question))


def capture_screen(jobs: queue.Queue):
    """Callback del boton de captura; corre en un hilo propio."""
    try:
        text = screen.grab_text()
    except Exception as e:
        server.broadcast({"type": "error", "text": str(e)})
        return
    if text:
        jobs.put(("pantalla", text))
    else:
        server.broadcast(
            {"type": "error", "text": "el OCR no encontro texto en la pantalla"}
        )


def answer(cfg: dict, profile: str, jobs: queue.Queue):
    """Hilo de respuesta: unico consumidor de la cola y dueno del historial."""
    history = deque(maxlen=int(cfg["history_max_turns"]))
    llm_cfg = {
        "api_key": cfg["deepseek_api_key"],
        "base_url": cfg["deepseek_base_url"],
        "model": cfg["deepseek_model"],
    }
    while True:
        source, text = jobs.get()
        if source == "pantalla":
            # ponytail: al telefono y al historial va la version recortada;
            # el OCR completo solo viaja a DeepSeek en este turno
            shown = "[pantalla] " + " ".join(text.split())[:150]
            prompt = llm.SCREEN_PREFIX + text
        else:
            shown = prompt = text
        server.broadcast({"type": "question", "text": shown, "source": source})
        reply = ""
        try:
            for delta in llm.stream_answer(prompt, profile, history, llm_cfg,
                                           notes=server.notes):
                reply += delta
                server.broadcast({"type": "delta", "text": delta})
        except Exception as e:
            server.broadcast({"type": "error", "text": str(e)})
            continue
        server.broadcast({"type": "done"})
        history.append((shown, reply))


def main():
    cfg = config()
    profile_path = Path(cfg["profile_path"])
    if not profile_path.exists():
        sys.exit(
            f"No existe {profile_path}. Copia perfil.example.md a "
            f"{profile_path} y completalo con tus datos."
        )
    profile = profile_path.read_text()
    jobs = queue.Queue()
    server.on_screenshot = lambda: capture_screen(jobs)

    @server.app.on_event("startup")
    async def start():
        server.loop = asyncio.get_running_loop()
        threading.Thread(target=listen, args=(cfg, jobs), daemon=True).start()
        threading.Thread(
            target=answer, args=(cfg, profile, jobs), daemon=True
        ).start()

    print(f"[susurro] abri en el telefono: "
          f"http://{local_ip()}:{cfg['server_port']}", flush=True)
    uvicorn.run(
        server.app, host=cfg["server_host"], port=int(cfg["server_port"]),
        log_level="warning",
    )


if __name__ == "__main__":
    main()
