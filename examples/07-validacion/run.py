"""Ejemplo 7 — Validacion de VentPy contra referencias independientes.

Cada caso compara un resultado de VentPy con una referencia que NO usa el
codigo de VentPy:

- Redes con solucion cerrada (serie y paralelo, ley cuadratica de Atkinson).
- Una red en puente (no reducible a serie/paralelo), resuelta aparte con
  scipy.optimize sobre las leyes de Kirchhoff.
- Un ventilador de curva cuadratica acoplado a una red en serie.
- La atmosfera estandar ISA (ISO 2533:1975) y el factor diesel por HP de cada
  norma, calculados a mano.

Imprime la tabla de errores relativos y la guarda en `validacion.csv` si se
pasa una carpeta: `python run.py salida/`. Termina en `assert`: si corre sin
errores, todos los casos estan dentro de la tolerancia.

Requiere scipy (solo para la red en puente).
"""
import csv
import math
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import fsolve

import ventpy

TOL_RED = 1e-4     # error relativo admitido en redes (tolerancia del solver)
TOL_FORMULA = 1e-9  # error relativo admitido en formulas cerradas
ATM = ventpy.AtmosphericParams()
PARAMS = ventpy.SolverParams()
PARAMS.tolerance_m3min = 1e-4
PARAMS.max_iterations = 5000

casos = []


def registrar(caso, magnitud, referencia, ventpy_valor, tol):
    err = abs(ventpy_valor - referencia) / abs(referencia)
    casos.append({"caso": caso, "magnitud": magnitud, "referencia": referencia,
                  "ventpy": ventpy_valor, "error_relativo": err, "tolerancia": tol})


def ramal(bid, a, b, r, p_fan=0.0):
    x = ventpy.NetworkBranch()
    x.branch_id, x.from_node, x.to_node, x.r_manual = bid, a, b, r
    x.fan_pressure_pa = p_fan
    return x


def resolver(ramales):
    red = ventpy.NetworkDefinition()
    red.branches = ramales
    res = ventpy.NetworkSolver.solve(red, ATM, PARAMS)
    assert res.converged
    return {b.branch_id: b.q_m3min / 60.0 for b in res.branches}  # m3/s


# --- 1. Serie: un ventilador de presion fija P y tres ramales en serie.
#        Q = sqrt(P / sum R)   (Atkinson, p = R Q^2)
P = 1500.0
R = [0.12, 0.35, 0.08]
q = resolver([ramal("F", "S", "A", R[0], P), ramal("B1", "A", "B", R[1]),
              ramal("B2", "B", "S", R[2])])
registrar("Serie", "Q [m3/s]", math.sqrt(P / sum(R)), q["F"], TOL_RED)

# --- 2. Paralelo: ventilador en serie con dos ramales en paralelo.
#        R_par = 1 / (1/sqrt(R1) + 1/sqrt(R2))^2 ;  Qi = Q (1/sqrt(Ri)) / sum(1/sqrt(Rj))
RF, R1, R2 = 0.05, 0.2, 0.8
r_par = 1.0 / (1 / math.sqrt(R1) + 1 / math.sqrt(R2)) ** 2
Q = math.sqrt(P / (RF + r_par))
q = resolver([ramal("F", "S", "A", RF, P), ramal("P1", "A", "S", R1),
              ramal("P2", "A", "S", R2)])
w1, w2 = 1 / math.sqrt(R1), 1 / math.sqrt(R2)
registrar("Paralelo", "Q total [m3/s]", Q, q["F"], TOL_RED)
registrar("Paralelo", "Q ramal 1 [m3/s]", Q * w1 / (w1 + w2), q["P1"], TOL_RED)
registrar("Paralelo", "Q ramal 2 [m3/s]", Q * w2 / (w1 + w2), q["P2"], TOL_RED)

# --- 3. Puente (Wheatstone): S->A (ventilador), A->B, A->C, B->C (diagonal),
#        B->D, C->D, D->S. Sin forma cerrada: referencia con fsolve sobre
#        3 ecuaciones de nudo (A, B, C) y 4 de malla.
Rb = {"F": 0.06, "AB": 0.30, "AC": 0.55, "BC": 0.90, "BD": 0.45, "CD": 0.25, "DS": 0.04}


def kirchhoff(x):
    qF, qAB, qAC, qBC, qBD, qCD, qDS = x
    h = lambda r, z: r * z * abs(z)
    return [qF - qAB - qAC,                     # nudo A
            qAB - qBC - qBD,                    # nudo B
            qAC + qBC - qCD,                    # nudo C
            qBD + qCD - qDS,                    # nudo D
            # mallas: S-A-B-D-S con el ventilador; A-B-C-A; B-D-C-B
            P - h(Rb["F"], qF) - h(Rb["AB"], qAB) - h(Rb["BD"], qBD) - h(Rb["DS"], qDS),
            h(Rb["AB"], qAB) + h(Rb["BC"], qBC) - h(Rb["AC"], qAC),
            h(Rb["BD"], qBD) - h(Rb["CD"], qCD) - h(Rb["BC"], qBC)]


# 7 incognitas: nudos A, B, C, S (el D es redundante) y las 3 mallas.
def kirchhoff_7(x):
    e = kirchhoff(x)
    return [e[0], e[1], e[2], e[4], e[5], e[6], x[0] - x[6]]  # nudo S: qDS = qF


ref = fsolve(kirchhoff_7, np.full(7, 30.0), xtol=1e-14)
assert max(abs(v) for v in kirchhoff(ref)) < 1e-9
q = resolver([ramal("F", "S", "A", Rb["F"], P), ramal("AB", "A", "B", Rb["AB"]),
              ramal("AC", "A", "C", Rb["AC"]), ramal("BC", "B", "C", Rb["BC"]),
              ramal("BD", "B", "D", Rb["BD"]), ramal("CD", "C", "D", Rb["CD"]),
              ramal("DS", "D", "S", Rb["DS"])])
for nombre, valor in zip(["F", "AB", "AC", "BC", "BD", "CD"], ref):
    registrar("Puente", f"Q {nombre} [m3/s]", valor, q[nombre], TOL_RED)

# --- 4. Ventilador de curva cuadratica p = a - b Q^2 en una red en serie de
#        resistencia total R:  Q = sqrt(a / (R + b)). La curva se entrega como
#        200 puntos de catalogo (VentPy interpola linealmente entre ellos).
a, b = 2400.0, 0.9
Rs = [0.15, 0.30, 0.10]
curva = ventpy.FanCurve()
curva.fan_id = "CUAD"
pts = []
for qs in np.linspace(5.0, math.sqrt(a / b) * 0.98, 200):
    p = ventpy.FanCurvePoint()
    p.q_m3min, p.pressure_pa = qs * 60.0, a - b * qs ** 2
    pts.append(p)
curva.points = pts
red = ventpy.NetworkDefinition()
red.branches = [ramal("F", "S", "A", Rs[0]), ramal("B1", "A", "B", Rs[1]),
                ramal("B2", "B", "S", Rs[2])]
op = ventpy.FanCalculator.operating_point_in_network(
    red, "F", curva, ATM, PARAMS, ventpy.FanOperatingParams())
assert op.converged
# La curva de catalogo esta referida a 1.2 kg/m3 y se escala a la densidad del
# sitio (leyes del ventilador, McPherson ec. 10.28): rho = p / (R_aire T) con la
# atmosfera por defecto (nivel del mar, 20 C).
rho = 101325.0 / (287.05 * (20.0 + 273.15))
f = rho / 1.2
q_ref = math.sqrt(a * f / (sum(Rs) + b * f))
registrar("Ventilador", "Q [m3/s]", q_ref, op.q_m3min / 60.0, 1e-4)
registrar("Ventilador", "p [Pa]", (a - b * q_ref ** 2) * f, op.pressure_pa, 1e-4)

# --- 5. Atmosfera estandar ISA (ISO 2533:1975), troposfera:
#        p = 101.325 (1 - 0.0065 h / 288.15)^(g0 M / (R L)), exponente 5.25588 con
#        g0 = 9.80665. VentPy usa g = 9.81 (exponente 5.2576): la diferencia es de
#        la constante, no del metodo, y crece con la altitud (2e-4 a 4500 m).
for h in (0.0, 1500.0, 3000.0, 4500.0):
    p_ref = 101.325 * (1 - 0.0065 * h / 288.15) ** 5.25588
    registrar("Atmosfera ISA", f"p a {h:.0f} m [kPa]", p_ref,
              ventpy.calculate_pressure_kpa(h), 5e-4)

# --- 6. Factor diesel por HP de cada norma, a nivel del mar: Q = f x HP x Dm x Fu
#        (Peru: DS 024 Anexo 38; Chile: DS 132 Art. 132; Colombia: Decreto 1886
#        Art. 54; Mexico: NOM-023 8.4.4). Flota: 150 HP (0.85, 0.70) + 300 HP (0.90, 0.60).
hp_ef = 150 * 0.85 * 0.70 + 300 * 0.90 * 0.60
for std, f in [("DS024_Peru", 3.0), ("DS132_Chile", 2.83),
               ("D1886_Colombia", 6.0), ("NOM023_Mexico", 2.13)]:
    flota = ventpy.DieselFleet()
    flota.add_equipment("Scoop", 150.0, 0.85, 0.70)
    flota.add_equipment("Dumper", 300.0, 0.90, 0.60)
    cfg = ventpy.RegulatoryConfig.for_standard(getattr(ventpy.RegulatoryStandard, std))
    r = ventpy.calculate_diesel_flow(flota, cfg)
    registrar("Diesel por HP", f"{std} [m3/min]", math.ceil(f * hp_ef - 1e-9), r.q_diesel,
              TOL_FORMULA)

# --- Tabla ---
print(f"{'caso':16s} {'magnitud':26s} {'referencia':>14s} {'VentPy':>14s} {'error rel.':>11s}")
for c in casos:
    print(f"{c['caso']:16s} {c['magnitud']:26s} {c['referencia']:14.6f} "
          f"{c['ventpy']:14.6f} {c['error_relativo']:11.2e}")
peor = max(casos, key=lambda c: c["error_relativo"] / c["tolerancia"])
print(f"\n{len(casos)} comparaciones; mayor error relativo: "
      f"{max(c['error_relativo'] for c in casos):.2e} ({peor['caso']}, {peor['magnitud']})")

if len(sys.argv) > 1:
    salida = Path(__file__).parent / sys.argv[1]
    salida.mkdir(parents=True, exist_ok=True)
    with open(salida / "validacion.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(casos[0]))
        w.writeheader()
        w.writerows(casos)

for c in casos:
    assert c["error_relativo"] <= c["tolerancia"], c
print("OK: todos los casos dentro de su tolerancia")
