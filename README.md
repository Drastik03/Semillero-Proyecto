# Proyecto Semillero - Grupo GuayasIA

Este es el repositorio del proyecto del semillero del grupo GuayasIA.

Repositorio en GitHub: [Drastik03/Semillero-Proyecto](https://github.com/Drastik03/Semillero-Proyecto).

Proyecto final del Semillero de Inteligencia Artificial: desarrollo de un asistente conversacional que planifica rutas sobre el mapa real de Quito.

## Equipo 3 - TaxiAndes

El asistente de TaxiAndes utiliza LangChain y Google Gemini para coordinar agentes especializados que consultan la normativa, ubican destinos y optimizan el recorrido del conductor.

### Requisitos principales

- Construir los agentes con LangChain y Google Gemini como LLM y proveedor de embeddings.
- Crear una colección independiente de Chroma para la normativa, usando los archivos `.txt` de `base_conocimiento/`.
- Crear una colección independiente de Chroma para los lugares, usando una ficha por lugar y almacenando la latitud y longitud en la metadata.
- Calcular las rutas mediante una tool propia con Dijkstra, el grafo de calles y el algoritmo correspondiente a TaxiAndes. El LLM no debe inventar distancias ni rutas.
- Incluir como mínimo el agente multimodal de imagen o el agente de acción.
- Entregar el código fuente, este README y un video de máximo 10 minutos con la participación de todos los integrantes.

Las exposiciones comienzan la semana del **14 al 18 de diciembre de 2026**.

## Estructura del proyecto

```text
GuayasIA/
├── 00_Lineamientos_Generales.md
├── README.md
└── Equipo_3_TaxiAndes/
    ├── Enunciado_TaxiAndes.md
    ├── base_conocimiento/   # normativa para el agente RAG
    ├── datos_mapa/          # fichas de lugares y grafo de calles
    └── imagenes/            # imagen de prueba de la agenda
```

## Abrir y ejecutar el proyecto en Google Colab

El desarrollo debe guardarse como un notebook Jupyter con extensión `.ipynb`.

El notebook inicial del equipo es [Proyecto_TaxiAndes.ipynb](./Equipo_3_TaxiAndes/Proyecto_TaxiAndes.ipynb). Contiene el encabezado, los integrantes y la configuración inicial para Google Colab.

### 1. Abrir el notebook desde GitHub

1. Abra el repositorio en GitHub.
2. Seleccione el archivo `.ipynb` ubicado dentro de `Equipo_3_TaxiAndes/`.
3. Haga clic en **Open in Colab** si el repositorio tiene habilitado ese enlace.
4. Si no aparece el enlace, abra Colab en `https://colab.research.google.com/` y use **GitHub** en el selector de orígenes para introducir la URL del repositorio o del notebook.

También puede descargar el repositorio como ZIP:

1. En GitHub, haga clic en **Code** y después en **Download ZIP**.
2. En Colab, haga clic en **Archivo → Subir notebook**.
3. Seleccione el archivo `.ipynb`.
4. En el panel izquierdo de Colab, use el icono de archivos y cargue la carpeta completa del proyecto o monte Google Drive.

### 2. Preparar los archivos

Desde una celda de Colab, clone el repositorio:

```python
!git clone https://github.com/Drastik03/Semillero-Proyecto.git
%cd /content/Semillero-Proyecto/Equipo_3_TaxiAndes
```

Si el archivo `.ipynb` se abre por separado, antes de ejecutar las rutas use:

```python
from google.colab import files

uploaded = files.upload()
```

También puede subir el directorio completo desde la interfaz de archivos de Colab.

### 3. Configurar la API key de Google

No agregue la clave al notebook ni al repositorio.

En Colab, active los secretos del panel izquierdo y cree `GOOGLE_API_KEY` con la clave de Google AI Studio. Después, cargue la clave desde el notebook:

```python
import os
from google.colab import userdata

os.environ["GOOGLE_API_KEY"] = userdata.get("GOOGLE_API_KEY")
```

Como alternativa, puede configurar una variable de entorno en una celda antes de ejecutar el proyecto:

```python
import os

os.environ["GOOGLE_API_KEY"] = "SU_CLAVE_AQUI"
```

Esta última opción debe usarse únicamente de forma temporal y la clave no debe quedar guardada en el notebook ni confirmarse al repositorio.

### 4. Instalar dependencias

Ejecute al inicio del notebook:

```python
%pip install langchain langchain-google-genai langchain-chroma chromadb osmnx networkx folium pillow
```

### 5. Ejecutar el proyecto

1. Seleccione **Entorno de ejecución → Cambiar tipo de entorno de ejecución**.
2. Elija Python y el acelerador deseado.
3. Ejecute las celdas en orden con **Entorno de ejecución → Ejecutar todas**.
4. Verifique que el notebook pueda leer:
   - `base_conocimiento/`
   - `datos_mapa/`
   - `imagenes/`
5. Reinicie el entorno si cambia una dependencia y vuelva a ejecutar todas las celdas.
