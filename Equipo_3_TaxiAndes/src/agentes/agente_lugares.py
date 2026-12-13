# ==============================================================================
# ARCHIVO: src/agentes/agente_lugares.py
# FUNCIÓN: Agente 2 (Lugares) - Geocodificación semántica y desambiguación
# ==============================================================================
import json
from langchain_core.tools import tool

from src.config import (
    COL_LUGARES,
    DEFAULT_TOP_K_LUGARES,
    UMBRAL_AMBIGUEDAD_LUGARES,
    UMBRAL_DISTANCIA_MAX_LUGARES,
)
from src.rag.indexer import GeminiEmbeddingFunction, obtener_cliente_chroma


# --- 1. BÚSQUEDA SEMÁNTICA Y DETECCIÓN DE AMBIGÜEDAD ---
def buscar_lugar_rag(
    consulta: str,
    tipo_filtro: str | None = None,
    top_k: int = DEFAULT_TOP_K_LUGARES,
) -> dict:
    client = obtener_cliente_chroma()
    embed_fn_query = GeminiEmbeddingFunction(task_type="RETRIEVAL_QUERY")
    coleccion = client.get_collection(name=COL_LUGARES, embedding_function=embed_fn_query)

    where_clause = {"categoria": tipo_filtro} if tipo_filtro else None

    resultados = coleccion.query(
        query_texts=[consulta],
        n_results=top_k,
        where=where_clause,
        include=["documents", "metadatas", "distances"],
    )

    metas = resultados["metadatas"][0] if resultados["metadatas"] else []
    dists = resultados["distances"][0] if resultados["distances"] else []

    # Control: Sin coincidencias dentro del umbral de similitud
    if not metas or dists[0] > UMBRAL_DISTANCIA_MAX_LUGARES:
        return {
            "estado": "NO_ENCONTRADO",
            "mensaje": f"No se encontró un lugar registrado en Quito que coincida con '{consulta}'. Solicita una referencia más exacta o calle principal.",
            "candidatos": [],
        }

    candidatos = []
    for meta, dist in zip(metas, dists):
        candidatos.append({
            "codigo": meta["codigo"],
            "nombre": meta["nombre"],
            "categoria": meta["categoria"],
            "parroquia": meta["parroquia"],
            "sector": meta["sector"],
            "referencia": meta["referencia"],
            "latitud": meta["latitud"],
            "longitud": meta["longitud"],
            "distancia_coseno": round(dist, 4),
        })

    # Control: Desambiguación si los 2 mejores resultados son muy cercanos
    if len(candidatos) >= 2:
        brecha = candidatos[1]["distancia_coseno"] - candidatos[0]["distancia_coseno"]
        if brecha < UMBRAL_AMBIGUEDAD_LUGARES:
            opciones_txt = "\n".join(
                f"- [{c['codigo']}] {c['nombre']} (Sector: {c['sector']}, Ref: {c['referencia']})"
                for c in candidatos[:2]
            )
            return {
                "estado": "AMBIGUO",
                "mensaje": (
                    f"Existen dos lugares muy similares para '{consulta}'. "
                    f"Pide al usuario que confirme cuál corresponde:\n{opciones_txt}"
                ),
                "candidatos": candidatos[:2],
            }

    mejor = candidatos[0]
    return {
        "estado": "ENCONTRADO",
        "lugar": mejor,
    }


# --- 2. HERRAMIENTA LANGCHAIN PARA EL ORQUESTADOR ---
@tool
def herramienta_lugares(consulta: str, solo_estacionamientos: bool = False) -> str:
    """
    Ubica paradas/estacionamientos de taxis o puntos de recogida/destino en Quito.
    Devuelve JSON con estado ('ENCONTRADO', 'AMBIGUO' o 'NO_ENCONTRADO') y coordenadas exactas
    (latitud, longitud) desde metadata. Si estado es 'AMBIGUO', debes pedir aclaración al usuario.
    """
    filtro = "estacionamiento_taxi" if solo_estacionamientos else None
    resultado = buscar_lugar_rag(consulta=consulta, tipo_filtro=filtro)
    return json.dumps(resultado, ensure_ascii=False, indent=2)
