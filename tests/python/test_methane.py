"""P4: metano, emisión proyectada y caudal de dilución por año (`methane_table`)."""
import pytest

import ventpy
from ventpy import cli, tables

# Datos sintéticos: un frente y un retorno de tajo de una mina de carbón.
YEARS = [
    {"year": 2028, "zone": "Face 1", "site": "Face", "production_t_day": 2880,
     "specific_emission_m3_t": 7.0, "peak_factor": 1.5, "q_supplied_m3min": 2400},
    {"year": 2027, "zone": "Face 1", "site": "Face", "production_t_day": 2400,
     "specific_emission_m3_t": 6.0, "peak_factor": 1.5, "q_supplied_m3min": 2400},
    {"year": 2027, "zone": "Return A", "site": "StopeReturn", "production_t_day": 2400,
     "specific_emission_m3_t": 6.0, "peak_factor": 1.5, "intake_ch4_pct": 0.1,
     "q_supplied_m3min": 2400},
    {"year": 2028, "zone": "Return A", "site": "StopeReturn", "production_t_day": 2880,
     "specific_emission_m3_t": 7.0, "peak_factor": 1.5, "intake_ch4_pct": 0.1,
     "q_supplied_m3min": 2400},
]


def _core(row, config=None):
    p = ventpy.MethaneParams()
    p.production_t_day = row["production_t_day"]
    p.specific_emission_m3_t = row["specific_emission_m3_t"]
    p.peak_factor = row.get("peak_factor", 1.0)
    p.intake_ch4_pct = row.get("intake_ch4_pct", 0.0)
    p.site = getattr(ventpy.MethaneSite, row.get("site", "Face"))
    p.q_supplied_m3min = row.get("q_supplied_m3min", 0.0)
    return ventpy.project_methane(p, config or ventpy.RegulatoryConfig.colombia())


def test_core_is_exposed():
    r = _core(YEARS[1])
    assert r.emission_m3min == pytest.approx(10.0)
    assert r.q_dilution_m3min == pytest.approx(1500.0)       # 10 × 1.5 × 100 / 1.0
    assert r.concentration_pct == pytest.approx(0.625)       # 15 × 100 / 2400
    assert r.category.startswith("III")
    assert ventpy.methane_specific_emission(2400, 1200, 0.9, 0.1) == pytest.approx(5.76)


def test_table_rows_match_the_core_and_come_sorted():
    out = tables.methane_table(YEARS, standard="colombia")
    assert [(r["year"], r["zone"]) for r in out] == [
        (2027, "Face 1"), (2027, "Return A"), (2028, "Face 1"), (2028, "Return A")]
    for row in out:
        source = next(y for y in YEARS if (y["year"], y["zone"]) == (row["year"], row["zone"]))
        core = _core(source)
        assert row["site"] == source["site"]
        assert row["emission_m3min"] == pytest.approx(core.emission_m3min)
        assert row["q_dilution_m3min"] == pytest.approx(core.q_dilution_m3min)
        assert row["limit_pct"] == core.limit_pct
        assert row["concentration_pct"] == pytest.approx(core.concentration_pct)
        assert row["coverage_pct"] == pytest.approx(core.coverage_pct)
        assert row["in_deficit"] == core.in_deficit
        assert row["category"] == core.category
        assert row["regulation_ref"] == core.regulation_ref
    assert list(out[0]) == ["year", "zone", "site", "emission_m3min", "q_dilution_m3min",
                            "limit_pct", "q_supplied_m3min", "concentration_pct",
                            "coverage_pct", "in_deficit", "category", "regulation_ref",
                            "warnings"]


def test_dataframe_in_dataframe_out():
    pd = pytest.importorskip("pandas")
    out = tables.methane_table(pd.DataFrame(YEARS), standard="colombia")
    assert isinstance(out, pd.DataFrame) and len(out) == 4


def test_optional_columns_take_their_defaults():
    row = {"year": 2027, "production_t_day": 1440, "specific_emission_m3_t": 2.0}
    out = tables.methane_table([row], standard="mexico")[0]
    assert out["zone"] == "" and out["site"] == "Face"
    assert out["q_dilution_m3min"] == pytest.approx(200.0)   # 2 × 100 / 1.0
    assert out["q_supplied_m3min"] is None and out["in_deficit"] is None
    assert "peak" in out["warnings"]


def test_site_is_case_insensitive_and_checked():
    out = tables.methane_table([{**YEARS[2], "site": "stopereturn"}], standard="colombia")
    assert out[0]["site"] == "StopeReturn" and out[0]["limit_pct"] == 1.5
    with pytest.raises(ValueError, match="site"):
        tables.methane_table([{**YEARS[0], "site": "Shaft"}])


@pytest.mark.parametrize("cambio, mensaje", [
    ({"year": "01/15/2027"}, "year"),
    ({"production_t_day": None}, "production_t_day"),
    ({"specific_emission_m3_t": -1}, "specific_emission_m3_t"),
    ({"peak_factor": 0.5}, "peak_factor"),
    ({"intake_ch4_pct": 1.2}, "intake_ch4_pct"),
    ({"q_supplied_m3min": 0}, "q_supplied_m3min"),
    ({"porosity": 3}, "unknown column 'porosity'"),
])
def test_invalid_rows(cambio, mensaje):
    with pytest.raises(ValueError, match=mensaje):
        tables.methane_table([{**YEARS[0], **cambio}], standard="colombia")


def test_repeated_year_and_zone_is_an_error():
    with pytest.raises(ValueError, match="repeated"):
        tables.methane_table([YEARS[0], YEARS[0]])


def test_first_deficit_years_by_zone():
    out = tables.methane_table(YEARS, standard="colombia")
    # 2028, frente: 14 × 1.5 × 100 / 1.0 = 2100 <= 2400; retorno: 2100 / 1.4 = 1500 <= 2400
    assert tables.first_methane_deficit_years(out) == {"Face 1": None, "Return A": None}
    peru = tables.methane_table(YEARS, standard="peru")      # 0.5 %: 2028 frente pide 4200
    assert tables.first_methane_deficit_years(peru) == {"Face 1": 2027, "Return A": 2027}


def test_calibration_adds_the_specific_emission_and_keeps_labels():
    medidas = [{"zone": "Face 1", "date": "11/15/2026", "production_t_day": 2400,
                "q_return_m3min": 1200, "return_ch4_pct": 0.9, "intake_ch4_pct": 0.1},
               {"zone": "Face 1", "date": "12/15/2026", "production_t_day": 1440,
                "q_return_m3min": 1000, "return_ch4_pct": 0.6}]
    out = tables.methane_calibration(medidas)
    assert [r["specific_emission_m3_t"] for r in out] == pytest.approx([5.76, 6.0])
    assert out[0]["date"] == "11/15/2026" and out[1]["zone"] == "Face 1"
    with pytest.raises(ValueError, match="q_return_m3min"):
        tables.methane_calibration([{"production_t_day": 2400, "return_ch4_pct": 0.9}])


# --- CLI --------------------------------------------------------------------------------
def _csv(tmp_path, filas):
    import csv
    path = tmp_path / "anios.csv"
    columnas = list(dict.fromkeys(k for f in filas for k in f))
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, columnas)
        w.writeheader()
        w.writerows(filas)
    return str(path)


def test_cli_methane_prints_the_projection_and_saves_table_and_chart(tmp_path, capsys):
    pytest.importorskip("matplotlib")
    salida, grafico = tmp_path / "m.csv", tmp_path / "m.png"
    code = cli.main(["methane", _csv(tmp_path, YEARS), "--standard", "peru",
                     "--out", str(salida), "--plot", str(grafico)])
    out = capsys.readouterr().out
    assert code == 0
    assert "PROJECTION (engineering criterion)" in out
    assert "FIRST DEFICIT YEAR" in out and "Face 1: 2027" in out
    assert "compliant" not in out.lower()
    assert salida.read_text(encoding="utf-8-sig").splitlines()[0].startswith("year,zone,site,")
    assert grafico.stat().st_size > 0


def test_cli_methane_error_exits_1(tmp_path, capsys):
    code = cli.main(["methane", _csv(tmp_path, [{**YEARS[0], "peak_factor": 0.2}])])
    assert code == 1
    assert "peak_factor" in capsys.readouterr().err


# --- gráfico ----------------------------------------------------------------------------
@pytest.mark.parametrize("tema", ["report", "editorial"])
@pytest.mark.parametrize("lang", ["en", "es"])
def test_plot_methane_by_year(tema, lang):
    pytest.importorskip("matplotlib")
    from ventpy import visualization as viz
    fig, ax = viz.plot_methane_by_year(tables.methane_table(YEARS, standard="peru"),
                                       style=getattr(viz.VentPyStyle, tema)(), lang=lang)
    assert len(ax.get_lines()) >= 2           # required airflow of each zone
    import matplotlib.pyplot as plt
    plt.close(fig)


def test_plot_methane_without_supplied_airflow():
    pytest.importorskip("matplotlib")
    from ventpy import visualization as viz
    rows = [{k: v for k, v in y.items() if k != "q_supplied_m3min"} for y in YEARS]
    fig, _ = viz.plot_methane_by_year(tables.methane_table(rows, standard="colombia"))
    import matplotlib.pyplot as plt
    plt.close(fig)


def test_plot_methane_limits_keep_one_decimal():
    pytest.importorskip("matplotlib")
    from ventpy import visualization as viz
    fig, _ = viz.plot_methane_by_year(tables.methane_table(YEARS, standard="colombia"))
    texts = [t.get_text() for t in fig.findobj(lambda a: hasattr(a, "get_text"))]
    assert "1.0 / 1.5 %" in texts             # not "1 / 1.5 %"
    import matplotlib.pyplot as plt
    plt.close(fig)
