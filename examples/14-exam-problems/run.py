"""Example 14 - Seven exam problems solved with VentPy.

Mine ventilation questions of the GATE exam, Mining Engineering (MN), India. The
statements are reworded; question papers and official keys are linked in the README.
The key accepts a range, which is wide in some questions, so each result is also
compared with the exact solution worked by hand.

It ends in `assert`. Requires scipy (it searches for the unknown of problems 3, 5, 6 and 7).
"""
import math

from scipy.optimize import brentq

import ventpy

AIR = ventpy.AtmosphericParams()  # 1.2 kg/m3, the reference density of Atkinson's k
AIR.dry_bulb_temp_c = 20.0
AIR.barometric_pressure_kpa = 1.2 * 287.05 * 293.15 / 1000.0
PARAMS = ventpy.SolverParams()
PARAMS.tolerance_m3min = 1e-4
PARAMS.max_iterations = 20_000

results = []


def record(question, quantity, key, by_hand, value):
    results.append((question, quantity, key, by_hand, value))


def network(branches):
    """branches: {id: (from, to, R)} or {id: (from, to, R, fan pressure)}."""
    net = ventpy.NetworkDefinition()
    items = []
    for bid, (a, z, r, *fan) in branches.items():
        b = ventpy.NetworkBranch()
        b.branch_id, b.from_node, b.to_node, b.r_manual = bid, a, z, r
        b.fan_pressure_pa = fan[0] if fan else 0.0
        items.append(b)
    net.branches = items
    return net


def flows(result):
    assert result.converged
    return {b.branch_id: b.q_m3min / 60.0 for b in result.branches}


def solve(branches):
    return flows(ventpy.NetworkSolver.solve(network(branches), AIR, PARAMS))


def pressure_drop(length, area, perimeter, k, q_m3s):
    p = ventpy.AirwayParams()
    p.length_m, p.area_m2, p.perimeter_m, p.atkinson_k = length, area, perimeter, k
    return ventpy.AtkinsonCalculator.calculate(p, AIR, q_m3s * 60).pressure_drop_pa


def fan_curve(name, pressure, airflows):
    points = []
    for q in airflows:
        x = ventpy.FanCurvePoint()
        x.q_m3min, x.pressure_pa = q * 60.0, pressure(q)
        points.append(x)
    curve = ventpy.FanCurve()
    curve.fan_id, curve.points = name, points
    return curve


# --- 1. GATE 2025, Q.32. Airways of 4, 6.25 and 9 Ns2/m8 in parallel. Equivalent resistance?
P = 1000.0  # any pressure: R = P / Q2. The return has a negligible resistance.
q = solve({"a": ("S", "X", 4.0), "b": ("S", "X", 6.25), "c": ("S", "X", 9.0),
           "return": ("X", "S", 1e-9, P)})
record("2025 Q.32", "R equivalent [Ns2/m8]", (0.50, 0.80), (1 / 2 + 1 / 2.5 + 1 / 3) ** -2,
       P / q["return"] ** 2)

# --- 2. GATE 2025, Q.61. Gate road of 900 m, 2.5 x 3 m, 1.2 m/s, k = 0.022. Pressure drop?
record("2025 Q.61", "p [Pa]", (35.0, 45.0), 0.022 * 11 * 900 * 1.2 ** 2 / 7.5,
       pressure_drop(900, 7.5, 11, 0.022, 1.2 * 7.5))


# --- 3. GATE 2026, Q.33. An opening of 5 m in diameter and 500 m passes 30 m3/s. Diameter
#        that passes twice as much with the same drop? k cancels out: any value serves.
def drop(d, q_m3s):
    return pressure_drop(500, math.pi * d ** 2 / 4, math.pi * d, 0.01, q_m3s)


record("2026 Q.33", "Diameter [m]", (6.40, 6.80), 5 * 2 ** 0.4,
       brentq(lambda d: drop(d, 60) - drop(5, 30), 5, 10))

# --- 4. GATE 2019, Q.40. Fans P = 2000 - 6Q - 0.2Q2 and P = 3000 - 8Q - 0.2Q2 in series
#        pass 70 m3/s. Mine resistance?
fans = [fan_curve("1", lambda x: 2000 - 6 * x - 0.2 * x ** 2, (60, 70, 80)),
        fan_curve("2", lambda x: 3000 - 8 * x - 0.2 * x ** 2, (60, 70, 80))]
p = sum(ventpy.FanCalculator.pressure_at(f, 70 * 60, 1.2) for f in fans)
record("2019 Q.40", "R mine [Ns2/m8]", (0.40, 0.45), 2060 / 70 ** 2, p / 70 ** 2)

# --- 5. GATE 2019, Q.42. The main fan (P = 1700 - 10Q) feeds sections A (30 m3/s) and B
#        (40 m3/s) in parallel, with 400 Pa across them. A booster in A leaves B without
#        airflow. Pressure of the main fan?
main_fan = fan_curve("main", lambda x: 1700 - 10 * x, (20, 160))
TRUNK = (1700 - 10 * 70 - 400) / 70 ** 2


def with_booster_in_a(p_booster):
    net = network({"main": ("S", "X", TRUNK, 1000.0), "A": ("X", "S", 400 / 30 ** 2, p_booster),
                   "B": ("X", "S", 400 / 40 ** 2)})
    return ventpy.FanCalculator.operating_point_in_network(net, "main", main_fan, AIR, PARAMS)


p_booster = brentq(lambda x: flows(with_booster_in_a(x).network)["B"], 1000, 5000, xtol=1e-3)
q_exact = (-10 + math.sqrt(100 + 4 * TRUNK * 1700)) / (2 * TRUNK)
record("2019 Q.42", "Main fan pressure [Pa]", (858.25, 865.25), 1700 - 10 * q_exact,
       with_booster_in_a(p_booster).pressure_pa)


# --- 6. GATE 2023, Q.64. A fan passes 30 m3/s through two trunks of 0.2 and the districts
#        A (2.0) and B (4.0) in parallel. Booster in B that raises its airflow by 20 % while
#        the pressure of the main fan does not change?
def districts(p_main, p_booster=0.0):
    return solve({"T1": ("S", "X", 0.2, p_main), "A": ("X", "Y", 2.0),
                  "B": ("X", "Y", 4.0, p_booster), "T2": ("Y", "S", 0.2)})


p_main = brentq(lambda x: districts(x)["T1"] - 30, 100, 5000)
target = 1.2 * districts(p_main)["B"]
# By hand: q_a solves 0.4 (q_a + q_b)2 + 2 q_a2 = p_main, with q_b already known.
q_b = 1.2 * 30 / (1 + math.sqrt(4 / 2))
p_exact = 0.4 * 30 ** 2 + 2 * (30 - q_b / 1.2) ** 2
q_a = (-0.8 * q_b + math.sqrt((0.8 * q_b) ** 2 - 4 * 2.4 * (0.4 * q_b ** 2 - p_exact))) / 4.8
record("2023 Q.64", "Booster pressure [Pa]", (305, 325), 4 * q_b ** 2 - 2 * q_a ** 2,
       brentq(lambda x: districts(p_main, x)["B"] - target, 0, 2000))


# --- 7. GATE 2014, Q.47. Splits A (0.35) and B (0.05), shafts and trunks 0.4, surface fan of
#        1000 Pa. Critical pressure of a booster in A, the one that stops the air in B?
def flow_in_b(p_booster):
    return solve({"trunk": ("S", "X", 0.4, 1000.0), "A": ("X", "S", 0.35, p_booster),
                  "B": ("X", "S", 0.05)})["B"]


record("2014 Q.47", "Critical pressure [Pa]", (874, 876), 1000 * 0.35 / 0.4,
       brentq(flow_in_b, 100, 3000, xtol=1e-3))

# --- Table ---
print(f"{'question':10s} {'quantity':24s} {'official key':>18s} {'by hand':>10s} {'VentPy':>10s}")
for question, quantity, (low, high), by_hand, value in results:
    print(f"{question:10s} {quantity:24s} {f'{low:g} to {high:g}':>18s} {by_hand:10.4f} {value:10.4f}")
    assert low <= value <= high, question
    assert math.isclose(value, by_hand, rel_tol=1e-4), question
print(f"\nOK: the {len(results)} results fall within the official key and match the exact solution")
