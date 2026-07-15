# Susurro

Asistente discreto en tiempo real para entrevistas. Escucha el audio del sistema (la voz del entrevistador), lo transcribe localmente con Whisper, arma el contexto con tu perfil y el historial de la conversación, y genera con DeepSeek la respuesta que ves en tu teléfono — invisible en la pantalla compartida.

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![faster-whisper](https://img.shields.io/badge/faster--whisper-STT%20local-00A67E?style=for-the-badge)
![DeepSeek](https://img.shields.io/badge/DeepSeek-FF6F00?style=for-the-badge&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Linux](https://img.shields.io/badge/Linux-PipeWire-FCC624?style=for-the-badge&logo=linux&logoColor=black)

---

## Pipeline

```
  audio del       +---------+    +-----------+    +----------------+    +---------------+    +-----------+
  sistema ------->| parec   |--->| VAD       |--->| faster-whisper |--->| DeepSeek      |--->| telefono  |
  (entrevistador) | monitor |    | (energia) |    | STT local      |    | deepseek-chat |    | WebSocket |
                  +---------+    +-----------+    +----------------+    +---------------+    +-----------+
                       |               |                  |                     |                   |
                  captura lo      corta frases       transcribe          perfil fijo +        pregunta y
                  que suena en    completas por      offline en CPU      historial rodante,   respuesta en
                  los parlantes   silencios          (es/en auto)        streaming            streaming
```

---

## ¿Cómo funciona?

1. `parec` captura el **monitor source** de PipeWire/PulseAudio: todo lo que suena por tus parlantes o auriculares (la voz del entrevistador en la videollamada)
2. Un **VAD por energía** corta el stream en frases completas, descartando silencios y ruidos sueltos
3. **faster-whisper** transcribe cada frase localmente (offline, gratis, sin enviar tu audio a nadie)
4. La pregunta se combina con tu **perfil** (`perfil.md`) y el **historial rodante** de la entrevista: cada respuesta es coherente con lo ya dicho, no un guión estático
5. **DeepSeek** (`deepseek-chat`) genera la respuesta en streaming, en el idioma en que preguntó el entrevistador
6. **FastAPI + WebSocket** empujan pregunta y respuesta a una página que abres en el teléfono por WiFi local

---

## ¿Por qué al teléfono y no en pantalla?

El entorno objetivo es **Linux compartiendo pantalla completa**. En Linux (X11/PipeWire) no existe API para excluir una ventana de la captura (Windows y macOS sí la tienen): cualquier overlay aparece sí o sí en la compartición. La salida es una página web local y tú eliges dónde abrirla:

- **Teléfono** (recomendado) — por WiFi local; funciona con un solo monitor y pantalla completa compartida
- **Segundo monitor** — compartes solo el monitor 1 y abres la página en el 2
- **Misma pantalla** — solo si compartes una ventana específica en vez de la pantalla completa

---

## Funcionalidades

- **Contexto dinámico** — perfil fijo + historial rodante de la entrevista; las respuestas recuerdan lo ya conversado
- **Transcripción 100% local** — el audio nunca sale de tu PC; a DeepSeek solo viaja texto
- **Bilingüe** — autodetecta el idioma de la pregunta y responde en ese idioma (español o inglés)
- **Respuestas en streaming** — empiezas a leer mientras se genera, latencia realista de 2-4 s
- **Resiliente** — si PipeWire corta el stream de audio, se relanza solo; el teléfono se reconecta solo
- **Cero configuración de audio** — autodetecta el monitor del dispositivo de salida por defecto
- **Botón de pausa** — corta la transcripción y las llamadas a la API (música de fondo, descansos); las frases se descartan sin gastar CPU
- **Analizar pantalla** — un botón captura la pantalla de la PC, extrae el texto con OCR local (tesseract) y DeepSeek lo analiza: ejercicios, preguntas escritas, código. La imagen nunca sale de tu PC; solo viaja el texto
- **Agregar contexto** — escribes notas desde el teléfono durante la entrevista ("puedo empezar el lunes", "el puesto es backend Django") y las respuestas las tienen en cuenta de ahí en adelante

---

## Stack

| Capa | Tecnología |
|------|-----------|
| Captura de audio | `parec` (PipeWire/PulseAudio, subprocess) |
| VAD | Detección por energía RMS + VAD de whisper |
| STT | `faster-whisper` (CPU, int8) |
| Pantalla | `import` (ImageMagick) + `tesseract` OCR |
| LLM | DeepSeek `deepseek-chat` vía `httpx` (streaming SSE) |
| Servidor | FastAPI + WebSocket (uvicorn) |
| Cliente | HTML + JavaScript vanilla, un solo archivo |

---

## Estructura

```
Susurro/
├── main.py              # entrada: config, hilo del pipeline y servidor
├── susurro/
│   ├── audio.py         # captura (parec) + VAD por energía
│   ├── stt.py           # faster-whisper
│   ├── llm.py           # DeepSeek streaming + prompt (perfil + historial)
│   ├── screen.py        # captura de pantalla + OCR (tesseract)
│   └── server.py        # FastAPI + WebSocket + comandos del cliente
├── static/index.html    # la página del teléfono
├── perfil.example.md    # plantilla del perfil       → copiar a perfil.md
├── .env.example         # plantilla de configuración → copiar a .env
└── test_susurro.py      # self-check (VAD + parseo SSE)
```

---

## Instalación

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env             # completar DEEPSEEK_API_KEY
cp perfil.example.md perfil.md   # completar con tus datos
```

Requiere `parec` y `pactl` (vienen con pipewire-pulse, ya presentes en Kali).
Para el botón de analizar pantalla: `sudo apt install tesseract-ocr tesseract-ocr-spa`
(la captura usa `import` de ImageMagick, ya presente en Kali).

## Uso

```sh
.venv/bin/python main.py
```

Al arrancar imprime la URL (`http://<ip-de-la-pc>:8000`): ábrela en el navegador del teléfono conectado a la misma WiFi. La primera vez descarga el modelo de whisper.

---

## Configuración (.env)

| Variable | Qué es |
|----------|--------|
| `DEEPSEEK_API_KEY` | API key de DeepSeek (platform.deepseek.com) |
| `DEEPSEEK_BASE_URL` | Endpoint de la API |
| `DEEPSEEK_MODEL` | Modelo (`deepseek-chat`) |
| `WHISPER_MODEL` | Tamaño de faster-whisper: `tiny` / `base` / `small` |
| `WHISPER_LANGUAGE` | Idioma del STT; vacío = autodetectar (recomendado) |
| `AUDIO_DEVICE` | Monitor source; vacío = autodetectar |
| `SERVER_HOST` / `SERVER_PORT` | Dónde escucha el servidor web |
| `PROFILE_PATH` | Ruta al perfil del usuario |
| `HISTORY_MAX_TURNS` | Tope del historial rodante |

`.env` y `perfil.md` están en `.gitignore`: contienen tu API key y tus datos personales.

## Test

```sh
python3 test_susurro.py
```

Self-check de la segmentación por silencio (VAD) y del parseo del streaming SSE, la lógica no trivial del proyecto.
