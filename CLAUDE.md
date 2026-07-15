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
- **`websockets` es dependencia obligatoria**: uvicorn pelado NO trae soporte
  WebSocket; sin ese paquete el endpoint `/ws` falla. Ya esta en
  requirements.txt; no quitarlo.
- **`parec` se relanza solo** si se corta a mitad de sesion (PipeWire puede
  suspender el stream tras silencios largos); solo aborta si falla 3 veces
  seguidas al arrancar (dispositivo mal configurado).
- **Idiomas**: el system prompt hace responder en el idioma del entrevistador.
  Pero `WHISPER_LANGUAGE` fija el idioma del STT: para entrevista en ingles
  poner `en` (o vacio = autodetectar) en `.env`, si no whisper fuerza espanol.
- **Botones (v1.1)**: pausa, analizar pantalla y agregar contexto. El cliente
  manda comandos por el MISMO WebSocket
  (`{type: pause|screenshot|context}`); el server responde con
  `{type: paused, on: bool}` / `{type: context, text}` para sincronizar
  todos los clientes.
- **Contexto en vivo = `server.notes`** (lista en memoria, solo dura la
  sesion): se inyecta al final del system prompt en cada llamada. Un append
  desde el event loop y lectura desde el hilo answer; sin lock (GIL alcanza
  para append/join de una lista).
- **Pausa = flag `server.paused`**: el hilo de escucha descarta las frases SIN
  transcribir (cero CPU y cero API). Un bool compartido entre hilos alcanza.
- **Analizar pantalla = captura + OCR, NO vision**: `deepseek-chat` no acepta
  imagenes. `screen.py` captura con `import`/scrot y extrae texto con
  tesseract (spa+eng, instalado por apt). Mismo patron que Respondon con ML
  Kit. Techo: diagramas/imagenes no se "ven"; upgrade seria un modelo vision.
- **Cola de trabajos en main**: voz y pantalla encolan en un `queue.Queue`; el
  hilo `answer` es el UNICO consumidor y dueno del historial (sin locks). Al
  historial y al telefono va la version recortada del OCR (150 chars); el OCR
  completo solo viaja a DeepSeek en su turno.
- **Seguridad LAN (techo conocido)**: la pagina no tiene auth; cualquiera en
  la misma WiFi puede ver respuestas y disparar capturas de pantalla. En WiFi
  domestica se acepta; upgrade barato: token en la URL si se usa en redes
  ajenas.

## Gotcha del entorno de desarrollo (Claude Code)

Las sesiones de Claude Code en esta maquina corren como **root**, pero
PipeWire es del usuario `mickaell` (uid 1000): las consultas (`pactl get...`)
funcionan pero abrir streams de audio (parec/paplay) da "Stream error:
Timeout". Para probar audio desde una sesion de Claude:
`sudo -u mickaell env HOME=/home/mickaell XDG_RUNTIME_DIR=/run/user/1000 ...`.
El usuario debe correr la app desde su propia terminal, donde funciona
directo. Ojo tambien con crear archivos como root en el proyecto (chown si
pasa). Para simular voz en pruebas: `spd-say` (instalado).

## Estado actual

- v1 completa y probada end-to-end con audio real del sistema: captura ->
  VAD -> whisper -> DeepSeek -> WebSocket, todos los eventos llegando al
  cliente. Falta solo la prueba en una videollamada real.
- `perfil.md` (real, armado desde ApplyJob/profile: cv.md + story_bank.md) y
  `.env` (con API key temporal que el usuario dijo que va a revocar) estan en
  `.gitignore` y ya existen en la maquina.
- El modelo whisper `small` esta cacheado en `/home/mickaell/.cache/huggingface`.

## Latencia medida (2026-07-15, CPU del usuario)

Desglose por frase: ~0.8 s del VAD (espera de fin de frase) + STT + ~0.9 s
primer token de DeepSeek. STT para 8 s de audio: `small` 2.0 s, `base` 1.0 s,
`tiny` 0.4 s. El cuello es el STT local, NO DeepSeek. El usuario usa `base`
en su `.env` (mas errores de transcripcion que `small`; si molestan, volver a
`small`). `beam_size` no movio la aguja en esta CPU. Cada transcripcion se
loguea con su tiempo: `[susurro] transcrito en X.Xs: ...`.

## Proximos pasos

1. Prueba en videollamada real y calibrar `_SILENCE_RMS` /
   `_END_SILENCE_SECONDS` en `susurro/audio.py` si corta mal las frases.
2. Ajustar el prompt de sistema (`llm._SYSTEM`) segun la calidad de las
   respuestas.
3. Mas opciones en la pagina (regenerar, escribir a mano): SOLO cuando el uso
   real muestre que hacen falta. Pausa y analizar pantalla ya estan (v1.1).

## Reglas del usuario (recordatorio)

- Sin emojis en codigo, docs ni commits.
- No commitear ni ponerse como co-author sin que el usuario lo pida.
- Modo ponytail (dev senior perezoso): menos codigo, stdlib/nativo primero, sin
  abstracciones ni dependencias que no se pidieron.
