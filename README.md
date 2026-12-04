<div align="center">

<img src="./docs/screenshots/title.svg" alt="Susurro" width="560"/>

### Un apuntador que escucha la llamada y te sopla la respuesta en el teléfono.

**Transcribe el audio del sistema en tu PC, arma el contexto con tu tema y DeepSeek responde en streaming.**
<br/>
**Nada aparece en la pantalla compartida: la respuesta llega al teléfono por WiFi local.**

<br/>

<img src="./docs/screenshots/telefono.png" alt="La página de Susurro en el teléfono con dos preguntas, sus respuestas y una nota de contexto" width="300"/>

<sub>La página real (<code>static/index.html</code>) con una conversación de ejemplo.</sub>

<br/>
<br/>

[![Stars](https://img.shields.io/github/stars/Mickaell22/Susurro?style=social)](https://github.com/Mickaell22/Susurro)

[![audio local](https://img.shields.io/badge/audio-no_sale_de_tu_PC-81C995?style=for-the-badge)](#cómo-funciona)
[![temas](https://img.shields.io/badge/temas-CV_·_tesis_·_examen-8AB4F8?style=for-the-badge)](#funcionalidades)
[![bilingüe](https://img.shields.io/badge/responde_en-español_e_inglés-FDD663?style=for-the-badge)](#funcionalidades)
[![analizar pantalla](https://img.shields.io/badge/OCR-de_la_pantalla-F28B82?style=for-the-badge)](#funcionalidades)

[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white)](#instalación)
[![faster-whisper](https://img.shields.io/badge/faster--whisper-STT_local-00A67E?style=flat-square)](#stack)
[![FastAPI](https://img.shields.io/badge/FastAPI-WebSocket-009688?style=flat-square&logo=fastapi&logoColor=white)](#stack)
[![Linux](https://img.shields.io/badge/Linux-PipeWire-FCC624?style=flat-square&logo=linux&logoColor=black)](#por-qué-al-teléfono-y-no-en-pantalla)

[**Instalación**](#instalación) • [**Cómo funciona**](#cómo-funciona) • [**Funcionalidades**](#funcionalidades) • [**Configuración**](#configuración-env) • [**Stack**](#stack)

</div>

---

## Pipeline

```mermaid
flowchart LR
  A["Audio del sistema<br/>parec · monitor"] --> V["VAD<br/>por energía"]
  V --> W["faster-whisper<br/>STT local"]
  W --> L["DeepSeek<br/>tema + historial"]
  L -- "WebSocket" --> T["Teléfono"]
  T -- "pausa · tema · contexto · pantalla" --> L
```

---

## Cómo funciona

1. `parec` captura el **monitor source** de PipeWire/PulseAudio: todo lo que suena por tus parlantes o auriculares (la voz del otro en la videollamada)
2. Un **VAD por energía** corta el stream en frases completas, descartando silencios y ruidos sueltos
3. **faster-whisper** transcribe cada frase localmente (offline, gratis, sin enviar tu audio a nadie)
4. La pregunta se combina con el **tema activo** (un `.md` de `temas/`) y el **historial rodante** de la conversación: cada respuesta es coherente con lo ya dicho, no un guión estático
5. **DeepSeek** (`deepseek-flash`) genera la respuesta en streaming, en el idioma en que te preguntaron
6. **FastAPI + WebSocket** empujan pregunta y respuesta a una página que abres en el teléfono por WiFi local

---

## Por qué al teléfono y no en pantalla

El entorno objetivo es **Linux compartiendo pantalla completa**. En Linux (X11/PipeWire) no existe API para excluir una ventana de la captura (Windows y macOS sí la tienen): cualquier overlay aparece sí o sí en la compartición. La salida es una página web local y tú eliges dónde abrirla:

- **Teléfono** (recomendado) — por WiFi local; funciona con un solo monitor y pantalla completa compartida
- **Segundo monitor** — compartes solo el monitor 1 y abres la página en el 2
- **Misma pantalla** — solo si compartes una ventana específica en vez de la pantalla completa

---

## Funcionalidades

- **Temas intercambiables** — un `.md` por contexto en `temas/` (tu CV para una entrevista, tu tesis para la defensa, el temario de un examen, un proyecto para una reunión). Se cambia desde el selector del teléfono sin reiniciar, y el archivo se relee en cada pregunta: puedes editarlo con Susurro corriendo
- **Contexto dinámico** — tema activo + historial rodante de la conversación; las respuestas recuerdan lo ya conversado (cambiar de tema arranca historial limpio)
- **Transcripción 100% local** — el audio nunca sale de tu PC; a DeepSeek solo viaja texto
- **Bilingüe** — autodetecta el idioma de la pregunta y responde en ese idioma (español o inglés)
- **Respuestas en streaming** — empiezas a leer mientras se genera, latencia realista de 2-4 s
- **Resiliente** — si PipeWire corta el stream de audio, se relanza solo; el teléfono se reconecta solo
- **Cero configuración de audio** — autodetecta el monitor del dispositivo de salida por defecto
- **Botón de pausa** — corta la transcripción y las llamadas a la API (música de fondo, descansos); las frases se descartan sin gastar CPU
- **Analizar pantalla** — un botón captura la pantalla de la PC, extrae el texto con OCR local (tesseract) y DeepSeek lo analiza: ejercicios, preguntas escritas, código. La imagen nunca sale de tu PC; solo viaja el texto
- **Agregar contexto** — escribes notas desde el teléfono durante la sesión ("puedo empezar el lunes", "el puesto es backend Django") y las respuestas las tienen en cuenta de ahí en adelante

---

## Stack

| Capa | Tecnología |
|------|-----------|
| Captura de audio | `parec` (PipeWire/PulseAudio, subprocess) |
| VAD | Detección por energía RMS + VAD de whisper |
| STT | `faster-whisper` (CPU, int8) |
| Pantalla | `import` (ImageMagick) + `tesseract` OCR |
| LLM | DeepSeek `deepseek-flash` vía `httpx` (streaming SSE) |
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
│   ├── llm.py           # DeepSeek streaming + prompt (tema + historial)
│   ├── screen.py        # captura de pantalla + OCR (tesseract)
│   ├── temas.py         # listado y carga de los .md de temas/
│   └── server.py        # FastAPI + WebSocket + comandos del cliente
├── static/index.html    # la página del teléfono
├── temas/               # un .md por tema (cv.md, tesis.md…)  → en .gitignore
├── tema.example.md      # plantilla de tema           → copiar a temas/<nombre>.md
├── .env.example         # plantilla de configuración  → copiar a .env
└── test_susurro.py      # self-check (VAD + parseo SSE + temas)
```

---

## Instalación

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env                  # completar DEEPSEEK_API_KEY
mkdir -p temas
cp tema.example.md temas/cv.md        # completar con el contexto de ese tema
```

Cada `.md` que pongas en `temas/` aparece como opción en el selector de la página; el nombre del archivo es el nombre del tema.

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
| `DEEPSEEK_MODEL` | Modelo (`deepseek-flash`) |
| `WHISPER_MODEL` | Tamaño de faster-whisper: `tiny` / `base` / `small` |
| `WHISPER_LANGUAGE` | Idioma del STT; vacío = autodetectar (recomendado) |
| `AUDIO_DEVICE` | Monitor source; vacío = autodetectar |
| `SERVER_HOST` / `SERVER_PORT` | Dónde escucha el servidor web |
| `TEMAS_DIR` | Carpeta con los `.md` de temas |
| `TEMA` | Tema activo al arrancar; vacío = el primero alfabéticamente |
| `HISTORY_MAX_TURNS` | Tope del historial rodante |

`.env` y `temas/` están en `.gitignore`: contienen tu API key y tus datos personales.

## Test

```sh
python3 test_susurro.py
```

Self-check de la segmentación por silencio (VAD), del parseo del streaming SSE y de la validación de nombres de tema (llegan del cliente), la lógica no trivial del proyecto.
