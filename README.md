# VentPy

[English](https://github.com/Miqueas7/VentPy/blob/master/README.md) | [Español](https://github.com/Miqueas7/VentPy/blob/master/README.es.md)

[![PyPI version](https://img.shields.io/pypi/v/ventpy)](https://pypi.org/project/ventpy/)
[![Python versions](https://img.shields.io/pypi/pyversions/ventpy)](https://pypi.org/project/ventpy/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/Miqueas7/VentPy/blob/master/LICENSE)
[![Tests](https://img.shields.io/github/actions/workflow/status/Miqueas7/VentPy/tests.yml?branch=master&label=tests)](https://github.com/Miqueas7/VentPy/actions/workflows/tests.yml)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25163537.svg)](https://doi.org/10.5281/zenodo.25163537)

> **Documentation:** **https://miqueas.dev/ventpy** — bilingual, with worked examples, the regulatory tables generated from the library itself, and the article-to-code-to-test traceability matrix.
>
> Start here: [Installation](https://miqueas.dev/ventpy/en/guia/instalacion/) · [First calculation](https://miqueas.dev/ventpy/en/guia/primer-calculo/) · [The auditable result](https://miqueas.dev/ventpy/en/guia/resultado-auditable/) · [Worked examples](https://miqueas.dev/ventpy/en/casos/demanda/) · [Engineering criteria](https://miqueas.dev/ventpy/en/fundamento/criterios/)

High-performance underground mine ventilation calculations for Python, backed by a C++20 core.

VentPy helps mining engineers estimate ventilation demand for underground operations through an auditable API covering personnel, diesel fleets, blasting, dust, thermal load, atmospheric corrections, duct/network design, fan selection and the regulatory compliance of measurements, currently under the Peruvian (`DS 024-2016-EM` / `DS 023-2017-EM`), Chilean (`DS 132` / `DS 594`), Colombian (`Decreto 1886 de 2015`) and Mexican (`NOM-023-STPS-2012` / `NOM-010-STPS-2014`; coal mines: `NOM-032-STPS-2008`) regulatory frameworks, with coal-mine presets for Peru, Colombia and Mexico. Calculations run in a typed, tested C++ core instead of a spreadsheet: every result carries its governing criterion and its regulatory citation, not just a number.

## What VentPy Does

- Personnel-based airflow demand (`DS 024-2016-EM, Art. 247` altitude scale / `DS 132, Art. 138`)
- Diesel fleet airflow demand at the regulatory HP factor, with a separate CO/NO2 dilution check by engine emission tier
- Blasting gas dilution airflow
- Respirable dust and thermal-load airflow, integrated into the consolidated demand
- Leakage adjustments for ducted ventilation
- Atmospheric corrections at altitude (pressure, density, oxygen partial pressure)
- Consolidated ventilation demand with governing-factor selection (`VentilationGovernor`)
- Coverage/deficit analysis: measured airflow vs. required, by zone and for the whole mine
- Atkinson airway resistance and duct sizing (technical and economic criteria)
- Ventilation network balance by the Hardy Cross method, with automatic mesh detection
- Fan curve, operating point and stall margin, standalone or coupled to a network
- Permissible exposure limits (LMP) for regulated gases, by standard
- Coal mines under Peru, Colombia and Mexico: gassy zones, the diesel factor by exhaust CO and the minimum velocity by coal airway
- Regulatory compliance of measurements in 13 topics (air balance, survey interval, main fan panel, re-entry, diesel exhaust and ambient gases, auxiliary ventilation, dust, methane, methane monitoring, gas exposure, air velocity and heat stress), each check with its limit, margin and article
- Exposure limits corrected for the shift, and heat stress by WBGT or effective temperature, as each standard fixes them
- A `ventpy` command-line interface and an optional charts module (one chart per calculation, ready for Word reports) with HTML reporting

## Multi-Standard Support

VentPy ships official presets for the four countries, coal mines included, each constant citing its article:

```python
import ventpy

peru = ventpy.calculate_personnel_flow(15, 4200.0, ventpy.RegulatoryConfig.peru())
chile = ventpy.calculate_personnel_flow(15, 4200.0, ventpy.RegulatoryConfig.chile())
colombia = ventpy.calculate_personnel_flow(15, 4200.0, ventpy.RegulatoryConfig.colombia())
mexico = ventpy.calculate_personnel_flow(15, 4200.0, ventpy.RegulatoryConfig.mexico())

print(f"Peru:     {peru.q_personnel} m3/min ({peru.flow_per_person_base} m3/min/person)")
print(f"Chile:    {chile.q_personnel} m3/min ({chile.flow_per_person_base} m3/min/person)")
print(f"Colombia: {colombia.q_personnel} m3/min ({colombia.flow_per_person_base} m3/min/person)")
print(f"Mexico:   {mexico.q_personnel} m3/min ({mexico.flow_per_person_base} m3/min/person)")
```

Output:

```
Peru:     90.0 m3/min (6.0 m3/min/person)
Chile:    45.0 m3/min (3.0 m3/min/person)
Colombia: 90.0 m3/min (6.0 m3/min/person)
Mexico:   23.0 m3/min (1.5 m3/min/person)
```

- `RegulatoryConfig.peru()`: `DS 024-2016-EM` / `DS 023-2017-EM`.
- `RegulatoryConfig.chile()`: `DS 132`, Reglamento de Seguridad Minera (gas limits also draw on `DS 594`).
- `RegulatoryConfig.colombia()`: `Decreto 1886 de 2015`, Reglamento de Seguridad en las Labores Mineras Subterráneas (as amended by `Decreto 944 de 2022`). A single altitude step at 1,500 masl; 6 m³/min per HP.
- `RegulatoryConfig.mexico()`: `NOM-023-STPS-2012`, for underground mines other than coal. No altitude scale; gas limits come by reference from `NOM-010-STPS-2014`. Coal mines fall under `NOM-032-STPS-2008`: use `mexico_coal()`.
- `RegulatoryConfig.chile_small_mining()`: `DS 132`, Título XV, for operations of up to 5,000 t/month (3 m³/min per HP, Art. 627, and the surveys of Art. 628).
- `RegulatoryConfig.chile_coal()`: `DS 132`, Título V. The airflow and velocities of `chile()` (Art. 266), the methane of Arts. 274, 279 and 285, and the bituminous coal dust of `DS 594`, Art. 66 (1.7 mg/m³).
- `RegulatoryConfig.peru_coal()`: `DS 024-2016-EM`, Arts. 258 and 259. 4.5 m³/min per person up to 1,500 masl, raised by the percentages of Art. 247 (6.3 / 7.65 / 9.0), and doubled in a gassy zone (`ch4_percent` above 0.5%).
- `RegulatoryConfig.colombia_coal()`: `Decreto 1886 de 2015` for coal mines. 4 m³/min per HP when `diesel_exhaust_co_ppm` does not exceed 800 ppm (Art. 54 par. 2, also under `colombia()`), and the minimum velocity of Art. 56 by `coal_airway`.
- `RegulatoryConfig.mexico_coal()`: `NOM-032-STPS-2008`, its own standard (`RegulatoryStandard.NOM032_Mexico`). 3 m³/min per worker, 6 m³/min per HP and 0.5 to 8.0 m/s; no value is taken from `NOM-023-STPS-2012`.
- `RegulatoryConfig.for_standard(standard)` builds a preset from a `RegulatoryStandard` enum member. The tables and the `--standard` flag of the CLI take the names `peru`, `chile`, `colombia`, `mexico`, `chile-small-mining`, `chile-coal`, `peru-coal`, `colombia-coal` and `mexico-coal`.

Where a standard does not regulate a concept (post-blast dilution time, duct leakage, minimum velocity outside coal mines in Colombia, minimum oxygen in workings in Mexico), the printed citation says so and attributes the value to engineering criteria.

Adding another country's standard is the contribution VentPy needs most — see [Contributing](#contributing).

## Project Status

VentPy is in **beta**. Personnel, diesel, blasting, dust, thermal, coverage, network, fan and atmospheric calculations are implemented, tested (428 C++ tests and 1545 Python tests, including property-based and 500-branch scale tests) and exposed to Python for all the presets.

> **The demand changed in 0.5.0.** The full calculation was checked against published calculations from the four countries and four choices of its own were removed: the airflow per person and per HP is the value of the standard with no extra altitude correction (now the option `altitude_correction`); the minimum velocity only counts in faces with a given section, as its own term `q_velocity_m3min`, never in the mine total; in faces, stopes and ramps personnel is added to diesel; and under Decreto 1886 de 2015 and NOM-023-STPS-2012 the dilution of blasting gases is reported but not added. Three defaults changed as well: dust suppression with water only counts when `DustParams.water_suppression` is set (it was on, at 70 %); the airflow for minimum velocity uses the velocity of the standard, not an engineering value by type of working; and the 30 m/min thermal floor is kept above 29 °C. If you computed a demand with 0.4.0 or earlier, recompute it. Details in the [changelog](https://github.com/Miqueas7/VentPy/blob/master/CHANGELOG.md).
>
> **Diesel airflow changed in 0.4.0.** Until 0.3.1 the diesel airflow was the largest of the regulatory HP factor and the CO and NOx dilution, with all NOx taken as NO2, so NOx dilution governed under every preset (about four times the regulatory figure under DS 024-2016-EM). From 0.4.0 `q_diesel` is always the regulatory HP-factor figure. CO and NO2 dilution is reported as an engineering check, with NO2 taken as 15% of NOx (UK NAEI, 2012) unless `DieselEquipment.no2_fraction_of_nox` says otherwise, and raises a warning when it exceeds the regulatory figure. Under the 0.2 ppm NO2 limit of the Colombian and Mexican presets that warning is common.

> **Blasting airflow changed in 0.3.0.** Until 0.2.1, setting `gas_volume_per_kg` made blasting airflow equal to gas volume divided by dilution time, never diluted to an exposure limit: the result was in the order of 1 m³/min. From 0.3.0 blasting is computed by CO and NOx dilution by default, and `gas_volume_per_kg` only sets the reported gas volume. If you computed a demand with blasting and that parameter, recompute it: blasting airflow rises by several orders of magnitude and may become the governing factor. Under the Peruvian preset that model is an engineering criterion for the face; the mine total (`ZoneType.GeneralMine`) follows Annex 38 of DS 024-2016-EM instead: blasting is left out when diesel equipment is present, and otherwise the larger of the total and `Q_Ex = A × V × N` governs. Details in [`CHANGELOG.md`](https://github.com/Miqueas7/VentPy/blob/master/CHANGELOG.md).
>
> **Citations changed in 0.2.1 — the numbers did not.** Until 0.2.0, every result cited the Peruvian framework even when built with `RegulatoryConfig.chile()`: the airflow was correct, the legal reference printed next to it was not. From 0.2.1 the citation follows the configured standard, and where `DS 132` does not regulate a concept the citation says so explicitly instead of borrowing a Peruvian article. If you issued reports using the Chilean preset, reissue them.

> **Results changed between 0.1.0 and 0.2.0.** Version 0.2.0 corrects three normative citations in the core. If you calculated anything with 0.1.0, recompute it, especially above 1,500 masl.
>
> - **Personnel airflow scale** (`DS 024-2016-EM, Art. 247`): now 3/4/5/6 m³/min per person with thresholds at 1,500 / 3,000 / 4,000 masl, matching the article's actual text. 0.1.0 used a 3/4/5 scale with thresholds at 3,000 and 4,000 masl only, and under-counted every mine above 1,500 masl.
> - **Respirable dust**: the correct citation is `Art. 111` (3 mg/m³ limit for an 8-hour shift, with mandatory work stoppage above it), not "Art. 103-107" as previously cited.
> - **Maximum effective temperature**: the "Art. 240: 30°C" citation does not exist in the current regulation, it came from the repealed `DS 055-2010-EM`. The applicable rule is `Art. 252.d` (30 m/min minimum velocity between 24-29°C dry bulb) plus `Art. 104` / Annex 13 for heat stress.

## Installation

```bash
pip install ventpy
```

Prebuilt wheels are published for Python 3.9 to 3.15 on Linux, macOS and Windows, so no compiler or CMake is required.

For chart rendering and HTML report generation, install the visualization extra:

```bash
pip install ventpy[viz]
```

## Quick Start

```python
import ventpy

config = ventpy.RegulatoryConfig.peru()
governor = ventpy.VentilationGovernor(config)

inp = ventpy.VentilationInput()
inp.zone_type = ventpy.ZoneType.DevelopmentFace
inp.num_workers = 15
inp.altitude_masl = 4200.0

result = governor.calculate_total_demand(inp)

print(f"Q_total = {result.q_total_m3min} m3/min")
print(f"Q_total = {result.q_total_cfm:.1f} cfm")
print(f"Governing factor = {result.governing_factor}")
```

Output:

```
Q_total = 104.0 m3/min
Q_total = 3672.7 cfm
Governing factor = personnel (Q_Per)
```

Fourteen worked, self-verifying examples (each `run.py` asserts its own documented numbers) live under [`examples/`](https://github.com/Miqueas7/VentPy/tree/master/examples/), covering diesel-limited demand, the Chilean preset, coverage/deficit (with the trend of periodic gaugings), a fan coupled to a network, duct sizing, the 28 charts, validation against independent references, a complete synthetic mine, batch calculation from tables (with the airflow balance, the rock and air temperatures, the methane and the fan energy of a mine plan, and a short-term gas forecast), fan design by similarity, the regulatory compliance of a mine's measurements, eleven textbook problems, four published networks and seven exam problems.

## Batch calculation from tables

`ventpy.tables` calculates a whole table in one call: one row per scenario, with the same column names as the tables of the CLI. It takes a list of dicts or a pandas DataFrame and returns the same kind of object. pandas is optional.

```python
import pandas as pd
from ventpy import tables

scenarios = pd.DataFrame({
    "scenario": ["Ramp 4200", "Stope 12"],
    "zone_type": ["Ramp", "Stope"],
    "num_workers": [6, 12],
    "altitude_masl": [4200, 4200],
    "face_area_m2": [16, 20],
})
result = tables.demand_table(scenarios, standard="peru")
print(result[["scenario", "governing_factor", "q_total_m3min"]])
```

An unknown column or an invalid row stops the run before any calculation, and the error lists the rows by number. `coverage_table`, `network_table` and `balance_table` (the mine plan year by year, with the first year in deficit) work the same way; see [`examples/09-tables`](https://github.com/Miqueas7/VentPy/tree/master/examples/09-tables).

## Regulatory compliance

`tables.compliance_table` checks measurements against a standard: one row per measurement, with an `id`, a `topic` and the columns of that topic. It returns one row per check with `measured`, `limit`, `comparison`, `status`, `margin`, `citation` and `notes`.

```python
from ventpy import tables

rows = [
    {"id": "MINE", "topic": "air_balance", "q_in_m3min": 5200, "q_out_m3min": 4600},
    {"id": "FAN-1", "topic": "main_fan_panel", "fan_q_m3min": 3400, "has_control_panel": "no"},
    {"id": "RP-450", "topic": "auxiliary_ventilation", "single_access": "yes",
     "advance_m": 85, "has_auxiliary_fan": "yes", "duct_to_face_m": 12},
]
for r in tables.compliance_table(rows, standard="peru"):
    margin = "-" if r["margin"] is None else f"{r['margin']:.1%}"
    print(f"{r['id']:<7} {r['check']:<24} {r['status']:<14} {margin}")
```

Output:

```
MINE    balance                  non_compliant  -15.4%
FAN-1   control_panel            non_compliant  -
RP-450  auxiliary_fan_required   compliant      -
RP-450  duct_to_face             compliant      20.0%
```

`status` is `compliant`, `non_compliant`, `not_regulated` (the standard fixes no value, and the citation says so) or `insufficient_data` (an empty cell is "not measured", never a pass). The 13 topics and their columns are in the docstring of `compliance_table` and in [`examples/11-compliance`](https://github.com/Miqueas7/VentPy/tree/master/examples/11-compliance). `shift_factor`, `heat_index` and `heat_limit` are also available on their own.

Since 0.5.0 the warnings, the errors and the CLI of VentPy are in English only; the official names of the standards are not translated. The Spanish equivalents are in [`GLOSSARY_ES_EN.md`](https://github.com/Miqueas7/VentPy/blob/master/GLOSSARY_ES_EN.md).

## Command Line Interface

Installing VentPy also installs the `ventpy` command, a thin presentation layer over the same public API (no calculation logic of its own) with 13 subcommands; `ventpy -h` lists them all. The input is a CSV or Excel table and `--out result.csv` saves the result as a table:

- `ventpy demand <scenarios.csv> [--fleet fleet.csv] [--standard STANDARD] [--out FILE]`: total ventilation demand, one row per scenario
- `ventpy gas-limits [--standard STANDARD] [--gas GAS] [--out FILE]`: permissible exposure limits (LMP) for regulated gases
- `ventpy coverage <zones.csv> [--stations stations.csv] [--standard ...] [--out FILE]`: coverage/deficit analysis of a zone survey
- `ventpy network <branches.csv> [--singularities FILE] [--standard ...] [--out FILE]`: ventilation network balance (Hardy Cross)
- `ventpy fan <curve.csv> (--resistance R | --branches branches.csv --fan-branch ID) [--out FILE]`: fan operating point (standalone or coupled to a network)
- `ventpy fan-design <family.csv> --flow Q --pressure P --catalog-diameter D --catalog-speed N [--plot fan.png] [--out FILE]`: fan size and speed by similarity, with the motor and the chart of its curves
- `ventpy compliance <measurements.csv> [--standard STANDARD] [--as-of MM/DD/YYYY] [--out FILE]`: regulatory compliance of the measurements, one row per check

`STANDARD` is one of `peru` (the default), `chile`, `colombia`, `mexico`, `chile-small-mining`, `chile-coal`, `peru-coal`, `colombia-coal` and `mexico-coal`.

Exit codes are meaningful: `0` success, `1` invalid input, `2` a calculated-but-unreliable result (a network that did not converge, a zone in deficit, a fan operating point outside its catalog curve, a non-compliant check). See each subcommand's help (`ventpy <subcommand> -h`).

```
$ ventpy gas-limits --standard peru --gas CO
standard: DS024_Peru
gas: CO
unit: PPM
twa_8h: 25.0
stel: None
ceiling: None
floor_min: None
regulation_ref: DS 024-2016-EM, Anexo 15, row 33 (via Art. 246)
```

## Core API

VentPy exposes 133 public names (`ventpy.__all__`). Main entry points:

- `RegulatoryConfig` (`.peru()`, `.chile()`, `.colombia()`, `.mexico()`, `.chile_small_mining()`, `.chile_coal()`, `.peru_coal()`, `.colombia_coal()`, `.mexico_coal()`, `.for_standard(...)`), `regulation_reference(topic, config)` / `RegulatoryTopic`
- `VentilationGovernor`, `VentilationInput`
- `DieselFleet`, `AtmosphericParams`, `PersonnelParams`, `BlastingParams`, `DustParams`, `ThermalParams`

Direct calculators:

- `calculate_personnel_flow`, `calculate_diesel_flow`, `calculate_blasting_flow`, `calculate_dust_flow`, `calculate_thermal_flow`, `calculate_atmospheric_corrections`

Network, duct and fan:

- `AtkinsonCalculator`, `DuctSizingCalculator`, `NetworkSolver`, `FanCalculator`

Coverage and gas limits:

- `CoverageCalculator`, `gas_limits(standard)`, `lmp_for(standard, gas)`
- `TrendCalculator` (least-squares trend with a prediction interval, for periodic gaugings), `student_t_quantile`
- `project_thermal` / `ThermalProjection` (rock and air temperatures for the airflow that reaches a working, year by year)
- `project_methane` / `MethaneProjection` / `methane_specific_emission` (methane emission and dilution airflow of a coal mine, year by year, and the specific emission from a gauging of the return)
- `project_fan_energy` / `FanEnergyParams` / `FanEnergyProjection` (power, energy and cost of a fan in one year of the plan, with the VFD scenario by the affinity laws)
- `forecast_gas` / `GasForecast` (short-term forecast of evenly spaced gas readings by Holt's exponential smoothing, with its prediction band; not an alarm system)

Compliance, shift and heat stress:

- `ComplianceCalculator` / `ComplianceCheck` / `ComplianceStatus` (one check per topic, with its limit, margin and citation), `tables.compliance_table`
- `shift_factor` / `ShiftFactor` (limits corrected for the shift), `altitude_factor_chile`
- `heat_index` / `heat_limit` / `Workload` / `workload_from_metabolic_chile` (WBGT or effective temperature and its limit)

Utilities:

- `calculate_pressure_kpa`, `calculate_density_kg_m3`, `calculate_volume_correction_factor`, `calculate_diesel_derate_factor`, `get_min_velocity`, `min_air_velocity_mpm`, `max_air_velocity_mpm`, `dilution_target_ppm`, `timber_production_factor`, `safety_ceil`, `safety_ceil_decimals`

## Visualization

`ventpy.visualization` draws a chart for every calculation, ready for a Word report or a class. Every plotted value comes from a VentPy function, and the regulatory or bibliographic citation printed under each chart comes from the result itself, so it follows the configured standard.

| | |
|---|---|
| ![Ventilation network](https://raw.githubusercontent.com/Miqueas7/VentPy/master/examples/06-charts/img/18_network.png) | ![Fan operating point](https://raw.githubusercontent.com/Miqueas7/VentPy/master/examples/06-charts/img/15_fan.png) |
| ![Coverage by zone](https://raw.githubusercontent.com/Miqueas7/VentPy/master/examples/06-charts/img/12_coverage.png) | ![Airflow per person by altitude](https://raw.githubusercontent.com/Miqueas7/VentPy/master/examples/06-charts/img/04_personnel_altitude.png) |

| Family | Functions |
|---|---|
| Demand | `plot_flow_comparison`, `plot_flow_breakdown`, `plot_altitude_corrections`, `plot_personnel_flow_vs_altitude`, `plot_diesel_flow`, `plot_demand_sensitivity` (tornado), `create_dashboard`, `generate_html_report` |
| Criteria | `plot_blasting_flow_vs_time`, `plot_dust_flow`, `plot_thermal_flow_vs_temperature`, `plot_leakage`, `plot_gas_limits` |
| Coverage | `plot_coverage`, `plot_station_velocities`, `plot_balance_by_year`, `plot_gauging_trend`, `plot_temperature_by_year`, `plot_methane_by_year`, `plot_energy_by_year`, `plot_gas_forecast` |
| Fan and duct | `plot_fan_operating_point`, `plot_fan_altitude`, `plot_duct_options` |
| Network | `plot_system_curves`, `plot_pressure_losses`, `plot_network`, `plot_pressure_profile` |
| Compliance | `plot_compliance` |

```python
import ventpy
from ventpy import visualization as viz

inp = ventpy.VentilationInput()
inp.zone_type = ventpy.ZoneType.DevelopmentFace
inp.num_workers = 15
inp.altitude_masl = 4200.0
result = ventpy.VentilationGovernor(ventpy.RegulatoryConfig.peru()).calculate_total_demand(inp)
fig, ax = viz.plot_flow_comparison(result)
viz.savefig("demand.png", fig=fig, width_cm=16)   # 16 cm wide, 300 dpi: an A4 page in Word
```

The charts come in two themes, `VentPyStyle.report()` (the default) and `VentPyStyle.editorial()`, and the colours are set by role, so one line gives them the colours of your company:

```python
from ventpy import visualization as viz

viz.set_default_style(viz.VentPyStyle.report(primary="#1C1917", accent="#C2410C"))
```

[`examples/06-charts`](https://github.com/Miqueas7/VentPy/tree/master/examples/06-charts) builds all 28 charts from the cases of examples 1 to 5 and 9 to 11. Chart rendering requires `matplotlib` 3.8 or later, included in the `viz` extra (`pip install ventpy[viz]`).

## Contributing

See [`CONTRIBUTING.md`](https://github.com/Miqueas7/VentPy/blob/master/CONTRIBUTING.md). The most-requested contribution is adding another country's regulatory standard, following the Chilean preset pattern (`RegulatoryConfig::chile()`): locate the values in the regulation, cite each article, add a preset, and add a test with a known case. See [`CHANGELOG.md`](https://github.com/Miqueas7/VentPy/blob/master/CHANGELOG.md) for the full version history.

## How to cite

If VentPy helps your work, please cite it (the metadata is in [`CITATION.cff`](https://github.com/Miqueas7/VentPy/blob/master/CITATION.cff)):

> Quintanilla Ventura, M. (2026). *VentPy: underground mine ventilation demand, coverage and network calculations*
> (version 0.5.1) [Computer software]. https://doi.org/10.5281/zenodo.25163537

Each result also carries its governing criterion and regulatory citation; cite that original regulation as well.

## Engineering Disclaimer

VentPy is a calculation library, not a substitute for engineering judgment, ventilation surveys, field measurements, or regulatory review.

Use it as a computational aid. Final ventilation design decisions remain the responsibility of the qualified engineer of record.

## License

MIT — see [`LICENSE`](https://github.com/Miqueas7/VentPy/blob/master/LICENSE).
