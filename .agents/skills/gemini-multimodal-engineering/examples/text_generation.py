"""Ejemplo: generación de texto con Gemini (SDK oficial google-genai).

Requisitos:
- pip install google-genai
- Variable de entorno: GEMINI_API_KEY (o GOOGLE_API_KEY)

Uso:
    python text_generation.py
"""

from __future__ import annotations

import os
import sys

from google import genai
from google.genai import types


def obtener_api_key() -> str:
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError(
            "No se encontró GEMINI_API_KEY ni GOOGLE_API_KEY en el entorno. "
            "Configura la variable antes de ejecutar."
        )
    return api_key


def generar_texto(prompt: str, modelo: str) -> str:
    if not prompt or not prompt.strip():
        raise ValueError("El prompt no puede estar vacío.")

    cliente = genai.Client(api_key=obtener_api_key())
    respuesta = cliente.models.generate_content(
        model=modelo,
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.2),
    )

    texto = (respuesta.text or "").strip()
    if not texto:
        raise RuntimeError("El modelo no devolvió texto.")
    return texto


def main() -> int:
    modelo = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    prompt = (
        "Explica en 3 puntos breves cómo un agente multimodal puede ayudar "
        "a una cooperativa de taxis a procesar agendas manuscritas."
    )

    try:
        salida = generar_texto(prompt=prompt, modelo=modelo)
        print("=== Respuesta ===")
        print(salida)
        return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
