# Example 4 - Fan coupled to a network (Hardy Cross + curve)

[English](README.md) | [Español](README.es.md)

## What it calculates

The operating point of an axial fan (curve "AX-001") installed in branch
`F` of Network A: a ventilation network with one parallel mesh (branches
`P1`/`P2` between nodes `A` and `B`) fed from node `S` through the fan
branch (`F`) and closed by the return branch (`R`).

```
S --F(fan)--> A --P1--> B --R--> S
              A --P2--> B
```

`FanCalculator.operating_point_in_network` solves at the same time:

1. The network balance (Hardy Cross, `NetworkSolver`) for a given fan
   pressure.
2. The fan curve (linear interpolation between the catalog points).

iterating by fixed point until both converge to the same `(Q, P)`.

## CLI command

The input is two tables: `curve.csv` (the catalog curve, one row per
point) and `branches.csv` (the network, one row per branch).

```bash
ventpy fan examples/04-network-fan/curve.csv --branches examples/04-network-fan/branches.csv --fan-branch F
```

## Expected output (relevant lines)

```text
FAN: AX-001
OPERATING POINT: Q = 2797.44 m3/min  P = 519.30 Pa
converged=True  in_curve_range=True  stall_ok=True
WARNINGS:
  - Monotonically decreasing curve within the catalog: no observable stall zone (peak at the first point)
```

`q_m3min ~= 2797.4 m3/min` (within the ±1.0 numerical tolerance of the
fixed-point iteration). `exit code == 0`: the 3 reliability flags
(`converged`, `stall_ok`, `in_curve_range`) are `true`.

## Why there is no risk of stall

The catalog curve of the "AX-001" fan is **monotonically decreasing** over
its whole range (900 Pa at 1200 m3/min down to 200 Pa at 3600 m3/min, with
no interior peak): the `FanCalculator` finds no region of the curve where
the pressure rises with the airflow (the classic signature of stall), so it
reports `stall_ok = true` with the informative warning "no observable stall
zone (peak at the first point)" instead of calculating a stall margin
against a peak that does not exist.

## Basis (engineering literature, NOT regulatory)

McPherson, M.J., *"Subsurface Ventilation Engineering"* (2009):

- **Ch. 7, §7.3.2**: solution of mesh networks by the Hardy Cross method
  (iterative balance of airflows in parallel branches).
- **Ch. 10**: fan curves, operating point by intersection with the system
  curve, and stall detection.

## Run it

```bash
python examples/04-network-fan/run.py
```

The script builds the `NetworkDefinition` and the `FanCurve` through the
public API and calls `FanCalculator.operating_point_in_network` directly,
without going through `ventpy.cli`. It ends in `assert`.
