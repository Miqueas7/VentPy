# Example 4 - Fan coupled to a network (Hardy Cross + curve)

## What it calculates

The operating point of an axial fan (curve "AX-RED") installed in branch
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

```bash
ventpy fan examples/04-network-fan/input.json --json
```

## Expected output (relevant keys)

```json
{
  "q_m3min": 2797.4402293280987,
  "converged": true,
  "in_curve_range": true,
  "stall_ok": true,
  "warnings": [
    "Monotonically decreasing curve within the catalog: no observable stall zone (peak at the first point)"
  ]
}
```

`q_m3min ~= 2797.4 m3/min` (within the ±1.0 numerical tolerance of the
fixed-point iteration). `exit code == 0`: the 3 reliability flags
(`converged`, `stall_ok`, `in_curve_range`) are `true`.

## Why there is no risk of stall

The catalog curve of the "AX-RED" fan is **monotonically decreasing** over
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
