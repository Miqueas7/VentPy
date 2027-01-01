# Registro de cambios

Todas las versiones publicadas de VentPy. El formato sigue
[Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y el versionado es
[semántico](https://semver.org/lang/es/).

## [Unreleased]

### Added

- `examples/07-validation` compares VentPy with two worked examples of McPherson
  (2009), Ch. 7: the equivalent resistance of Fig. 7.2 and the ten airflows of the
  Hardy Cross network of Fig. 7.5.
- `examples/12-solved-problems` solves eleven problems of the same book from their
  statements: a tunnel with a bend, an auxiliary duct and its fan, the fan laws,
  dust dilution, an equivalent resistance, a booster fan, a regulator, shaft
  friction, methane dilution, the yearly cost of an airway and the economic
  diameter of a shaft.
- `examples/13-published-networks` solves four published networks of 35, 13, 46
  and 3 branches and compares their 97 airflows.
- `examples/14-exam-problems` solves seven questions of the GATE exam (Mining
  Engineering) and checks them against the official key.

No change in the library.

## [0.5.1] — 2026-12-27

The values the four standards fix and 0.5.0 only named are now calculated or
checked. The results of 0.5.0 under the general presets do not change: coal
mines and compliance are new paths.

### Added

**Coal mines.** Four presets, also as standard names in every table and in
the CLI (`--standard chile-coal|peru-coal|colombia-coal|mexico-coal`):

- `RegulatoryConfig.chile_coal()`: DS 132, Título V. Airflow and velocities are
  those of `chile()`, because Art. 266 applies the whole regulation to coal
  mines. It adds the methane limits of Art. 274 (2 % at coal-winning faces,
  0.75 % in the general return), 1.5 % before blasting (Art. 285) and the
  bituminous coal dust of DS 594, Art. 66 (1.7 mg/m3 respirable, x Fj x Fa;
  the table has no anthracite row, so `anthracite=True` is `not_regulated`).
  Art. 274 fixes no value for a stope return: that site is `not_regulated`.
  `ch4_percent` warns above the face limit of each standard (2 % in Chile).

- `RegulatoryConfig.peru_coal()`: 4.5 m3/min per person up to 1500 m a.s.l.
  (DS 024-2016-EM, Art. 258 a), raised by the percentages of the Art. 247 scale:
  6.3 / 7.65 / 9.0 m3/min. A zone with `ch4_percent` above 0.5 % is gassy and
  its airflow per person doubles (Art. 259 a), with a warning to measure the
  methane of the return every hour (Art. 259 b), to remove an explosion hazard
  at once (Art. 259 c) and to evacuate the mine until conditions are normal
  (Art. 259 d).
- `RegulatoryConfig.colombia_coal()`: with `diesel_exhaust_co_ppm` at or below
  800 ppm the diesel factor is 4 m3/min per HP (Decreto 1886 de 2015, Art. 54
  par. 2 num. 2), also under `colombia()`; above 1200 ppm the decree fixes no factor, 6 is used and a
  warning says so. The new `coal_airway` (`CoalAirway`: `Trolley`, `Production`,
  `AuxCoal`, `AuxUp`, `AuxDown`, `AuxRock`) sets the minimum velocity of
  Art. 56, in the demand and in the coverage; without it a warning says no
  Art. 56 minimum was applied. Stopes take the 4.5 m/s maximum of Art. 56
  par. 2 without `coal_mine`.
- `RegulatoryConfig.mexico_coal()`, with its own standard
  `RegulatoryStandard.NOM032_Mexico` (NOM-032-STPS-2008), because NOM-023-STPS-2012
  excludes coal mines (numeral 2.2 b). 3 m3/min per worker of the largest shift
  and 6 m3/min per brake HP (8.1.10.1 a), no altitude scale, 0.5 to 8.0 m/s
  (8.1.10.2). Its gas table is the one of NOM-010-STPS-2014, referenced by
  NOM-032-STPS-2008 numeral 3, with a 50 ppm CO ceiling (8.1.12.13) and 19.5 %
  minimum oxygen (8.1.11.3). Where NOM-032-STPS-2008 fixes no value the citation
  says so; no value is taken from NOM-023-STPS-2012.
- New `VentilationInput` fields, also table columns: `ch4_percent`,
  `diesel_exhaust_co_ppm` and `coal_airway`. Under a standard that does not use
  them they are ignored with a warning.
- `chile-small-mining` is accepted as a standard name in the tables and the CLI.
- `RegulatoryTopic` and `regulation_reference(topic, config)` are available in
  Python.

**Exposure limits by shift.** `shift_factor(standard, hours_day=8,
hours_week=None, brief_scala=False)` returns a `ShiftFactor` (`factor`,
`method`, `citation`, `notes`): Fj of DS 594, Art. 62 (Chile: above 8 h a day,
or 0.90 for 8 h days over 45 h a week); Brief and Scala
of Decreto 1886 de 2015, Art. 39 par. 2 (Colombia); NOM-010-STPS-2014, numeral
10.4.1 (Mexico, 6 to 12 h a day and 30 to 60 h a week, a `ValueError` outside).
DS 024-2016-EM asks for the correction and fixes no method: the factor is 1.0
with a note, and `brief_scala=True` applies Brief and Scala as an engineering
criterion. A factor above 1 would relax the limit and is never applied.
`altitude_factor_chile(pressure_mmhg)` gives Fa = P/760 rounded to two
decimals (DS 594, Art. 63).

**Heat stress.** `heat_index(standard, wet_bulb_c, globe_c=None,
dry_bulb_c=None, air_velocity_ms=None, solar=False)` and `heat_limit(standard,
workload, work_fraction=1.0, index_c=None)`, with `Workload` and
`workload_from_metabolic_chile(kcal_h)`: WBGT and the Tabla 1 of Guía N.º 2 of
DS 024-2016-EM (Art. 104), with its limit value and action level (Peru); WBGT
of DS 594, Art. 96 (Chile); WBGT of NOM-015-STPS-2001 (Mexico); effective
temperature and permitted hours of Decreto 1886 de 2015, Arts. 217 and 218
(Colombia).

**Regulatory compliance.** `ComplianceCalculator` checks 13 topics and returns
`ComplianceCheck` items with the measured value, the limit, the comparison,
the `ComplianceStatus`, the margin, the citation and notes: `air_balance`,
`survey_interval`, `main_fan_panel`, `reentry`, `diesel_exhaust`,
`diesel_ambient`, `auxiliary_ventilation`, `dust`, `methane`,
`methane_monitoring`, `gas_exposure`, `air_velocity` and `heat`. Where the standard fixes no value the status is `not_regulated`
and the citation says so; an empty cell is `insufficient_data`, never a pass.

- Each limit comes from the standard's own table: respirable coal dust
  0.9 mg/m3, or 0.4 mg/m3 with `anthracite=True` (`peru-coal`, `mexico-coal`);
  crystalline silica by `SilicaType` (`Quartz`, `Cristobalite`, `Tridymite`,
  `Tripoli`); under `colombia-coal` and `mexico-coal` the methane limit is the
  value at which work stops, so reaching it is `non_compliant` with margin 0
  (also the 500 ppm CO of the Peruvian diesel exhaust);
  NOM-032-STPS-2008 surveys every 7 days (8.1.11.1). Under `chile` the methane
  check is `not_regulated` and points to `chile-coal`: DS 132 fixes methane
  limits only for coal mines (Título V, Arts. 274 and 285). The
  30 m duct distance of DS 132, Art. 141 applies to development drifts, not
  to stopes. The Peruvian WBGT limit cites Art. 104 and Anexo 13 with
  Guía N.º 2. In Chile an inhalable value is `not_regulated`: DS 594, Art. 66
  fixes total dust and the respirable fraction. `anthracite` under `peru`,
  `mexico` or `chile`, and `coal_airway` outside Colombia, leave a note naming
  where they apply and do not change the verdict.
- `gas_exposure` (`GasExposureMeasurement`): the 8-h average against the gas
  table of each standard times its shift factor (Fj, Brief and Scala,
  NOM-010 10.4.1; Peru 1.0 with a note), the STEL and the ceiling as printed,
  the oxygen minimum and maximum, and the excursions of DS 594, Art. 60 in
  Chile (up to 5 times the LPP, or the LPT if there is one; 4 a day; one an
  hour). Peru, Colombia and Mexico allow 4 STEL exposures a day, 60 min
  apart. Methane goes to the `methane` topic under a coal preset and where the
  table is in % (the explosive limits of Chile and Colombia); in ppm under
  `peru` or `mexico` (DS 024-2016-EM Anexo 15, NOM-010-STPS-2014) it is checked
  as an exposure, with a note that 1 % = 10,000 ppm. The Chilean CO LPP stays at 44 ppm (DS 594,
  Art. 66); the 40 ppm of DS 132, Art. 135 is the diesel stop threshold of
  `diesel_ambient`.
- `methane_monitoring` (`CoalCategory`: `I`, `II`, `III`): how often methane
  is read. Decreto 1886 de 2015, Art. 60, by the category of Art. 58 (I at
  shift start and before blasting; II also at least every 2 h; III
  continuous, so an interval given there is `not_regulated`); DS 132, Art. 279, every 30 min; DS 024-2016-EM, Art. 259 b),
  every hour in a gassy zone; NOM-032-STPS-2008, 8.2.13.2, at the start,
  during and at the end of each shift. Outside coal mines it is
  `not_regulated`.
- `DustMeasurement.total_mgm3`: total dust in Chile, DS 594, Art. 66,
  8 mg/m3 x Fj x Fa.
- `tables.compliance_table(rows, standard="peru", as_of=None)`: one row per
  measurement in, one row per check out (`id`, `topic`, `check`, `measured`,
  `limit`, `unit`, `comparison`, `status`, `margin`, `citation`, `notes`). A
  cell of another topic is a row error. Survey months are counted by calendar
  from `last_survey` (MM/DD/YYYY) to `as_of`.
- `ventpy compliance <table> [--standard ...] [--as-of MM/DD/YYYY] [--out FILE]`
  prints the checks and a summary; the exit code is 2 when a check is
  `non_compliant`.
- `visualization.plot_compliance`: the margin of each check as a bar, green if
  compliant and red if not; checks with no limit or no data are labelled at
  zero. A strict limit reached reads "0 %" in red. The axis stops at
  +/-200 %; a longer bar is cut at the edge and its label keeps the true value.
- `examples/11-compliance` checks a synthetic mine against Peru, Chile and
  `colombia-coal`, and `examples/06-charts` draws the compliance chart (28
  charts).

- The ten examples have their README in Spanish too (`README.es.md`), with a
  language selector at the top of each one.

### Changed

- `RegulatoryStandard` has a fifth member, `NOM032_Mexico`, and
  `RegulatoryConfig.for_standard(RegulatoryStandard.NOM032_Mexico)` returns
  `mexico_coal()`. C++ code with a `switch` over the enum needs the new case.
- `coal_mine = True` under a general preset (Peru, Chile, Colombia or Mexico)
  keeps its result and its warning now names the coal standard to use
  (`chile-coal`, `peru-coal`, `colombia-coal` or `mexico-coal`) instead of saying the coal
  rules are not implemented.
- The heat stress referral of the thermal demand (`RegulatoryTopic.ThermalStressReferral`)
  now names `heat_index` and `heat_limit`, and under DS 024-2016-EM also
  Guía N.º 2. Only the citation text changes; no airflow changes. This closes
  the Peruvian thermal floor above 29 C: the standard is silent and the floor
  stays as an engineering criterion, as in 0.5.0.

### Fixed

- `FanCalculator.operating_point`: without an operating point (the system curve
  does not cross the fan curve) `stall_ok` is now `False` for every curve. A
  monotonically decreasing curve gave `True` with Q = 0, while a curve with a peak
  gave `False`; the CSV of `ventpy fan --out` carried the same value.
- `ventpy fan`: when the system curve does not cross the fan curve there is no
  operating point, and the `STALL MARGIN` line now says `no verdict (no operating
  point)` instead of `OK` with a 0.0 % margin. The exit code was already 2.
- Tables with `;`: a value such as `0.025` (a point where the comma is the
  decimal mark) is now a row error that says so; it was read as 25.
- `tables.*` read the standard name in any case and with spaces around it
  (`"Peru"`, `" PERU "`), as the CLI already did.

## [0.5.0] — 2026-12-26

From this version the changelog is written in English, like the rest of the
library. It also carries everything listed under 0.4.0, which was never
published to PyPI.

### The demand is the one the standard states

`VentilationGovernor` was checked against published calculations from the
four countries: 60 documents from Peru, 9 from Chile, 8 from Colombia and 14
from Mexico. The formulas of each standard matched; the full calculation did
not, because of four choices of its own that no document makes. They change
from this version. **Results for the same input are different from 0.4.0.**

| | Until 0.4.0 | From 0.5.0 |
|---|---|---|
| Altitude | The airflow per person and per HP of the standard was multiplied by an air-density correction (10.63 m3/min per person instead of 6 at 4200 m a.s.l. under DS 024-2016-EM) | The value of the standard, as written. The correction is an option: `altitude_correction = True` |
| Minimum velocity | `face_area_m2` defaulted to 12 m2 and the minimum velocity raised the personnel airflow, also in the mine total (17 workers gave 240 m3/min instead of 51) | `face_area_m2` defaults to 0, "not given". The minimum velocity is its own term, `q_velocity_m3min`, only in faces, stopes and ramps with a given section and where the standard sets a minimum: under NOM-023-STPS-2012 only with diesel machinery (numeral 8.4.4 b), and not under Decreto 1886 de 2015 |
| Faces, stopes and ramps | The largest of personnel, diesel and the other criteria | Personnel is added to diesel (DS 132, Art. 132; NOM-023-STPS-2012, numeral 8.4.4 a) and that sum is compared with blasting, dust, heat and the minimum velocity |
| Blasting under Decreto 1886 and NOM-023 | The dilution of every gas to its limit was added to the demand (tens of thousands of m3/min under the 0.2 ppm NO2 limit) | Reported in `q_blasting_m3min` with a warning and left out of the demand: it is a re-entry condition |

- New `BlastingParams.empirical_dilution`: the formula
  Q = 100 x A x a / (d x t) with d = 0.008 % (16.67 x kg for 30 minutes),
  which is what the Chilean and Colombian guides and theses use. It counts
  in the demand under every standard except the Peruvian mine total, where
  Anexo 38 rules.
- New `governing_factor` values: `personnel + diesel (Q_Per + Q_Eq)` and
  `minimum air velocity (Q_Vel)`.
- `plot_flow_comparison` and the HTML report show the minimum-velocity term
  when there is one. The mine total carries no minimum-velocity check, and
  `hot_levels = 0` does not need a section.
- The section is optional. In a face, blasting by contaminant without a
  section leaves out the volume-exchange and sweep-velocity criteria. In the
  Peruvian mine total, Q_Ex = A x V x N and Q_Te = Vm x A x N cannot be
  computed without the average area: 12 m2 is assumed and a warning says so.
- Under Decreto 1886 de 2015 there is no minimum-velocity term: the decree
  sets minimum velocities only for coal mines. The engineering value by type
  of working stays as a warning.
- Fixed: in the Peruvian mine total, when Q_Ex governed (Anexo 38 num. 2)
  the result reported the governing airflow and the leakage of the summation
  it had discarded (0 m3/min with no workers, against a total of 900). The
  governing airflow is now Q_Ex, with no leakage.
- The thermal, dust, fan and Atkinson calculations keep using the air density
  of the site: that is physics, not a correction of a regulatory figure.

Four more changes move figures (decided on 2026-12-24):

- **Dust:** `DustParams.water_suppression` is `False` by default. The 70 %
  suppression that was on by default cut the airflow to a third without anyone
  asking for it (50 mg/s gave 300 m3/min; it gives 1000). Set
  `water_suppression = True` to count on it.
- **Minimum velocity (Q_Vel):** the demand uses the minimum velocity of the
  standard, not the engineering value by type of working. A 20 m2 ramp asks for
  300 m3/min under DS 132 (15 m/min; it was 360) and 305 under
  NOM-023-STPS-2012 with diesel (15.24 m/min; it was 360). The engineering
  value stays as a velocity warning.
- **Thermal:** the 30 m/min velocity floor no longer disappears above 29 C
  (12 m2 with air at 29.01 C asked for 86 m3/min against 360 at 29.0 C). Above
  29 C it is kept as an engineering criterion, with a warning, and the citation
  stays that of the heat balance.
- **Personnel:** when the activity level or the density correction raises the
  airflow per person above the standard, the citation ends with
  "+ activity or density correction (engineering criterion)". The figures do
  not change.

### Charts redesigned

- Two themes for the 24 charts, the dashboard and the HTML report:
  `VentPyStyle.report()` (the default, a data sheet with a title block, a card
  for the plot and side panels with the key figure) and
  `VentPyStyle.editorial()` (serif titles on a paper background). Each figure
  carries its title, a one-line reading, the citation and the key result, and
  reads at 16 cm wide.
- Colours are set by role, not chart by chart: `primary`, `accent`,
  `background`, `surface`, `text`, `muted`, `ok`, `warning`, `alert` and
  `series`. `VentPyStyle.report(accent="#C2410C", primary="#1C1917")` recolours
  every chart; the lighter tones are derived from the roles. A value that is
  not a hex colour raises `ValueError`. `viz.set_default_style(style)` sets the
  style for the session and `style=` does it for one chart.
- With `ax=` a chart is drawn on the given axes without the frame, as before.
- With `lang="es"` the dashboard translates the governing factor and the footer
  citation reads in Spanish. Official names (`DS 024-2016-EM`, `Anexo 38`,
  `Decreto 1886 de 2015`, `NOM-023-STPS-2012`) stay as each country writes them;
  a phrase the glossary does not know stays in English.
- `plot_duct_options(..., currency="USD")` names the unit of the costs; without
  it the axis says they are in the currency of the inputs.
- `plot_balance_by_year(..., cite="...")` puts the source of the airflows in the
  footer; without it the footer gives the coverage formula.

**What changes for code that inspects the figures**

- Titles are in the frame: read them with `fig.get_suptitle()`, not
  `ax.get_title()`. `fig.axes[0]` is the frame canvas.
- `create_dashboard` returns two axes (bars and canvas) instead of four.
- `plot_flow_comparison`, `plot_coverage`, `plot_station_velocities` and
  `plot_pressure_losses` draw horizontal rows; the last three no longer fill
  `ax.containers`.
- `plot_flow_breakdown` is a ring with the governing airflow in the centre;
  `compact=True` gives the small version with a legend.
- `plot_gas_limits` is a gas by standard table. A limit that a standard gives
  in another unit (the CH4 ceiling: ppm in Peru, % by volume in Chile and
  Colombia) is converted to the unit of its row.
- `plot_duct_options` still returns `(fig, (ax_cost, ax_hydraulics))`, with
  the costs as lines and pressure drop and velocity in their own panels.
- `plot_balance_by_year`: default `figsize` is (12, 8) instead of (12, 6).
- `plot_blasting_flow_vs_time`: the default sweep is every minute instead of
  every five.
- `plot_dust_flow`: the footer cites the article of each standard.
  `plot_fan_altitude` cites McPherson for the density correction.
- `plot_network`: the non-convergence notice is in the figure title.
- `plot_pressure_losses`: the Pareto of a network with more than 12 branches
  shows the 12 largest; `top=n` shows n.

### English only

Warnings, error messages, the CLI, docstrings and chart texts are now in
English. Official regulation names are not translated: `DS 024-2016-EM`,
`Art. 247`, `Anexo 38`, `Decreto 1886 de 2015`, `NOM-023-STPS-2012` and the
acronyms LMP, LEO, LPP, VLP and VLE-PPT stay as each country writes them. The
terms used are listed in [`GLOSSARY_ES_EN.md`](GLOSSARY_ES_EN.md). Numbers and
cited articles are the same as before: a test compares them against the
output of the previous version for the four standards.

**What changes for existing users**

| Before | Now | Old name |
|---|---|---|
| `ventpy demanda`, `lmp`, `cobertura`, `red`, `ventilador` | `ventpy demand`, `gas-limits`, `coverage`, `network`, `fan` | works with a warning, removed in 0.6 |
| `--norma` | `--standard` | works with a warning, removed in 0.6 |
| CLI JSON input and `--json` | CSV or Excel tables and `--out` | **not kept**: a `.json` file exits with code 1 and a message that points to the tables |
| coverage status `SOBREVENTILADO`, `ADVERTENCIA` | `OVERVENTILATED`, `WARNING` (`OK` and `DEFICIT` unchanged) | **not kept**: update any script that reads it |
| C++ headers `caudal_*.hpp`, `cobertura.hpp`, `ducto.hpp`, `limites_gases.hpp`, `normativa.hpp`, `red.hpp`, `ventilador.hpp` | `diesel_flow.hpp`, `blasting_flow.hpp`, `leakage_flow.hpp`, `personnel_flow.hpp`, `dust_flow.hpp`, `thermal_flow.hpp`, `coverage.hpp`, `duct.hpp`, `gas_limits.hpp`, `regulations.hpp`, `network.hpp`, `fan.hpp` | forwarding headers with a compiler message, removed in 0.6 |
| chart texts in Spanish | English by default | pass `lang="es"` to any `plot_*` function |
| example folders in Spanish | `01-demand-peru` … `08-synthetic-mine` | renamed |

Code that matches the text of a warning or an error must be updated. The
Python and C++ names of classes, functions and fields do not change: they
were already in English.

### Batch calculation from tables

New module `ventpy.tables`: one row per scenario, one call for the whole
table. Each function takes a list of dicts or a pandas DataFrame and returns
the same kind of object. pandas is optional and is never imported by VentPy.

- `demand_table(scenarios, fleet=None, standard="peru")`
- `coverage_table(zones, stations=None, standard="peru", params=None, fleet=None)`
- `network_table(branches, singularities=None, solver=None, atmospheric=None, standard="peru")`
- `fleet_from_table`, `fan_curve_from_table`, `fan_family_from_table`,
  `network_from_table`

Columns use the same names as the tables of the CLI, with a dot for
nested fields (`atmospheric.altitude_masl`). An empty cell means "not given".
An unknown column or an invalid row stops the run before any calculation, and
the error lists the rows by number. See
[`examples/09-tables`](examples/09-tables/).

### Projected airflow balance of the mine plan

- `tables.balance_table(years, fleet=None, standard="peru")`: one row per year
  of the mine plan, with the demand of that year against the airflow the fans
  supply (`q_supplied_m3min`): `q_required_m3min`, `coverage_pct`,
  `difference_m3min` and `in_deficit`, ordered by year.
  `tables.first_deficit_year` gives the first year in deficit.
- `ventpy balance years.csv [--fleet F] [--plot balance.png]` prints the table,
  `FIRST DEFICIT YEAR` and draws `plot_balance_by_year`.
- It is a projection (engineering criterion), labelled as such; it never says
  compliant for the years to come, and it always ends with exit 0.
- The year is a whole number (2027): a date is an error. One standard for the
  whole plan, and each year once.
- [`examples/09-tables`](examples/09-tables/) has a five-year plan.

### Trend of the periodic gaugings

- `TrendCalculator.fit(x, y, confidence=0.95)` (C++ core): least-squares line
  with R², the residual standard deviation and a prediction interval
  (Student's t, `student_t_quantile`), `predict(x)` and `crossing(level)`.
- `tables.gauging_trend(gaugings, until=None, confidence=0.95)`: the coverage
  (measured / required) and, if the table has `q_fan_m3min`, the leakage
  ((fan − measured) / fan) of each gauging, with the fitted line and its band,
  plus projected rows up to `until` (default: one year after the last gauging).
  `tables.trend_summary` gives the slopes in points per year, R² and the date
  each line crosses 100 % coverage and the leakage allowance (15 %, the
  `default_leakage_factor` of the standard).
- `ventpy trend gaugings.csv [--until MM/DD/YYYY] [--confidence 0.95]
  [--plot trend.png]` prints both trends and the table, and draws
  `plot_gauging_trend` (chart 23).
- Dates are MM/DD/YYYY, in the table and in the output. A date that reads as
  DD/MM/YYYY (month above 12) is an error that says so; an Excel date cell is
  read as its date. A repeated date, fewer than 3 gaugings or a fan column with
  gaps are errors.
- It is a projection (engineering criterion), labelled as such, and it always
  ends with exit 0. The band is a prediction interval for the next gauging,
  not a confidence interval of the line.
- [`examples/03-coverage-survey`](examples/03-coverage-survey/) has ten monthly
  gaugings.

### Rock and air temperatures of the mine plan, year by year

- `project_thermal(params, atm, q_supplied_m3min, config)` (C++ core,
  `ThermalFlowCalculator::project`) gives `ThermalProjection`: the virgin rock
  at the depth (surface rock + gradient × depth), the air on arrival after
  autocompression, the rise from the heat of equipment and oxidation
  (heat / (ρ × Q × cp)) and the estimated air, with its band: below 24 C,
  24-29 C (the 30 m/min floor) or above 29 C (a WBGT heat stress assessment).
- `tables.temperature_table(years, standard="peru")`: one row per year and
  zone, with `q_supplied_m3min` and the `thermal_params.*` and `atmospheric.*`
  columns of the demand table; the other demand columns are accepted and
  ignored. `tables.first_temperature_years` gives, by zone, the first year at
  24 C or more and the first year above 29 C.
- `ventpy temperature years.csv [--plot temperature.png]` prints the table and
  those years, and draws `plot_temperature_by_year` (chart 24).
- The thresholds are the ones of the thermal calculator in the four presets,
  and the citation of each standard says where they come from. Where the
  standard uses WBGT, a dry bulb above 29 C refers to an assessment; it is
  not a non-compliance.
- The air leaves out the heat from the rock, so it is a lower bound; when the
  rock is hotter than the air a warning says so. Without a rock temperature or
  a gradient the defaults (25 C, 1.0 C/100 m) are used, with a warning that
  asks for measured values. The heat goes in kW, as in `ThermalParams`.
- A projection (engineering criterion), labelled as such; it always ends with
  exit 0. [`examples/09-tables`](examples/09-tables/) has two levels over three
  years.

### Methane of a coal mine, year by year

- `project_methane(params, config)` (C++ core, `MethaneCalculator::project`)
  gives `MethaneProjection`: the emission (t/day / 1440 × specific emission
  in m3/t) and the airflow that keeps the peak under the limit,
  Q = emission × peak factor × 100 / (limit − intake %), the mass balance of
  NIOSH IC 9486. With the supplied airflow it adds the concentration, the
  coverage and whether the site is in deficit.
- `MethaneParams.site` is `MethaneSite.Face`, `StopeReturn` or `MainReturn`,
  and the limit is the one of each standard for that site: Colombia,
  Decreto 1886 de 2015, Art. 53 (1.0 % / 1.5 % / 1.0 %); Mexico,
  NOM-032-STPS-2008, 8.1.4 (1.0 % / 1.5 % / 1.5 %); Chile, DS 132, Art. 274
  (2.0 % at the face, 0.75 % in the main return; the stope return takes
  0.75 % as an engineering criterion); Peru, DS 024-2016-EM, Art. 259
  (0.5 %).
- `methane_specific_emission(production_t_day, q_return_m3min,
  return_ch4_pct, intake_ch4_pct=0)` turns a gauging of the return into the
  specific emission, and `tables.methane_calibration` does it for each row of
  a table.
- `tables.methane_table(years, standard="peru")`: one row per year and zone,
  with `site`, `production_t_day`, `specific_emission_m3_t`, `intake_ch4_pct`,
  `peak_factor` and `q_supplied_m3min`. `tables.first_methane_deficit_years`
  gives, by zone, the first year in deficit. Under Colombia each row also has
  the indicative category of Art. 58; the mining authority classifies the
  mine.
- `ventpy methane years.csv [--standard colombia] [--plot methane.png]` prints
  the table, the first deficit years and the category, and draws
  `plot_methane_by_year` (chart 25).
- Without a peak factor the mean emission is used (1.0) with a warning:
  NIOSH IC 9486 asks the dilution to cover the peaks and gives no single
  factor. A projection (engineering criterion), labelled as such; it always
  ends with exit 0. [`examples/09-tables`](examples/09-tables/) has a face and
  a return over three years, and a calibration.

### Fan energy and cost, year by year

- `project_fan_energy(params)` (C++ core, `FanEnergyCalculator::project`)
  gives `FanEnergyProjection` from the operating point of a fan in one year:
  the electric power P = (Q/60) × Δp / efficiency / 1000, the energy
  (P × hours) and, with a tariff, the cost. The efficiency is the overall one
  (fan × motor × drive).
- With the airflow the mine needs that year (`q_required_m3min`) at or below
  the one the fan delivers, it adds the scenario with a variable frequency
  drive by the affinity laws: speed N = required / delivered, power × N³ (same
  network, constant efficiency). A fan that does not deliver the required
  airflow gets a warning and no scenario.
- `tables.energy_table(fans, currency="USD")`: one row per year and fan, with
  `q_m3min`, `pressure_pa`, `efficiency` (default 0.65), `hours_per_year`
  (default 8760), `tariff_per_kwh` and `q_required_m3min`. A missing
  efficiency or number of hours takes its default with a warning; without a
  tariff there is no cost (no price is assumed). `tables.energy_totals` adds
  the fans of each year, also with VFDs where they apply.
- `ventpy energy fans.csv [--currency USD] [--plot energy.png]` prints the
  table and the totals by year, and draws `plot_energy_by_year` (chart 26).
- No standard requires this calculation: a projection (engineering
  criterion), labelled as such; it always ends with exit 0.
  [`examples/09-tables`](examples/09-tables/) has a main fan and a booster over
  three years.

### Short-term gas forecast of the continuous monitoring

- `forecast_gas(values, horizon_steps, confidence=0.95)` (C++ core,
  `GasForecaster::forecast`) gives `GasForecast`: Holt's exponential smoothing
  (level and trend, alpha and beta fitted on a grid from 0.05 to 0.95 by the
  one-step squared error) and the prediction band of Hyndman and
  Athanasopoulos, σ²[1 + (h−1)(α² + αβh + β²h(2h−1)/6)], with Student's t.
  Neither the forecast nor its band goes below 0. It needs 12 readings or more.
- `tables.gas_forecast(readings, horizon_min=60, confidence=0.95,
  standard="peru")`: one series per sensor and gas, from `time`
  (MM/DD/YYYY HH:MM, or a datetime), `gas`, `value`, and optionally `sensor`
  and `unit` (`ppm` or `%`, converted to the unit of the limit). The step is
  the median interval; after a gap longer than 1.5 steps only the readings
  after it are used, with a warning. One row per forecast step, with the limit
  of the standard for the gas: its ceiling, else its STEL, else its 8 h TWA
  (with a warning that it is an 8-hour average). O2 is not forecast.
  `tables.first_gas_crossings` gives, by sensor and gas, the first time the
  forecast and its upper band reach the limit.
- `ventpy gas-forecast readings.csv [--horizon 60] [--confidence 0.95]
  [--standard] [--plot forecast.png]` prints the forecast and the first
  crossings, and draws `plot_gas_forecast` (chart 27) in % of the limit of
  each gas.
- It is a projection of the trend (engineering criterion), **not an alarm
  system**, and every output says so; it always ends with exit 0. ARIMA and
  neural networks are left out: the published evidence for them is weak and
  they would add dependencies foreign to the C++ core.
  [`examples/09-tables`](examples/09-tables/) has the CO and NO2 of one sensor
  every 5 minutes.

### The command line reads tables

The CLI input is a CSV or Excel table, one row per scenario, zone, branch or
curve point, with the column names of `ventpy.tables`. JSON input and
`--json` are removed: a `.json` file, or one that starts with `{` or `[`,
exits with code 1 and a message that points to the tables.

- `--out result.csv` (or `.xlsx`) saves the result table: one row per
  scenario, zone, branch, gas or curve point. It is written even when the
  exit code is 2.
- `--fleet`, `--stations`, `--branches` and `--singularities` take the
  other tables; the parameters that are not a table (`CoverageParams`,
  `SolverParams`, the atmosphere of the fan) are options.
- The delimiter is detected: with `;` the comma is the decimal mark. The
  encoding is UTF-8 (with or without BOM) or cp1252. Excel reads the first
  sheet.
- Booleans take `true/false`, `yes/no`, `1/0`, `si/sí/no` and
  `verdadero/falso`.
- Errors name the file, the row and the column: an unknown column, a cell
  that cannot be read and a repeated header stop the run before any
  calculation.
- The examples 01 to 04 read CSV files; the JSON cases moved to
  `tests/python/data/examples_json` as references of the tests.

### Fan design by similarity

- `FanCalculator.scale_curve(curve, diameter_m, speed_rpm)` moves a
  catalog curve with the fan laws (McPherson 2009, sec. 10.4).
- `FanCalculator.design(family, q_m3min, pressure_pa, params)` takes a
  family of curves of one model (several blade angles), fixes the speed or
  the diameter, finds the other one for the duty point and returns the
  curve used, the efficiency, the shaft power and the smallest listed motor
  that covers it (`FanDesignParams`, `FanDesignResult`). Without a motor
  that is large enough the result carries a warning.
- `FanCurvePoint.efficiency` and `power_kw`, `FanCurve.diameter_m` and
  `speed_rpm`; all optional.
- `fan_family_from_table` builds the family from a table with a `fan_id`
  column.
- `ventpy fan-design family.csv --flow Q --pressure P --catalog-diameter D
  --catalog-speed N`, with `--plot` for the chart and `--out` for the
  scaled curves; exit 2 when no listed motor fits or the duty point is in
  the stall zone.
- `plot_fan_design` (chart 22): the scaled family, the system curve and the
  duty point, with the design on the side.
- [`examples/10-fan-design`](examples/10-fan-design/).

### Added

- CLI columns that were only reachable from Python: `blasting_params.blasting_levels`,
  `silica_cristobalite_or_tridymite`, `coal_mine`, `personnel.*` and
  `duct_params.*`.
- `openpyxl` in the `test` extra, for the Excel tests.
- `ventpy --version`.
- `ThermalFlowResult.ventilation_feasible`: false when the temperature margin is
  0.5 C or less. The airflow is then 0, or only the velocity floor, because
  ventilation alone cannot reach the target, not because no air is needed.
- Python: `DieselFleet.add_equipment(name, hp, availability, utilization, tier,
  has_dpf=False)`, which C++ already had.
- Atkinson: a warning when `perimeter_m` is smaller than the perimeter of a
  circle with area `area_m2`, which no cross-section can have.

### Fixed

- Inputs that gave a wrong demand without an error are now rejected: negative
  or NaN `num_joints`, `leakage_per_joint` and `leakage_per_100m` (a negative
  number of joints gave a negative leakage), `safety_factor` below 1 or not
  finite, `simultaneity_factor` outside (0, 1], and a negative `num_workers`.
- `barometric_pressure_kpa`: 0 still means "not measured"; any other value
  must be between 30 and 200 kPa. NaN and negative values used to fall back
  to the ISA pressure silently.
- Coverage: a zone that measures exactly the required airflow is compliant.
  10 m2 at 20 m/min against 200 m3/min was reported with a deficit of 1 m3/min
  because of floating-point rounding.
- The coal-mine warning cited Decreto 1886 de 2015 under every standard. It
  now does so only under the Colombian preset.
- Under the Mexican preset the coal-mine warning now points to
  NOM-032-STPS-2008, numeral 8.1.10.1, which governs underground coal mines
  and which VentPy does not implement.
- Python: `RegulatoryConfig(RegulatoryStandard.D1886_Colombia)` returned the
  Peruvian values under the Colombian label. A value left out of the
  constructor now comes from the preset of the standard given.
- C++: `RegulatoryConfig(RegulatoryStandard::DS132_Chile)` had the same defect;
  with only the standard it now builds the preset of that standard.
- Blasting: the minimum-velocity floor was rounded up one extra m3/min for some
  sections (20 m2 with ANFO gave 501 m3/min instead of 500).
- Blasting: `dilution_time_min = 0`, the default of `BlastingParams`, was an
  error. It now means the dilution time of the configuration (30 min in the four
  presets, an engineering criterion). A negative time is still an error.
- A measured `barometric_pressure_kpa` now also corrects the blasting dilution and
  the diesel altitude correction; they used the ISA pressure of the altitude.
- `AtmosphericCorrections.volume_correction_factor` is the factor the calculators
  apply, the pressure ratio: 1.000 at sea level whatever the air temperature. It
  used to report 1.017 at sea level with air at 20 C. `density_ratio` does not
  change.
- With a safety factor the total no longer gains 1 m3/min from binary rounding
  (30 workers at sea level with a factor of 1.1 gave 100; it is 99), and the
  warning reads "Safety factor 1.1 applied".
- Coverage: a mine with one zone could be reported as non-compliant with a
  deficit of 1 m3/min while its only zone complied.
- Charts with a safety factor: the dashboard, the comparison, the breakdown and
  the leakage chart showed "governing + leakage" figures that did not add up
  to the total and charged the safety factor to leakage. They now show the
  governing airflow times the factor.
- `plot_flow_comparison(unit="CFM")` converts the values; it only changed the
  label.
- `coverage_table` rejects a `standard` column: it was accepted and ignored.
  The standard of a survey goes in the `standard` argument.
- CLI: an invalid argument exits with 1 (2 stays reserved for an unreliable
  result), and the output is UTF-8, so a redirected Windows console no longer
  dies on a warning with a symbol.
- `generate_html_report(include_charts=False)` works again without matplotlib,
  and the wheel tests no longer fail to collect without it.
- Charts take their limits from the calculation: `plot_station_velocities`
  uses the velocity range the survey was judged against
  (`MineCoverageResult.velocity_min_mpm` and `velocity_max_mpm`, new) and
  `plot_fan_operating_point` the stall margin of the operating point
  (`FanOperatingResult.stall_margin_required`, new). A chart drawn without
  repeating the parameters could contradict the result.
- `plot_network`: the total airflow no longer depends on the order of the
  branches, and a `root` that is not a node of the network is an error.
- `plot_pressure_losses` and `plot_pressure_profile` say in the title when the
  network did not converge.
- The fleet tables and the CLI take `has_dpf`, `has_doc` and
  `no2_fraction_of_nox`, which the documentation pointed to and the schema
  rejected.
- `python -m ventpy` runs the command line.
- The HTML report escapes the title and the warnings, and no longer shows
  percentages of a governing airflow of zero.
- Charts need matplotlib 3.8 or later (`ventpy[viz]`); 3.7 was declared but
  the charts use a function it does not have.
- A velocity exactly at a limit of the standard (3000 m3/min in 12 m2, 250
  m/min) no longer warns of being out of range.
- A negative or non-numeric `face_area_m2` in the demand is an error; it was
  accepted in silence.
- Personnel: the airflow no longer gains 1 m³/min from binary rounding (30 workers at
  3.9 m³/min per person are 117, not 118). It moved about one case in thirteen with heavy
  or very heavy activity.
- Thermal above 29 C with an infeasible heat balance: the velocity floor is cited as an
  engineering criterion, with its warning, and no longer as Art. 252.d. The warning about
  the floor appears only when the floor is what sets the airflow.
- Demand: a velocity exactly at the maximum of the standard no longer warns (3000 m³/min
  in 12 m² under DS 024-2016-EM), as in the network and Atkinson calculations.
- Network sketch: the total airflow names the node it leaves from.
- Comparison chart, editorial theme: the leakage note shows the safety factor.
- Dashboard: the headline of a whole-mine result says "mine" also when blasting governs.
- Importing `ventpy.__main__` no longer ends the process.
- `velocity_ok` of the demand follows the standard: it is false below the minimum or above the maximum that the standard sets, and true where the standard sets none. The engineering minimum by type of working is only a warning (a 20 m2 ramp under DS 132 at 15 m/min gave `velocity_ok = False` against 18 m/min)
- Parts of a standard keep their official name in the citations: "Título XV" and "Título V" (DS 132), "Tabla I.1" (NOM-010-STPS-2014) and "numeral 8.4.4" (NOM-023-STPS-2012), instead of "Title", "Table" and "section"
- The minimum velocity warning rounds the velocity ("Velocity 0.17 m/min", two decimals, not "0.166667")
- The thermal texts write "DT" instead of the Greek delta, which a cp1252 console could not print from a user script
- `ventpy demand` in text mode lists the warnings one per line with a dash
- `save_report` takes `style`, like `generate_html_report`
- The docstring of `safety_factor` says ">= 1.0", which is what is validated (it said 1.0 to 2.0)
- A shortcut given together with its block is an error, in the tables and in the CLI: `num_workers` with `personnel.num_workers`, `altitude_masl` with `atmospheric.altitude_masl`, `leakage_factor` with `duct_params` (one of the two was dropped without notice)
- Tables: an unknown nested column lists the valid columns of its block (`blasting_params.kg` lists `blasting_params.explosive_kg` and the rest)
- `calculate_personnel_flow` cites the altitude scale of Art. 247 when it applies, as the Governor already did (the citation said "3 m3/min per person" next to a result of 6)
- Tables: an argument that is not a table (a dict of lists, a file name) gives an error that says what a table is, instead of a Python conversion error
- `ventpy fan --out` carries `stall_margin_required`, which the text report already showed
- Coverage: a measuring station outside the velocity limits leaves the zone non-compliant (new `ZoneCoverageResult.velocity_ok`, status `VELOCITY`, exit code 2) even when the airflow is enough; before, the zone came out compliant with only a warning. Under Colombia, where VentPy applies no minimum of the decree (it sets them only for coal mines), the engineering 15 m/min only warns; a `min_velocity_mpm` set by the user still counts
- Coverage under Mexico: the minimum of 15.24 m/min (numeral 8.4.4 b) applies to a zone only when it has a `diesel_fleet`; without diesel the engineering 15 m/min only warns
- Coverage under Colombia: a stope of a coal mine (`coal_mine`) is held to the maximum of 270 m/min, as the demand already was, and the coal-mine warning of the demand is repeated in the coverage warnings with the name of the zone
- Coverage: when the minimum velocity of a station is a `min_velocity_mpm` set by the user, the warning says so
- `compare_zone` and `velocity_limits` take `diesel` and `coal_stope` (defaults `True` and `False`, the behaviour they had)
- Network: a warning when no branch has `fan_pressure_pa`; the airflows came out close to zero without notice
- Fan design: the "cannot be reached" message gives the pressure at the air density of the site, and a 0 in a partial set of efficiencies says that it counts as not given
- `ventpy fan-design --out`: pressure and power at the air density of the site, with a new column `air_density_kg_m3`; they were at the catalog density while the text report was at the site's. `--density` together with `--altitude-masl` or `--dry-bulb-temp-c` is an error
- CLI tables: with `;` as separator the point groups thousands (`1.250,5`) and a decimal point is an error; a `.xls` file is rejected with a message to save it as `.xlsx` or CSV; an `.xlsx` that cannot be read names the file; a row shorter than the header is an error; the line numbers in errors count blank lines
- CLI: `--out` must end in `.csv` or `.xlsx` and `--plot` in `.png`, `.svg` or `.pdf`, in a folder that exists; this is checked before the calculation, not after it
- `ventpy coverage`: the line `TOTAL DEFICIT` is now `GLOBAL DEFICIT`, the deficit of the mine as a whole (Art. 252, lit. f); the deficit of each zone is in the warnings and in `--out`
- Tables: the values of `zone_type` and the other enumerations ignore capitals (`stope`, `STOPE`)
- Tables: with a fleet table, a repeated scenario key is an error; the rows with the same key were merged into one scenario
- Charts: `plot_coverage` has a third state, "Velocity out of range", for a zone that fails on velocity with enough airflow (it was drawn as a deficit of 0); the eyebrows keep units as written (kg, m³) when they turn the text to capitals; the blasting card rounds CO and NOx up; the values of `plot_balance_by_year` no longer sit on the 100 % line; the labels of `plot_fan_design` no longer cross the curves
- `examples/10-fan-design/run.py` prints in UTF-8 on any console (the name of the curve carries a degree sign)
- Examples and tests use neutral identifiers (`AX-001`, `Scoop LHD`) instead of a commercial model name
- Thermal: a warning when the margin between the inlet and the target
  temperature is under 2 C. With a target of 28 C, air at 27.49 C gave
  29 911 m3/min without notice.
- Network: the default `SolverParams` are now a tolerance of 0.006 m3/min and
  1000 iterations (they were 0.6 and 100). With the old defaults a network
  could be reported as converged with flows up to 3.8 % off, and a loop
  without a fan kept 0.5 m3/min.
- The optional altitude correction of the airflow per person uses the measured
  pressure too.
- An altitude above 11 000 m a.s.l. is an error; the pressure used to be clipped
  to the one at 11 000 m without notice.
- CLI: `--standard PERU` is accepted; a repeated column and `true`/`false`
  in a numeric cell are errors; a wrong number type gives a one-line
  message.

## [0.4.0] — 2026-12-15

### Un gráfico por cada cálculo

`ventpy.visualization` pasa de cuatro gráficos de demanda a uno por cada
cálculo de la librería, pensados para pegar en un informe de Word y para
clases. Cada valor dibujado sale de una función de VentPy: ningún gráfico
recalcula física ni normativa. La cita al pie de cada figura sale del propio
resultado, así que sigue la norma configurada.

| Familia | Gráficos nuevos |
|---|---|
| Demanda | `plot_personnel_flow_vs_altitude` (escalones de las cuatro normas), `plot_diesel_flow` (caudal según la potencia y, con `altitude_masl`, con el factor corregido por altitud y el derrateo del motor), `plot_demand_sensitivity` (tornado sobre el caudal total) |
| Criterios | `plot_blasting_flow_vs_time`, `plot_dust_flow` (supresión y sílice por norma), `plot_thermal_flow_vs_temperature` (con la zona no alcanzable por ventilación marcada), `plot_leakage`, `plot_gas_limits` |
| Cobertura | `plot_coverage` (color según cumple, cerca del déficit, déficit o sobreventilada), `plot_station_velocities` (franja de la norma), `plot_balance_by_year` |
| Ventilador y ducto | `plot_fan_operating_point` (curva a la densidad del sitio, sistema, zona de inestabilidad, límite y margen de stall), `plot_fan_altitude`, `plot_duct_options` (con `max_velocity_mps`, el límite de velocidad) |
| Red | `plot_system_curves`, `plot_pressure_losses` (Pareto por ramal o fricción y choque por labor), `plot_network` (esquema con ancho según el caudal y color según velocidad, caudal o presión), `plot_pressure_profile` |

- `savefig` acepta `fig`, `width_cm` y `dpi` (300 por defecto): con
  `width_cm=16` la figura sale con 16 cm exactos, el ancho útil de una página A4.
- Un barrido donde la librería rechaza todos los puntos deja el gráfico con
  «Sin datos» y un aviso, no un eje vacío.
- Nuevo ejemplo [`examples/06-graficos`](examples/06-graficos/) con los 21
  gráficos armados sobre los casos de los ejemplos 1 a 5.
- `visualization` pasa de un archivo a un paquete. Las importaciones de antes
  siguen funcionando.

### Correcciones en los gráficos que ya existían

- El caudal por consumo de madera (`Q_Ma`) y por temperatura (`Q_Te`) del
  Anexo 38 no aparecían en las barras, la torta ni la tabla del reporte HTML.
  Ahora aparecen cuando son mayores que cero.
- `plot_altitude_corrections` usaba una atmósfera propia, tomaba la densidad
  igual a la presión y una pérdida diésel inventada. Ahora cada curva sale de
  `calculate_pressure_kpa`, `calculate_density_ratio`,
  `calculate_volume_correction_factor`, `calculate_diesel_derate_factor` (con
  turbo y sin turbo) y `calculate_o2_partial_pressure_kpa`.
- `create_dashboard` y `generate_html_report` escribían siempre «DS 024-2016-EM
  (Peru)». Ahora nombran la norma del resultado, y con un dict no nombran
  ninguna.
- Los textos de las figuras, del dashboard y del reporte HTML van con tildes
  («Comparación», «Diésel», «Térmico», «Métricas clave», «Reporte de
  ventilación») y el caudal en m³/min.

### El caudal diésel es la cifra de la norma (cambia resultados)

Hasta la 0.3.1 `DieselFlowCalculator.calculate_full`, y con él el Governor,
tomaba el mayor entre el factor por HP de la norma y el aire para diluir el
CO y el NOx del escape a su límite de 8 h, con **todo** el NOx tomado como
NO2. Esa dilución mandaba en las cuatro normas: para 300 HP a nivel del mar
daba 3963 m³/min con el DS 024 (la norma pide 900) y 59 440 con el Decreto
1886 o la NOM-023 (límite de NO2 de 0,2 ppm).

- `q_diesel` es ahora siempre la cifra del factor por HP de la norma
  (Anexo 38 del DS 024, Art. 132 del DS 132, Art. 54 del Decreto 1886,
  numeral 8.4.4 de la NOM-023), con su corrección por altitud.
- La dilución del CO y del NO2 se sigue calculando (`q_for_co_dilution`,
  `q_for_nox_dilution`) como verificación de ingeniería. Si supera la cifra
  de la norma, queda un aviso en `DieselFlowResult.warnings` y, con el prefijo
  `Q_Eq:`, en los avisos del Governor.
- Del NOx solo se diluye la parte emitida como NO2: 15 % por defecto, el
  valor que recomienda el inventario de emisiones del Reino Unido para motores
  diésel fuera de carretera sin postratamiento avanzado (NAEI, *Primary NO2
  Emission Factors for Aviation and Other Transport Sources*, marzo de 2012).
  Un catalizador de oxidación con platino sube esa fracción (NIOSH RI 9687):
  el valor medido se indica en el campo nuevo
  `DieselEquipment.no2_fraction_of_nox`.
- Campos nuevos en `DieselFlowResult`: `no2_emission_total_g_min` y
  `warnings`. `regulation_ref` siempre marca «Gobernante: factor HP».
- Los ejemplos cambian: el 1 (Perú) pasa de 1923 a 520 m³/min y el 2 (Chile)
  de 2219 a 492.

La voladura no cambia: sus gases se siguen diluyendo con todo el NOx tomado
como NO2.

### Temperaturas fuera de lo físico

El cálculo térmico aceptaba −300 °C o 200 °C y devolvía caudales sin sentido.
Ahora `calculate_thermal_flow` rechaza con `ValueError` una temperatura del
aire fuera de −60 a 60 °C, una temperatura virgen de roca fuera de −30 a
100 °C y un objetivo mayor que 50 °C. El cálculo de densidad, que comparten la
resistencia de Atkinson y el ventilador, valida el mismo rango del aire. Son
rangos físicos para atrapar errores de unidades, no límites de ninguna norma.

### Ejemplos de validación y de una mina completa

- [`examples/07-validacion`](examples/07-validacion/): 20 resultados de VentPy
  comparados con referencias independientes (redes en serie, en paralelo y en
  puente resueltas con scipy sobre las leyes de Kirchhoff, ventilador de curva
  cuadrática, atmósfera ISO 2533 y caudal diésel por HP de las cuatro normas).
  El mayor error relativo es 1.8e-4, en la presión atmosférica a 4500 m. scipy
  entra al extra `test`.
- [`examples/08-mina-sintetica`](examples/08-mina-sintetica/): una mina
  inventada a 4200 msnm, de la demanda a la cobertura por labor, con la red,
  el ventilador principal y la comparación de las cuatro normas.

## [0.3.1] — 2026-12-15

### Los avisos de velocidad de ramal siguen la norma configurada

`AtkinsonCalculator.calculate`, `NetworkSolver.solve` y
`FanCalculator.operating_point_in_network` avisaban siempre con los 20 y
250 m/min del DS 024-2016-EM, Art. 248, aunque el cálculo fuera para otra
norma. Ahora aceptan un `config` (Perú por defecto) y avisan con sus límites y
su cita, los mismos que ya usaba `CoverageCalculator`:

| Norma | Rango por ramal [m/min] | Cita |
|---|---|---|
| Perú | 20 a 250 | DS 024-2016-EM, Art. 248 |
| Chile | 15 a 150 | DS 132, Art. 138 inc. 3 |
| Colombia | 15 a 360 | Decreto 1886 de 2015, Art. 56 par. 1; la mínima de 15 es criterio de ingeniería, porque el decreto solo fija mínimas en minas de carbón |
| México | 15,24, sin máxima | NOM-023-STPS-2012, numeral 8.4.4 b) |

**A quién afecta:** a quien resolvía redes o ramales con el preajuste de
Chile, Colombia o México. Con Chile aparecen avisos nuevos entre 150 y
250 m/min y desaparecen los de 15 a 20 m/min. Sin `config` el resultado es
idéntico al de la 0.3.0, aviso incluido.

- La CLI acepta `--norma` en `ventpy red` y en `ventpy ventilador` (modo red).
- Ruedas para Python 3.14 y 3.15. La compilación pasa a cibuildwheel 4.4.

## [0.3.0] — 2026-11-15

### El caudal de voladura cambia

Hasta la 0.2.1, declarar `gas_volume_per_kg` en `BlastingParams` desviaba el
cálculo a una fórmula que dividía el volumen total de gases entre el tiempo de
dilución. Ese cociente es el ritmo al que se generan los gases, no el caudal
que los diluye hasta un límite de exposición. Con 50 kg de explosivo,
0,04 m³/kg y 30 min daba 0,067 m³/min, que el redondeo de seguridad subía a 1.
El defecto alcanzaba a `calculate_blasting_flow` y también a
`VentilationGovernor`, y estaba presente desde la 0.1.0.

Desde la 0.3.0 hay un solo modelo: dilución de CO y de NOx según el tipo de
explosivo, recambio volumétrico y velocidad mínima de barrido.
`gas_volume_per_kg` ya no cambia el caudal; solo fija el volumen total de
gases que se reporta en `total_gas_volume_m3`.

**A quién afecta:** a quien haya calculado una demanda con voladura declarando
`gas_volume_per_kg`. Conviene recalcular: el caudal de voladura sube varios
órdenes de magnitud y puede pasar a ser el criterio gobernante.

| Caso (50 kg de ANFO, 30 min, frente de 12 m²) | 0.2.1 | 0.3.0 |
|---|---|---|
| `calculate_blasting_flow`, nivel del mar | 1 m³/min | 6.667 m³/min (dilución de NOx a 3 ppm) |
| `VentilationGovernor`, 4.200 msnm, con un scoop de 150 HP | `Q_Exp` = 1; gobierna el diésel; total 981 | `Q_Exp` = 11.251; gobierna la voladura; total 12.939 |

Quien no declaraba `gas_volume_per_kg` ya obtenía en el Governor el modelo por
contaminante: sus resultados no cambian.

- `VentilationGovernor` exige ahora sección y longitud del frente para toda
  voladura (las toma de `VentilationInput` si la voladura no las trae). Antes,
  con `gas_volume_per_kg`, no las necesitaba.
- `calculate_blasting_flow` usa el mismo modelo sin corrección por altitud,
  porque no recibe atmósfera, y omite los dos criterios de sección si no se
  dan `face_area_m2` y `face_length_m`. Sin `gas_volume_per_kg` también
  devolvía 1 m³/min.
- El ejemplo `01-demanda-peru` ya no incluye voladura, para seguir mostrando
  el caso gobernado por el diésel. Su README explica el cambio.
- El modelo por contaminante es conservador: diluye todo el CO y todo el NOx
  (como NO2) a su límite de 8 h en la norma configurada dentro del tiempo
  declarado, con 20 % de margen (ver «Objetivo de dilución» más abajo). Con el
  DS 024 es criterio de ingeniería para el frente, y la cita lo declara: el
  reglamento fija el caudal de voladura solo en el total de mina.

### Total de mina con el DS 024: voladura según el Anexo 38

Con el preajuste peruano, `ZoneType.GeneralMine` sigue el Anexo 38 del
DS 024-2016-EM (texto del DS 023-2017-EM):

- Con equipos diésel (num. 1), la voladura no entra en el total. El resultado
  lo advierte y `q_blasting_m3min` queda en 0.
- Sin equipos diésel (num. 2 lit. e), rige el mayor entre el total con fugas y
  `Q_Ex = A × V × N`: área promedio de labores, velocidad mínima del Art. 248
  (25 m/min con ANFO u otros agentes de voladura, 20 m/min con dinamita) y
  niveles en voladura, el campo nuevo `BlastingParams.blasting_levels`
  (por defecto 1). `Q_Ex` no lleva fugas.

**A quién afecta:** a quien calcule el total de mina con voladura bajo el
DS 024. Hasta ahora se sumaba el caudal por dilución de contaminantes; con
50 kg de ANFO a 2.500 msnm, sin diésel, eso agregaba 5.428 m³/min y ahora
agrega 300 (12 m² × 25 m/min × 1 nivel). Chile, Colombia y México no tienen
un equivalente al Anexo 38 y siguen sumando la dilución.

### Advertencia de velocidad máxima

`VentilationGovernor` advierte cuando la velocidad en el frente, la rampa o el
tajeo supera la máxima de la norma: 250 m/min en Perú (DS 024, Art. 248),
150 m/min en Chile (DS 132, Art. 138 inc. 3) y 6 m/s (360 m/min) en Colombia
(Decreto 1886, Art. 56 par. 1). México no fija máxima y no se advierte. Solo
es un aviso: el caudal requerido no cambia. La función `max_air_velocity_mpm`
devuelve esos topes.

### Valores y citas revisados contra el texto oficial de cada norma

Cada valor que la librería atribuye a una norma se volvió a cotejar con el
texto vigente (DS 024-2016-EM consolidado y DS 023-2017-EM; DS 132 y DS 594;
Decreto 1886 de 2015 con el 944 de 2022; NOM-023-STPS-2012 y
NOM-010-STPS-2014). Varios valores compartidos entre normas seguían con
defaults peruanos, y algunos defaults peruanos no eran los de la norma. Los
cambios de resultados van primero, cada uno con a quién afecta.

#### El caudal por persona nunca baja del mínimo de la norma

`PersonnelFlowCalculator.calculate_full` multiplicaba el caudal por persona
por un factor de actividad (0,6 en reposo, 0,8 ligera). Ninguna norma
implementada reduce el mínimo por persona según la actividad: ahora la
actividad y la densidad pueden subirlo, nunca bajarlo.

**A quién afecta:** a quien calcule con `ActivityLevel.Rest` o `Light` en
`VentilationGovernor`. 20 trabajadores en reposo a 0 msnm daban 36 m³/min
(20 × 3 × 0,6); ahora dan 60 (DS 024, Art. 247). Con México, 100
trabajadores en reposo daban 90; ahora 150 (8.4.4 a) 1).

#### Bordes de altitud: rige la banda alta

El Art. 247 del DS 024 pone 1.500 y 3.000 msnm en dos bandas a la vez, y el
Art. 54 del Decreto 1886 hace lo mismo con 1.500. En el umbral exacto ahora
rige la banda de mayor caudal (antes la menor). La cita dice `(>=1500 msnm)`.

**A quién afecta:** a quien calcule exactamente a 1.500, 3.000 o 4.000 msnm
con Perú (3 → 4, 4 → 5 y 5 → 6 m³/min por persona) o a 1.500 msnm con
Colombia (3 → 6).

#### Velocidades mínimas según la norma

`get_min_velocity` tomaba 15 m/min en el frente, 18 en la rampa y 12 en el
tajeo para toda norma, por debajo de los 20 m/min del DS 024, Art. 248.
Ahora devuelve el mayor entre ese valor por tipo de labor (que queda como
criterio de ingeniería) y la mínima de la norma: Perú 20 m/min, 25 con ANFO
u otros agentes de voladura (Art. 248); Chile 15 (DS 132, Art. 138 inc. 3);
México 15,24 donde opere maquinaria diésel (8.4.4 b); Colombia no fija mínima
fuera del carbón y conserva los valores por labor. El barrido de la voladura
(`BlastingParams.min_velocity_mps`) tampoco baja de la mínima de la norma.

**A quién afecta:**
- Perú: el piso de velocidad de `Q_Per` en un frente de 12 m² sube de 180 a
  240 m³/min (12 × 20), y con voladura de ANFO a 300 (12 × 25). El barrido de
  la voladura sube de 18 a 25 m/min con ANFO y a 20 con dinamita. Un frente
  con 10 trabajadores sin flota pasa de 207 a 276 m³/min en el ventilador.
- Chile: el tajeo sube de 12 a 15 m/min.
- México con diésel: frente y tajeo suben a 15,24 m/min.

#### Cobertura: límites de velocidad de la norma configurada

`CoverageParams` traía 20 y 250 m/min (Perú) para todas las normas, y el
piso de 25 m/min con ANFO se aplicaba en cualquier país. Ahora
`min_velocity_mpm` y `max_velocity_mpm` valen 0 por defecto, que significa
«los de la norma», y un valor propio solo puede endurecerlos. Los límites
efectivos los da `CoverageCalculator.velocity_limits(params, config)`:

| Norma | Mínimo | Máximo |
|---|---|---|
| Perú (DS 024, Art. 248) | 20 m/min; 25 con ANFO | 250 m/min |
| Chile (DS 132, Art. 138 inc. 3) | 15 m/min | 150 m/min |
| Colombia (Decreto 1886, Art. 56 par. 1) | 15 m/min, criterio de ingeniería | 360 m/min |
| México (NOM-023, 8.4.4 b) | 15,24 m/min | sin máximo |

**A quién afecta:** a quien evalúe estaciones de aforo con Chile (una
estación a 160 m/min ahora no cumple), Colombia (300 m/min ahora cumple;
el ANFO ya no sube el mínimo) o México (la máxima ya no se aplica). Con
Perú no cambia nada. Quien leía `CoverageParams().min_velocity_mpm` esperando
20 ahora lee 0.

#### Velocidad máxima de Chile

`max_air_velocity_mpm(DS132_Chile)` devuelve 150 m/min (Art. 138 inc. 3: «Las
velocidades, como promedio, no podrán ser mayores de ciento cincuenta metros
por minuto»). Antes no había máxima chilena.

**A quién afecta:** a quien calcule con Chile: el Governor advierte sobre
150 m/min y la cobertura marca las estaciones por encima.

#### Objetivo de dilución: el límite de 8 h de la norma

La dilución de gases de voladura (`BlastingParams.target_co_ppm` y
`target_nox_ppm`) y de escape diésel usaba CO 25 ppm y NOx 5 ppm en toda
norma. Los 5 ppm son el STEL de NO2 del Anexo 15; su TWA es 3 ppm. Ahora el
objetivo es el TWA de la tabla de gases de la norma configurada
(`dilution_target_ppm`); si una norma no fija TWA para un gas, el más
estricto entre su STEL y su techo. El NOx se diluye como NO2. Los objetivos
de `BlastingParams` valen 0 por defecto («el de la norma») y el usuario
puede fijar el suyo; los resultados de voladura y de diésel muestran el
objetivo usado (`target_co_ppm`, `target_nox_ppm`). Las constantes de
referencia `TLV_NO2_PPM` y `TLV_SO2_PPM` pasan a 3 y 2 ppm (Anexo 15, TWA).

| Norma | CO | NO2 | Caudal por NOx frente a la 0.2.1 |
|---|---|---|---|
| Perú (Anexo 15) | 25 ppm | 3 ppm | × 5/3 (+67 %) |
| Chile (DS 594, Art. 66) | 44 ppm | 2,6 ppm | × 5/2,6 |
| Colombia (Art. 39) | 25 ppm | 0,2 ppm | × 25 |
| México (NOM-010, fila 320) | 25 ppm | 0,2 ppm | × 25 |

**A quién afecta:** a todo cálculo con voladura o con la dilución por
contaminante del diésel. Con Colombia y México los caudales por NOx suben
25 veces y pasan a gobernar con frecuencia: es lo que exige su límite de
0,2 ppm. Quien quiera conservar el criterio anterior debe fijar
`target_nox_ppm = 5.0` y asumirlo como criterio propio.

#### Simultaneidad del diésel: 1,0 por defecto

`VentilationInput.simultaneity_factor` valía 0,85. Ninguna norma prevé
simultaneidad; con el DS 024, `Q_Eq = 3 × HP × Dm × Fu` (Anexo 38) ya la
incluye en Dm × Fu. Ahora vale 1,0, y con un valor menor el resultado
advierte que `Q_Eq` queda bajo la norma. El factor por HP tampoco baja ya del
valor de la norma por la corrección volumétrica del nivel del mar (0,99999).

**A quién afecta:** a quien no fijaba la simultaneidad: `Q_Eq` por factor HP
sube 1/0,85 (+17,6 %). Con 100 HP a 0 msnm el Governor daba 255 m³/min;
ahora 300, el mínimo del Anexo 38.

#### Total de mina peruano: madera y temperatura del Anexo 38

El total de mina con el DS 024 (`ZoneType.GeneralMine`) suma ahora los dos
términos del Anexo 38 que faltaban, con entradas opcionales nuevas de
`VentilationInput`:

- `Q_Ma = T × u` (lit. b): `production_t_per_shift` (T, t métricas húmedas
  por guardia) y `timber_consumption_pct`. u = 0 bajo 20 %; 0,60 de 20 a
  40 %; 1,00 de 41 a 70 %; 1,25 sobre 70 % (`timber_production_factor`). El
  num. 2 del anexo escribe «> 71» en la última fila; el num. 1 y el Art. 252
  dicen «> 70», que es lo que se usa. Entre 40 y 41 % rige 1,00.
- `Q_Te = Vm × A × N` (lit. c): `hot_levels` (N, niveles con temperatura
  mayor a 23 °C), A = `face_area_m2` y Vm = 30 m/min.

Entran en `Q_T1 = Q_Tr + Q_Ma + Q_Te + Q_Eq`, con fugas del 15 % de `Q_T1`.
`Q_Te` y el balance térmico (`q_thermal`) responden al mismo concepto, el
aire para la temperatura de confort del Art. 252 lit. d: rige el mayor de
los dos, sin sumarlos. El polvo sigue sumando como criterio de ingeniería.
Sin sus datos cada término vale 0 y el resultado advierte que el total no lo
incluye. El resultado expone `q_timber_m3min` y `q_temperature_m3min`, y la
CLI acepta las tres entradas.

**A quién afecta:** a quien calcule el total de mina peruano. Sin las
entradas nuevas el número no cambia, pero aparecen dos advertencias. Con
ellas el total sube: 100 t por guardia con 30 % de madera agregan 60 m³/min;
dos niveles calientes con 12 m² agregan 720, o nada si el balance térmico ya
pedía más.

#### Polvo: límite de la norma y corrección Fa de Chile

`DustParams.target_concentration_mg_m3` vale 0 por defecto, que significa
«el límite de la norma»: Perú 3 mg/m³ (Art. 111); Chile 2,4 mg/m³ de polvos
no especificados, fracción respirable (DS 594, Art. 66), multiplicado sobre
1.000 msnm por Fa = P/760 con dos decimales (Art. 63); México 3 mg/m³
(NOM-010, fila 609); Colombia 3 mg/m³ como criterio de ingeniería (el Art. 74
remite a la ACGIH). La advertencia de objetivo alto compara con ese límite y
no con 3 fijo. `calculate_dust_flow` acepta la atmósfera (`atm`) para la
corrección por altitud.

**A quién afecta:** a quien calcule polvo con Chile usando el objetivo por
defecto: el caudal sube 25 % al nivel del mar (3 → 2,4 mg/m³) y 81 % a
3.000 msnm (2,4 × 0,69 = 1,656 mg/m³).

#### Chile: óxido nítrico en la tabla de gases

La tabla chilena incluye el NO con LPP de 22 ppm (DS 594, Art. 66).
`lmp_for(DS132_Chile, NO)` ya no lanza error.

**A quién afecta:** a quien consulte el NO con Chile (`ventpy lmp --norma
chile --gas NO` ahora responde) o cuente las filas de la tabla chilena (7 → 8).

#### Citas corregidas (sin cambio de números)

- Perú: el caudal por persona cita el Art. 247 (el Art. 236 vigente trata de
  vibraciones por voladura); el factor diésel, el Art. 252 lit. e y el
  Anexo 38 num. 1 lit. d (no el Art. 246); el reingreso tras la voladura, el
  Art. 240 (no los Arts. 243-244); el O2 de 19,5 %, el Art. 246 lit. b; las
  mangas a 15 m, el Art. 246 lit. f; el circuito de ventilación, el Art. 246
  lit. c; los límites de gases, el Art. 110 y el Anexo 15 (no el Art. 108).
  El tope de 30 min de dilución deja de llamarse «max normativo»: es criterio
  de ingeniería, como el volumen de 0,04 m³/kg.
- Chile: polvo y sílice citan el DS 594, Art. 66 (cuarzo 0,08 mg/m³;
  cristobalita y tridimita 0,04); la carga térmica, el Art. 143 que remite al
  DS 594, Arts. 96 a 98 (TGBH); la cobertura de mina, el Art. 139; la
  velocidad, el Art. 138 inc. 3. El metano del Art. 274 se aclara como del
  Título V (carbón). El factor diésel declara que la pequeña minería
  (Título XV, Art. 627: 3 m³/min por HP) no está cubierta por el preajuste.
- Colombia: la advertencia de velocidad máxima cita el Art. 56 par. 1 y
  menciona los 4,5 m/s de los tajos de carbón (par. 2); ya no remite a
  «límites configurados en CoverageParams».
- México: la corrección por altitud del factor diésel se declara criterio de
  ingeniería; el objetivo térmico no alcanzable también (igual en las otras
  tres normas).

#### API

- Nuevas en C++ y Python: `min_air_velocity_mpm`, `max_air_velocity_mpm`
  (ahora también en Python), `dilution_target_ppm`,
  `timber_production_factor` y `CoverageCalculator.velocity_limits`.
- `get_min_velocity(zone_type, standard=DS024_Peru, diesel=False,
  blasting_agents=False)` depende de la norma; con un solo argumento devuelve
  el valor peruano.
- Campos nuevos: `VentilationInput.production_t_per_shift`,
  `timber_consumption_pct` y `hot_levels`;
  `VentilationDemandResult.q_timber_m3min` y `q_temperature_m3min`;
  `target_co_ppm` y `target_nox_ppm` en los resultados de voladura y diésel.

#### Ejemplos

`01-demanda-peru` pasa de 981 a 1.923 m³/min, `02-preset-chile` de 981 a
2.219 y en `03-cobertura-levantamiento` cada zona requiere 276 m³/min en vez
de 207 (los aforos del ejemplo se ajustaron para conservar el caso). Cada
README explica la derivación.

### Pequeña minería chilena, sílice y tajos de carbón

- **`RegulatoryConfig.chile_small_mining()`**: preajuste para faenas de hasta
  5.000 t/mes (DS 132, Título XV, ámbito del Art. 594). Igual a `chile()` salvo
  3 m³/min por HP (Art. 627); las citas de caudal por persona y por HP nombran
  el Art. 627.
- **Sílice respirable**: con `DustParams.silica_content_percent` > 0, el
  objetivo de polvo por defecto es el menor entre el límite respirable y el
  límite de sílice dividido entre la fracción de sílice. Perú 0,05 mg/m³
  (Anexo 15), Chile cuarzo 0,08 o, con `silica_cristobalite_or_tridymite`,
  0,04 mg/m³ (DS 594, Art. 66, con Fa), México 0,025 mg/m³ (NOM-010, fila 668).
  Colombia remite a la ACGIH sin fijar el valor: solo se advierte.
- **`VentilationInput.coal_mine`**: con Colombia, el máximo en tajos baja a
  4,5 m/s = 270 m/min (Decreto 1886, Art. 56 par. 2). El resultado advierte que
  las demás reglas de carbón no están implementadas.

**A quién afecta:** a quien declare contenido de sílice sin fijar un objetivo
propio: con 10 % de sílice en Perú el objetivo baja de 3 a 0,5 mg/m³ y el
caudal por polvo sube seis veces. Los otros dos cambios solo actúan si se
eligen.

### Metadatos del paquete

- `pyproject.toml` declara los clasificadores de Python 3.9, 3.10, 3.11, 3.12 y 3.13, las
  mismas versiones para las que `cibuildwheel` ya compila ruedas. Así PyPI las muestra en la
  ficha del paquete. No cambia el código.
- Ya no se publican ruedas para Linux de 32 bits (`manylinux_i686`): su contenedor de
  compilación no logra instalar `scikit-build-core`. En esa plataforma `pip` compila desde
  el código fuente publicado.

### Normas de Colombia y México

Dos preajustes nuevos, con el mismo patrón que el chileno: cada valor cita el
artículo o numeral leído en el texto vigente, y donde la norma no regula un
concepto la cita lo declara en vez de tomar prestado el artículo de otro país.

| Concepto | Colombia (Decreto 1886 de 2015) | México (NOM-023-STPS-2012) |
|---|---|---|
| Caudal por persona | 3 m³/min hasta 1.500 msnm y 6 de 1.500 en adelante (Art. 54, nums. 1 y 2) | 1,50 m³/min, sin escala por altitud (numeral 8.4.4 a) 1) |
| Caudal por HP diésel | 6 m³/min con CO en el escape ≤ 0,12 % (Art. 54, par. 2, num. 1) | 2,13 m³/min (numeral 8.4.4 a) 2) |
| Voladura | Sin tiempo de dilución; reingreso no antes de 15 min (Art. 157) | Sin tiempo de dilución; reconocimiento a los 30 min y sin humo (numeral 8.6.9 g) |
| Gases | Tabla del Art. 39; oxígeno en el Art. 38 y metano en el Art. 53 | NOM-010-STPS-2014, Tabla I.1, por remisión de la NOM-023 |
| Polvo | Remite a los VLP de la ACGIH (Art. 74) | NOM-010-STPS-2014, Tabla I.1 |
| Carga térmica | Temperatura efectiva (Arts. 217 y 218): el piso de 30 m/min queda como criterio de ingeniería | Índice TGBH de la NOM-015-STPS-2001: el piso de 30 m/min queda como criterio de ingeniería |

- `RegulatoryConfig.colombia()` y `RegulatoryConfig.mexico()`, los miembros
  `RegulatoryStandard.D1886_Colombia` y `RegulatoryStandard.NOM023_Mexico`, y
  `--norma colombia|mexico` en `ventpy demanda`, `ventpy lmp` y
  `ventpy cobertura`.
- **Colombia, borde de 1.500 msnm.** Las dos bandas del Art. 54 incluyen el
  1.500 en su texto. Rige la regla común de la librería: a 1.500 msnm exactos
  aplica la banda alta (6 m³/min).
- **Colombia, factor diésel.** El preajuste usa 6 m³/min por HP. Quien acredite
  CO en el escape ≤ 0,08 % puede construir su configuración con 4 (Art. 54,
  par. 2, num. 2). Con CO sobre 0,12 % el decreto no da valor.
- **México, oxígeno.** La NOM-023 no fija el mínimo de oxígeno en labores. La
  tabla trae 19,5 % como criterio de ingeniería y la cita lo dice.
- **México, carbón.** La NOM-023 exceptúa las minas de carbón, que se rigen por
  la NOM-032-STPS-2008. Este preajuste no las cubre.
- En las dos tablas de gases el SO2 solo tiene límite de corto tiempo: su
  `twa_8h` es `None`, no cero.
- Colombia se verificó contra el texto consolidado con el Decreto 944 de 2022
  y México contra el DOF del 11-oct-2012 y del 28-abr-2014.

### Correcciones

- `shock_factors()` listaba `x = 0.0` en expansión, contracción, codos y unión,
  donde el factor sale por fórmula o es manual. Un cero se lee como «sin
  pérdida»: ahora `x` es `None` en esas filas.

### Documentación de la API

- Los campos de `GasLimit` que la norma no fija valen `None`, y la ayuda lo
  dice.
- `calculate_diesel_flow` aclara que solo aplica el factor por HP de la norma;
  la dilución de CO y NOx por contaminante la calcula `VentilationGovernor`.

## [0.2.1] — 2026-08-20

### La cita normativa sigue a la norma configurada

Hasta 0.2.0 la referencia legal de cada resultado estaba escrita como literal
peruano dentro de cada calculador y no consultaba la norma de la
configuración. Con `RegulatoryConfig.chile()` los caudales eran correctos,
pero la cita que los acompañaba era el DS 024-2016-EM peruano.

**A quién afecta:** a quien haya emitido informes con el preajuste chileno. Los
números no cambian —ni uno solo—; lo que cambia es el respaldo legal impreso
junto a ellos. Conviene reemitir esos informes: citaban el reglamento peruano
en una faena chilena.

| Resultado | Perú (DS 024) | Chile (DS 132) |
|---|---|---|
| Caudal por persona | Art. 236, con la escala por altitud del Art. 247 | **Art. 138**, sin escala por altitud |
| Caudal por HP diésel | Art. 246 | **Art. 132** |
| Dilución tras voladura | Art. 243-244 | **Arts. 156, 571 y 585** (reingreso). El DS 132 no fija tiempo de dilución ni volumen de gases por kg: son criterio de ingeniería, y la cita lo dice |
| Polvo respirable | Art. 111 | Sin límite verificado: la cita declara el vacío y atribuye la concentración objetivo a criterio de ingeniería |
| Carga térmica | Art. 252 lit. d | Sin criterio verificado: el piso de 30 m/min se mantiene —el caudal es el mismo— pero la cita lo declara criterio de ingeniería |
| Cobertura y velocidad del aire | Art. 252 lit. f/g y Art. 248 | Sin régimen ni límites verificados: la cita declara el vacío y remite a los umbrales configurados |

Donde el DS 132 no regula un concepto, la cita lo dice explícitamente en vez de
trasladar el artículo peruano. Ningún artículo chileno se cita sin verificar
contra el texto vigente (LeyChile idNorma=221064, versión 09-abr-2024).

### Cambios

- Nueva función `regulation_reference(topic, config)` en `normativa.hpp`: único
  lugar del núcleo donde vive el texto de una cita. Cada calculador la consulta
  en lugar de llevar su propio literal.
- `CoverageCalculator.compare_zone` acepta un cuarto argumento `config` que fija
  la norma de la cita. Su valor por defecto es el preajuste peruano, igual que
  el constructor por defecto de `RegulatoryConfig`; el código existente no
  cambia de comportamiento. `analyze_survey` propaga la configuración que ya
  recibía.
- Las advertencias de sílice, de concentración de polvo sobre el umbral, de
  estrés térmico y de velocidad fuera de rango también siguen la norma activa.

### Versiones

- `CMakeLists.txt` declaraba 0.1.0 mientras `pyproject.toml` y el paquete
  Python declaraban 0.2.0. Las tres quedan en 0.2.1.

## [0.2.0] — 2026-08-20

### ⚠️ Los resultados cambian respecto de 0.1.0

Esta versión corrige tres citas normativas del núcleo. **Un cálculo hecho con
0.1.0 puede quedar por debajo del mínimo legal**, así que conviene rehacer los
que se hayan emitido con esa versión.

| Corrección | 0.1.0 | 0.2.0 |
|---|---|---|
| Escala de caudal por persona (DS 024-2016-EM, **Art. 247**) | 3/4/5 m³/min con umbrales de 3.000 y 4.000 msnm | **3/4/5/6** m³/min con umbrales de **1.500, 3.000 y 4.000** msnm, que es el texto vigente del artículo |
| Polvo respirable | citado como "Art. 103-107" | **Art. 111**: límite de 3 mg/m³ para jornada de 8 h, con paralización de la labor si se supera |
| Temperatura efectiva máxima | citada como "Art. 240: 30 °C" | No existe en la norma vigente (proviene del derogado DS 055-2010-EM). El criterio normativo real es el **Art. 252 lit. d** (velocidad mínima de 30 m/min con temperatura seca entre 24 y 29 °C) y la remisión del **Art. 104 / Anexo 13** para estrés térmico |

El efecto práctico de la primera corrección: toda mina por encima de 1.500 msnm
exige más aire por persona del que 0.1.0 calculaba.

### Cambio incompatible

- El constructor de `RegulatoryConfig` pasa de 10 a 12 parámetros por el tercer
  umbral de altitud del Art. 247. Quien use los preajustes
  (`RegulatoryConfig.peru()`, `.chile()`, `.for_standard()`) no necesita
  cambiar nada; solo afecta a quien construya la configuración parámetro a
  parámetro.

### Nuevas capacidades

- **Multi-norma.** Preajustes por país mediante `peru()`, `chile()` y
  `for_standard()`. El preajuste chileno implementa el DS 132 (Art. 138:
  3 m³/min por persona sin escalón por altitud; Art. 132: 2,83 m³/min por HP
  efectivo al freno).
- **Límites máximos permisibles de gases** consultables por norma
  (`gas_limits`, `lmp_for`): Perú (DS 024, Anexo 15) y Chile (DS 594 / DS 132),
  con la cita de cada valor. Un gas no regulado por la norma lanza una
  excepción en vez de devolver un valor por omisión.
- **Cobertura y déficit de ventilación** (Art. 252, literales f y g): compara
  el caudal medido en campo, directo o por estaciones de aforo, contra el
  requerido, por labor y para la mina completa, con verificación de la
  velocidad del aire del Art. 248.
- **Red de ventilación**: resistencias de Atkinson con corrección por densidad
  y pérdidas por choque, dimensionamiento de ducto con criterio técnico y
  económico, balance de red por el método de Hardy Cross con detección
  automática de mallas, y curva de ventilador con punto de operación y margen
  de entrada en pérdida.
- **Polvo respirable y carga térmica** integrados al cálculo consolidado.
- **Interfaz de línea de comandos** `ventpy` con cinco subcomandos sobre
  archivos JSON y códigos de salida pensados para automatización: 0 correcto,
  1 error de entrada y 2 resultado no confiable.
- **Ejemplos resueltos** en `examples/`, cada uno con su comando, la salida
  esperada y el artículo que lo sustenta.

### Correcciones

- El solver de red rechaza resistencias no finitas. Un valor infinito se
  aceptaba y el balance devolvía caudales inválidos marcados como convergidos.
- Las funciones de validación rechazan NaN e infinito en todos sus parámetros.
- El cálculo simplificado de gases de voladura recupera la advertencia por
  exceder el tiempo máximo de dilución del Art. 243.

### Interno

- La suite pasó de 55 a 197 pruebas en C++ y 151 en Python, incluidas pruebas
  basadas en propiedades y de escala hasta 500 ramales.
- Integración continua en Linux, macOS y Windows, con analizadores dinámicos
  de memoria y comportamiento indefinido, y medición de cobertura.

## [0.1.0] — 2026-08-16

- Primera versión publicada: cálculo de demanda de ventilación según
  DS 024-2016-EM (personal, equipos diésel, explosivos y fugas), correcciones
  atmosféricas por altitud y visualización opcional.
