# Referencia: Gemini API y SDK `google-genai`

## Fuentes oficiales

- Documentación Gemini API: https://ai.google.dev/gemini-api/docs
- Documentación SDK Python (`google-genai`): https://googleapis.github.io/python-genai/
- Modelos Gemini: https://ai.google.dev/gemini-api/docs/models
- Inicio rápido / API key (AI Studio): https://ai.google.dev/gemini-api/docs/api-key

> Verificar siempre en la documentación oficial los modelos disponibles, límites y parámetros vigentes. No inventar métodos ni capacidades.

## SDK oficial

El SDK oficial para Python es `google-genai`.

Instalación:

```bash
pip install google-genai
```

Importaciones básicas:

```python
from google import genai
from google.genai import types
```

## Autenticación y cliente

La API key debe obtenerse desde Google AI Studio y configurarse como variable de entorno. No hardcodear credenciales.

```python
import os
from google import genai

api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
if not api_key:
    raise RuntimeError("Falta GEMINI_API_KEY/GOOGLE_API_KEY en el entorno.")

client = genai.Client(api_key=api_key)
```

También es posible usar `genai.Client()` cuando la variable de entorno ya está configurada según la documentación oficial.

## Patrón base de generación de contenido

```python
response = client.models.generate_content(
    model="gemini-2.0-flash",  # usar un modelo disponible en tu cuenta
    contents="Explica qué es un agente multimodal en una frase.",
)
print(response.text)
```

## Capacidades relevantes para agentes multimodales

- **Texto**: generación, resumen, extracción y clasificación.
- **Imagen**: comprensión visual, descripción, OCR/campos visibles, extracción estructurada.
- **Audio**: comprensión/transcripción/análisis según modelo y formato soportado.
- **Video**: comprensión de contenido audiovisual según modelo y formato soportado.
- **Documentos**: procesamiento de PDF/documentos compatibles.
- **Salida estructurada**: JSON/esquema para integración con código.
- **Function calling**: el modelo puede proponer llamadas a funciones declaradas.

## Selección de modelo

- Definir el modelo por configuración (`GEMINI_MODEL`) para evitar cambios de código.
- Confirmar compatibilidad de modalidad (texto/imagen/audio/video/documentos) en la documentación oficial.
- Manejar errores cuando un modelo no esté disponible para la cuenta/proyecto.

## Límites y errores (consideraciones)

- Validar tamaño/formato de archivos antes de enviar.
- Manejar errores de autenticación, permisos, cuota/rate limit, modelo no encontrado y errores de red.
- Implementar reintentos solo para errores transitorios y con backoff; no reintentar credenciales inválidas.
- Registrar mensajes de error sin exponer secretos.

## Buenas prácticas de integración

- Encapsular el cliente Gemini en un módulo/función.
- Separar la construcción del prompt, la llamada al modelo y la validación de respuesta.
- Mantener prompts determinísticos para extracción (instrucciones claras, esquema esperado).
- Tratar toda entrada multimodal como dato no confiable.
