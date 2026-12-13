# ==============================================================================
# ARCHIVO: src/rag/indexer.py
# FUNCIÓN: Embeddings con control de cuota (100 RPM) y reanudación en ChromaDB
# ==============================================================================
import time
import chromadb
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings
from google import genai
from google.genai import errors, types

from src.config import (
    COL_LUGARES,
    COL_NORMATIVA,
    DIR_BASE_CONOCIMIENTO,
    DIR_CHROMA,
    DIR_DATOS_MAPA,
    EMBEDDING_MODEL,
    GEMINI_API_KEY,
)
from src.rag.parsers import parsear_fichas_lugares, parsear_normativa_por_seccion


class GeminiEmbeddingFunction(EmbeddingFunction[Documents]):
    def __init__(self, task_type: str = "RETRIEVAL_DOCUMENT"):
        self.client = genai.Client(
            api_key=GEMINI_API_KEY,
            http_options=types.HttpOptions(api_version="v1beta"),
        )
        self.task_type = task_type

    def _embed_con_reintento(self, texto: str) -> list[float]:
        for intento in range(1, 6):
            try:
                res = self.client.models.embed_content(
                    model=EMBEDDING_MODEL,
                    contents=texto,
                    config=types.EmbedContentConfig(task_type=self.task_type),
                )
                return res.embeddings[0].values
            except errors.ClientError as e:
                if e.code == 429 and intento < 5:
                    print("[CUOTA 429] Límite por minuto alcanzado. Esperando 35s para continuar...")
                    time.sleep(35)
                    continue
                raise
        raise RuntimeError("No se pudo generar el embedding tras 5 reintentos.")

    def __call__(self, input: Documents) -> Embeddings:
        textos = list(input)
        if not textos:
            return []

        # Si es una consulta individual (RETRIEVAL_QUERY), responde sin pausa artificial
        if len(textos) == 1:
            return [self._embed_con_reintento(textos[0])]

        # Si es indexación por lotes, regula a ~75 req/min para respetar el Free Tier (100 RPM)
        vectores: Embeddings = []
        for idx, t in enumerate(textos):
            vectores.append(self._embed_con_reintento(t))
            if idx < len(textos) - 1:
                time.sleep(0.75)
        return vectores


def obtener_cliente_chroma() -> chromadb.PersistentClient:
    DIR_CHROMA.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(DIR_CHROMA))


def construir_indices(recrear: bool = False) -> None:
    client = obtener_cliente_chroma()
    embed_fn_doc = GeminiEmbeddingFunction(task_type="RETRIEVAL_DOCUMENT")

    # 1. Colección de Normativa
    if recrear:
        try:
            client.delete_collection(COL_NORMATIVA)
        except Exception:
            pass

    col_normativa = client.get_or_create_collection(
        name=COL_NORMATIVA,
        embedding_function=embed_fn_doc,
        metadata={"hnsw:space": "cosine"},
    )

    chunks_normativa = []
    for txt_file in sorted(DIR_BASE_CONOCIMIENTO.glob("*.txt")):
        chunks_normativa.extend(parsear_normativa_por_seccion(txt_file))

    ids_norm_existentes = set(col_normativa.get(include=[])["ids"])
    pendientes_norm = [c for c in chunks_normativa if c["id"] not in ids_norm_existentes]

    if pendientes_norm:
        col_normativa.upsert(
            ids=[c["id"] for c in pendientes_norm],
            documents=[c["texto"] for c in pendientes_norm],
            metadatas=[c["metadata"] for c in pendientes_norm],
        )
    print(f"[OK] Colección '{COL_NORMATIVA}' lista ({col_normativa.count()} secciones en total).")

    # 2. Colección de Lugares y Estacionamientos
    if recrear:
        try:
            client.delete_collection(COL_LUGARES)
        except Exception:
            pass

    col_lugares = client.get_or_create_collection(
        name=COL_LUGARES,
        embedding_function=embed_fn_doc,
        metadata={"hnsw:space": "cosine"},
    )

    chunks_lugares = []
    archivo_est = DIR_DATOS_MAPA / "fichas_estacionamientos_taxis.txt"
    archivo_ref = DIR_DATOS_MAPA / "fichas_lugares_referencia.txt"
    archivo_frec = DIR_DATOS_MAPA / "fichas_lugares_frecuentes.txt"

    if archivo_est.exists():
        chunks_lugares.extend(parsear_fichas_lugares(archivo_est, "estacionamiento_taxi"))
    if archivo_ref.exists():
        chunks_lugares.extend(parsear_fichas_lugares(archivo_ref, "lugar_referencia"))
    if archivo_frec.exists():
        chunks_lugares.extend(parsear_fichas_lugares(archivo_frec, "lugar_frecuente"))

    ids_lug_existentes = set(col_lugares.get(include=[])["ids"])
    pendientes_lug = [c for c in chunks_lugares if c["id"] not in ids_lug_existentes]
    print(f"[INFO] Lugares pendientes por indexar: {len(pendientes_lug)} de {len(chunks_lugares)}.")

    batch_size = 25
    for i in range(0, len(pendientes_lug), batch_size):
        lote = pendientes_lug[i : i + batch_size]
        col_lugares.upsert(
            ids=[c["id"] for c in lote],
            documents=[c["texto"] for c in lote],
            metadatas=[c["metadata"] for c in lote],
        )
        print(f"   -> Guardados {min(i + batch_size, len(pendientes_lug))}/{len(pendientes_lug)} pendientes...")

    print(f"[OK] Colección '{COL_LUGARES}' lista ({col_lugares.count()} lugares en total).")


if __name__ == "__main__":
    construir_indices(recrear=False)
