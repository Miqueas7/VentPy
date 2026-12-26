# Example 1 - Ventilation demand, development face (Peru)

[English](README.md) | [Español](README.es.md)

## What it calculates

The total ventilation demand (`Q_total`) of a development face
(`DevelopmentFace`) with:

- 15 workers, at 4200 m a.s.l., in a cross-section of 12 m2
- 1 diesel scoop of 150 HP (availability 0.85, utilization 0.70)
- no blasting (see the note at the end)

using the Peruvian standard `DS 024-2016-EM` (the default preset of
`RegulatoryConfig`).

## CLI command

The input is two tables (CSV, or Excel with the same columns):
`scenarios.csv` has one row per scenario and `fleet.csv` one row per diesel
machine, joined by the `scenario` column.

```bash
ventpy demand examples/01-demand-peru/scenarios.csv --fleet examples/01-demand-peru/fleet.csv
```

Add `--out result.csv` (or `result.xlsx`) to save the result as a table,
one row per scenario.

## Expected output (relevant lines)

```text
SCENARIO: Face 4200
  standard: DS024_Peru
  q_personnel_m3min: 90.0
  q_diesel_m3min: 268.0
  q_blasting_m3min: 0.0
  q_velocity_m3min: 240.0
  governing_factor: personnel + diesel (Q_Per + Q_Eq)
  q_total_m3min: 412.0
  velocity_at_face_mps: 0.49722222222222223
  velocity_ok: True
```

`q_total_m3min == 412.0` = ceil((90 + 268) × 1.15) = ceil(411.7).

## Why personnel plus diesel governs

In a face, stope or ramp the Governor adds the personnel airflow to the
diesel airflow and compares that sum with blasting, dust, heat and the
minimum air velocity (`select_governing_flow`,
`include/ventpy/governor.hpp`):

`Q_governing = max(Q_Per + Q_Eq, Q_Exp, Q_Dust, Q_Thermal, Q_Vel)`

Here `Q_Per + Q_Eq` = 90 + 268 = 358 m3/min is greater than `Q_Vel` (240)
and there is no blasting, so **"personnel + diesel (Q_Per + Q_Eq)"** is the
governing criterion.

- `Q_Per` = 15 workers × 6 m3/min = 90 (Art. 247: 6 m3/min per person above
  4000 m a.s.l.).
- `Q_Eq` (`DieselFlowCalculator::calculate_full`,
  `include/ventpy/diesel_flow.hpp`) is the **regulatory HP factor**
  (Art. 252 lit. e and Anexo 38: Q_Eq = 3 × HP × Dm × Fu):
  150 HP × 0.85 × 0.70 × 3 = 267.75 m3/min → 268. The simultaneity factor
  is 1.0 because the standard does not provide for it: Dm × Fu already
  plays that role.

Both figures are the ones of the standard, with no extra altitude
correction: Art. 247 already steps the airflow per person with altitude and
Anexo 38 fixes 3 m3/min per HP. The density correction that VentPy applied
up to 0.4.0 is an optional engineering criterion,
`altitude_correction = True` (column `altitude_correction` in `scenarios.csv`), off
by default.

## The exhaust gas check (not part of Q_Eq)

Besides the figure of the standard, VentPy calculates the air that would
dilute the exhaust CO and NO2 to their 8 h limit of Anexo 15 (through
Art. 110). It is an engineering criterion: it is not part of `Q_Eq` and, if
it asks for more than the standard, it is reported as a warning in
`diesel.warnings` and in `result.warnings`.

1. CO at 25 ppm: 137.26 m3/min.
2. NO2 at 3 ppm: 250.68 m3/min. Only part of the engine NOx leaves as NO2;
   the rest is NO, with a much higher limit. VentPy uses f-NO2 = 0.15, the
   value recommended by the United Kingdom emission inventory for off-road
   diesel engines without advanced aftertreatment (NAEI, *Primary NO2
   Emission Factors for Aviation and Other Transport Sources*, 2012). A
   platinum oxidation catalyst raises that fraction (NIOSH RI 9687): in
   that case the measured value is given in
   `DieselEquipment.no2_fraction_of_nox`.

Derivation of the NO2 figure: derated HP = 89.25 × 0.84 = 74.97 HP; NOx =
6.0 g/kWh × 74.97 × 0.7457 kW / 60 = 5.5905 g/min; NO2 = 0.15 × 5.5905 =
0.83858 g/min; volume = 0.83858 / 46.01 × 24.45 = 0.44563 L/min; air =
0.44563 × 10^6 / 3 / 1000 = 148.54 m3/min; × volumetric correction at
4200 m a.s.l. (1.6876) = 250.68.

Both are below the 268 m3/min of the standard, so there is no warning.

### Why the numbers changed

- **0.5.0.** Up to 0.4.0 this example gave 520 m3/min: the HP factor was
  multiplied by a volumetric altitude correction (452 m3/min for diesel),
  the face took the larger of personnel and diesel instead of their sum, and
  the minimum air velocity was hidden inside `Q_Per` (240). Now `Q_Per` and
  `Q_Eq` are the figures of the standard, they are added, and the minimum
  air velocity is a term of its own, `Q_Vel`.
- **0.4.0.** Up to 0.3.1 the NOx dilution entered the maximum of `Q_Eq`
  and took all the NOx as NO2: this example gave 1672 m3/min for diesel
  and 1923 in total, almost four times the figure of the standard. Now
  `Q_Eq` is the figure of the standard and the gas dilution is a separate
  warning.
- **0.3.0.** Up to 0.2.1 it gave 981 m3/min: it diluted the NOx to 5 ppm
  (the STEL of NO2, not its TWA of 3 ppm) and applied a simultaneity
  factor of 0.85 that the standard does not have. The minimum air velocity
  was 0.25 m/s (15 m/min), below the 20 m/min of Art. 248.

See `CHANGELOG.md`.

## The minimum air velocity (not what governs here)

**DS 024-2016-EM, Art. 248** asks for at least 20 m/min in mining,
development and preparation workings
(`get_min_velocity(ZoneType.DevelopmentFace)`). With the cross-section given
in `face_area_m2`, that is a term of its own: `Q_Vel` = 12 m2 × 20 m/min =
240 m3/min, less than the 358 that govern. The resulting velocity is
358 / 12 = 29.8 m/min (`velocity_at_face_mps ~= 0.50 m/s`), between the 20
and the 250 m/min of Art. 248, so `velocity_ok = true`.

`face_area_m2` has no default value: without it `Q_Vel` is 0 and the
velocity is not checked.

## Note: why this example has no blasting

Up to 0.2.1 this case had a blast of 50 kg of ANFO with
`gas_volume_per_kg = 0.04`, and `Q_Exp` came out at 1 m3/min: the library
divided the gas volume by the dilution time, without taking it to an
exposure limit. Since 0.3.0 blasting is calculated by dilution of CO and
NOx (since 0.5.0 the empirical formula is an option,
`empirical_dilution`). With that same blast, `Q_Exp` is 11251 m3/min and
becomes the governing airflow (`Q_total` = 12939 m3/min). It was removed
from the example so that it keeps showing the case governed by personnel
and diesel; the detail of the change is in `CHANGELOG.md`.

## Run it

```bash
python examples/01-demand-peru/run.py
```

The script uses only the public API of `ventpy` (without going through
`ventpy.cli`) and ends in `assert`: if it runs without errors, the numbers
above still hold.
