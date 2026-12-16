"""Ejemplo 6 — Todos los gráficos de VentPy, listos para un informe en Word.

Genera una figura por cada gráfico del módulo `ventpy.visualization` con casos
sintéticos (los mismos de los ejemplos 1 a 5) y las guarda a 16 cm de ancho,
el ancho útil de una página A4. Requiere el extra `viz` (matplotlib, numpy).

Uso:
    python run.py            # escribe en ./salida/
    python run.py img        # regenera las figuras del README (./img/)

Este script ES su propia verificación: comprueba que cada archivo exista y
algunos valores dibujados contra la librería.
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

import ventpy  # noqa: E402
from ventpy import visualization as viz  # noqa: E402

salida = Path(__file__).resolve().parent / (sys.argv[1] if len(sys.argv) > 1 else "salida")
salida.mkdir(exist_ok=True)
peru = ventpy.RegulatoryConfig.peru()
chile = ventpy.RegulatoryConfig.chile()
guardadas = []


def guardar(nombre, fig):
    ruta = salida / f"{nombre}.png"
    viz.savefig(str(ruta), fig=fig, width_cm=16, dpi=110)
    plt.close(fig)
    guardadas.append(ruta)


# --- Demanda (ejemplo 1: 15 trabajadores, 4200 msnm, scoop de 150 HP) ----------
def frente(valores):
    inp = ventpy.VentilationInput()
    inp.zone_type = ventpy.ZoneType.DevelopmentFace
    inp.num_workers = int(round(valores["Trabajadores"]))
    inp.altitude_masl = valores["Altitud [msnm]"]
    fleet = ventpy.DieselFleet()
    fleet.add_equipment("Scoop ST7", valores["Potencia [HP]"], 0.85, 0.70)
    inp.diesel_fleet = fleet
    return inp


base = {"Trabajadores": 15.0, "Altitud [msnm]": 4200.0, "Potencia [HP]": 150.0}
demanda = ventpy.VentilationGovernor(peru).calculate_total_demand(frente(base))
assert demanda.q_total_m3min == 1923.0

guardar("01_comparacion", viz.plot_flow_comparison(demanda)[0])
guardar("02_distribucion", viz.plot_flow_breakdown(demanda)[0])
guardar("03_altitud", viz.plot_altitude_corrections()[0])
guardar("04_personal_altitud", viz.plot_personnel_flow_vs_altitude()[0])
guardar("05_diesel_potencia", viz.plot_diesel_flow(altitude_masl=4200.0)[0])
guardar("06_sensibilidad", viz.plot_demand_sensitivity(frente, base, peru)[0])

# --- Criterios por separado ------------------------------------------------------
voladura = ventpy.BlastingParams()
voladura.explosive_kg = 100.0
voladura.dilution_time_min = 30.0
guardar("07_voladura", viz.plot_blasting_flow_vs_time(voladura, peru)[0])

polvo = ventpy.DustParams()
polvo.dust_generation_rate_mg_s = 50.0
polvo.silica_content_percent = 5.0
guardar("08_polvo", viz.plot_dust_flow(polvo, peru)[0])

termico = ventpy.ThermalParams()
termico.virgin_rock_temp_c = 35.0
termico.depth_below_surface_m = 800.0
termico.heat_from_equipment_kw = 200.0
atm_3000 = ventpy.AtmosphericParams()
atm_3000.altitude_masl = 3000.0
guardar("09_termico", viz.plot_thermal_flow_vs_temperature(termico, atm_3000, peru)[0])

con_fugas = frente(base)
guardar("10_fugas", viz.plot_leakage(con_fugas, peru)[0])
guardar("11_gases", viz.plot_gas_limits()[0])

# --- Cobertura (ejemplo 3) y balance por año -------------------------------------
def zona(nombre, q=None, velocidades=()):
    inp = ventpy.VentilationInput()
    inp.zone_type = ventpy.ZoneType.DevelopmentFace
    inp.num_workers = 10
    inp.altitude_masl = 4200.0
    medida = ventpy.ZoneMeasurement()
    if q is not None:
        medida.q_measured_m3min = q
    else:
        estaciones = []
        for i, vel in enumerate(velocidades):
            st = ventpy.AirflowStation()
            st.station_id, st.area_m2, st.velocity_mps = f"E{i + 1}", 12.0, vel / 60
            estaciones.append(st)
        medida.stations = estaciones
    z = ventpy.ZoneSurvey()
    z.zone_name, z.input, z.measurement = nombre, inp, medida
    return z


cobertura = ventpy.CoverageCalculator.analyze_survey(
    [zona("Rampa 4200", 350.0), zona("Frente N-02", 210.0),
     zona("Tajo 3", velocidades=[25.0, 14.0, 22.0])], peru)
assert cobertura.zones[1].deficit_m3min == 66.0
guardar("12_cobertura", viz.plot_coverage(cobertura)[0])
guardar("13_estaciones", viz.plot_station_velocities(cobertura, peru)[0])
guardar("14_balance_anual", viz.plot_balance_by_year(
    range(2027, 2034), [800, 900, 1100, 1200, 1250, 1300, 1280],
    [820, 930, 1120, 1180, 1300, 1330, 1300], target_range=(100, 105))[0])

# --- Ventilador en red (ejemplo 4) y ducto (ejemplo 5) ----------------------------
def ramal(i, desde, hasta, r):
    b = ventpy.NetworkBranch()
    b.branch_id, b.from_node, b.to_node, b.r_manual = i, desde, hasta, r
    return b


red = ventpy.NetworkDefinition()
red.branches = [ramal("F", "S", "A", 0.05), ramal("P1", "A", "B", 0.2),
                ramal("P2", "A", "B", 0.8), ramal("R", "B", "S", 0.1)]
curva = ventpy.FanCurve()
curva.fan_id = "AX-RED"
puntos = []
for q, p in [(1200.0, 900.0), (1800.0, 800.0), (2400.0, 650.0), (3000.0, 450.0),
             (3600.0, 200.0)]:
    fp = ventpy.FanCurvePoint()
    fp.q_m3min, fp.pressure_pa = q, p
    puntos.append(fp)
curva.points = puntos
solver = ventpy.SolverParams()
solver.tolerance_m3min, solver.max_iterations = 0.006, 1000
ventilador = ventpy.FanCalculator.operating_point_in_network(
    red, "F", curva, ventpy.AtmosphericParams(), solver, ventpy.FanOperatingParams())
assert abs(ventilador.q_m3min - 2797.4) < 1.0

guardar("15_ventilador", viz.plot_fan_operating_point(curva, ventilador)[0])
guardar("16_ventilador_altitud", viz.plot_fan_altitude(curva)[0])
guardar("17_curvas_sistema", viz.plot_system_curves(
    {"Rama P1": 0.2, "Rama P2": 0.8, "Retorno R": 0.1}, 3600.0, fan_curve=curva)[0])
guardar("18_red", viz.plot_network(ventilador.network, color_by="q")[0])
guardar("19_perdidas", viz.plot_pressure_losses(ventilador.network)[0])
guardar("20_perfil", viz.plot_pressure_profile(ventilador.network, ["S", "A", "B", "S"])[0])

ducto = ventpy.DuctSizingParams()
ducto.q_m3min, ducto.length_m = 1200.0, 400.0
ducto.duct_lining = ventpy.AirwayLining.DuctFlexibleSpiral
ducto.max_velocity_mps = 25.0
economia = ventpy.EconomicParams()
economia.energy_cost_per_kwh, economia.duct_cost_per_m_per_m_diam = 0.12, 40.0
economia.operating_hours, economia.fan_efficiency = 4000.0, 0.65
seleccion = ventpy.DuctSizingCalculator.calculate_full(ducto, ventpy.AtmosphericParams(),
                                                       economia)
assert abs(seleccion.selected_diameter_m - 1.22) < 1e-9
guardar("21_ducto", viz.plot_duct_options(seleccion, max_velocity_mps=ducto.max_velocity_mps)[0])

assert len(guardadas) == 21
assert all(r.is_file() and r.stat().st_size > 10_000 for r in guardadas)
print(f"OK: {len(guardadas)} figuras en {salida}")
