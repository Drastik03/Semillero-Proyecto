"""
Agente 3 - Rutas (orden de carreras) | TaxiAndes
=================================================
@tool + grafo de calles (OSM) + algoritmo propio.

Qué hace
--------
Dado el punto de salida y una lista de carreras (recogida -> destino), decide en
qué orden hacerlas para MINIMIZAR LOS KM EN VACÍO respetando horarios:
  * km en vacío = salida -> 1ª recogida  +  destino(i) -> recogida(i+1)
  * una carrera a la vez (el taxi no mezcla pasajeros)
  * hora_recogida fija: si llega antes, espera; si llega tarde, es violación
  * llegar_antes_de: hora límite de llegada al destino

Algoritmos (comparación obligatoria del enunciado)
  1. Fuerza bruta (exacta): evalúa las n! órdenes (n <= MAX_FUERZA_BRUTA).
  2. Vecino más cercano (heurística voraz).
  3. Orden original de la agenda (línea base para medir el ahorro).

Lo que NO hace (a propósito): no calcula tarifas. Entrega, por carrera, los km con
pasajero y la hora de inicio que consume `calcular_cobro`. Los precios salen de la
normativa, nunca de este módulo ni del LLM.

Control: si ningún orden cumple todos los horarios, el resultado trae
estado="INFACTIBLE" y el aviso va PRIMERO, antes de la ruta propuesta (la menos mala).
"""
from __future__ import annotations

import itertools
import json
import math
from dataclasses import dataclass, field

import networkx as nx
import numpy as np
from langchain_core.tools import tool

# --------------------------------------------------------------------------
# Parámetros (AJUSTAR con el Reglamento de Operación, sección de velocidades)
# --------------------------------------------------------------------------
RUTA_GRAFO = "datos_mapa/grafo_taxiandes_drive.graphml"
VELOCIDAD_KMH = 25.0        # velocidad media urbana. TODO: tomar del reglamento
MIN_ABORDAJE = 2.0          # min para subir pasajero / bajar en destino. TODO: reglamento
TOLERANCIA_MIN = 5.0        # min de retraso tolerado en una hora de recogida fija. TODO: reglamento
MAX_FUERZA_BRUTA = 8        # 8! = 40 320 órdenes; más allá se usa vecino más cercano
CAPACIDAD_PASAJEROS = 4
MAX_MALETAS_GRANDES = 2


# --------------------------------------------------------------------------
# Utilidades de hora
# --------------------------------------------------------------------------
def _a_min(hhmm: str) -> float:
    h, m = hhmm.strip().split(":")[:2]
    return int(h) * 60 + int(m)


def _a_hhmm(minutos: float) -> str:
    minutos = int(round(minutos))
    return f"{(minutos // 60) % 24:02d}:{minutos % 60:02d}"


def _haversine_km(lat1, lon1, lat2, lon2) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * r * math.asin(math.sqrt(a))


# --------------------------------------------------------------------------
# Grafo de calles
# --------------------------------------------------------------------------
class Calles:
    """Envuelve el grafo OSM: nodo más cercano a una coordenada y km por calle."""

    def __init__(self, G: nx.MultiDiGraph):
        self.G = G
        self.ids = list(G.nodes)
        self.lat = np.array([float(G.nodes[n]["y"]) for n in self.ids])
        self.lon = np.array([float(G.nodes[n]["x"]) for n in self.ids])
        self._cache: dict = {}
        self.sin_ruta = 0  # pares sin camino en el grafo (se usa distancia aérea x 1.4)

    def nodo_cercano(self, lat: float, lon: float):
        dy = self.lat - lat
        dx = (self.lon - lon) * math.cos(math.radians(lat))
        return self.ids[int(np.argmin(dx * dx + dy * dy))]

    def km(self, a, b) -> float:
        if a == b:
            return 0.0
        if a not in self._cache:  # Dijkstra desde a, respeta sentidos de las calles
            self._cache[a] = nx.single_source_dijkstra_path_length(self.G, a, weight="length")
        d = self._cache[a].get(b)
        if d is None:
            self.sin_ruta += 1
            return 1.4 * _haversine_km(self.G.nodes[a]["y"], self.G.nodes[a]["x"],
                                       self.G.nodes[b]["y"], self.G.nodes[b]["x"])
        return d / 1000.0


_CALLES: Calles | None = None


def set_grafo(G: nx.MultiDiGraph) -> None:
    """Permite inyectar un grafo ya cargado (útil en notebooks y pruebas)."""
    global _CALLES
    _CALLES = Calles(G)


def get_calles() -> Calles:
    global _CALLES
    if _CALLES is None:
        import osmnx as ox  # import perezoso: el grafo pesa, se carga una sola vez
        _CALLES = Calles(ox.load_graphml(RUTA_GRAFO))
    return _CALLES


# --------------------------------------------------------------------------
# Simulación de un orden
# --------------------------------------------------------------------------
@dataclass
class Plan:
    orden: list[int]
    tramos: list[dict] = field(default_factory=list)
    km_vacio: float = 0.0
    km_pasajero: float = 0.0
    fin_min: float = 0.0
    violaciones: list[str] = field(default_factory=list)
    tardanza_min: float = 0.0

    @property
    def clave(self):
        # 1) menos violaciones, 2) menos minutos de tardanza, 3) menos km en vacío, 4) termina antes
        # Gancho de prioridades (reglamento sec. 6): añadir aquí una penalización si se requiere.
        return (len(self.violaciones), round(self.tardanza_min, 3),
                round(self.km_vacio, 6), self.fin_min)


def _simular(orden, nodo_origen, t0, carr, km) -> Plan:
    plan = Plan(orden=list(orden))
    t, pos = t0, nodo_origen
    for k in orden:
        c = carr[k]
        km_v = km(pos, c["n_rec"])
        llegada_rec = t + km_v / VELOCIDAD_KMH * 60
        inicio = llegada_rec
        if c["t_rec"] is not None:
            if llegada_rec > c["t_rec"] + TOLERANCIA_MIN:
                tarde = llegada_rec - c["t_rec"]
                plan.violaciones.append(
                    f"{c['pasajero']}: llegaría a la recogida a las {_a_hhmm(llegada_rec)} "
                    f"({tarde:.0f} min tarde para las {_a_hhmm(c['t_rec'])}).")
                plan.tardanza_min += tarde
            inicio = max(llegada_rec, c["t_rec"])  # si llega antes, espera
        inicio += MIN_ABORDAJE
        km_p = km(c["n_rec"], c["n_des"])
        llegada_des = inicio + km_p / VELOCIDAD_KMH * 60
        margen = None
        if c["t_lim"] is not None:
            margen = c["t_lim"] - llegada_des
            if margen < 0:
                plan.violaciones.append(
                    f"{c['pasajero']}: llegaría al destino a las {_a_hhmm(llegada_des)}, "
                    f"{-margen:.0f} min después del límite {_a_hhmm(c['t_lim'])}.")
                plan.tardanza_min += -margen
        plan.tramos.append(dict(
            idx=k, pasajero=c["pasajero"], km_vacio_previo=km_v, km_con_pasajero=km_p,
            llegada_recogida=llegada_rec, inicio_carrera=inicio - MIN_ABORDAJE,
            llegada_destino=llegada_des, margen_min=margen))
        plan.km_vacio += km_v
        plan.km_pasajero += km_p
        t, pos = llegada_des + MIN_ABORDAJE, c["n_des"]
    plan.fin_min = t
    return plan


def _vecino_mas_cercano(nodo_origen, carr, km) -> list[int]:
    pend, pos, orden = set(range(len(carr))), nodo_origen, []
    while pend:
        # más cercano; desempate por la hora límite/fija más temprana
        k = min(pend, key=lambda i: (km(pos, carr[i]["n_rec"]),
                                     carr[i]["t_lim"] or carr[i]["t_rec"] or 1e9))
        orden.append(k)
        pend.remove(k)
        pos = carr[k]["n_des"]
    return orden


# --------------------------------------------------------------------------
# Núcleo (sin LangChain, fácil de testear)
# --------------------------------------------------------------------------
def planificar(origen: dict, carreras: list[dict], hora_salida: str,
               calles: Calles | None = None) -> dict:
    calles = calles or get_calles()
    errores = []
    for i, p in enumerate([origen] + [x for c in carreras for x in (c.get("recogida"), c.get("destino"))]):
        if not isinstance(p, dict) or p.get("lat") is None or p.get("lon") is None:
            errores.append(f"Punto #{i} sin coordenadas (lat/lon): {p}. "
                           "Pide al agente de Lugares que identifique el sitio exacto.")
    if not carreras:
        errores.append("No hay carreras para ordenar.")
    if errores:
        return {"estado": "ERROR", "aviso": " ".join(errores)}

    t0 = _a_min(hora_salida)
    n_origen = calles.nodo_cercano(origen["lat"], origen["lon"])
    carr = []
    for c in carreras:
        carr.append(dict(
            pasajero=c.get("pasajero", "?"),
            recogida=c["recogida"], destino=c["destino"],
            n_rec=calles.nodo_cercano(c["recogida"]["lat"], c["recogida"]["lon"]),
            n_des=calles.nodo_cercano(c["destino"]["lat"], c["destino"]["lon"]),
            t_rec=_a_min(c["hora_recogida"]) if c.get("hora_recogida") else None,
            t_lim=_a_min(c["llegar_antes_de"]) if c.get("llegar_antes_de") else None,
            raw=c))
    n = len(carr)
    km = calles.km

    advertencias = []
    for c in carr:  # capacidad (4 pasajeros, 2 maletas grandes)
        r = c["raw"]
        if (r.get("pasajeros") or 1) > CAPACIDAD_PASAJEROS:
            advertencias.append(f"{c['pasajero']}: {r['pasajeros']} pasajeros superan la capacidad ({CAPACIDAD_PASAJEROS}).")
        if (r.get("maletas_grandes") or 0) > MAX_MALETAS_GRANDES:
            advertencias.append(f"{c['pasajero']}: {r['maletas_grandes']} maletas grandes superan el máximo "
                                f"({MAX_MALETAS_GRANDES}). Preguntar si alguna es de mano o derivar a camioneta.")

    # 1) línea base: orden de la agenda
    p_agenda = _simular(range(n), n_origen, t0, carr, km)
    # 2) vecino más cercano
    p_nn = _simular(_vecino_mas_cercano(n_origen, carr, km), n_origen, t0, carr, km)
    # 3) exacto por fuerza bruta
    if n <= MAX_FUERZA_BRUTA:
        todos = [_simular(o, n_origen, t0, carr, km) for o in itertools.permutations(range(n))]
        p_opt = min(todos, key=lambda p: p.clave)
        min_sin_horarios = min(p.km_vacio for p in todos)  # referencia: ignora horarios
        metodo, evaluados = "fuerza bruta (exacto)", math.factorial(n)
    else:
        min_sin_horarios = None
        p_opt, metodo, evaluados = p_nn, f"vecino más cercano (n={n} > {MAX_FUERZA_BRUTA})", 1
        advertencias.append(f"Con {n} carreras no se usa fuerza bruta; la solución no es garantizada óptima.")

    if calles.sin_ruta:
        advertencias.append(f"{calles.sin_ruta} tramo(s) sin camino en el grafo: se usó distancia aérea x 1.4.")

    factible = not p_opt.violaciones
    salida = {"estado": "OK" if factible else "INFACTIBLE"}
    if not factible:  # el aviso va ANTES de la ruta
        salida["aviso"] = ("Ningún orden cumple todos los horarios. Se muestra el orden con menor "
                           "incumplimiento: " + " | ".join(p_opt.violaciones))

    salida["metodo"] = metodo
    salida["hora_salida"] = hora_salida
    salida["orden_sugerido"] = [dict(
        orden=i + 1,
        pasajero=t["pasajero"],
        recogida=carr[t["idx"]]["recogida"].get("nombre"),
        destino=carr[t["idx"]]["destino"].get("nombre"),
        hora_llegada_recogida=_a_hhmm(t["llegada_recogida"]),
        hora_inicio_carrera=_a_hhmm(t["inicio_carrera"]),  # -> hora_inicio de calcular_cobro
        hora_llegada_destino=_a_hhmm(t["llegada_destino"]),
        km_vacio_previo=round(t["km_vacio_previo"], 2),
        km_con_pasajero=round(t["km_con_pasajero"], 2),  # -> entrada de calcular_cobro
        margen_min=None if t["margen_min"] is None else round(t["margen_min"], 1),
    ) for i, t in enumerate(p_opt.tramos)]
    salida["km_vacio"] = dict(
        optimo=round(p_opt.km_vacio, 2),
        orden_agenda=round(p_agenda.km_vacio, 2),
        vecino_mas_cercano=round(p_nn.km_vacio, 2),
        ahorro_vs_agenda=round(p_agenda.km_vacio - p_opt.km_vacio, 2),
        ahorro_vs_vecino_mas_cercano=round(p_nn.km_vacio - p_opt.km_vacio, 2),
        ordenes_evaluados=evaluados,
        minimo_sin_considerar_horarios=None if min_sin_horarios is None else round(min_sin_horarios, 2),
    )
    if p_agenda.violaciones or p_nn.violaciones:
        advertencias.append(
            "Ojo al comparar km: el orden de la agenda y/o el de vecino más cercano NO cumplen todos los "
            "horarios, por lo que su menor/mayor kilometraje no es una alternativa válida. "
            "El óptimo es el mejor entre los órdenes que sí cumplen.")
    salida["comparacion_ordenes"] = {
        "optimo": [carr[i]["pasajero"] for i in p_opt.orden],
        "agenda": [carr[i]["pasajero"] for i in p_agenda.orden],
        "vecino_mas_cercano": [carr[i]["pasajero"] for i in p_nn.orden],
        "agenda_cumple_horarios": not p_agenda.violaciones,
        "vecino_mas_cercano_cumple_horarios": not p_nn.violaciones,
    }
    salida["km_totales_con_pasajero"] = round(p_opt.km_pasajero, 2)
    salida["hora_fin_estimada"] = _a_hhmm(p_opt.fin_min)
    salida["supuestos"] = dict(velocidad_kmh=VELOCIDAD_KMH, min_abordaje=MIN_ABORDAJE,
                               tolerancia_min=TOLERANCIA_MIN)
    if advertencias:
        salida["advertencias"] = advertencias
    return salida


# --------------------------------------------------------------------------
# Tool para el orquestador
# --------------------------------------------------------------------------
@tool
def ordenar_carreras(origen: dict, carreras: list[dict], hora_salida: str) -> str:
    """Ordena las carreras del día para minimizar los km en vacío respetando horarios.

    Args:
        origen: punto de salida del conductor {"nombre": str, "lat": float, "lon": float}.
        carreras: lista de carreras, cada una:
            {"pasajero": "Ana",
             "recogida": {"nombre": str, "lat": float, "lon": float},
             "destino":  {"nombre": str, "lat": float, "lon": float},
             "hora_recogida": "08:30" | None,     # hora fija de recogida
             "llegar_antes_de": "10:00" | None,   # hora límite de llegada al destino
             "pasajeros": 1, "maletas_grandes": 0}   # opcionales (capacidad)
        hora_salida: "HH:MM" a la que el conductor sale del origen.

    Las coordenadas deben venir del agente de Lugares. Devuelve JSON con: estado
    (OK/INFACTIBLE; si es INFACTIBLE el aviso va primero), orden sugerido con horas
    estimadas, km_con_pasajero de cada carrera (para calcular_cobro), km en vacío del
    orden óptimo vs. el orden de la agenda y vs. vecino más cercano.
    No calcula tarifas.
    """
    try:
        return json.dumps(planificar(origen, carreras, hora_salida), ensure_ascii=False, indent=2)
    except Exception as e:  # el agente recibe el error en texto y puede corregir la entrada
        return json.dumps({"estado": "ERROR", "aviso": f"{type(e).__name__}: {e}"}, ensure_ascii=False)


# --------------------------------------------------------------------------
# Sub-agente opcional (si quieren probarlo de forma aislada con Gemini)
# --------------------------------------------------------------------------
PROMPT_RUTAS = (
    "Eres el agente de Rutas de TaxiAndes. Recibes las carreras ya ubicadas (con coordenadas) y "
    "usas SIEMPRE la herramienta ordenar_carreras; nunca inventes km, horas ni órdenes. "
    "Si el estado es INFACTIBLE, di primero el aviso y luego propón el orden. "
    "Si falta una coordenada, pide que el agente de Lugares la resuelva. No hables de tarifas."
)


def crear_agente_rutas(llm):
    from langchain.agents import create_agent
    return create_agent(model=llm, tools=[ordenar_carreras], system_prompt=PROMPT_RUTAS)
