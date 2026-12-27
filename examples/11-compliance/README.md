# Example 11 - Regulatory compliance of measurements, topic by topic

[English](README.md) | [Español](README.es.md)

## What it calculates

The measurements of a synthetic metal mine come in one table, one row per
measurement. Each row has an `id`, a `topic` and the columns of that topic.
`tables.compliance_table` checks every row against a standard and returns
one row per check with the measured value, the limit, the comparison, the
status, the margin and the article that fixes the limit.

The table covers the 11 topics:

| Topic | Columns used here |
|---|---|
| `air_balance` | `q_in_m3min`, `q_out_m3min` |
| `survey_interval` | `survey` (`general` or `inlet_outlet`), `last_survey` (MM/DD/YYYY) |
| `main_fan_panel` | `fan_q_m3min`, `has_control_panel` |
| `reentry` | `minutes_since_blast`, `gases_below_limits`, `initiation`, `misfire`, `no_smoke` |
| `diesel_exhaust` | `co_ppm`, `no2_ppm` |
| `diesel_ambient` | `co_ppm`, `no2_ppm`, `formaldehyde_ppm` |
| `auxiliary_ventilation` | `single_access`, `advance_m`, `has_auxiliary_fan`, `duct_to_face_m`, `working` |
| `dust` | `inhalable_mgm3`, `respirable_mgm3`, `hours_day`, `hours_week`, `altitude_masl` |
| `methane` | `site`, `ch4_percent`, `before_blasting` |
| `air_velocity` | `velocity_ms`, `zone_type`, `diesel` |
| `heat` | `wet_bulb_c`, `globe_c`, `dry_bulb_c`, `air_velocity_ms`, `solar`, `workload`, `work_fraction` |

After the CSV, the script checks two more topics with rows written in the code: `gas_exposure` and total dust against DS 594 (Chile: the CO average of a 10-h shift against 44 ppm x Fj = 30.8 ppm, NO2 peaks against the LPT, the lowest oxygen reading), and `methane_monitoring` under `chile-coal` (every 30 min, DS 132, Art. 279) and `colombia-coal` (category II: every 2 h, at shift start and before blasting, Decreto 1886 de 2015, Art. 60).

The docstring of `compliance_table` lists every column of each topic. A
cell of another topic must stay empty: filling it is an error of the row.

Each check ends in one of four states:

- `compliant` and `non_compliant`: the margin is the distance to the limit,
  in parts of the limit, negative when the check is not met;
- `not_regulated`: the standard fixes no limit for that check (the methane
  of a metal mine in Peru, the intake/outlet survey interval);
- `insufficient_data`: an empty cell means "not measured" and is never a
  pass (row `R-02`, a re-entry with no gas reading).

The same table is checked against Peru (DS 024-2016-EM) and Chile (DS 132,
DS 594): the limits change and so do the verdicts. A short coal case
(methane at a face before blasting and the velocity of a production airway)
is checked against `colombia-coal` (Decreto 1886 de 2015).

The months since the last survey are counted to a fixed date,
`as_of="12/26/2026"`, so the result does not change with the day you run it.
Without `as_of`, the count goes to today.

## Input table

```text
id,topic,q_in_m3min,q_out_m3min,survey,last_survey,...
B-01,air_balance,5200,5000,,,...
S-01,survey_interval,,,general,03/16/2026,...
...
```

## CLI command

```bash
ventpy compliance examples/11-compliance/compliance.csv --standard peru --as-of 12/26/2026 --out result.csv
```

`--standard` takes any of the eight names (`peru`, `chile`, `colombia`,
`mexico` and their `-coal` versions). `--out` saves the table of checks as
CSV or Excel.

## Expected output and INTENTIONAL exit code 2

```text
REGULATORY COMPLIANCE (peru)
ID       TOPIC                  CHECK                      MEASURED      LIMIT UNIT    STATUS
---------------------------------------------------------------------------------------------
B-01     air_balance            balance                       3.846 <=      10 %       compliant
S-01     survey_interval        interval                      9.323 <=       6 months  non_compliant
S-02     survey_interval        interval                      2.806          - months  not_regulated
...
E-01     diesel_exhaust         co                              650  <     500 ppm     non_compliant
...
X-01     auxiliary_ventilation  duct_to_face                     25 <=      15 m       non_compliant
...
V-01     air_velocity           min                            10.8 >=      20 m/min   non_compliant
V-01     air_velocity           max                            10.8 <=     250 m/min   compliant
H-01     heat                   wbgt                          25.05 <=      28 C       compliant

SUMMARY: 11 compliant, 4 non_compliant, 5 not_regulated, 1 insufficient_data
```

The command **ends with `exit code 2`** because four checks are not met:
the general survey is 9.3 months old (limit 6), the CO of the exhaust is
650 ppm (limit 500), the duct is 25 m from the face (limit 15) and the air
moves at 10.8 m/min (minimum 20). A script or a CI job that calls the
command must expect `exit == 2` for this table. With every check met (or
not regulated, or without data) it ends with 0; an input error ends with 1.

Against Chile (`--standard chile`) the summary is 10 compliant, 3 not
compliant and 7 not regulated: the intake/outlet survey (every 3 months)
and the CO of the exhaust (2000 ppm) are met, the respirable dust is not
(DS 594, Art. 66: the limit of 2.4 mg/m3 drops to 1.27 with the factors of
the 48-hour week, Art. 62, and of 4200 m a.s.l., Art. 63).

## The chart

`visualization.plot_compliance(table, lang="en")` draws the margin of each
check as a horizontal bar, green when it is met and red when it is not. The
checks with no margin (not regulated, no data, or a yes/no requirement) have
their state written at zero. The script saves it in both themes (`report`
and `editorial`) and both languages (`en` and `es`), 16 cm wide.

## Regulatory basis

Each check carries its citation in the `citation` column, for example:

- **DS 024-2016-EM, Art. 252**: half-yearly comprehensive evaluation; lit. c,
  intakes and returns differ by no more than 10 %.
- **DS 024-2016-EM, Art. 254 lit. c and d**: CO below 500 ppm and NO2 not
  above 100 ppm in the diesel exhaust.
- **DS 024-2016-EM, Art. 246 lit. f**: auxiliary ventilation in single-access
  workings advanced more than 60 m, with the duct within 15 m of the face.
- **DS 024-2016-EM, Art. 248**: minimum and maximum air velocity.

## Run it

```bash
python examples/11-compliance/run.py            # tables and charts to ./output/
python examples/11-compliance/run.py <folder>   # to another folder
```

It prints the checks against Peru, Chile and the coal case, writes
`compliance_peru.csv`, `compliance_chile.csv` and the four charts, and ends
in `assert` with exit 0 (it is a Python script, not the CLI: the `exit 2`
above is a behavior of the `compliance` command).
