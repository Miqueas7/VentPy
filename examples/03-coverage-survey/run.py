"""Example 3 - Ventilation coverage survey, 2 zones.

Uses ONLY the public API of `ventpy` (`ZoneSurvey`, `ZoneMeasurement`,
`CoverageCalculator.analyze_survey`) to reproduce a field survey with 2
faces: one well ventilated and one in deficit. The mine, as a whole, covers
the required airflow (Art. 252.f), but one individual zone does NOT
(Art. 252.g) -> the overall "compliant" result is False even though
"global_compliant" is True.

Unlike Examples 1/2/4, this case shows why the CLI returns exit code 2 (a
"not reliable" result under the CLI contract, see the README.md of this
example) even though the Python script does not "fail": the result is
perfectly valid and auditable, it only requires the attention of the engineer
before it is accepted for operation.

CLI equivalent (INTENTIONAL exit code 2, see the README of this example):
    ventpy coverage examples/03-coverage-survey/zones.csv
"""
from pathlib import Path

import ventpy
from ventpy import tables


def build_zone(name, num_workers, altitude_masl, q_measured_m3min):
    vent_input = ventpy.VentilationInput()
    vent_input.zone_type = ventpy.ZoneType.DevelopmentFace
    vent_input.num_workers = num_workers
    vent_input.altitude_masl = altitude_masl
    vent_input.face_area_m2 = 12.0

    measurement = ventpy.ZoneMeasurement()
    measurement.q_measured_m3min = q_measured_m3min

    survey = ventpy.ZoneSurvey()
    survey.zone_name = name
    survey.input = vent_input
    survey.measurement = measurement
    return survey


zones = [
    build_zone("Ramp 4200", num_workers=10, altitude_masl=4200.0, q_measured_m3min=350.0),
    build_zone("Face N-02", num_workers=10, altitude_masl=2500.0, q_measured_m3min=210.0),
]

config = ventpy.RegulatoryConfig()  # DS024_Peru
params = ventpy.CoverageParams()

result = ventpy.CoverageCalculator.analyze_survey(zones, config, params)

print(f"q_required_total_m3min = {result.q_required_total_m3min}")
print(f"q_measured_total_m3min = {result.q_measured_total_m3min}")
print(f"global_compliant        = {result.global_compliant}")
print(f"all_zones_compliant     = {result.all_zones_compliant}")
print(f"compliant                = {result.compliant}")
for zone in result.zones:
    print(f"  zone '{zone.zone_name}': required={zone.q_required_m3min} "
          f"measured={zone.q_measured_m3min} deficit={zone.deficit_m3min} "
          f"compliant={zone.compliant}")

# --- The mine as a whole covers the total demand (Art. 252.f) ---
assert result.global_compliant is True

# --- But NOT every individual zone complies (Art. 252.g): both zones require
# the same airflow (276 m3/min: the minimum air velocity governs, Q_Vel =
# 12 m2 x 20 m/min of Art. 248 = 240, x 1.15 for leakage; the personnel
# airflow, 60 and 40 m3/min, is below it at both altitudes), but
# "Face N-02" measured much less (210 against 350) and is therefore in
# deficit ---
assert result.zones[0].demand.governing_factor == "minimum air velocity (Q_Vel)"
assert result.zones[0].q_required_m3min == 276.0
assert result.zones[1].q_required_m3min == 276.0
assert result.all_zones_compliant is False
assert result.compliant is False  # strict compliant = global AND every zone

face_n02 = result.zones[1]
assert face_n02.zone_name == "Face N-02"
assert face_n02.deficit_m3min == 66.0
assert face_n02.compliant is False

print("OK: the mine is covered, but 'Face N-02' has a deficit of 66 m3/min "
      "(Art. 252.f/g) -> the CLI reports this as exit code 2")

# --- Ten monthly gaugings: where are the coverage and the leakage going? ---
# A projection (engineering criterion): a least-squares line with its 95 %
# prediction band. Dates are MM/DD/YYYY. CLI: ventpy trend gaugings.csv
import csv  # noqa: E402

with open(Path(__file__).parent / "gaugings.csv", newline="", encoding="utf-8") as f:
    gaugings = [{k: (v if k == "date" else float(v)) for k, v in row.items()}
                for row in csv.DictReader(f)]
summary = tables.trend_summary(gaugings)
print(f"coverage {summary['coverage_slope_pct_per_year']:+.1f} points per year, "
      f"fitted 100 % on {summary['coverage_100_on']}; leakage "
      f"{summary['leakage_slope_pct_per_year']:+.1f} points per year, over the "
      f"{summary['leakage_allowance_pct']:g} % allowance since {summary['leakage_allowance_on']}")
assert summary["coverage_100_on"] == "12/02/2026"      # two months after the last gauging
assert summary["leakage_allowance_on"] == "03/04/2026"  # the allowance of the demand: 15 %
trend = tables.gauging_trend(gaugings)
assert trend[-1]["kind"] == "projected" and trend[-1]["coverage_high_pct"] < 100
print("OK: the trend projects the first gauging below 100 % for 12/2026")
