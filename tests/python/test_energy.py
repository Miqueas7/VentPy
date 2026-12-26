"""P5: energía y costo de la ventilación por año (`energy_table`, `energy_totals`)."""
import pytest

import ventpy
from ventpy import cli, tables

# Datos sintéticos: el ventilador principal y un reforzador, del plan 2027-2029.
FANS = [
    {"year": 2028, "fan": "Main fan", "q_m3min": 6000, "pressure_pa": 2000, "efficiency": 0.8,
     "hours_per_year": 8760, "tariff_per_kwh": 0.10, "q_required_m3min": 5400},
    {"year": 2027, "fan": "Main fan", "q_m3min": 6000, "pressure_pa": 1800, "efficiency": 0.8,
     "hours_per_year": 8760, "tariff_per_kwh": 0.10, "q_required_m3min": 4800},
    {"year": 2027, "fan": "Booster 1", "q_m3min": 1500, "pressure_pa": 1200,
     "tariff_per_kwh": 0.10},
    {"year": 2028, "fan": "Booster 1", "q_m3min": 1500, "pressure_pa": 1200,
     "tariff_per_kwh": 0.10},
]


def _core(row):
    p = ventpy.FanEnergyParams()
    p.q_m3min = row["q_m3min"]
    p.pressure_pa = row["pressure_pa"]
    p.efficiency = row.get("efficiency", 0.65)
    p.hours_per_year = row.get("hours_per_year", 8760.0)
    p.tariff_per_kwh = row.get("tariff_per_kwh", 0.0)
    p.q_required_m3min = row.get("q_required_m3min", 0.0)
    return ventpy.project_fan_energy(p)


def test_core_is_exposed():
    r = _core(FANS[0])
    assert r.power_kw == pytest.approx(250.0)                # 100 m3/s × 2000 Pa / 0.8
    assert r.energy_mwh == pytest.approx(2190.0)
    assert r.cost == pytest.approx(219000.0)
    assert r.vfd_speed_pct == pytest.approx(90.0)
    assert r.vfd_power_kw == pytest.approx(182.25)           # 250 × 0.9³


def test_table_rows_match_the_core_and_come_sorted():
    out = tables.energy_table(FANS)
    assert [(r["year"], r["fan"]) for r in out] == [
        (2027, "Booster 1"), (2027, "Main fan"), (2028, "Booster 1"), (2028, "Main fan")]
    for row in out:
        source = next(f for f in FANS if (f["year"], f["fan"]) == (row["year"], row["fan"]))
        core = _core(source)
        assert row["power_kw"] == pytest.approx(core.power_kw)
        assert row["energy_mwh"] == pytest.approx(core.energy_mwh)
        assert row["cost"] == pytest.approx(core.cost)
        assert row["currency"] == "USD"
    assert list(out[0]) == ["year", "fan", "q_m3min", "pressure_pa", "efficiency",
                            "hours_per_year", "power_kw", "energy_mwh", "tariff_per_kwh",
                            "cost", "currency", "vfd_speed_pct", "vfd_power_kw",
                            "vfd_energy_mwh", "vfd_cost", "warnings"]


def test_dataframe_in_dataframe_out():
    pd = pytest.importorskip("pandas")
    out = tables.energy_table(pd.DataFrame(FANS), currency="PEN")
    assert isinstance(out, pd.DataFrame) and len(out) == 4
    assert set(out["currency"]) == {"PEN"}


def test_defaults_are_used_with_a_warning():
    out = tables.energy_table(FANS)
    booster = out[0]
    assert booster["efficiency"] == 0.65 and booster["hours_per_year"] == 8760
    assert "not given, default used: efficiency 0.65, hours_per_year 8760" in booster["warnings"]
    assert booster["vfd_speed_pct"] is None and booster["vfd_cost"] is None
    main = out[1]
    assert "default used" not in main["warnings"]
    assert main["vfd_speed_pct"] == pytest.approx(80.0)


def test_without_tariff_there_is_energy_but_no_cost():
    row = {"year": 2027, "q_m3min": 6000, "pressure_pa": 2000, "efficiency": 0.8}
    out = tables.energy_table([row])[0]
    assert out["fan"] == "" and out["energy_mwh"] == pytest.approx(2190.0)
    assert out["tariff_per_kwh"] is None and out["cost"] is None
    assert "tariff_per_kwh" in out["warnings"]


def test_required_above_delivered_has_no_vfd_and_warns():
    out = tables.energy_table([{**FANS[1], "q_required_m3min": 6500}])[0]
    assert out["vfd_power_kw"] is None
    assert "does not deliver" in out["warnings"]


@pytest.mark.parametrize("cambio, mensaje", [
    ({"year": "01/15/2027"}, "year"),
    ({"q_m3min": None}, "q_m3min"),
    ({"pressure_pa": -5}, "pressure_pa"),
    ({"efficiency": 80}, "efficiency"),
    ({"hours_per_year": 9000}, "hours_per_year"),
    ({"tariff_per_kwh": "cheap"}, "tariff_per_kwh"),
    ({"voltage": 440}, "unknown column 'voltage'"),
])
def test_invalid_rows(cambio, mensaje):
    with pytest.raises(ValueError, match=mensaje):
        tables.energy_table([{**FANS[0], **cambio}])


def test_repeated_year_and_fan_is_an_error():
    with pytest.raises(ValueError, match="repeated"):
        tables.energy_table([FANS[0], FANS[0]])


def test_currency_must_be_text():
    with pytest.raises(ValueError, match="currency"):
        tables.energy_table(FANS, currency="")


def test_totals_by_year():
    totals = tables.energy_totals(tables.energy_table(FANS))
    assert [t["year"] for t in totals] == [2027, 2028]
    booster_mwh = 25 * 1200 / 0.65 / 1000 * 8760 / 1000
    t27 = totals[0]
    assert t27["energy_mwh"] == pytest.approx(225 * 8760 / 1000 + booster_mwh)
    assert t27["cost"] == pytest.approx(t27["energy_mwh"] * 100)
    # Con variador donde aplica: el principal baja a 0.8³; el reforzador sigue igual.
    assert t27["vfd_energy_mwh"] == pytest.approx(225 * 0.512 * 8760 / 1000 + booster_mwh)
    assert t27["currency"] == "USD"


def test_totals_without_cost_or_vfd_are_empty():
    rows = [{"year": 2027, "fan": "A", "q_m3min": 6000, "pressure_pa": 2000},
            {"year": 2027, "fan": "B", "q_m3min": 6000, "pressure_pa": 2000,
             "tariff_per_kwh": 0.1}]
    t = tables.energy_totals(tables.energy_table(rows))[0]
    assert t["cost"] is None and t["vfd_energy_mwh"] is None


# --- CLI --------------------------------------------------------------------------------
def _csv(tmp_path, filas):
    import csv
    path = tmp_path / "ventiladores.csv"
    columnas = list(dict.fromkeys(k for f in filas for k in f))
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, columnas)
        w.writeheader()
        w.writerows(filas)
    return str(path)


def test_cli_energy_prints_the_projection_and_saves_table_and_chart(tmp_path, capsys):
    pytest.importorskip("matplotlib")
    salida, grafico = tmp_path / "e.csv", tmp_path / "e.png"
    code = cli.main(["energy", _csv(tmp_path, FANS), "--currency", "USD",
                     "--out", str(salida), "--plot", str(grafico)])
    out = capsys.readouterr().out
    assert code == 0
    assert "PROJECTION (engineering criterion)" in out
    assert "TOTAL BY YEAR" in out
    assert salida.read_text(encoding="utf-8-sig").splitlines()[0].startswith("year,fan,")
    assert grafico.stat().st_size > 0


def test_cli_energy_error_exits_1(tmp_path, capsys):
    code = cli.main(["energy", _csv(tmp_path, [{**FANS[0], "efficiency": 0}])])
    assert code == 1
    assert "efficiency" in capsys.readouterr().err


# --- gráfico ----------------------------------------------------------------------------
@pytest.mark.parametrize("tema", ["report", "editorial"])
@pytest.mark.parametrize("lang", ["en", "es"])
def test_plot_energy_by_year(tema, lang):
    pytest.importorskip("matplotlib")
    from ventpy import visualization as viz
    fig, ax = viz.plot_energy_by_year(tables.energy_table(FANS),
                                      style=getattr(viz.VentPyStyle, tema)(), lang=lang)
    assert len(ax.patches) == 4               # 2 years × 2 fans, stacked
    assert len(ax.get_lines()) == 1           # with VFD where it applies
    import matplotlib.pyplot as plt
    plt.close(fig)


def test_plot_energy_without_vfd_or_tariff():
    pytest.importorskip("matplotlib")
    from ventpy import visualization as viz
    rows = [{k: v for k, v in f.items() if k not in ("q_required_m3min", "tariff_per_kwh")}
            for f in FANS]
    fig, ax = viz.plot_energy_by_year(tables.energy_table(rows))
    assert len(ax.get_lines()) == 0
    import matplotlib.pyplot as plt
    plt.close(fig)
