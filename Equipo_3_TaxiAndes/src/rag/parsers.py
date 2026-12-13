# ==============================================================================
# ARCHIVO: src/rag/parsers.py
# FUNCIÓN: Segmentación (chunking) de normativa por sección y lugares por '---'
# ==============================================================================
import re
from pathlib import Path
from typing import Any


# --- 1. PARSER DE NORMATIVA (CHUNK POR SECCIÓN NUMERADA) ---
def parsear_normativa_por_seccion(ruta_archivo: Path) -> list[dict[str, Any]]:
    contenido = ruta_archivo.read_text(encoding="utf-8").strip()
    patron = re.compile(r"(?m)^(\d+)\.\s+([^\n]+)")
    coincidencias = list(patron.finditer(contenido))

    chunks: list[dict[str, Any]] = []
    if not coincidencias:
        return chunks

    for idx, match in enumerate(coincidencias):
        inicio = match.start()
        fin = coincidencias[idx + 1].start() if idx + 1 < len(coincidencias) else len(contenido)
        texto_seccion = contenido[inicio:fin].strip()
        num_seccion = int(match.group(1))
        titulo_seccion = match.group(2).strip()

        chunks.append({
            "id": f"{ruta_archivo.stem}_sec_{num_seccion}",
            "texto": f"Documento: {ruta_archivo.name}\n{texto_seccion}",
            "metadata": {
                "documento": ruta_archivo.name,
                "seccion": num_seccion,
                "titulo": titulo_seccion,
            },
        })

    return chunks


# --- 2. PARSER DE LUGARES Y ESTACIONAMIENTOS (CHUNK POR FICHA '---') ---
def parsear_fichas_lugares(ruta_archivo: Path, categoria_origen: str) -> list[dict[str, Any]]:
    contenido = ruta_archivo.read_text(encoding="utf-8").strip()
    bloques = [b.strip() for b in contenido.split("---") if b.strip()]

    chunks: list[dict[str, Any]] = []
    for idx, bloque in enumerate(bloques, start=1):
        campos: dict[str, str] = {}
        for linea in bloque.splitlines():
            if ":" in linea:
                clave, valor = linea.split(":", 1)
                campos[clave.strip().upper()] = valor.strip()

        # Validación y conversión de coordenadas numéricas
        lat_raw = campos.get("LATITUD", "").replace(",", ".")
        lon_raw = campos.get("LONGITUD", "").replace(",", ".")
        if not lat_raw or not lon_raw:
            continue

        try:
            latitud = float(lat_raw)
            longitud = float(lon_raw)
        except ValueError:
            continue

        codigo = campos.get("CODIGO") or campos.get("ID") or f"{categoria_origen}_{idx}"
        nombre = campos.get("NOMBRE") or campos.get("OPERADORA") or codigo

        # Aislamiento: LATITUD y LONGITUD van solo a metadata, no al texto vectorizado
        campos_excluidos = {"LATITUD", "LONGITUD"}
        lineas_semanticas = [
            f"{k}: {v}" for k, v in campos.items() if k not in campos_excluidos and v
        ]
        texto_semantico = " | ".join(lineas_semanticas)

        chunks.append({
            "id": f"{ruta_archivo.stem}_{codigo}_{idx}",
            "texto": texto_semantico,
            "metadata": {
                "codigo": codigo,
                "nombre": nombre,
                "categoria": categoria_origen,
                "parroquia": campos.get("PARROQUIA", ""),
                "sector": campos.get("SECTOR", ""),
                "referencia": campos.get("REFERENCIA", ""),
                "latitud": latitud,
                "longitud": longitud,
                "fuente": ruta_archivo.name,
            },
        })

    return chunks
