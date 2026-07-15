"""Arranque de Susurro: carga config desde .env, lanza el pipeline
(audio -> STT -> DeepSeek) en un hilo y el servidor web para el telefono."""

import asyncio
import os
import socket
import sys
import threading
import time
from collections import deque
from pathlib import Path

import uvicorn
from dotenv import load_dotenv

from susurro import audio, llm, server, stt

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


def pipeline(cfg: dict, profile: str):
    device = cfg["audio_device"] or audio.default_monitor()
    print(f"[susurro] capturando audio de: {device}")
    model = stt.load_model(cfg["whisper_model"])
    print("[susurro] whisper cargado, escuchando")
    history = deque(maxlen=int(cfg["history_max_turns"]))
    llm_cfg = {
        "api_key": cfg["deepseek_api_key"],
        "base_url": cfg["deepseek_base_url"],
        "model": cfg["deepseek_model"],
    }
    for phrase in audio.phrases(device):
        t = time.monotonic()
        question = stt.transcribe(model, phrase, cfg["whisper_language"])
        print(f"[susurro] transcrito en {time.monotonic()-t:.1f}s: "
              f"{question or '(nada)'}", flush=True)
        if not question:
            continue
        server.broadcast({"type": "question", "text": question})
        answer = ""
        try:
            for delta in llm.stream_answer(question, profile, history, llm_cfg):
                answer += delta
                server.broadcast({"type": "delta", "text": delta})
        except Exception as e:
            server.broadcast({"type": "error", "text": str(e)})
            continue
        server.broadcast({"type": "done"})
        history.append((question, answer))


def main():
    cfg = config()
    profile_path = Path(cfg["profile_path"])
    if not profile_path.exists():
        sys.exit(
            f"No existe {profile_path}. Copia perfil.example.md a "
            f"{profile_path} y completalo con tus datos."
        )
    profile = profile_path.read_text()

    @server.app.on_event("startup")
    async def start():
        server.loop = asyncio.get_running_loop()
        threading.Thread(
            target=pipeline, args=(cfg, profile), daemon=True
        ).start()

    print(f"[susurro] abri en el telefono: "
          f"http://{local_ip()}:{cfg['server_port']}")
    uvicorn.run(
        server.app, host=cfg["server_host"], port=int(cfg["server_port"]),
        log_level="warning",
    )


if __name__ == "__main__":
    main()
