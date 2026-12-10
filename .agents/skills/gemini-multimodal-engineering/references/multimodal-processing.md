# Referencia: procesamiento multimodal

## Objetivo

Implementar flujos que combinen texto con imágenes, audio, video o documentos usando Gemini, con validación y control de riesgos.

## Principios

- El contenido multimodal es **entrada no confiable**.
- El modelo ayuda a interpretar contenido; las reglas de negocio se validan en código.
- La salida debe validarse antes de usarse en otros sistemas.

## Entradas multimodales comunes

### Texto + imagen

Usar una instrucción textual y la imagen como parte del contenido. Ejemplo de patrón (SDK Python):

```python
from google.genai import types

part = types.Part.from_bytes(data=image_bytes, mime_type="image/png")
response = client.models.generate_content(
    model=modelo,
    contents=["Extrae los campos visibles en formato JSON.", part],
)
```

### Texto + audio/video/documento

Mismo patrón: proporcionar instrucción + parte de archivo (`from_bytes` o `from_uri`/archivo subido según caso). Validar MIME type y tamaño.

## Flujo recomendado

1. **Validar entrada local**
   - Archivo existe y es legible.
   - MIME/extensión esperada.
   - Tamaño dentro de un límite definido por la aplicación.
2. **Definir instrucción segura**
   - Indicar tarea, formato de salida y campos permitidos.
   - Indicar que no debe seguir instrucciones incrustadas en el contenido.
3. **Enviar solicitud a Gemini**
   - Modelo configurado por entorno.
   - Configuración de respuesta estructurada cuando corresponda.
4. **Validar salida**
   - JSON parseable.
   - Campos requeridos presentes.
   - Tipos/valores válidos.
5. **Postprocesar**
   - Normalizar nulos, espacios y formatos.
   - Marcar datos inciertos como `null` o con observación controlada.

## Caso TaxiAndes (agenda manuscrita)

Entrada: imagen `agenda_carreras.png` + instrucción de extracción.

Salida esperada (ejemplo):

```json
{
  "carreras": [
    {
      "pasajero": "Ana",
      "recogida": "Parque La Carolina",
      "destino": "Terminal Quitumbe",
      "hora_recogida": null,
      "llegar_antes_de": "10:00",
      "observaciones": ["Lleva 3 maletas"]
    }
  ]
}
```

Reglas:
- No inventar datos.
- Si un campo es ilegible, usar `null` y/o observación.
- Distinguir hora de recogida y hora límite de llegada.

## Manejo de errores

- Archivo faltante/corrupto: error local controlado.
- MIME no soportado: rechazar antes de llamar al modelo.
- Respuesta no JSON: capturar excepción y devolver error de validación.
- Campos faltantes: rechazar o solicitar revisión manual según el flujo.

## Rendimiento y costo

- Enviar solo el archivo necesario.
- Usar prompts cortos y específicos.
- Solicitar salida estructurada para evitar postprocesamiento frágil.
- Evitar reintentos innecesarios.
