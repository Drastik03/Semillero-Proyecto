# ==============================================================================
# ARCHIVO: src/rag/indexer.py
# FUNCIÓN: Generación de embeddings con Gemini e indexación en ChromaDB
# ==============================================================================
import chromadb
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings
from google import genai
from google.genai import types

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


# --- 1. FUNCIÓN DE EMBEDDINGS CON SDK OFICIAL GOOGLE-GENAI ---
class GeminiEmbeddingFunction(EmbeddingFunction[Documents]):
    def __init__(self, task_type: str = "RETRIEVAL_DOCUMENT"):
        if not GEMINI_API_KEY:
            raise RuntimeError("Falta GOOGLE_API_KEY o GEMINI_API_KEY en el entorno.")
        self.client = genai.Client(api_key=GEMINI_API_KEY)
        self.task_type = task_type

    def __call__(self, input: Documents) -> Embeddings:
        response = self.client.models.embed_content(
            model=EMBEDDING_MODEL,
            contents=list(input),
            config=types.EmbedContentConfig(task_type=self.task_type),
        )
        return [emb.values for emb in response.embeddings]


# --- 2. CONEXIÓN PERSISTENTE A CHROMADB ---
def obtener_cliente_chroma() -> chromadb.PersistentClient:
    DIR_CHROMA.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(DIR_CHROMA))


# --- 3. CONSTRUCCIÓN DE COLECCIONES (NORMATIVA Y LUGARES) ---
def construir_indices(recrear: bool = False) -> None:
    client = obtener_cliente_chroma()
    embed_fn_doc = GeminiEmbeddingFunction(task_type="RETRIEVAL_DOCUMENT")

    # A. Indexación de la colección de Normativa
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

    if chunks_normativa:
        col_normativa.upsert(
            ids=[c["id"] for c in chunks_normativa],
            documents=[c["texto"] for c in chunks_normativa],
            metadatas=[c["metadata"] for c in chunks_normativa],
        )
    print(f"[OK] Colección '{COL_NORMATIVA}' indexada con {len(chunks_normativa)} secciones.")

    # B. Indexación de la colección de Lugares y Estacionamientos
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
    archivo_frecuentes = DIR_DATOS_MAPA / "fichas_lugares_frecuentes.txt"

    if archivo_est.exists():
        chunks_lugares.extend(parsear_fichas_lugares(archivo_est, "estacionamiento_taxi"))
    if archivo_ref.exists():
        chunks_lugares.extend(parsear_fichas_lugares(archivo_ref, "lugar_referencia"))
    if archivo_frecuentes.exists():
        chunks_lugares.extend(parsear_fichas_lugares(archivo_frecuentes, "lugar_referencia"))

    # Inserción por lotes de 100 registros
    batch_size = 100
    for i in range(0, len(chunks_lugares), batch_size):
        lote = chunks_lugares[i : i + batch_size]
        col_lugares.upsert(
            ids=[c["id"] for c in lote],
            documents=[c["texto"] for c in lote],
            metadatas=[c["metadata"] for c in lote],
        )
    print(f"[OK] Colección '{COL_LUGARES}' indexada con {len(chunks_lugares)} lugares.")


if __name__ == "__main__":
    construir_indices(recrear=False)
