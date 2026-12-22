# Example 2 - Same diesel-limited case, with the Chilean preset (DS 132)

## What it calculates

The same idea as Example 1 (demand of a face with diesel equipment at high
altitude), but with **10** workers and the `--standard chile` flag, which
selects the preset `RegulatoryConfig.for_standard(RegulatoryStandard.DS132_Chile)`
instead of the default `DS024_Peru`:

- 10 workers, at 4200 m a.s.l.
- 1 diesel scoop of 150 HP (availability 0.85, utilization 0.70)
- no blasting

## CLI command

```bash
ventpy demand examples/02-chile-preset/input.json --standard chile --json
```

## Expected output (relevant keys)

```json
{
  "standard": "DS132_Chile",
  "q_diesel_m3min": 427.0,
  "governing_factor": "diesel (Q_Eq)",
  "q_total_m3min": 492.0
}
```

`q_total_m3min == 492.0`. The same criterion as in Example 1 governs (the
diesel equipment), but with the HP factor of each standard:

| | Peru (Example 1) | Chile (this example) |
|---|---|---|
| HP factor | 3.0 (DS 024, Anexo 38) | 2.83 (DS 132, Art. 132) |
| `Q_Eq` = 89.25 HP × factor × 1.6876 | 451.85 → 452 | 426.25 → 427 |
| `Q_total` = ceil(`Q_Eq` × 1.15) | 520 | 492 |
| 8 h limit of NO2 | 3 ppm (DS 024, Anexo 15) | 2.6 ppm (DS 594, Art. 66, LPP) |
| Check: NO2 dilution | 250.68 | 250.68 × 3 / 2.6 = 289.24 |

The NO2 check (15 % of the NOx, see Example 1) is below the figure of the
standard in both cases, so there is no warning.

With a cross-section of 12 m2, 427 m3/min give 36 m/min at the face, within
the range of 15 to 150 m/min of **DS 132, Art. 138 inc. 3**.

Up to 0.3.1 this example gave 2219 m3/min: the NOx dilution, with all the
NOx taken as NO2, entered `Q_Eq`. Up to 0.2.1 both examples gave
981 m3/min: the NOx was diluted to 5 ppm under any standard and a
simultaneity factor of 0.85 was applied. See `CHANGELOG.md`.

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
