# CLAUDE.md — Susurro

Contexto para retomar el proyecto en una sesion nueva. Guarda el "por que" y los
invariantes, no un changelog.

## Que es

Asistente en tiempo real para entrevistas. Captura el audio del sistema (voz del
entrevistador), transcribe, arma un prompt con el perfil del usuario + historial
de la conversacion, y genera respuestas con DeepSeek. La salida NO va sobre la
pantalla compartida (ver invariante de Linux abajo).

Es un proyecto NUEVO y aparte. No confundir con "Respondon" (app movil del mismo
usuario, sin relacion): esa sesion se inicio en la carpeta de Respondon por
error. Susurro es de escritorio.

## Invariantes / gotchas (leer antes de proponer nada)

- **Objetivo: Linux (Kali), compartiendo PANTALLA COMPLETA.** En Linux
  (X11/PipeWire) no hay API para ocultar una ventana de la captura. Un overlay
  sobre el escritorio SIEMPRE se ve en la comparticion. => Nada de burbujas ni
  ventanas flotantes sobre la pantalla. La salida va al **telefono** (via web
  local) o a un **segundo monitor** que no se comparte.
- **DeepSeek es solo texto, no transcribe.** El STT es una pieza aparte
  (faster-whisper local). No asumir que DeepSeek hace audio.
- **DeepSeek no tiene modelo "flash"** (el usuario lo llamo asi; "flash" es de
  Gemini). Para tiempo real usar **`deepseek-chat`** (rapido), no
  `deepseek-reasoner` (lento). Endpoint compatible OpenAI:
  `https://api.deepseek.com`.
- **Nada hardcodeado.** API key y config van en `.env` (con `.env.example` de
  plantilla, `.env` en `.gitignore`). El perfil del usuario tampoco se hardcodea
  en el codigo: va en un archivo de datos editable.
- **Contexto dinamico = perfil fijo + historial rodante de la entrevista.** Ese
  es el diferencial pedido frente al guion estatico.

## Arquitectura acordada

Un proceso Python headless: captura audio (monitor de PipeWire/PulseAudio) ->
VAD -> STT (faster-whisper) -> prompt (perfil + historial) -> DeepSeek
(`deepseek-chat`, streaming) -> salida por FastAPI + WebSocket a una pagina que
se abre en el telefono. Detalle completo en README.md.

## Decision tomada: salida web unica, vista en el telefono

El usuario confirmo el **telefono** como salida. Clave de diseno: NO hay que
elegir entre telefono/segundo monitor a nivel de codigo. La salida es UNA
pagina web (FastAPI + WebSocket) y el usuario la abre donde convenga ese dia
(telefono por WiFi, segundo monitor, u otra ventana si comparte solo una
ventana en vez de pantalla completa). No construir salidas alternativas.

Opciones extra en la pagina (pausa, regenerar, escribir a mano): se agregan
DESPUES, segun el uso real. v1 = pregunta transcrita + respuesta en streaming
+ historial visible.

## Decisiones de implementacion (v1)

- **Captura con `parec` por subprocess, NO sounddevice.** En Linux, PortAudio
  va por ALSA y no ve los monitor sources de forma confiable; `parec` los
  toma directo y es nativo de la plataforma. Autodeteccion:
  `pactl get-default-sink` + `.monitor`.
- **Segmentacion de frases por energia RMS** (`audio._segment`), no un VAD
  neural: el monitor source trae audio digital de la llamada, el silencio son
  ceros. Techo conocido: musica/ruido continuo en la llamada; upgrade seria
  silero-vad. Ademas whisper corre con `vad_filter=True` como segunda capa.
- **DeepSeek con `httpx` a pelo** (POST + parseo SSE en `llm.py`), sin SDK de
  OpenAI: una dependencia menos.
- **Organizacion por carpetas pero SIN capas tipo clean architecture** (pedido
  explicito del usuario): paquete plano `susurro/`, un modulo por etapa del
  pipeline, `main.py` en la raiz como entrada.
- **Concurrencia**: el pipeline (audio->STT->LLM) corre en un hilo daemon; el
  servidor en el event loop de uvicorn. El puente es
  `server.broadcast()` -> `run_coroutine_threadsafe` sobre `server.loop`
  (seteado en el evento startup). No hay locks: un solo productor.
- **Eventos WebSocket**: `{type: question|delta|done|error, text}`. La pagina
  es JS vanilla con reconexion automatica.
- **Self-check en `test_susurro.py`** (asserts pelados, sin framework): cubre
  `audio._segment` y `llm.parse_sse_line`, la logica no trivial. Correr tras
  tocar esos modulos: `python3 test_susurro.py`.

## Estado actual

- v1 completa implementada: pipeline entero + servidor + pagina. Self-check
  pasando. NO probada todavia en una llamada real.
- `perfil.md` (datos personales reales) y `.env` estan en `.gitignore`.

## Proximos pasos

1. Prueba real: correr `main.py` durante una llamada y calibrar
   `_SILENCE_RMS` / `_END_SILENCE_SECONDS` en `susurro/audio.py` si corta mal
   las frases.
2. Ajustar el prompt de sistema (`llm._SYSTEM`) segun la calidad de las
   respuestas.
3. Opciones extra en la pagina (pausa, regenerar, escribir a mano): SOLO
   cuando el uso real muestre que hacen falta.

## Reglas del usuario (recordatorio)

- Sin emojis en codigo, docs ni commits.
- No commitear ni ponerse como co-author sin que el usuario lo pida.
- Modo ponytail (dev senior perezoso): menos codigo, stdlib/nativo primero, sin
  abstracciones ni dependencias que no se pidieron.
