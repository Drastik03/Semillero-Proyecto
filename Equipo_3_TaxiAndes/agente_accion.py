"""Agente de Acción - TaxiAndes (Equipo 3, GuayasIA).

Registra cada carrera con su cobro en `registro_carreras.txt`, validando los
datos obligatorios de la sección 8 del Reglamento de Operación. Si falta o es
inválido algún dato, NO registra y devuelve qué falta (sistema de control).
"""
import os
import re
from datetime import datetime

from langchain.agents import create_agent
from langchain.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import InMemorySaver

RUTA_REGISTRO = "registro_carreras.txt"

# Sección 8 del Reglamento: si falta cualquiera, la carrera no puede registrarse.
CAMPOS_OBLIGATORIOS = {
    "pasajero": "nombre del pasajero",
    "recogida": "punto de recogida",
    "destino": "destino",
    "hora_inicio": "hora de inicio (HH:MM)",
    "km": "kilómetros recorridos",
    "minutos_espera": "minutos de espera (0 si no hubo)",
    "tipo_tarifa": "tipo de tarifa (diurna, nocturna o fija)",
    "valor_cobrado": "valor cobrado en USD",
}

TIPOS_TARIFA = ("diurna", "nocturna", "fija")
MINIMA = {"diurna": 1.45, "nocturna": 1.75}  # Ordenanza, sección 4
_RE_HORA = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
TARIFA_FIJA = 26.00  # Ordenanza sección 5: tarifa fija aeropuerto
ESPERA_CANCELACION = 10  # Reglamento sección 4: espera máxima antes de cancelar
MAX_CARRERAS_TURNO = 6   # Reglamento sección 2


def _es_nocturna(hora: str) -> bool:
    """Ordenanza sección 3: nocturna de 19:00 a 05:59."""
    h = int(hora.split(":")[0])
    return h >= 19 or h < 6


def _carreras_registradas(fecha: str) -> int:
    """Cuenta las carreras ya registradas en la fecha dada (AAAA-MM-DD)."""
    if not os.path.exists(RUTA_REGISTRO):
        return 0
    with open(RUTA_REGISTRO, encoding="utf-8") as f:
        return sum(1 for linea in f if linea.startswith(fecha))


def validar_carrera(datos: dict) -> list[str]:
    """Devuelve la lista de problemas encontrados (vacía si todo está bien)."""
    problemas = []

    # 1. Campos obligatorios presentes (0 es un valor válido en minutos_espera)
    for campo, descripcion in CAMPOS_OBLIGATORIOS.items():
        valor = datos.get(campo)
        if valor is None or (isinstance(valor, str) and not valor.strip()):
            problemas.append(f"Falta '{campo}': {descripcion}.")

    # 2. Formato y rango de los presentes
    hora = datos.get("hora_inicio")
    hora_ok = bool(hora) and bool(_RE_HORA.match(str(hora).strip()))
    if hora and not hora_ok:
        problemas.append("'hora_inicio' debe tener formato HH:MM (24 h), ej. 08:30.")

    km = datos.get("km")
    if km is not None and km <= 0:
        problemas.append("'km' debe ser mayor que 0.")

    espera = datos.get("minutos_espera")
    if espera is not None and espera < 0:
        problemas.append("'minutos_espera' no puede ser negativo.")

    tipo = (datos.get("tipo_tarifa") or "").strip().lower()
    if tipo and tipo not in TIPOS_TARIFA:
        problemas.append("'tipo_tarifa' debe ser diurna, nocturna o fija.")

    cobro = datos.get("valor_cobrado")
    if cobro is not None:
        if cobro <= 0:
            problemas.append("'valor_cobrado' debe ser mayor que 0.")
        elif abs(round(cobro / 0.05) * 0.05 - cobro) > 1e-6:
            problemas.append("'valor_cobrado' debe estar redondeado a 5 centavos.")

    # 3. Coherencia con el tarifario
    descuento = bool(datos.get("descuento"))
    cancelada = bool(datos.get("cancelada"))

    if hora_ok and tipo in MINIMA:
        esperada = "nocturna" if _es_nocturna(hora.strip()) else "diurna"
        if tipo != esperada:
            problemas.append(
                f"A las {hora.strip()} corresponde tarifa {esperada}, no {tipo} "
                "(la tarifa se define por la hora en que el pasajero sube)."
            )

    if tipo == "fija":
        # Ordenanza sección 5: valor fijo y sin descuento
        if descuento:
            problemas.append("La tarifa fija (aeropuerto) no admite descuento.")
        if cobro is not None and abs(cobro - TARIFA_FIJA) > 1e-6:
            problemas.append(f"La tarifa fija es de USD {TARIFA_FIJA:.2f}.")
    elif tipo in MINIMA and cobro is not None:
        if descuento:
            # Ordenanza sección 7: nunca menor a la mitad de la carrera mínima
            piso = MINIMA[tipo] / 2
            if cobro < piso - 1e-6:
                problemas.append(
                    f"Con descuento, el valor no puede ser menor a la mitad de la "
                    f"carrera mínima (USD {piso:.3f})."
                )
        elif cobro < MINIMA[tipo] - 1e-6:
            problemas.append(
                f"El cobro es menor que la carrera mínima {tipo} (USD {MINIMA[tipo]:.2f})."
            )

    # Reglamento sección 4: cancelación tras más de 10 minutos de espera
    if cancelada:
        if espera is not None and espera <= ESPERA_CANCELACION:
            problemas.append(
                f"Solo se puede cancelar tras más de {ESPERA_CANCELACION} minutos de espera."
            )
        if (tipo in MINIMA and cobro is not None and not descuento
                and abs(cobro - MINIMA[tipo]) > 1e-6):
            problemas.append(
                f"Una carrera cancelada se cobra con la carrera mínima {tipo} "
                f"(USD {MINIMA[tipo]:.2f})."
            )
    return problemas


@tool
def registrar_carrera(
    pasajero: str | None = None,
    recogida: str | None = None,
    destino: str | None = None,
    hora_inicio: str | None = None,
    km: float | None = None,
    minutos_espera: float | None = None,
    tipo_tarifa: str | None = None,
    valor_cobrado: float | None = None,
    descuento: bool = False,
    cancelada: bool = False,
    observaciones: str | None = None,
) -> str:
    """Registra una carrera terminada con su cobro en registro_carreras.txt.

    Datos obligatorios (Reglamento, sección 8): pasajero, recogida, destino,
    hora_inicio (HH:MM), km, minutos_espera (0 si no hubo), tipo_tarifa
    (diurna, nocturna o fija) y valor_cobrado (USD, ya calculado con la tool
    de cobro; no lo inventes). Si falta alguno, la tool NO registra y devuelve
    qué falta: pídeselo al usuario. Opcionales: descuento, observaciones y
    cancelada (True si el pasajero no llegó tras más de 10 minutos de espera).
    """
    datos = {
        "pasajero": pasajero,
        "recogida": recogida,
        "destino": destino,
        "hora_inicio": hora_inicio,
        "km": km,
        "minutos_espera": minutos_espera,
        "tipo_tarifa": tipo_tarifa,
        "valor_cobrado": valor_cobrado,
        "descuento": descuento,
        "cancelada": cancelada,
    }
    problemas = validar_carrera(datos)
    if problemas:
        return "NO REGISTRADO. Corrige lo siguiente:\n- " + "\n- ".join(problemas)

    hoy = datetime.now().strftime("%Y-%m-%d")
    if _carreras_registradas(hoy) >= MAX_CARRERAS_TURNO:
        return (
            f"NO REGISTRADO. Ya hay {MAX_CARRERAS_TURNO} carreras registradas hoy "
            "(máximo por turno, Reglamento §2)."
        )

    marca = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    linea = (
        f"{marca} | pasajero={pasajero.strip()} | recogida={recogida.strip()} | "
        f"destino={destino.strip()} | hora_inicio={hora_inicio.strip()} | "
        f"km={km:.2f} | espera_min={minutos_espera:g} | "
        f"tarifa={tipo_tarifa.strip().lower()} | "
        f"descuento={'si' if descuento else 'no'} | "
        f"cancelada={'si' if cancelada else 'no'} | valor_usd={valor_cobrado:.2f}"    
    )
    if observaciones:
        linea += f" | obs={observaciones.strip()}"

    with open(RUTA_REGISTRO, "a", encoding="utf-8") as f:
        f.write(linea + "\n")
    return f"REGISTRADO en {RUTA_REGISTRO}: {pasajero.strip()} - USD {valor_cobrado:.2f}"


SYSTEM_PROMPT = """Rol: eres el agente de registro de TaxiAndes.
Tarea: registrar carreras terminadas usando la tool `registrar_carrera`.
Reglas:
- Nunca inventes datos ni calcules el cobro tú mismo: usa solo los valores que
  te da el usuario o el agente de cobro.
- Si falta algún dato obligatorio (pasajero, recogida, destino, hora de inicio,
  km, minutos de espera, tipo de tarifa o valor cobrado), NO llames a la tool
  con datos inventados: pregunta al usuario solo por lo que falta.
- Si la tool responde "NO REGISTRADO", explica qué falta o qué está mal y pídelo.
- Si el pasajero no llegó tras más de 10 minutos de espera, usa cancelada=True.
- Tras registrar, confirma en una frase con pasajero y valor cobrado.
Ejemplos:
Usuario: Registra a Luis, de La Floresta al Mercado Central, 08:30, 5.2 km.
Agente: (faltan datos; no llama a la tool) Me falta: minutos de espera, tipo de tarifa (diurna, nocturna o fija) y valor cobrado. ¿Me los indicas?

Usuario: Sin espera, diurna, 2.60.
Agente: (llama a la tool con todos los datos) Listo: carrera de Luis registrada por USD 2,60.

Usuario: Registra a Ana, de Parque La Carolina a Terminal Quitumbe, 19:05, 12 km, sin espera, tarifa diurna, 5.00.
Agente: (la tool responde NO REGISTRADO) A las 19:05 corresponde tarifa nocturna, no diurna. ¿La corrijo a nocturna y me confirmas el valor cobrado?
Formato: respuestas cortas, en español."""


def crear_agente_accion():
    """Agente de Acción autónomo (para pruebas). El orquestador puede reutilizar
    `registrar_carrera` directamente como tool."""
    llm = ChatGoogleGenerativeAI(model="gemini-3.1-flash-lite", temperature=0)
    return create_agent(
        model=llm,
        tools=[registrar_carrera],
        system_prompt=SYSTEM_PROMPT,
        checkpointer=InMemorySaver(),
    )

def texto(mensaje) -> str:
        """Extrae solo el texto de la respuesta (Gemini devuelve bloques)."""
        c = mensaje.content
        if isinstance(c, str):
            return c
        return "".join(b.get("text", "") for b in c if isinstance(b, dict))


if __name__ == "__main__":
    assert os.getenv("GOOGLE_API_KEY"), "Falta GOOGLE_API_KEY en el entorno."
    agente = crear_agente_accion()
    cfg = {"configurable": {"thread_id": "prueba-1"}}

    for msg in [
        "Registra la carrera de Luis: de La Floresta al Mercado Central, 08:30, 5.2 km.",
        "No hubo espera, tarifa diurna, cobré 2.60 dólares.",
    ]:
        r = agente.invoke({"messages": [("user", msg)]}, cfg)
        print("Usuario:", msg)
        print("Agente:", texto(r["messages"][-1]), "\n")
