# Referencia: salida estructurada y function calling

## Salida estructurada (JSON)

Usar salida estructurada cuando otro componente consumirá la respuesta.

### Beneficios

- Reduce ambigüedad.
- Facilita validación automática.
- Mejora la integración con agentes y herramientas.

### Patrón con `response_json_schema`

El SDK de Python permite configurar `response_mime_type` y `response_json_schema` (o esquema equivalente soportado por la API/modelo).

```python
from google import genai
from google.genai import types

schema = {
    "type": "object",
    "properties": {
        "resumen": {"type": "string"},
        "prioridad": {"type": "string", "enum": ["alta", "media", "baja"]},
    },
    "required": ["resumen", "prioridad"],
}

response = client.models.generate_content(
    model=modelo,
    contents="Analiza el texto y clasifica la prioridad.",
    config=types.GenerateContentConfig(
        response_mime_type="application/json",
        response_json_schema=schema,
    ),
)
```

### Validación posterior

Aunque se solicite JSON schema, siempre validar en código:

- Parseo JSON.
- Campos obligatorios.
- Tipos y enums.
- Reglas de dominio.

## Function calling

Function calling permite que el modelo devuelva una propuesta de llamada a función (nombre y argumentos), según declaraciones proporcionadas.

### Patrón seguro

1. Declarar funciones con nombre, descripción y esquema de parámetros.
2. Enviar herramientas al modelo.
3. Inspeccionar `function_call` devuelto.
4. **Validar argumentos** (tipos, rangos, permisos, existencia de recursos).
5. Ejecutar solo funciones permitidas por la aplicación.
6. Devolver el resultado al modelo si el flujo lo requiere.

### Reglas de seguridad

- No ejecutar funciones no permitidas.
- No ejecutar comandos del sistema basados en argumentos del modelo.
- No usar function calling para acciones destructivas en esta skill.
- Registrar llamadas aprobadas/rechazadas.
- Mantener una lista de funciones permitidas (allowlist).

### Ejemplo conceptual

```python
tool = types.Tool(
    function_declarations=[
        {
            "name": "obtener_tarifa",
            "description": "Consulta una tarifa por tipo",
            "parameters": {
                "type": "object",
                "properties": {"tipo": {"type": "string"}},
                "required": ["tipo"],
            },
        }
    ]
)
```

La función real `obtener_tarifa` debe ser implementada por la aplicación y validar entradas antes de ejecutarse.
