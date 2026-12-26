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

year     required   supplied  coverage %
2027          541        900      166.4%
2028          653        900      137.8%
2029          927        900       97.1%
2030         1203       1400      116.4%
2031         1698       1400       82.4%
first year in deficit: 2029
OK
```

In a face, stope or ramp the personnel airflow is added to the diesel
airflow, and that sum is compared with blasting and with the minimum air
velocity times the cross-section (`face_area_m2`, which has no default
value). In `Face N-02` the dilution of the gases of 40 kg of explosive
governs; in `Face S-07`, without diesel, the minimum air velocity does
(12 m2 × 15 m/min = 180 m3/min, × 1.15 for leakage = 207).

Then the mine plan year by year: `lom.csv` has one row per year (`year`, the
airflow the fans supply that year in `q_supplied_m3min`, and the inputs of that
year) and `lom_fleet.csv` the fleet of each year. `tables.balance_table` gives the
demand of each year against that airflow, and `tables.first_deficit_year` the
first year in deficit: 2029, so the fan planned for 2030 comes a year late. It is
a projection (engineering criterion), not a compliance verdict. The year is a
whole number (2027); a date is an error.

Last, the temperatures as the levels deepen: `lom_temperature.csv` has one row per
year and level, with the airflow that reaches the level, its depth, the rock
temperature at the surface, the geothermal gradient, the heat from equipment and
oxidation in kW and the intake air. `tables.temperature_table` gives the virgin rock
and the estimated air of each row: Level 3300 passes 24 C in 2027 and 29 C in 2028.
The air leaves out the heat from the rock, so it is a lower bound.

The script checks that a row of the table equals the same scenario calculated
on its own with `VentilationGovernor`, and, if pandas is installed, that
DataFrames give the same numbers as lists of rows.

## Other tables

- `balance_table(years, fleet=None)`: the projected balance of the mine plan, one row per year (also `ventpy balance lom.csv --fleet lom_fleet.csv --plot balance.png`).
- `temperature_table(years)`: the projected rock and air temperatures, one row per year and level, from `lom_temperature.csv` (also `ventpy temperature lom_temperature.csv --plot temperature.png`). `first_temperature_years` gives, by level, the first year at 24 C or more and the first year above 29 C.
- `coverage_table(zones, stations=None)`: required against measured airflow, one row per zone.
- `network_table(branches, singularities=None)`: a solved network, one row per branch.
- `fleet_from_table`, `fan_curve_from_table`, `fan_family_from_table`, `network_from_table`: build one object from many rows (`fan_family_from_table` gives one curve per `fan_id`, the input of `FanCalculator.design`).

A column the library does not know is an error before anything is calculated,
and invalid rows are reported together, with their row number.
