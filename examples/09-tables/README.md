# Example 9 - Batch calculation from tables

## What it calculates

The ventilation demand of four scenarios in one call. The scenarios and their
diesel fleet come from two CSV files; `ventpy.tables.demand_table` reads them as
tables and returns one row per scenario. Synthetic data.

| File | One row is | Columns |
|---|---|---|
| `scenarios.csv` | one scenario | `scenario`, the `VentilationInput` fields, optional `standard`, and `blasting_params.*` for the nested blasting data |
| `fleet.csv` | one machine | `scenario` and the `DieselEquipment` fields |

An empty cell means "not given": the default of the library is kept. A scenario
whose `blasting_params.*` cells are all empty has no blasting. The `standard`
column overrides the standard for that row (`Face S-07` uses Chile).

## Run it

```
python run.py
```

```
scenario     standard     governing                           Q total [m3/min]
Ramp 4200    DS024_Peru   personnel + diesel (Q_Per + Q_Eq)                570
Face N-02    DS024_Peru   blasting (Q_Exp)                               10352
Stope 310    DS024_Peru   personnel + diesel (Q_Per + Q_Eq)                664
Face S-07    DS132_Chile  minimum air velocity (Q_Vel)                     207
OK
```

In a face, stope or ramp the personnel airflow is added to the diesel
airflow, and that sum is compared with blasting and with the minimum air
velocity times the cross-section (`face_area_m2`, which has no default
value). In `Face N-02` the dilution of the gases of 40 kg of explosive
governs; in `Face S-07`, without diesel, the minimum air velocity does
(12 m2 × 15 m/min = 180 m3/min, × 1.15 for leakage = 207).

The script checks that a row of the table equals the same scenario calculated
on its own with `VentilationGovernor`, and, if pandas is installed, that
DataFrames give the same numbers as lists of rows.

## Other tables

- `coverage_table(zones, stations=None)`: required against measured airflow, one row per zone.
- `network_table(branches, singularities=None)`: a solved network, one row per branch.
- `fleet_from_table`, `fan_curve_from_table`, `fan_family_from_table`, `network_from_table`: build one object from many rows (`fan_family_from_table` gives one curve per `fan_id`, the input of `FanCalculator.design`).

A column the library does not know is an error before anything is calculated,
and invalid rows are reported together, with their row number.
