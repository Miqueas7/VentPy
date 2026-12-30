"""Example 12 - Eleven textbook problems solved with VentPy.

The data and the published answers come from McPherson, M.J., "Subsurface
Ventilation Engineering" (2009), free at
https://www.srk.com/en/products/ventilation-textbook. Each problem is solved from
its statement only; the published answer is used just for the comparison.

It ends in `assert`: every result must match the published one within its rounding
(the exceptions are commented where they appear).

Requires scipy (problems 6, 7 and 11 search for an unknown).
"""
import math

from scipy.optimize import brentq, fsolve, minimize_scalar

import ventpy

PARAMS = ventpy.SolverParams()
PARAMS.tolerance_m3min = 1e-4
PARAMS.max_iterations = 5000

results = []


def record(problem, quantity, published, value, tol):
    """`tol`: half a unit of the last digit printed in the book."""
    results.append((problem, quantity, published, value, tol))


def air(density):
    """Atmosphere at 20 C with the density the problem states (p = rho R T)."""
    atm = ventpy.AtmosphericParams()
    atm.dry_bulb_temp_c = 20.0
    atm.barometric_pressure_kpa = density * 287.05 * 293.15 / 1000.0
    return atm


def airway(length, area, perimeter, k, shock_factors):
    p = ventpy.AirwayParams()
    p.length_m, p.area_m2, p.perimeter_m, p.atkinson_k = length, area, perimeter, k
    singularities = []
    for x in shock_factors:
        s = ventpy.AirwaySingularity()
        s.type, s.shock_factor_x = ventpy.SingularityType.Bend90, x
        singularities.append(s)
    p.singularities = singularities
    return p


def solve(branches):
    """branches: {id: (from, to, R)} or {id: (from, to, R, fan pressure)} -> Q in m3/s."""
    network = ventpy.NetworkDefinition()
    items = []
    for bid, (a, z, r, *fan) in branches.items():
        b = ventpy.NetworkBranch()
        b.branch_id, b.from_node, b.to_node, b.r_manual = bid, a, z, r
        b.fan_pressure_pa = fan[0] if fan else 0.0
        items.append(b)
    network.branches = items
    res = ventpy.NetworkSolver.solve(network, ventpy.AtmosphericParams(), PARAMS)
    assert res.converged
    return {b.branch_id: b.q_m3min / 60.0 for b in res.branches}


# --- 1. Tunnel with a bend (pp. 5-12, 5-13). 4 x 3 m, 450 m, k = 0.012 kg/m3, bend
#        X = 0.75, 60 m3/s at 1.1 kg/m3. Resistance and pressure drop?
r = ventpy.AtkinsonCalculator.calculate(airway(450, 12, 14, 0.012, [0.75]), air(1.1), 60 * 60)
record("1 Tunnel", "R friction [Ns2/m8]", 0.0401, r.r_friction, 5e-5)
record("1 Tunnel", "R bend [Ns2/m8]", 0.00286, r.r_shock, 5e-6)
# The book adds the two rounded terms, hence twice the tolerance.
record("1 Tunnel", "R total [Ns2/m8]", 0.04296, r.r_total, 1e-5)
record("1 Tunnel", "p [Pa]", 155, r.pressure_drop_pa, 0.5)

# --- 2. Auxiliary fan and duct (pp. 4-22, 4-23). Fibreglass duct of 0.9 m and 200 m,
#        k = 0.0032 kg/m3, one sharp bend (X = 1.2), entry and exit (X = 1 each),
#        15 m3/s at 1.2 kg/m3, fan efficiency 60 %. Fan pressure and power?
D = 0.9
duct = airway(200, math.pi * D ** 2 / 4, math.pi * D, 0.0032, [1.0, 1.2, 1.0])
r = ventpy.AtkinsonCalculator.calculate(duct, air(1.2), 15 * 60)
record("2 Duct", "R shock [Ns2/m8]", 4.744, r.r_shock, 5e-4)
record("2 Duct", "R friction [Ns2/m8]", 7.028, r.r_friction, 5e-4)
record("2 Duct", "Fan pressure [Pa]", 2649, r.pressure_drop_pa, 0.5)
record("2 Duct", "Fan power [kW]", 66.2, r.pressure_drop_pa * 15 / 0.6 / 1000, 0.05)

# --- 3. Fan at another speed and density (p. 10-25). 150 m3/s, 2.2 kPa and 440 kW at
#        850 rpm and 1.2 kg/m3. The same point at 1100 rpm and 1.1 kg/m3?
#        The neighbouring points only give the curve a slope; the answer is the middle one.
points = []
for q, p, kw in ((140, 2300, 430), (150, 2200, 440), (160, 2050, 445)):
    x = ventpy.FanCurvePoint()
    x.q_m3min, x.pressure_pa, x.power_kw = q * 60.0, p, kw
    points.append(x)
curve = ventpy.FanCurve()
curve.fan_id, curve.diameter_m, curve.speed_rpm, curve.points = "850 rpm", 2.0, 850.0, points
faster = ventpy.FanCalculator.scale_curve(curve, 2.0, 1100.0)
q = faster.points[1].q_m3min
p = ventpy.FanCalculator.pressure_at(faster, q, 1.1)
op = ventpy.FanCalculator.operating_point(faster, p / (q / 60) ** 2, air(1.1))
record("3 Fan laws", "Q [m3/s]", 194.1, op.q_m3min / 60, 0.05)
record("3 Fan laws", "p [kPa]", 3.377, op.pressure_pa / 1000, 5e-4)
# Shaft power also scales with density; VentPy returns it at the catalog density.
record("3 Fan laws", "Power [kW]", 874, faster.points[1].power_kw * op.density_factor, 0.5)

# --- 4. Respirable dust (pp. 9-8, 9-9). 1000 t in 8 h, 1300 mg/t, intake at 0.5 mg/m3,
#        return limit 2 mg/m3. Airflow? VentPy takes the net dilution capacity: 2 - 0.5.
dust = ventpy.DustParams()
dust.dust_generation_rate_mg_s = 1000 * 1300 / (8 * 3600)
dust.target_concentration_mg_m3 = 2.0 - 0.5
d = ventpy.calculate_dust_flow(dust, ventpy.RegulatoryConfig.peru())
record("4 Dust", "Q [m3/s]", 30.1, d.q_dust / 60, 0.05)

# --- 5. Nine airways (Fig. 7.2, pp. 7-8, 7-9). Equivalent resistance?
P = 1000.0  # any pressure: R = P / Q^2
q = solve({"8": ("S", "C", 0.12, P), "5": ("C", "A", 0.15), "2": ("A", "E", 0.1),
           "1": ("E", "F", 0.6), "3": ("F", "B", 0.1), "4": ("A", "B", 0.3),
           "6": ("B", "D", 0.17), "7": ("C", "D", 10.0), "9": ("D", "S", 0.13)})
record("5 Nine airways", "R equivalent [Ns2/m8]", 0.548, P / q["8"] ** 2, 5e-4)


# --- 6. Booster fan (Fig. 7.3, pp. 7-10 to 7-12). The shafts pass 100 m3/s and the
#        booster must give 40 m3/s in the central branch. Its pressure and the airflows?
#        Unknowns: the pressure across the mine and that of the booster. The shaft
#        resistance (0.01) is arbitrary: it does not change the airflow split.
def booster(x):
    return solve({"S": ("S", "A", 0.01, x[0]), "AB": ("A", "B", 0.2),
                  "BC": ("B", "C", 1.0, x[1]), "AC": ("A", "C", 0.1),
                  "BD": ("B", "D", 0.5), "CD": ("C", "D", 0.25), "U": ("D", "S", 0.01)})


def booster_error(x):
    flows = booster(x)
    return [flows["S"] - 100.0, flows["BC"] - 40.0]


x = fsolve(booster_error, [1000.0, 2000.0], epsfcn=1e-6)
q = booster(x)
record("6 Booster", "Booster pressure [Pa]", 2450, x[1], 0.5)
for bid, published in (("AB", 68.83), ("BD", 28.83), ("BC", 40.0), ("AC", 31.17), ("CD", 71.17)):
    record("6 Booster", f"Q {bid} [m3/s]", published, q[bid], 0.005)

# --- 7. Regulator in a Hardy Cross network (Fig. 7.5, pp. 7-17 to 7-24). Fan of 2000 Pa;
#        branch 3 must pass 10 m3/s. Regulator resistance and airflows? Branch 5 is 0.15,
#        as in Fig. 7.5(a): Fig. 7.5(e) prints 0.1, but its 317 Pa match 0.15.
FIG75 = {"1": ("X", "A", 0.1), "2": ("A", "B", 0.2), "4": ("D", "F", 0.3),
         "5": ("F", "X", 0.15, 2000.0), "6": ("A", "C", 0.25), "7": ("B", "C", 0.6),
         "8": ("E", "D", 0.12), "9": ("E", "F", 0.9), "10": ("C", "E", 0.8)}


def with_regulator(r_reg):
    return solve({**FIG75, "3": ("B", "D", 0.05 + r_reg)})


r_reg = brentq(lambda z: with_regulator(z)["3"] - 10.0, 1.0, 50.0, xtol=1e-4)
q = with_regulator(r_reg)
record("7 Regulator", "R regulator [Ns2/m8]", 11.4, r_reg, 0.05)
for bid, published in (("1", 45.95), ("2", 20.85), ("4", 28.30), ("6", 25.10), ("7", 10.85),
                       ("8", 18.30), ("9", 17.65), ("10", 35.95)):
    record("7 Regulator", f"Q branch {bid} [m3/s]", published, q[bid], 0.005)

# --- 8. Shaft friction (pp. 2-29, 2-30). 400 m deep, 5 m in diameter, 150 m3/s at
#        1.2 kg/m3, coefficient of friction f = 0.0049 (read from the Moody chart).
#        Pressure drop and work against friction? Atkinson k = 0.6 f at 1.2 kg/m3.
shaft = airway(400, math.pi * 5 ** 2 / 4, math.pi * 5, 0.6 * 0.0049, [])
r = ventpy.AtkinsonCalculator.calculate(shaft, air(1.2), 150 * 60)
record("8 Shaft", "p [Pa]", 54.91, r.pressure_drop_pa, 0.005)
record("8 Shaft", "Work [J/kg]", 45.76, r.pressure_drop_pa / 1.2, 0.005)

# --- 9. Methane at a face (p. 9-7). 2500 m3 emitted in a 7 h shift, design limit 0.5 %.
#        Airflow? VentPy takes t/day and m3/t: 1440 t/day is 1 t/min, so the specific
#        emission is the emission per minute. The coal preset of Peru has the 0.5 % limit.
ch4 = ventpy.MethaneParams()
ch4.production_t_day = 1440
ch4.specific_emission_m3_t = 2500 / (7 * 60)
ch4.peak_factor = 1.0  # the book works with the mean emission
m = ventpy.project_methane(ch4, ventpy.RegulatoryConfig.peru_coal())
assert m.limit_pct == 0.5
record("9 Methane", "Emission [m3/s]", 0.0992, m.emission_m3min / 60, 5e-5)
record("9 Methane", "Q [m3/s]", 19.84, m.q_dilution_m3min / 60, 0.005)


def energy_cost(q_m3s, pressure_pa, efficiency, tariff):
    """Cost of running a fan all year [$/year]."""
    fan = ventpy.FanEnergyParams()
    fan.q_m3min, fan.pressure_pa, fan.efficiency = q_m3s * 60, pressure_pa, efficiency
    fan.tariff_per_kwh, fan.hours_per_year = tariff, 24 * 365
    return ventpy.project_fan_energy(fan).cost


def annual_cost(capital, interest, years):
    """Equivalent annual cost of a capital (book, eq. 9.13); VentPy has no finance."""
    return capital * interest / (1 - (1 + interest) ** -years)


# --- 10. Cost of an airway (p. 9-23). $1.15 million, 8 years at 9.5 %, 120 m3/s with a
#         drop of 720 Pa, fan efficiency 72 %, $0.06 per kWh. Yearly cost?
energy = energy_cost(120, 720, 0.72, 0.06)
record("10 Airway cost", "Ventilation [$/year]", 63072, energy, 0.5)
record("10 Airway cost", "Total [$/year]", 274724, energy + annual_cost(1.15e6, 0.095, 8), 0.5)


# --- 11. Economic diameter of a shaft (pp. 9-25 to 9-27). 700 m, k = 0.006 kg/m3,
#         285 m3/s at 1.12 kg/m3, fan efficiency 65 %, $0.075 per kWh; sinking costs
#         $650 000 + $290 per m3 + $460 per m, over 15 years at 10 %. Diameter and cost?
def shaft_cost(d):
    area = math.pi * d ** 2 / 4
    r = ventpy.AtkinsonCalculator.calculate(airway(700, area, math.pi * d, 0.006, []),
                                            air(1.12), 285 * 60)
    capital = 650_000 + 290 * area * 700 + 460 * 700
    return energy_cost(285, r.pressure_drop_pa, 0.65, 0.075) + annual_cost(capital, 0.10, 15)


best = minimize_scalar(shaft_cost, bounds=(3, 8), method="bounded")
record("11 Shaft size", "Diameter [m]", 4.93, best.x, 0.005)
# The book adds rounded cost functions: its total is $10 (0.001 %) above the exact one.
record("11 Shaft size", "Total [$/year]", 841502, best.fun, 15)

# --- Table ---
print(f"{'problem':15s} {'quantity':24s} {'published':>10s} {'VentPy':>12s}")
for problem, quantity, published, value, _ in results:
    print(f"{problem:15s} {quantity:24s} {published:10.6g} {value:12.5f}")

for problem, quantity, published, value, tol in results:
    assert abs(value - published) <= tol, (problem, quantity, published, value)
print(f"\nOK: {len(results)} results of 11 problems match the published answers")
