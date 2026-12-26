"""Example 4 - Operating point of a fan within a network (Network A).

Uses ONLY the public API of `ventpy` (`NetworkBranch`, `NetworkDefinition`,
`FanCurve`/`FanCurvePoint`, `FanCalculator.operating_point_in_network`) to
couple the curve of an axial fan (AX-001) to branch "F" of Network A: one
parallel mesh (P1/P2 between nodes A-B) fed from S and closed through R. The
network solver (Hardy Cross) and the fan curve are solved together by fixed
point until they converge.

Literature (NOT regulatory): McPherson, M.J., "Subsurface Ventilation
Engineering" (2009) - Ch. 7 (networks, Hardy Cross, section 7.3.2) and Ch. 10
(fans, fan curves and stall detection).

CLI equivalent:
    ventpy fan examples/04-network-fan/curve.csv --branches examples/04-network-fan/branches.csv --fan-branch F
"""
import ventpy


def branch(branch_id, from_node, to_node, r_manual):
    b = ventpy.NetworkBranch()
    b.branch_id = branch_id
    b.from_node = from_node
    b.to_node = to_node
    b.r_manual = r_manual
    return b


network = ventpy.NetworkDefinition()
network.branches = [
    branch("F", "S", "A", 0.05),   # fan branch (no fan_pressure_pa: the
                                    # pressure is set by the coupled curve)
    branch("P1", "A", "B", 0.2),   # parallel mesh
    branch("P2", "A", "B", 0.8),
    branch("R", "B", "S", 0.1),    # return
]

curve = ventpy.FanCurve()
curve.fan_id = "AX-001"
points = [(1200.0, 900.0), (1800.0, 800.0), (2400.0, 650.0),
          (3000.0, 450.0), (3600.0, 200.0)]
curve_points = []
for q_m3min, pressure_pa in points:
    p = ventpy.FanCurvePoint()
    p.q_m3min = q_m3min
    p.pressure_pa = pressure_pa
    curve_points.append(p)
curve.points = curve_points

atm = ventpy.AtmosphericParams()
solver_params = ventpy.SolverParams()
solver_params.tolerance_m3min = 0.006
solver_params.max_iterations = 1000
fan_params = ventpy.FanOperatingParams()

result = ventpy.FanCalculator.operating_point_in_network(
    network, "F", curve, atm, solver_params, fan_params)

print(f"q_m3min          = {result.q_m3min}")
print(f"pressure_pa       = {result.pressure_pa}")
print(f"converged          = {result.converged}")
print(f"in_curve_range     = {result.in_curve_range}")
print(f"stall_ok            = {result.stall_ok}")
print(f"warnings            = {list(result.warnings)}")
print(f"network.converged  = {result.network.converged}")

# --- Operating point Q ~= 2797.4 m3/min (McPherson Ch. 7/10) ---
assert result.converged is True
assert abs(result.q_m3min - 2797.4) < 1.0

# --- Monotonically decreasing curve over its whole catalog range: there is
# no interior peak, so the curve has no observable stall zone ---
assert result.stall_ok is True
assert result.in_curve_range is True
assert any("Monotonically decreasing" in w for w in result.warnings)

# --- The associated network also converged (Hardy Cross) ---
assert result.network.converged is True

print("OK: q_m3min ~= 2797.4 m3/min, no stall zone (monotonic curve)")
