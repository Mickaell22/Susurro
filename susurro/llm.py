"""Cliente DeepSeek (deepseek-chat, streaming, endpoint compatible OpenAI)
y armado del prompt: perfil fijo + historial rodante de la entrevista."""

import json

import httpx

SCREEN_PREFIX = (
    "Esto no es una pregunta hablada: es texto extraido por OCR de la "
    "pantalla del candidato, puede venir desordenado o con errores. "
    "Identifica que es (pregunta, ejercicio, codigo, formulario) y responde "
    "con la ayuda mas directa posible: la solucion o la respuesta.\n\n"
)

_SYSTEM = (
    "Sos el candidato en una entrevista de trabajo. Te llega lo que acaba de "
    "decir el entrevistador (transcripcion automatica, puede traer errores). "
    "Respondes en primera persona lo que el candidato deberia decir, usando "
    "su perfil y lo ya hablado en la entrevista. Directo, natural y conciso "
    "(3-6 frases), sin encabezados ni listas: texto listo para decir en voz "
    "alta. Respondes SIEMPRE en el idioma en que hablo el entrevistador: si "
    "pregunta en ingles, respondes en ingles. Si lo transcrito no es una "
    "pregunta ni pide respuesta, resumi en una frase que conviene decir o "
    "hacer."
)


def stream_answer(question, profile, history, cfg, notes=()):
    """Pide la respuesta a DeepSeek y la va entregando en trozos (yield)."""
    system = _SYSTEM + "\n\nPerfil del candidato:\n" + profile
    if notes:
        system += (
            "\n\nNotas que el candidato agrego durante esta entrevista "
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
