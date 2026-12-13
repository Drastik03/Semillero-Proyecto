# Proyecto Semillero - Grupo GuayasIA

Este es el repositorio del proyecto del semillero del grupo GuayasIA.

Repositorio en GitHub: [Drastik03/Semillero-Proyecto](https://github.com/Drastik03/Semillero-Proyecto).

Proyecto final del Semillero de Inteligencia Artificial: desarrollo de un asistente conversacional que planifica rutas sobre el mapa real de Quito.

## Equipo 3 - TaxiAndes

El asistente de TaxiAndes utiliza LangChain y Google Gemini para coordinar agentes especializados que consultan la normativa, ubican destinos y optimizan el recorrido del conductor.

## Integrantes

- Veas Noboa Johan
- Mosquera Vergara George
- Ponce Castro Jonathan
- Lara Mazzini Kevin


## Enlace del video explicativo de TaxiAndes:

https://1drv.ms/v/c/b8e2c928d6693399/IQDvDxvMgGDITJAWdu9k3K4KAegIGmel2Z2wTSFkkGcxg6Q?e=IPGeMi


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

## Arquitectura

```mermaid
flowchart LR
    U[Conductor] --> O[Orquestador TaxiAndes]
    O --> M[Agente multimodal<br/>agenda manuscrita]
    O --> N[Agente de Normativa]
    O --> L[Agente de Lugares]
    O --> R[Agente de Rutas]
    O --> C[Herramienta de Cobro]
    O --> A[Agente de Acción]
    N --> V[(Chroma<br/>normativa)]
    L --> W[(Chroma<br/>lugares)]
    R --> G[(Grafo vial GraphML<br/>NetworkX / OSMnx)]
    A --> F[(registro_carreras.txt)]
```

### Agentes y herramientas

| Componente | Responsabilidad |
|---|---|
| Orquestador (`Proyecto_TaxiAndes.ipynb`) | Mantiene los turnos con un `InMemorySaver` compartido y el mismo `thread_id`; delega consultas a las tools. |
| Multimodal | Extrae agenda manuscrita a JSON con esquema fijo y valida campos; no inventa información ilegible. |
| Normativa | Recupera secciones de ordenanza/reglamento y responde con citas. |
| Lugares | Recupera fichas, devuelve coordenadas desde metadata y pide aclaración cuando hay ambigüedad. |
| Rutas (`ordenar_carreras_taxiandes`) | Usa fuerza bruta para hasta seis carreras y compara con vecino más cercano y agenda original; el grafo se procesa localmente. |
| Cobro (`calcular_cobro_local`) | Aplica tarifa por hora, espera por minuto, mínimos, recargos, descuentos y redondeo sin delegar aritmética al LLM. |
| Acción | Valida y registra carreras terminadas, sin inventar datos obligatorios. |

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


### Tokens y costo

El orquestador cuenta por API los tokens consumidos por el modelo. La medición exacta necesita ejecutar la celda con una API key configurada; no se registra aquí un valor simulado.

## Experimentos

### `top_k=1` frente a `top_k=3`

La salida guardada del experimento en `agente1_y_2.ipynb` consulta simultáneamente el descuento por discapacidad y la velocidad de planificación:

| `top_k` | Secciones recuperadas | Resultado observado |
|---:|---|---|
| 1 | Ordenanza §5 | “No tengo esa información”; faltaron las secciones de descuento y velocidad. |
| 3 | Ordenanza §§5 y 7; Reglamento §5 | Respondió ambas preguntas con citas. |

Para esa consulta compuesta rindió mejor `top_k=3`. Es una sola ejecución guardada, no una evaluación estadística; un `top_k` mayor también puede traer ruido y más contexto.

### Fuerza bruta frente a vecino más cercano

La celda de `Proyecto_TaxiAndes.ipynb` se ejecutó sobre las cinco carreras de demostración y el grafo incluido (120 permutaciones); el origen supuesto es la primera recogida de la agenda. El ahorro se calcula frente al orden original: positivo significa menos km vacíos, negativo significa más.

| Método | Orden | Km vacíos | Ahorro vs. agenda | Cumple horarios |
|---|---|---:|---:|---|
| Agenda original | Ana, Luis, Marta, Jorge, Sra. Carmen | 20,88 | 0,00 km | No |
| Fuerza bruta, priorizando horarios/prioridad | Marta, Luis, Ana, Jorge, Sra. Carmen | 31,13 | −10,25 km | Sí |
| Vecino más cercano | Ana, Marta, Jorge, Sra. Carmen, Luis | 19,53 | +1,35 km | No |
| Fuerza bruta, mínimo de km sin restricciones horarias | Luis, Marta, Sra. Carmen, Jorge, Ana | 8,76 | +12,12 km | No |

El plan operativo exacto prioriza no incumplir horarios y respetar prioridades antes de minimizar km; por eso aumenta el recorrido vacío frente a la agenda, que no cumple horarios. El mínimo geométrico y el vecino más cercano reducen km, pero tampoco cumplen los horarios, así que no son alternativas operativas válidas para esta prueba. Tiempos estimados: 14 km/h en hora pico y 22 km/h fuera de pico, sin tiempo de abordaje.

## Datos y limitaciones

- `datos_mapa/fichas_lugares_frecuentes.txt` contiene 25 fichas exportadas del notebook del equipo: 24 existentes más la Basílica del Voto Nacional. Cada ficha documenta OSM (`ox.geocode`) / Geoportal como fuente declarada. Las coordenadas se conservaron de los datos del equipo y **no se revalidaron contra esos servicios durante esta exportación**; verificar antes de uso operativo.
- `fichas_lugares_referencia.txt` se conserva sin cambios.
- `grafo_taxiandes_drive.graphml` cubre el área urbana indicada en el enunciado, no Tababela. Los trayectos urbanos usan caminos reales de NetworkX; aeropuerto usa el supuesto operativo configurable de **35 km y 45 min** fuera del grafo y tarifa fija de **USD 26,00**, sin descuento. Ese tiempo/distancia son supuestos de demo, no mediciones cartográficas.
- Tarifas y normas del proyecto son ficticias para evaluación y no representan tarifas vigentes de Quito.
- El mapa marca en azul los tramos con pasajero, en naranja discontinuo los tramos en vacío y numera las paradas. Una conexión de aeropuerto, fuera del grafo, se dibuja esquemática y se etiqueta como tal.
- Las coordenadas y los nombres recuperados pueden ser incompletos o ambiguos; revisar las advertencias y pedir confirmación antes de despachar.
