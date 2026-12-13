# ==============================================================================
# ARCHIVO: src/config.py
# FUNCIÓN: Configuración centralizada de rutas, API Key, modelos y umbrales RAG
# ==============================================================================
import os
from pathlib import Path
from dotenv import load_dotenv

# --- 1. RESOLUCIÓN DE RUTA RAÍZ Y CARGA DE API KEY ---
ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise ValueError("Falta GEMINI_API_KEY en el entorno.")

# --- 2. RUTAS DE DIRECTORIOS DEL PROYECTO ---
DIR_BASE_CONOCIMIENTO = ROOT_DIR / "base_conocimiento"
DIR_DATOS_MAPA = ROOT_DIR / "datos_mapa"
DIR_CHROMA = ROOT_DIR / "chroma_db"

# --- 3. MODELOS OFICIALES DE GEMINI ---
LLM_MODEL = "gemini-3.1-flash-lite"
EMBEDDING_MODEL = "gemini-embedding-2-preview"

# --- 4. NOMBRES DE COLECCIONES EN CHROMADB ---
COL_NORMATIVA = "normativa_taxiandes"
COL_LUGARES = "lugares_quito"

# --- 5. PARÁMETROS DE BÚSQUEDA Y UMBRALES DE DESAMBIGUACIÓN ---
DEFAULT_TOP_K_NORMATIVA = 3
DEFAULT_TOP_K_LUGARES = 3
UMBRAL_DISTANCIA_MAX_LUGARES = 0.45  # Distancia coseno máxima para aceptar un resultado
UMBRAL_AMBIGUEDAD_LUGARES = 0.04     # Diferencia mínima entre top-1 y top-2 para pedir aclaración
