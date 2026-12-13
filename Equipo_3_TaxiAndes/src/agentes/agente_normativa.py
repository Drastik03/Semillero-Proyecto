# ==============================================================================
# ARCHIVO: src/agentes/agente_normativa.py
# FUNCIÓN: Agente 1 (Normativa) - Consulta RAG de tarifas y reglas con citas
# ==============================================================================
from typing import Any
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI

from src.config import (
    COL_NORMATIVA,
    DEFAULT_TOP_K_NORMATIVA,
    GEMINI_API_KEY,
    LLM_MODEL,
)
from src.rag.indexer import GeminiEmbeddingFunction, obtener_cliente_chroma

# --- 1. PROMPT DE SISTEMA ESTRICTO (SIN ALUCINACIONES) ---
SYSTEM_PROMPT_NORMATIVA = """<role>
Eres el Agente de Normativa de la cooperativa TaxiAndes en Quito.
</role>

<instructions>
Responde consultas sobre tarifas, arranques, carrera mínima, recargos, descuentos, tiempos de espera, prioridades, capacidad vehicular y reglas operativas usando EXCLUSIVAMENTE los fragmentos de contexto proporcionados.
- Cita siempre el documento y el número de sección exacto (ejemplo: [01_Ordenanza_Tarifaria_TaxiAndes.txt - Sección 2]).
- Si la respuesta no aparece explícitamente en los fragmentos recuperados o está fuera del ámbito de TaxiAndes, responde únicamente: "No tengo esa información."
- No inventes valores, porcentajes ni excepciones.
</instructions>"""


def _extraer_texto(contenido: Any) -> str:
    """Extrae texto limpio tanto si AIMessage.content es str como si es list de bloques."""
    if isinstance(contenido, str):
        return contenido.strip()
    if isinstance(contenido, list):
        partes = []
        for bloque in contenido:
            if isinstance(bloque, str):
                partes.append(bloque)
            elif isinstance(bloque, dict) and bloque.get("type") == "text":
                partes.append(bloque.get("text", ""))
        return "\n".join(partes).strip()
    return str(contenido).strip()


# --- 2. MOTOR DE RECUPERACIÓN Y SÍNTESIS NORMATIVA ---
def consultar_normativa_rag(pregunta: str, top_k: int = DEFAULT_TOP_K_NORMATIVA) -> dict:
    client = obtener_cliente_chroma()
    embed_fn_query = GeminiEmbeddingFunction(task_type="RETRIEVAL_QUERY")
    coleccion = client.get_collection(name=COL_NORMATIVA, embedding_function=embed_fn_query)

    resultados = coleccion.query(
        query_texts=[pregunta],
        n_results=top_k,
        include=["documents", "metadatas", "distances"],
    )

    docs = resultados["documents"][0] if resultados["documents"] else []
    metas = resultados["metadatas"][0] if resultados["metadatas"] else []
    dists = resultados["distances"][0] if resultados["distances"] else []

    if not docs:
        return {"respuesta": "No tengo esa información.", "fuentes": []}

    contexto_formateado = []
    fuentes = []
    for doc, meta, dist in zip(docs, metas, dists):
        etiqueta = f"[{meta['documento']} - Sección {meta['seccion']}: {meta['titulo']}]"
        contexto_formateado.append(f"{etiqueta} (distancia={dist:.4f})\n{doc}")
        fuentes.append({
            "documento": meta["documento"],
            "seccion": meta["seccion"],
            "titulo": meta["titulo"],
            "distancia": round(dist, 4),
        })

    llm = ChatGoogleGenerativeAI(
        model=LLM_MODEL,
        google_api_key=GEMINI_API_KEY,
        temperature=0,
    )

    prompt_usuario = (
        f"Contexto normativo recuperado:\n\n"
        f"{'---'.join(contexto_formateado)}\n\n"
        f"Pregunta del conductor/orquestador: {pregunta}"
    )

    respuesta = llm.invoke([
        SystemMessage(content=SYSTEM_PROMPT_NORMATIVA),
        HumanMessage(content=prompt_usuario),
    ])

    return {
        "respuesta": _extraer_texto(respuesta.content),
        "fuentes": fuentes,
    }


# --- 3. HERRAMIENTA LANGCHAIN PARA EL ORQUESTADOR ---
@tool
def herramienta_normativa(pregunta: str) -> str:
    """
    Consulta la Ordenanza Tarifaria y el Reglamento de Operación de TaxiAndes.
    Úsala para resolver dudas sobre tarifas, carrera mínima, descuentos, tiempos de espera,
    recargos, capacidad máxima de pasajeros/maletas, prioridades o requisitos de registro.
    """
    resultado = consultar_normativa_rag(pregunta)
    return resultado["respuesta"]
