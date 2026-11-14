"""Cliente DeepSeek (deepseek-flash, streaming, endpoint compatible OpenAI)
y armado del prompt: contexto del tema activo + historial rodante."""

import json

import httpx

SCREEN_PREFIX = (
    "Esto no es una pregunta hablada: es texto extraido por OCR de la "
    "pantalla del usuario, puede venir desordenado o con errores. "
    "Identifica que es (pregunta, ejercicio, codigo, formulario) y responde "
    "con la ayuda mas directa posible: la solucion o la respuesta.\n\n"
)

_SYSTEM = (
    "Sos el apuntador en tiempo real de la persona que usa Susurro. Te llega "
    "lo que acaba de decir su interlocutor (transcripcion automatica, puede "
    "traer errores) o texto de su pantalla. Respondes en primera persona lo "
    "que esa persona deberia decir, apoyandote en el contexto de abajo y en "
    "lo ya hablado. Directo, natural y conciso (3-6 frases), sin encabezados "
    "ni listas: texto listo para decir en voz alta. Respondes SIEMPRE en el "
    "idioma en que hablo el interlocutor: si pregunta en ingles, respondes en "
    "ingles. Si lo transcrito no es una pregunta ni pide respuesta, resumi en "
    "una frase que conviene decir o hacer. Si el contexto define un rol o un "
    "estilo, esas instrucciones mandan sobre estas."
)


def stream_answer(question, context, history, cfg, notes=()):
    """Pide la respuesta a DeepSeek y la va entregando en trozos (yield)."""
    system = _SYSTEM + "\n\nContexto del tema activo:\n" + context
    if notes:
        system += (
            "\n\nNotas que el usuario agrego durante esta sesion "
            "(tenerlas en cuenta en las respuestas):\n"
            + "\n".join("- " + n for n in notes)
        )
    messages = [{"role": "system", "content": system}]
    for q, a in history:
        messages.append({"role": "user", "content": q})
        messages.append({"role": "assistant", "content": a})
    messages.append({"role": "user", "content": question})

    with httpx.stream(
        "POST",
        cfg["base_url"] + "/chat/completions",
        headers={"Authorization": "Bearer " + cfg["api_key"]},
        json={"model": cfg["model"], "messages": messages, "stream": True},
        timeout=60,
    ) as r:
        r.raise_for_status()
        for line in r.iter_lines():
            delta = parse_sse_line(line)
            if delta:
                yield delta


def parse_sse_line(line: str) -> str:
    """Extrae el trozo de texto de una linea SSE de chat/completions."""
    if not line.startswith("data: ") or line.strip() == "data: [DONE]":
        return ""
    chunk = json.loads(line[len("data: "):])
    return (chunk.get("choices") or [{}])[0].get("delta", {}).get("content") or ""
