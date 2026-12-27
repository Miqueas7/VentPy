"""Example 11 - Regulatory compliance of measurements, topic by topic.

The measurements of a synthetic metal mine come from one CSV file: one row per
measurement and one topic per row (air balance, survey interval, main fan
panel, re-entry after blasting, diesel exhaust and ambient gases, auxiliary
ventilation, dust, methane, air velocity and heat), plus gas exposure and
how often methane is read in a coal mine. One call checks all of them
against a standard and returns one row per check with its limit, margin and
citation. Synthetic data, not a real mine.

Usage:
    python run.py            # writes the tables and the charts to ./output/
    python run.py <folder>   # writes them to <folder>

This script IS its own check: it ends in `assert` against the library.
"""
import csv
import sys
from pathlib import Path

from ventpy import tables

HERE = Path(__file__).resolve().parent
AS_OF = "12/26/2026"   # the survey months are counted to this date (MM/DD/YYYY)
STATES = ("compliant", "non_compliant", "not_regulated", "insufficient_data")


def read(name):
    """CSV -> list of dicts; numbers are converted, empty cells become None."""
    def cell(text):
        if text == "":
            return None
        try:
            return int(text)
        except ValueError:
            try:
                return float(text)
            except ValueError:
                return text
    with open(HERE / name, newline="", encoding="utf-8") as f:
        return [{k: cell(v) for k, v in row.items()} for row in csv.DictReader(f)]


def counts(result):
    return {s: sum(r["status"] == s for r in result) for s in STATES}


def show(result, standard):
    print(f"REGULATORY COMPLIANCE ({standard}, as of {AS_OF})")
    print(f"{'id':<6} {'topic':<22} {'check':<24} {'measured':>9} {'limit':>9} "
          f"{'unit':<7} status")
    number = lambda x: "-" if x is None else f"{x:.4g}"
    for r in result:
        print(f"{r['id']:<6} {r['topic']:<22} {r['check']:<24} {number(r['measured']):>9} "
              f"{number(r['limit']):>9} {r['unit']:<7} {r['status']}")
    print("summary:", ", ".join(f"{n} {s}" for s, n in counts(result).items()))
    print()


measurements = read("compliance.csv")
assert len({r["topic"] for r in measurements}) == 11          # the 11 topics

peru = tables.compliance_table(measurements, standard="peru", as_of=AS_OF)
show(peru, "peru")
by_check = {(r["id"], r["check"]): r for r in peru}
# Last general survey on 03/16/2026: 9.3 months to 12/26/2026, the limit is 6 months.
assert by_check[("S-01", "interval")]["status"] == "non_compliant"
# Peru regulates only the general survey: the inlet/outlet one is not regulated.
assert by_check[("S-02", "interval")]["status"] == "not_regulated"
# Re-entry with no gas reading: "not measured" is never a pass.
assert by_check[("R-02", "gases")]["status"] == "insufficient_data"
# 0.18 m/s = 10.8 m/min against the minimum of 20 m/min: margin (10.8 - 20) / 20.
assert abs(by_check[("V-01", "min")]["margin"] - (10.8 - 20.0) / 20.0) < 1e-9
# Balance: (5200 - 5000) / 5200 = 3.8 % of the intake airflow, within 10 %.
assert by_check[("B-01", "balance")]["status"] == "compliant"
assert counts(peru) == {"compliant": 11, "non_compliant": 4, "not_regulated": 5,
                        "insufficient_data": 1}

# The same measurements against another standard: other limits, other verdicts.
chile = tables.compliance_table(measurements, standard="chile", as_of=AS_OF)
show(chile, "chile")
by_check_cl = {(r["id"], r["check"]): r for r in chile}
assert by_check_cl[("S-02", "interval")]["status"] == "compliant"    # every 3 months
assert by_check_cl[("E-01", "co")]["status"] == "compliant"          # 650 <= 2000 ppm
assert by_check_cl[("D-01", "respirable")]["status"] == "non_compliant"   # 48 h a week
assert counts(chile)["non_compliant"] == 3

# A coal case: methane at a face before blasting and the velocity of a production
# airway, against the coal standard of Colombia (Decreto 1886 de 2015).
coal = tables.compliance_table([
    {"id": "C-01", "topic": "methane", "site": "Face", "ch4_percent": 1.2,
     "before_blasting": True},
    {"id": "C-02", "topic": "methane", "site": "MainReturn", "ch4_percent": 0.6},
    {"id": "C-03", "topic": "air_velocity", "velocity_ms": 0.4, "coal_airway": "Production"},
], standard="colombia-coal", as_of=AS_OF)
show(coal, "colombia-coal")
assert [r["status"] for r in coal] == ["non_compliant", "compliant", "non_compliant",
                                       "compliant"]

# Gas exposure and total dust against DS 594 (Chile): the CO average of a 10-h
# shift against the LPP times Fj, NO2 peaks against the LPT (Art. 60), the
# lowest oxygen reading, and total dust times Fj.
gases = tables.compliance_table([
    {"id": "G-01", "topic": "gas_exposure", "gas": "co", "twa": 32, "hours_day": 10},
    {"id": "G-02", "topic": "gas_exposure", "gas": "no2", "peak": 6,
     "excursions_per_day": 2, "min_gap_min": 90},
    {"id": "G-03", "topic": "gas_exposure", "gas": "o2", "lowest": 19.0},
    {"id": "P-01", "topic": "dust", "total_mgm3": 6, "hours_day": 10},
], standard="chile", as_of=AS_OF)
show(gases, "chile")
g = {(r["id"], r["check"]): r for r in gases}
# LPP 44 ppm x Fj (8/10 x 14/16 = 0.70) = 30.8 ppm.
assert abs(g[("G-01", "twa")]["limit"] - 30.8) < 1e-9
assert g[("G-01", "twa")]["status"] == "non_compliant"
assert g[("G-02", "excursion_peak")]["status"] == "non_compliant"     # 6 > LPT 5 ppm
assert g[("G-02", "excursions_per_day")]["status"] == "compliant"
assert g[("G-03", "min")]["status"] == "non_compliant"                 # 19.0 < 19.5 %
assert abs(g[("P-01", "total")]["limit"] - 5.6) < 1e-9                 # 8 mg/m3 x 0.70

# How often methane is read in a coal mine: every 30 min in Chile (DS 132,
# Art. 279) and, in Colombia, by the category of the mine (Decreto 1886, Art. 60).
for standard, row, expected in (
        ("chile-coal", {"interval_min": 45}, "non_compliant"),
        ("colombia-coal", {"interval_min": 150, "coal_category": "II",
                           "at_shift_start": True, "before_blasting": True},
         "non_compliant")):
    reading = tables.compliance_table([{"id": "L-01", "topic": "methane_monitoring", **row}],
                                      standard=standard, as_of=AS_OF)
    show(reading, standard)
    assert {r["check"]: r["status"] for r in reading}["interval"] == expected

out_dir = HERE / (sys.argv[1] if len(sys.argv) > 1 else "output")
out_dir.mkdir(exist_ok=True)
for name, result in (("peru", peru), ("chile", chile)):
    with open(out_dir / f"compliance_{name}.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(result[0]))
        writer.writeheader()
        writer.writerows(result)

try:
    import matplotlib
except ImportError:
    matplotlib = None
if matplotlib is not None:
    matplotlib.use("Agg")
    from ventpy import visualization as viz
    for theme in ("report", "editorial"):
        for lang in ("en", "es"):
            path = out_dir / f"compliance_{theme}_{lang}.png"
            fig, _ = viz.plot_compliance(peru, style=getattr(viz.VentPyStyle, theme)(),
                                         lang=lang)
            viz.savefig(str(path), fig=fig, width_cm=16)
            assert path.stat().st_size > 10_000
print("OK")
