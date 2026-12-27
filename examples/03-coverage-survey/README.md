# Example 3 - Coverage survey: the mine is covered, one zone is not

[English](README.md) | [Español](README.es.md)

## What it calculates

The deficit/coverage analysis of a field ventilation survey
(`CoverageCalculator.analyze_survey`) with 2 zones of type `DevelopmentFace`
(10 workers and a cross-section of 12 m2 each):

| Zone           | Altitude      | Required   | Measured | Coverage    |
|----------------|---------------|------------|----------|-------------|
| Ramp 4200      | 4200 m a.s.l. | 276 m3/min | 350      | 126.8 %     |
| Face N-02      | 2500 m a.s.l. | 276 m3/min | 210      | 76.1 %      |
| **Mine total** |               | **552**    | **560**  | **101.4 %** |

Required per zone: the minimum air velocity of DS 024-2016-EM, Art. 248
(20 m/min) in the cross-section of 12 m2 given in `face_area_m2` gives
`Q_Vel` = 240 m3/min, which exceeds the personnel airflow of Art. 247
(10 × 6 = 60 at 4200 m a.s.l.; 10 × 4 = 40 at 2500 m a.s.l.), so the minimum
air velocity governs in both zones. With 15 % leakage: ceil(240 × 1.15) = 276.

Since 0.5.0 the cross-section has no default value and must be given:
without `face_area_m2` there is no `Q_Vel`, each zone would require only
its personnel airflow (69 and 46 m3/min with leakage) and neither would be
in deficit.

Up to 0.2.1 the minimum was 0.25 m/s (15 m/min), below Art. 248, and each
zone required 207 m3/min; the airflow measurements of the example (formerly
270 and 150) were raised to 350 and 210 to keep the same case: the mine is
covered and one zone is not.

## CLI command

The input is `zones.csv`: one row per zone of the survey, with its
demand data and the measured airflow (`q_measured_m3min`).

```bash
ventpy coverage examples/03-coverage-survey/zones.csv
```

## Expected output and INTENTIONAL exit code 2

```text
ZONE                         REQUIRED     MEASURED   COVERAGE %  STATUS
-----------------------------------------------------------------------------
Ramp 4200                      276.00       350.00       126.8%  OK
Face N-02                      276.00       210.00        76.1%  DEFICIT

TOTAL REQUIRED  : 552.00 m3/min
TOTAL MEASURED  : 560.00 m3/min
GLOBAL COVERAGE : 101.4 %
GLOBAL DEFICIT  : 0.00 m3/min
global_compliant=True  all_zones_compliant=False  compliant=False
WARNINGS:
  - Zone 'Face N-02': DEFICIT of 66 m3/min (coverage 76.087%) - DS 024-2016-EM (as amended by DS 023-2017-EM), Art. 252 lit. g - coverage of the airflow demand per working
```

`GLOBAL DEFICIT` is the deficit of the mine as a whole (Art. 252, lit. f):
0 here, because the mine receives 560 of the 552 m3/min it needs. The
deficit of each zone is in the warnings and in the `deficit_m3min` column
of `--out`.

The command above **ends with `exit code 2`**, not 0. This is intentional:
the CLI uses exit codes to tell an "input error" (1) from a "result
calculated correctly but not reliable" (2: `cmd_coverage` in
`python/ventpy/cli.py` returns 2 when `compliant` is false). Here `compliant = false` because,
although the mine as a whole covers the total required airflow
(560 >= 552), the zone "Face N-02" on its own is in deficit: a result that a
shift engineer should NOT be able to overlook by looking only at the
aggregate. `pytest`/CI runs that call this command must expect `exit == 2`
for this `zones.csv`, not `0`.

## Regulatory basis

- **DS 024-2016-EM (mod. DS 023-2017-EM), Art. 252, lit. f**: the mine as a
  whole must receive an airflow equal to or greater than the required one.
  This is the criterion of `global_compliant` (Σ measured ≥ Σ required).
  Here it is met: 560 ≥ 552.
- **DS 024-2016-EM (mod. DS 023-2017-EM), Art. 252, lit. g**: each
  individual zone of the survey must be covered. This is the criterion of
  `all_zones_compliant`. Here it is NOT met: "Face N-02" has a deficit of
  **66 m3/min** (276 required − 210 measured).

The `compliant` field of the result is the strict conjunction of both
(lit. f AND lit. g), exactly the criterion that exit code 2 enforces.

## Run it

```bash
python examples/03-coverage-survey/run.py
```

The script builds the 2 `ZoneSurvey` objects through the public API
(`ZoneMeasurement`/`VentilationInput`) and calls
`CoverageCalculator.analyze_survey` directly, without going through
`ventpy.cli`. It ends in `assert` with exit 0 (it is a normal Python script,
not the CLI): the `exit 2` documented above is a behavior of the `coverage`
subcommand of the CLI, not of this script.

## Trend of the gaugings

`gaugings.csv` has ten monthly gaugings of the same mine (synthetic data):
`date` (MM/DD/YYYY), `q_required_m3min`, `q_measured_m3min` and
`q_fan_m3min`, the airflow at the fans. The end of `run.py` fits a
least-squares line to the coverage (measured / required) and to the leakage
((fan − measured) / fan) with `tables.trend_summary` and
`tables.gauging_trend`:

```
coverage -13.9 points per year, fitted 100 % on 12/02/2026; leakage +6.0 points per year, over the 15 % allowance since 03/04/2026
```

The fitted coverage reaches 100 % two months after the last gauging, and
the leakage has been above the 15 % the demand allows for since March. It is
a projection (engineering criterion), with a 95 % prediction band: where the
next gauging would fall. From the command line:

```bash
ventpy trend examples/03-coverage-survey/gaugings.csv --plot trend.png
```
