# Example 1 - Ventilation demand, development face (Peru)

## What it calculates

The total ventilation demand (`Q_total`) of a development face
(`DevelopmentFace`) with:

- 15 workers, at 4200 m a.s.l.
- 1 diesel scoop of 150 HP (availability 0.85, utilization 0.70)
- no blasting (see the note at the end)

using the Peruvian standard `DS 024-2016-EM` (the default preset of
`RegulatoryConfig`).

## CLI command

```bash
ventpy demand examples/01-demand-peru/input.json --json
```

## Expected output (relevant keys)

```json
{
  "standard": "DS024_Peru",
  "q_personnel_m3min": 240.0,
  "q_diesel_m3min": 452.0,
  "q_blasting_m3min": 0.0,
  "governing_factor": "diesel (Q_Eq)",
  "q_total_m3min": 520.0,
  "velocity_at_face_mps": 0.6277777777777778,
  "velocity_ok": true
}
```

`q_total_m3min == 520.0` = ceil(452 × 1.15) = ceil(519.8).

## Why diesel governs

The Governor takes the `max()` of the personnel, diesel and explosives
airflows for a face/ramp zone (`select_governing_flow`,
`include/ventpy/governor.hpp`). Here `Q_Eq` (452 m3/min) is greater than
`Q_Per` (240) and there is no blasting, so **"diesel (Q_Eq)"** is the
governing criterion.

`Q_Eq` (`DieselFlowCalculator::calculate_full`,
`include/ventpy/diesel_flow.hpp`) is the figure of the standard:

**Regulatory HP factor** (Art. 252 lit. e and Anexo 38: Q_Eq = 3 × HP × Dm × Fu):
451.85 m3/min → 452
(`total_effective_hp * hp_factor_corrected * simultaneity_factor` =
`89.25 HP * 5.0628 m3/min/HP * 1.0`: HP with availability/utilization
but WITHOUT altitude derating, because `hp_factor_corrected` already
carries its own volumetric correction, which is an engineering criterion;
the simultaneity factor is 1.0 because the standard does not provide for
it: Dm × Fu already plays that role).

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

Both are below the 452 m3/min of the standard, so there is no warning.

### Why the numbers changed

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

Regardless of the criterion above, the Governor checks that the resulting
velocity at the face (`q_governing / area`) exceeds the minimum of
**DS 024-2016-EM, Art. 248** (20 m/min in mining, development and
preparation workings; `get_min_velocity(ZoneType.DevelopmentFace)`).
`Q_Per` already includes it: 12 m2 × 20 m/min = 240 m3/min. In this case
`velocity_at_face_mps ~= 0.63 m/s` (38 m/min), between the 20 and the
250 m/min of Art. 248, so `velocity_ok = true`.

## Note: why this example has no blasting

Up to 0.2.1 this case had a blast of 50 kg of ANFO with
`gas_volume_per_kg = 0.04`, and `Q_Exp` came out at 1 m3/min: the library
divided the gas volume by the dilution time, without taking it to an
exposure limit. Since 0.3.0 blasting is always calculated by dilution of CO
and NOx. With that same blast, `Q_Exp` is 11251 m3/min and becomes the
governing airflow (`Q_total` = 12939 m3/min). It was removed from the
example so that it keeps showing the diesel-governed case; the detail of the
change is in `CHANGELOG.md`.

## Run it

```bash
python examples/01-demand-peru/run.py
```

The script uses only the public API of `ventpy` (without going through
`ventpy.cli`) and ends in `assert`: if it runs without errors, the numbers
above still hold.
