# Susurro

Asistente discreto en tiempo real para entrevistas/reuniones. Escucha el audio
del sistema (lo que dice el entrevistador), lo transcribe localmente, lo
combina con tu perfil y el historial de la conversacion, y genera respuestas
con DeepSeek que ves en tu telefono.

La gracia frente a un guion estatico: el contexto es **dinamico**. Ademas de tu
perfil fijo, mantiene el historial rodante de la entrevista (lo preguntado y lo
respondido) para que cada respuesta sea coherente con lo ya dicho.

## Restriccion importante (Linux + pantalla completa)

El entorno objetivo es **Linux (Kali)** compartiendo **pantalla completa**.

En Linux (X11/PipeWire) **no existe** una API para marcar una ventana como
"no capturable" (Windows y macOS si la tienen). Al compartir toda la pantalla
se captura el framebuffer completo: cualquier overlay/ventana/burbuja en esa
pantalla **aparece si o si** en la comparticion. Por eso Susurro NO usa un
overlay sobre el escritorio.

La salida es **una pagina web local** y vos elegis donde abrirla:

- **Telefono** (recomendado): por WiFi local; funciona con un solo monitor y
  pantalla completa compartida.
- **Segundo monitor**: compartis solo el monitor 1 y abris la pagina en el 2.
- **Misma pantalla**: solo si en la reunion compartis una ventana especifica
  en vez de la pantalla completa.

## Como funciona

Un solo proceso Python en la PC:

1. **Captura**: `parec` lee el monitor source de PipeWire/PulseAudio (lo que
   suena por parlantes/auriculares). Autodetecta el monitor del sink por
   defecto, o usa `AUDIO_DEVICE`.
2. **VAD**: deteccion de frases por energia; se procesan frases completas,
   no ruido continuo.
3. **STT**: `faster-whisper` local (offline, gratis), CPU int8.
4. **Contexto**: perfil editable (`perfil.md`) + historial rodante de la
   entrevista.
5. **LLM**: DeepSeek (`deepseek-chat`, endpoint compatible OpenAI) con
   streaming. `deepseek-reasoner` no sirve para vivo: es lento.
6. **Salida**: FastAPI + WebSocket sirven `static/index.html`; el telefono
   muestra la pregunta transcrita y la respuesta en streaming.

Latencia realista: ~2-4 s (el cuello es el STT local en CPU).

## Instalacion

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env        # completar DEEPSEEK_API_KEY
cp perfil.example.md perfil.md   # completar con tus datos
```

Requiere `parec` y `pactl` (vienen con pipewire-pulse/pulseaudio, ya
presentes en Kali).

## Uso

```sh
.venv/bin/python main.py
```

Al arrancar imprime la URL (`http://<ip-de-la-pc>:8000`): abrila en el
navegador del telefono, conectado a la misma WiFi. La primera vez descarga el
modelo de whisper (tarda un rato).

## Configuracion (.env)

| Variable | Que es |
| --- | --- |
| `DEEPSEEK_API_KEY` | API key de DeepSeek (platform.deepseek.com) |
| `DEEPSEEK_BASE_URL` | Endpoint de la API |
| `DEEPSEEK_MODEL` | Modelo (deepseek-chat) |
| `WHISPER_MODEL` | Tamano de faster-whisper: tiny / base / small |
| `WHISPER_LANGUAGE` | Idioma de la entrevista (vacio = autodetectar) |
| `AUDIO_DEVICE` | Monitor source; vacio = autodetectar |
| `SERVER_HOST` / `SERVER_PORT` | Donde escucha el servidor web |
| `PROFILE_PATH` | Ruta al perfil del usuario |
| `HISTORY_MAX_TURNS` | Tope del historial rodante |

`.env` y `perfil.md` estan en `.gitignore`: contienen tu API key y tus datos
personales.

## Estructura

```
main.py              entrada: config, hilo del pipeline y servidor
susurro/
  audio.py           captura (parec) + VAD por energia
  stt.py             faster-whisper
  llm.py             DeepSeek streaming + prompt (perfil + historial)
  server.py          FastAPI + WebSocket
static/index.html    la pagina del telefono
perfil.example.md    plantilla del perfil
test_susurro.py      self-check (python3 test_susurro.py)
```

## Test

```sh
python3 test_susurro.py
```

Chequea la segmentacion por silencio (VAD) y el parseo del streaming SSE,
que es la logica no trivial del proyecto.
