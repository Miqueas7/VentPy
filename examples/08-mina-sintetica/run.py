"""Ejemplo 8 — Caso completo de una mina sintetica a 4200 msnm.

Recorre el flujo de trabajo de VentPy de punta a punta sobre una mina
inventada (ningun dato sale de una mina real):

1. Demanda del total de mina (DS 024-2016-EM, Anexo 38) y de cada labor.
2. Red de 15 labores con su resistencia de Atkinson (revestimiento, seccion y
   longitud), reguladores en los niveles 1 y 2 y la chimenea de extraccion.
3. Ventilador principal acoplado a la red, con la curva corregida a la
   densidad del sitio y su margen de stall.
4. Cobertura: caudal requerido frente al que entrega la red en cada labor.
5. La misma mina bajo las cuatro normas de VentPy.

    python run.py            # imprime y verifica
    python run.py salida/    # ademas guarda caso.json en esa carpeta
"""
import json
import math
import sys
from pathlib import Path

import ventpy

ALT = 4200.0
L = ventpy.AirwayLining
PERU = ventpy.RegulatoryConfig()

ATM = ventpy.AtmosphericParams()
ATM.altitude_masl = ALT
ATM.dry_bulb_temp_c = 8.0

# --- Mina ----------------------------------------------------------------------
# Tres niveles. En cada uno, un tajo con su scoop y un frente de avance con su
# jumbo. Dos camiones de bajo perfil sacan el mineral por la rampa.
SCOOP, JUMBO, CAMION = ("Scoop", 150.0, 0.85, 0.70), ("Jumbo", 100.0, 0.80, 0.50), \
    ("Truck", 300.0, 0.90, 0.60)
FLOTA_MINA = [SCOOP] * 3 + [JUMBO] * 3 + [CAMION] * 2
TAJO, AVANCE = [SCOOP], [JUMBO]


def flota(equipos):
    f = ventpy.DieselFleet()
    for nombre, hp, dm, fu in equipos:
        f.add_equipment(nombre, hp, dm, fu)
    return f


def entrada(tipo, trabajadores, equipos, area=16.0):
    e = ventpy.VentilationInput()
    e.zone_type = tipo
    e.num_workers = trabajadores
    e.altitude_masl = ALT
    e.face_area_m2 = area
    e.diesel_fleet = flota(equipos)
    return e


def mina():
    e = entrada(ventpy.ZoneType.GeneralMine, 90, FLOTA_MINA)
    e.production_t_per_shift = 1500.0   # Anexo 38 lit. b: sin consumo de madera
    e.timber_consumption_pct = 0.0
    e.hot_levels = 0                    # Anexo 38 lit. c: sin labores calientes
    return e


# --- Red -------------------------------------------------------------------------
def labor(bid, a, b, largo, area, perimetro, revestimiento, regulador_x=0.0):
    w = ventpy.AirwayParams()
    w.airway_id, w.length_m, w.area_m2, w.perimeter_m = bid, largo, area, perimetro
    w.lining = revestimiento
    if regulador_x > 0:   # regulador: perdida de choque con factor X (McPherson ec. 5.18)
        s = ventpy.AirwaySingularity()
        s.type, s.shock_factor_x = ventpy.SingularityType.Manual, regulador_x
        w.singularities = [s]
    r = ventpy.NetworkBranch()
    r.branch_id, r.from_node, r.to_node, r.airway = bid, a, b, w
    return r


def red():
    rampa = (22.5, 19.0)                       # 5.0 x 4.5 m
    galeria = (18.0, 17.0)                     # 4.5 x 4.0 m
    labor_4x4 = (16.0, 16.0)                   # 4.0 x 4.0 m
    chimenea = (math.pi * 3.1 ** 2 / 4, math.pi * 3.1)   # raise bore de 3.1 m
    ramales = [labor("RAMPA-1", "SUP", "N1", 900, *rampa, L.ArchedRampBolted),
               labor("RAMPA-2", "N1", "N2", 350, *rampa, L.ArchedRampBolted),
               labor("RAMPA-3", "N2", "N3", 350, *rampa, L.ArchedRampBolted)]
    for nivel, x in ((1, 88.0), (2, 18.0), (3, 0.0)):
        ramales += [
            labor(f"GAL-{nivel}", f"N{nivel}", f"L{nivel}", 200, *galeria,
                  L.ArchedDriftBolted, regulador_x=x),
            labor(f"TAJO-{nivel}", f"L{nivel}", f"R{nivel}", 180, *labor_4x4, L.UnlinedTypical),
            labor(f"AVANCE-{nivel}", f"L{nivel}", f"R{nivel}", 260, *labor_4x4,
                  L.UnlinedTypical)]
    ramales += [labor("CH-3", "R3", "R2", 120, *chimenea, L.UnlinedMinorIrreg),
                labor("CH-2", "R2", "R1", 120, *chimenea, L.UnlinedMinorIrreg),
                labor("CH-1", "R1", "SUP", 420, *chimenea, L.UnlinedMinorIrreg)]
    d = ventpy.NetworkDefinition()
    d.branches = ramales
    return d


def curva_ventilador():
    """Axial de catalogo, referida a 1.2 kg/m3, con pico (zona de stall) a 3600 m3/min."""
    c = ventpy.FanCurve()
    c.fan_id = "AX-2400"
    puntos = []
    for q, p in [(2400, 1450), (3000, 1560), (3600, 1620), (4200, 1590), (4800, 1500),
                 (5400, 1360), (6000, 1170), (6600, 930), (7200, 640), (7800, 300)]:
        fp = ventpy.FanCurvePoint()
        fp.q_m3min, fp.pressure_pa = float(q), float(p)
        puntos.append(fp)
    c.points = puntos
    return c


# --- 1. Demanda ------------------------------------------------------------------
demanda = ventpy.VentilationGovernor(PERU).calculate_total_demand(mina())
req_tajo = ventpy.VentilationGovernor(PERU).calculate_total_demand(
    entrada(ventpy.ZoneType.Stope, 10, TAJO)).q_total_m3min
req_avance = ventpy.VentilationGovernor(PERU).calculate_total_demand(
    entrada(ventpy.ZoneType.DevelopmentFace, 6, AVANCE)).q_total_m3min

# --- 2 y 3. Red y ventilador -------------------------------------------------------
solver = ventpy.SolverParams()
solver.tolerance_m3min, solver.max_iterations = 0.06, 20000
op = ventpy.FanCalculator.operating_point_in_network(
    red(), "CH-1", curva_ventilador(), ATM, solver, ventpy.FanOperatingParams())
q_red = {b.branch_id: abs(b.q_m3min) for b in op.network.branches}

# --- 4. Cobertura ------------------------------------------------------------------
def zona(nombre, entrada_zona, q):
    m = ventpy.ZoneMeasurement()
    m.q_measured_m3min = q
    z = ventpy.ZoneSurvey()
    z.zone_name, z.input, z.measurement = nombre, entrada_zona, m
    return z


zonas = []   # el total de mina no entra al levantamiento: se compara aparte con el Anexo 38
for n in (1, 2, 3):
    zonas.append(zona(f"Stope L{n}", entrada(ventpy.ZoneType.Stope, 10, TAJO), q_red[f"TAJO-{n}"]))
    zonas.append(zona(f"Development L{n}", entrada(ventpy.ZoneType.DevelopmentFace, 6, AVANCE),
                      q_red[f"AVANCE-{n}"]))
cobertura = ventpy.CoverageCalculator.analyze_survey(zonas, PERU)

# --- 5. Cuatro normas ---------------------------------------------------------------
normas = {}
for nombre, std in ventpy.RegulatoryStandard.__members__.items():
    cfg = ventpy.RegulatoryConfig.for_standard(std)
    e = mina()
    if std != ventpy.RegulatoryStandard.DS024_Peru:   # el Anexo 38 es solo peruano
        e.production_t_per_shift = None
        e.timber_consumption_pct = None
        e.hot_levels = None
    r = ventpy.VentilationGovernor(cfg).calculate_total_demand(e)
    normas[nombre] = {
        "q_personnel": r.q_personnel_m3min, "q_diesel": r.q_diesel_m3min,
        "q_total": r.q_total_m3min,
        "q_no2_check": r.diesel.q_for_nox_dilution,
        "no2_warning": any(w.startswith("Q_Eq: Diluting exhaust NO2") for w in r.warnings)}

# --- Resultados ----------------------------------------------------------------------
print(f"Demanda total (Anexo 38): {demanda.q_total_m3min:.0f} m3/min "
      f"(personal {demanda.q_personnel_m3min:.0f}, diesel {demanda.q_diesel_m3min:.0f}, "
      f"{demanda.governing_factor})")
print(f"Requerido por tajo: {req_tajo:.0f} | por frente de avance: {req_avance:.0f} m3/min")
print(f"Ventilador {op.fan_id}: Q = {op.q_m3min:.0f} m3/min, p = {op.pressure_pa:.0f} Pa, "
      f"rho = {op.air_density_kg_m3:.3f} kg/m3, margen de stall "
      f"{100 * op.stall_margin_actual:+.0f} %")
print(f"  {'Mine total':16s} req {demanda.q_total_m3min:6.0f}  red {op.q_m3min:6.0f}  "
      f"cobertura {100 * op.q_m3min / demanda.q_total_m3min:5.0f} %")
for z in cobertura.zones:
    print(f"  {z.zone_name:16s} req {z.q_required_m3min:6.0f}  red {z.q_measured_m3min:6.0f}  "
          f"cobertura {100 * z.coverage_ratio:5.0f} %  cumple={z.compliant}")
for n, d in normas.items():
    print(f"  {n:15s} Q_per {d['q_personnel']:6.0f}  Q_Eq {d['q_diesel']:6.0f}  "
          f"Q_total {d['q_total']:6.0f}  NO2 {d['q_no2_check']:7.0f}  aviso={d['no2_warning']}")

# --- Verificacion ----------------------------------------------------------------------
assert op.converged and op.network.converged
assert op.stall_ok and op.in_curve_range
assert all(z.compliant for z in cobertura.zones)
assert op.q_m3min >= demanda.q_total_m3min
assert normas["D1886_Colombia"]["no2_warning"] and normas["NOM023_Mexico"]["no2_warning"]
assert not normas["DS024_Peru"]["no2_warning"]

if len(sys.argv) > 1:
    salida = Path(__file__).parent / sys.argv[1]
    salida.mkdir(parents=True, exist_ok=True)
    caso = {
        "demand": {"q_total": demanda.q_total_m3min, "q_personnel": demanda.q_personnel_m3min,
                   "q_diesel": demanda.q_diesel_m3min, "governing": demanda.governing_factor,
                   "q_stope": req_tajo, "q_development": req_avance},
        "fan": {"q": op.q_m3min, "p": op.pressure_pa, "rho": op.air_density_kg_m3,
                "stall_margin": op.stall_margin_actual, "q_peak": op.q_peak_m3min},
        "network": {"branches": len(q_red), "meshes": op.network.mesh_count,
                    "iterations": op.network.iterations, "q": q_red},
        "coverage": [{"zone": "Mine total", "required": demanda.q_total_m3min,
                      "delivered": op.q_m3min, "ratio": op.q_m3min / demanda.q_total_m3min}] + [{"zone": z.zone_name, "required": z.q_required_m3min,
                      "delivered": z.q_measured_m3min, "ratio": z.coverage_ratio}
                     for z in cobertura.zones],
        "standards": normas,
    }
    (salida / "caso.json").write_text(json.dumps(caso, indent=2), encoding="utf-8")
print("OK: la mina sintetica cumple en todas sus labores")
