# Example 9 - Batch calculation from tables

[English](README.md) | [Español](README.es.md)

## What it calculates

The ventilation demand of four scenarios in one call, then the mine plan year by year. The scenarios and their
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

year   zone          rock C  air C  band
2027   Level 3300      28.0   25.9  24-29 C
2027   Level 3600      19.0   19.6  below 24 C
2028   Level 3300      31.0   31.2  above 29 C
2028   Level 3600      19.0   21.2  below 24 C
2029   Level 3300      34.0   36.4  above 29 C
2029   Level 3600      19.0   21.2  below 24 C
first years by zone: {'Level 3300': {'from_24_c': 2027, 'above_29_c': 2028}, 'Level 3600': {'from_24_c': None, 'above_29_c': None}}

year   zone       CH4 m3/min  dilution  supplied  coverage %
2027   Face 1           8.33      1250      1600      128.0%
2027   Return A         9.72      1042      1600      153.6%
2028   Face 1          10.00      1500      1600      106.7%
2028   Return A        11.67      1250      1600      128.0%
2029   Face 1          12.00      1800      1600       88.9%
2029   Return A        14.00      1500      1600      106.7%
first deficit year by zone: {'Face 1': 2029, 'Return A': None}

year   fan             kW      MWh      cost  VFD %
2027   Main fan     225.0   1971.0   197,100  80.0%
2028   Booster 1     42.9    375.4    37,543      -
2028   Main fan     250.0   2190.0   219,000  90.0%
2029   Booster 1     42.9    375.4    37,543      -
2029   Main fan     300.0   2628.0   262,800 100.0%
total 2027: 1,971.0 MWh, 197,100 USD; with VFD 1,009.2 MWh
total 2028: 2,565.4 MWh, 256,543 USD; with VFD 1,971.9 MWh
total 2029: 3,003.4 MWh, 300,343 USD; with VFD 3,003.4 MWh

gas  time              forecast            band  limit
CO   03/02/2027 11:00     25.54   23.02-28.06       25
CO   03/02/2027 11:25     28.75   20.37-37.12       25
CO   03/02/2027 11:55     32.59   16.42-48.76       25
NO2  03/02/2027 11:00      2.49    2.17-2.80         5
NO2  03/02/2027 11:25      3.61    0.74-6.48         5
NO2  03/02/2027 11:55      4.97    0.00-12.63        5
first time at the limit (forecast / upper band): {'Level 3300': {'CO': {'forecast': '03/02/2027 11:00', 'upper': '03/02/2027 11:00'}, 'NO2': {'forecast': None, 'upper': '03/02/2027 11:20'}}}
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

Then the methane of a coal mine under the Colombian standard. `tables.methane_calibration`
turns a gauging of the return (production, return airflow, methane in and out) into the
specific emission in m3/t: 7.0 for Return A. `lom_methane.csv` has one row per year and
zone, with the site (`Face`, `StopeReturn` or `MainReturn`), the production, that specific
emission, the methane in the intake air, the peak factor and the airflow supplied.
`tables.methane_table` gives the emission and the airflow that keeps the peak under the
limit of the site (1.0 % at a face, 1.5 % in a stope return): Face 1 needs 1800 m3/min in
2029 and gets 1600, so `first_methane_deficit_years` returns 2029 for it.

Last, the energy of the fans. `lom_energy.csv` has one row per year and fan, with the
operating point (airflow and pressure), the overall efficiency, the hours, the tariff and
the airflow the mine needs that year. `tables.energy_table` gives the power
(Q/60 x dp / efficiency), the energy and the cost; where the mine needs less air than the
fan delivers, it adds the scenario with a VFD by the affinity laws: in 2027 the main fan
would run at 80 % speed and use 0.8^3 = 51 % of the power. `tables.energy_totals` adds
the fans of each year. No standard requires it: it is an engineering criterion.

And the short-term forecast of the continuous monitoring. `gas_readings.csv` has the CO
and NO2 of one sensor every 5 minutes. `tables.gas_forecast` fits Holt's exponential
smoothing to each series and forecasts the next hour with its prediction band; the limit
is the one of the standard for the gas (Peru: the 8 h TWA of 25 ppm for CO, with a
warning, and the STEL of 5 ppm for NO2). `tables.first_gas_crossings` gives the first
time the forecast and its upper band reach the limit: 11:00 for CO, and only the band for
NO2, at 11:20. It is a projection of the trend, not an alarm system.

The script checks that a row of the table equals the same scenario calculated
on its own with `VentilationGovernor`, and, if pandas is installed, that
DataFrames give the same numbers as lists of rows.

## Other tables

- `balance_table(years, fleet=None)`: the projected balance of the mine plan, one row per year (also `ventpy balance lom.csv --fleet lom_fleet.csv --plot balance.png`).
- `temperature_table(years)`: the projected rock and air temperatures, one row per year and level, from `lom_temperature.csv` (also `ventpy temperature lom_temperature.csv --plot temperature.png`). `first_temperature_years` gives, by level, the first year at 24 C or more and the first year above 29 C.
- `methane_table(years, standard)`: the projected methane emission and dilution airflow, one row per year and zone, from `lom_methane.csv` (also `ventpy methane lom_methane.csv --standard colombia --plot methane.png`). `methane_calibration` gives the specific emission from a gauging of the return, and `first_methane_deficit_years` the first year in deficit by zone.
- `energy_table(fans, currency)`: the projected power, energy and cost of each fan, one row per year and fan, with the VFD scenario, from `lom_energy.csv` (also `ventpy energy lom_energy.csv --plot energy.png`). `energy_totals` adds the fans of each year.
- `gas_forecast(readings, horizon_min, confidence, standard)`: the short-term forecast of each sensor and gas, one row per step, from `gas_readings.csv` (also `ventpy gas-forecast gas_readings.csv --plot forecast.png`). `first_gas_crossings` gives the first time at the limit. Not an alarm system.
- `coverage_table(zones, stations=None)`: required against measured airflow, one row per zone.
- `network_table(branches, singularities=None)`: a solved network, one row per branch.
- `fleet_from_table`, `fan_curve_from_table`, `fan_family_from_table`, `network_from_table`: build one object from many rows (`fan_family_from_table` gives one curve per `fan_id`, the input of `FanCalculator.design`).

A column the library does not know is an error before anything is calculated,
and invalid rows are reported together, with their row number.
