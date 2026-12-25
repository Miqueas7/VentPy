"""P3: tendencia de la cobertura y las fugas desde aforos periódicos (fechas MM/DD/YYYY)."""
import datetime as dt
import math

import pytest

import ventpy
from ventpy import cli, tables

# Cuatro aforos trimestrales: la cobertura baja y las fugas suben.
AFOROS = [
    {"date": "01/15/2026", "q_required_m3min": 1000, "q_measured_m3min": 1120, "q_fan_m3min": 1300},
    {"date": "04/15/2026", "q_required_m3min": 1000, "q_measured_m3min": 1090, "q_fan_m3min": 1300},
    {"date": "07/15/2026", "q_required_m3min": 1050, "q_measured_m3min": 1100, "q_fan_m3min": 1320},
    {"date": "10/15/2026", "q_required_m3min": 1050, "q_measured_m3min": 1070, "q_fan_m3min": 1320},
]


def _x(fecha, origen="01/15/2026"):
    m, d, y = map(int, fecha.split("/"))
    m0, d0, y0 = map(int, origen.split("/"))
    return (dt.date(y, m, d) - dt.date(y0, m0, d0)).days / 365.25


# --- núcleo ------------------------------------------------------------------------
def test_core_trend_is_exposed():
    trend = ventpy.TrendCalculator.fit([0, 1, 2, 3, 4], [100, 98, 97, 94, 93])
    assert trend.slope == pytest.approx(-1.8)
    p = trend.predict(6.0)
    assert (p.fit, p.low, p.high) == pytest.approx((89.2, 86.45005209, 91.94994791))
    assert trend.crossing(95.0) == pytest.approx(5 / 1.8)
    assert ventpy.student_t_quantile(0.975, 10) == pytest.approx(2.2281389, abs=1e-6)
    with pytest.raises(ValueError, match="3 points"):
        ventpy.TrendCalculator.fit([0, 1], [1, 2])


# --- fechas --------------------------------------------------------------------------
@pytest.mark.parametrize("texto, esperado", [
    ("03/25/2027", dt.date(2027, 3, 25)), ("3/5/2027", dt.date(2027, 3, 5)),
    (dt.date(2027, 3, 25), dt.date(2027, 3, 25)),
    (dt.datetime(2027, 3, 25, 14, 30), dt.date(2027, 3, 25)),
])
def test_dates_are_american_or_date_objects(texto, esperado):
    assert tables._date(texto) == esperado


@pytest.mark.parametrize("texto, mensaje", [
    ("25/03/2027", "looks like DD/MM/YYYY"),
    ("2027-03-25", "MM/DD/YYYY"),
    ("02/30/2027", "not a valid date"),
    ("March 3", "MM/DD/YYYY"),
    (None, "MM/DD/YYYY"),
])
def test_other_date_forms_are_errors(texto, mensaje):
    with pytest.raises(ValueError, match=mensaje):
        tables._date(texto)


# --- tabla ---------------------------------------------------------------------------
def test_gauging_trend_measured_rows_match_the_core_fit():
    out = tables.gauging_trend(AFOROS)
    medidos = [r for r in out if r["kind"] == "measured"]
    assert [r["date"] for r in medidos] == [a["date"] for a in AFOROS]
    cobertura = [100 * a["q_measured_m3min"] / a["q_required_m3min"] for a in AFOROS]
    fugas = [100 * (a["q_fan_m3min"] - a["q_measured_m3min"]) / a["q_fan_m3min"] for a in AFOROS]
    assert [r["coverage_pct"] for r in medidos] == pytest.approx(cobertura)
    assert [r["leakage_pct"] for r in medidos] == pytest.approx(fugas)
    xs = [_x(a["date"]) for a in AFOROS]
    core = ventpy.TrendCalculator.fit(xs, cobertura, 0.95)
    for r, x in zip(medidos, xs):
        p = core.predict(x)
        assert (r["coverage_fit_pct"], r["coverage_low_pct"], r["coverage_high_pct"]) == \
            pytest.approx((p.fit, p.low, p.high))


def test_gauging_trend_projects_every_typical_step_until_one_year_later():
    out = tables.gauging_trend(AFOROS)
    proyectados = [r for r in out if r["kind"] == "projected"]
    # paso típico = mediana de los intervalos (90/91/92 días -> 91); hasta un año después
    assert [r["date"] for r in proyectados] == ["01/14/2027", "04/15/2027", "07/15/2027",
                                                "10/14/2027"]
    assert all(r["coverage_pct"] is None and r["leakage_pct"] is None for r in proyectados)
    anchos = [r["coverage_high_pct"] - r["coverage_low_pct"] for r in proyectados]
    assert anchos == sorted(anchos)          # the band widens with time


def test_gauging_trend_until_and_unsorted_input_and_dataframe():
    pd = pytest.importorskip("pandas")
    out = tables.gauging_trend(list(reversed(AFOROS)), until="03/01/2027")
    assert [r["date"] for r in out][-1] == "01/14/2027"
    df = tables.gauging_trend(pd.DataFrame(AFOROS))
    assert isinstance(df, pd.DataFrame) and list(df["kind"]).count("measured") == 4
    with_ts = pd.DataFrame(AFOROS).assign(date=pd.to_datetime([a["date"] for a in AFOROS],
                                                               format="%m/%d/%Y"))
    assert list(tables.gauging_trend(with_ts)["date"]) == list(df["date"])


def test_without_fan_airflow_there_is_no_leakage():
    out = tables.gauging_trend([{k: v for k, v in a.items() if k != "q_fan_m3min"}
                                for a in AFOROS])
    assert "leakage_pct" not in out[0]


@pytest.mark.parametrize("filas, mensaje", [
    (AFOROS[:2], "3 gaugings or more"),
    ([AFOROS[0], AFOROS[1], AFOROS[1]], "04/15/2026 is repeated"),
    ([{**AFOROS[0], "date": "15/01/2026"}] + AFOROS[1:], r"row 1: .*DD/MM"),
    ([{**AFOROS[0], "q_required_m3min": 0}] + AFOROS[1:], r"row 1: .*q_required_m3min"),
    ([{**AFOROS[0], "q_measured_m3min": -1}] + AFOROS[1:], r"row 1: .*q_measured_m3min"),
    ([{k: v for k, v in AFOROS[0].items() if k != "q_fan_m3min"}] + AFOROS[1:],
     "q_fan_m3min in every row or in none"),
    ([{**AFOROS[0], "zone": "N"}] + AFOROS[1:], "unknown column 'zone'"),
])
def test_invalid_gaugings(filas, mensaje):
    with pytest.raises(ValueError, match=mensaje):
        tables.gauging_trend(filas)


def test_until_must_be_after_the_last_gauging():
    with pytest.raises(ValueError, match="after the last gauging"):
        tables.gauging_trend(AFOROS, until="10/15/2026")


def test_trend_summary_gives_slopes_and_crossing_dates():
    s = tables.trend_summary(AFOROS)
    xs = [_x(a["date"]) for a in AFOROS]
    cobertura = [100 * a["q_measured_m3min"] / a["q_required_m3min"] for a in AFOROS]
    core = ventpy.TrendCalculator.fit(xs, cobertura)
    assert s["gaugings"] == 4 and s["confidence"] == 0.95
    assert s["coverage_slope_pct_per_year"] == pytest.approx(core.slope)
    assert s["coverage_r_squared"] == pytest.approx(core.r_squared)
    dias = round(core.crossing(100.0) * 365.25)
    assert s["coverage_100_on"] == (dt.date(2026, 1, 15) + dt.timedelta(days=dias)).strftime("%m/%d/%Y")
    assert s["leakage_allowance_pct"] == pytest.approx(15.0)   # default_leakage_factor
    assert s["leakage_allowance_on"] is not None
    assert s["coverage_slope_pct_per_year"] < 0 < s["leakage_slope_pct_per_year"]


def test_a_flat_trend_never_crosses():
    planos = [{**a, "q_measured_m3min": 1100, "q_required_m3min": 1000} for a in AFOROS]
    assert tables.trend_summary(planos)["coverage_100_on"] is None


# --- CLI ----------------------------------------------------------------------------
def _csv(tmp_path, filas):
    import csv
    path = tmp_path / "aforos.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    return str(path)


def test_cli_trend_prints_the_projection_and_saves_table_and_chart(tmp_path, capsys):
    pytest.importorskip("matplotlib")
    salida, grafico = tmp_path / "t.csv", tmp_path / "t.png"
    code = cli.main(["trend", _csv(tmp_path, AFOROS), "--out", str(salida),
                     "--plot", str(grafico)])
    out = capsys.readouterr().out
    assert code == 0
    assert "PROJECTION (engineering criterion)" in out
    assert "COVERAGE" in out and "LEAKAGE" in out
    assert tables.trend_summary(AFOROS)["coverage_100_on"] in out
    assert "compliant" not in out.lower()
    assert salida.read_text(encoding="utf-8-sig").splitlines()[0].startswith("date,kind,")
    assert grafico.stat().st_size > 0


def test_cli_trend_date_error_names_the_line(tmp_path, capsys):
    code = cli.main(["trend", _csv(tmp_path, [{**AFOROS[0], "date": "2026-01-15"}] + AFOROS[1:])])
    assert code == 1
    assert "MM/DD/YYYY" in capsys.readouterr().err


def test_cli_reads_a_real_excel_date_cell(tmp_path, capsys):
    pd = pytest.importorskip("pandas")
    pytest.importorskip("openpyxl")
    path = tmp_path / "aforos.xlsx"
    pd.DataFrame(AFOROS).assign(date=pd.to_datetime([a["date"] for a in AFOROS],
                                                    format="%m/%d/%Y")).to_excel(path, index=False)
    assert cli.main(["trend", str(path)]) == 0
    assert "01/15/2026" in capsys.readouterr().out


# --- gráfico ------------------------------------------------------------------------
@pytest.mark.parametrize("tema", ["report", "editorial"])
@pytest.mark.parametrize("lang", ["en", "es"])
def test_plot_gauging_trend(tema, lang):
    pytest.importorskip("matplotlib")
    from ventpy import visualization as viz
    trend = tables.gauging_trend(AFOROS)
    fig, ejes = viz.plot_gauging_trend(trend, leakage_allowance_pct=15.0,
                                       style=getattr(viz.VentPyStyle, tema)(), lang=lang)
    assert len(ejes) == 2                     # coverage and leakage
    assert any(c.__class__.__name__ in ("PolyCollection", "FillBetweenPolyCollection")
               for c in ejes[0].collections)  # the prediction band
    import matplotlib.pyplot as plt
    plt.close(fig)


def test_plot_gauging_trend_without_leakage_has_one_panel():
    pytest.importorskip("matplotlib")
    from ventpy import visualization as viz
    trend = tables.gauging_trend([{k: v for k, v in a.items() if k != "q_fan_m3min"}
                                  for a in AFOROS])
    fig, ejes = viz.plot_gauging_trend(trend)
    assert len(ejes) == 1
    import matplotlib.pyplot as plt
    plt.close(fig)
