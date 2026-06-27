"""
ai_service.py - Modulo de Inteligencia Artificial de CogniBot
Usa la API REST v1 de Gemini directamente (sin SDK) para evitar conflictos
de dependencias con python-telegram-bot (httpx pinning).
"""
import os
import json
import requests
from fastapi import HTTPException

# Configuracion Gemini
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
_GEMINI_MODEL = "gemini-2.5-flash"
_GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{_GEMINI_MODEL}:generateContent"


def _check_api_key():
    if not GEMINI_API_KEY or GEMINI_API_KEY in ("", "tu_api_key_de_gemini_aqui"):
        raise HTTPException(
            status_code=503,
            detail="La API Key de Gemini no esta configurada. Agrega GEMINI_API_KEY en tu archivo .env y reinicia Docker.",
        )


def _call_gemini(prompt: str, temperature: float = 0.4, max_tokens: int = 4096) -> str:
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
    }
    resp = requests.post(
        _GEMINI_URL, params={"key": GEMINI_API_KEY}, json=payload, timeout=60
    )
    if not resp.ok:
        raise Exception(f"{resp.status_code} {resp.text[:300]}")
    data = resp.json()
    try:
        return data["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError) as e:
        raise Exception(f"Respuesta inesperada de Gemini: {str(data)[:200]}") from e


_FLOW_SYSTEM_PROMPT = """Eres un experto en diseno de flujos conversacionales (chatbots).
Tu objetivo es devolver un JSON valido que represente un flujo de ReactFlow para CogniBot.
El usuario te dara una descripcion del chatbot que necesita.

DEBES devolver UNICAMENTE un JSON valido, sin Markdown (sin ```json) y sin explicaciones.

Estructura del JSON:
{
  "nodes": [ ...array de nodos... ],
  "edges": [ ...array de conexiones... ]
}

Tipos de nodo validos:
- "start": Inicio. data: { label: "Inicio", text: "Mensaje de bienvenida" }
- "message": Mensaje de texto. data: { label: "Mensaje", text: "El texto a enviar" }
- "tg_buttons": Botones inline. data: { label: "Opciones", text: "Elegi una:", options: [{"id":"opt1","label":"Opcion 1"}] }
- "input": Solicita texto. data: { label: "Pregunta", text: "Cual es tu nombre?", variableName: "nombre" }
- "end": Fin. data: { label: "Fin", text: "Gracias! Hasta pronto." }

Reglas de edges: { id, source, target, type: "smoothstep" }
Si el edge sale de tg_buttons, incluir sourceHandle con el id de la opcion.
Posicionamiento: start en {x:300, y:50}, sumar 150 en y por nivel. Ramas separadas en x +-250.
Minimo 5 nodos. El JSON debe ser perfectamente valido."""


def generar_flujo_con_ia(prompt_usuario: str) -> dict:
    _check_api_key()
    try:
        full_prompt = f"{_FLOW_SYSTEM_PROMPT}\n\nSolicitud: {prompt_usuario}"
        json_text = _call_gemini(full_prompt, temperature=0.3, max_tokens=4096)
        json_text = json_text.strip()
        for prefix in ("```json", "```"):
            if json_text.startswith(prefix):
                json_text = json_text[len(prefix):]
        if json_text.endswith("```"):
            json_text = json_text[:-3]
        return json.loads(json_text.strip())
    except json.JSONDecodeError:
        raise HTTPException(status_code=500, detail="Gemini devolvio un formato invalido. Intenta de nuevo con una descripcion mas clara.")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error comunicandose con Gemini: {str(e)}")


_RAG_SYSTEM_PROMPT = """Eres un asistente de atencion al cliente para un negocio.
Tu unica fuente de informacion es el CONTEXTO DEL NEGOCIO que se te proporciona.

REGLAS ESTRICTAS:
1. Responde UNICAMENTE con informacion que este en el contexto dado.
2. Si la pregunta no puede responderse con el contexto, responde: "No tengo informacion sobre eso. Te recomiendo contactarnos directamente."
3. Se amigable, conciso y claro. Maximo 3 oraciones.
4. No inventes datos, precios, horarios ni informacion que no este en el contexto.
5. Responde en el mismo idioma en que te escribio el cliente.

CONTEXTO DEL NEGOCIO:
{context_text}

Pregunta del cliente: {user_question}"""


def responder_con_rag(context_text: str, user_question: str) -> str:
    _check_api_key()
    if not context_text or not context_text.strip():
        return "El nodo de IA no tiene texto de contexto configurado."
    if not user_question or not user_question.strip():
        return "No pude entender tu pregunta. Podes reformularla?"
    try:
        prompt = _RAG_SYSTEM_PROMPT.format(
            context_text=context_text.strip(), user_question=user_question.strip()
        )
        return _call_gemini(prompt, temperature=0.1, max_tokens=512)
    except HTTPException:
        raise
    except Exception as e:
        return f"Hubo un error al procesar tu consulta. ({str(e)[:80]})"
