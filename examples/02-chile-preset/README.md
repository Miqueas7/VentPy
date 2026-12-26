# Example 2 - Same face with diesel equipment, with the Chilean preset (DS 132)

[English](README.md) | [Español](README.es.md)

## What it calculates

The same idea as Example 1 (demand of a face with diesel equipment at high
altitude), but with **10** workers and the `--standard chile` flag, which
selects the preset `RegulatoryConfig.for_standard(RegulatoryStandard.DS132_Chile)`
instead of the default `DS024_Peru`:

- 10 workers, at 4200 m a.s.l., in a cross-section of 12 m2
- 1 diesel scoop of 150 HP (availability 0.85, utilization 0.70)
- no blasting

## CLI command

```bash
ventpy demand examples/02-chile-preset/scenarios.csv --fleet examples/02-chile-preset/fleet.csv --standard chile
```

## Expected output (relevant lines)

```text
SCENARIO: Level 4200
  standard: DS132_Chile
  q_personnel_m3min: 30.0
  q_diesel_m3min: 253.0
  q_velocity_m3min: 180.0
  governing_factor: personnel + diesel (Q_Per + Q_Eq)
  q_total_m3min: 326.0
```

`q_total_m3min == 326.0`. The same criterion as in Example 1 governs
(personnel plus diesel), with the figures of each standard and no extra
altitude correction:

| | Peru (Example 1, 15 workers) | Chile (this example, 10 workers) |
|---|---|---|
| Airflow per person | 6 m3/min (DS 024, Art. 247, above 4000 m a.s.l.) | 3 m3/min (DS 132, Art. 138) |
| `Q_Per` | 15 × 6 = 90 | 10 × 3 = 30 |
| HP factor | 3.0 (DS 024, Anexo 38) | 2.83 (DS 132, Art. 132) |
| `Q_Eq` = 89.25 HP × factor | 267.75 → 268 | 252.58 → 253 |
| `Q_Per + Q_Eq` | 358 | 283 |
| `Q_total` = ceil(sum × 1.15) | 412 | 326 |
| 8 h limit of NO2 | 3 ppm (DS 024, Anexo 15) | 2.6 ppm (DS 594, Art. 66, LPP) |
| Check: NO2 dilution | 250.68 | 250.68 × 3 / 2.6 = 289.24 |

The NO2 check (15 % of the NOx, see Example 1) is below the figure of the
standard in Peru (250.68 < 268). In Chile it is above (289.24 > 253): `Q_Eq`
stays at the figure of the standard and VentPy reports the difference as a
warning in `diesel.warnings` and `warnings`, to be verified with gas
measurements.

With the cross-section of 12 m2 given in `face_area_m2`, the minimum air
velocity of **DS 132, Art. 138 inc. 3** (15 m/min) gives `Q_Vel` = 180 m3/min,
less than the 283 that govern; 283 m3/min give 23.6 m/min at the face, within
the range of 15 to 150 m/min.

Up to 0.4.0 this example gave 492 m3/min: the HP factor was multiplied by a
volumetric altitude correction (427 m3/min) and the face took the larger of
personnel and diesel instead of their sum. That correction is now the
option `altitude_correction = True`, off by default. Up to 0.3.1 it gave
2219 m3/min: the NOx dilution, with all the NOx taken as NO2, entered
`Q_Eq`. Up to 0.2.1 both examples gave 981 m3/min: the NOx was diluted to
5 ppm under any standard and a simultaneity factor of 0.85 was applied. See
`CHANGELOG.md`.

## What changes with the Chilean preset

`RegulatoryConfig.for_standard(DS132_Chile)` (`include/ventpy/regulations.hpp`,
`RegulatoryConfig::chile()`) sets:

- **Art. 132 (DS 132)**: diesel factor of **2.83 m3/min/HP** per effective
  brake horsepower (against 3.0 in Peru, Art. 252 lit. e and Anexo 38 of
  DS 024-2016-EM), the minimum when the manufacturer does not specify the
  airflow.
- **Art. 138 inc. 3 (DS 132)**: average velocity between 15 and 150 m/min.
- **Art. 138 (DS 132)**: **3.0 m3/min per person**, and unlike the Peruvian
  Art. 247 (which steps up to 4/5/6 m3/min above 1500/3000/4000 m a.s.l.),
  DS 132 **does NOT scale this airflow with altitude**: the 3 altitude
  thresholds are neutralized to the same value (3.0 in the 4 bands), so
  that `min_flow_per_person == flow_above_threshold_1 ==
  flow_above_threshold_2 == flow_above_threshold_3 == 3.0`.

## Run it

```bash
python examples/02-chile-preset/run.py
```

The script builds the same `VentilationInput` as the CLI, but selects the
Chilean preset through the API (`RegulatoryConfig.for_standard`), prints the
factors of `RegulatoryConfig` to show the "no altitude step" of Art. 138,
and ends in `assert`.
