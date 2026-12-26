"""P2: temperatura de roca y del aire por año y profundidad (`temperature_table`)."""
import pytest

import ventpy
from ventpy import cli, tables

# Datos sintéticos: dos niveles que se profundizan, a 2500 msnm.
BASE = {"atmospheric.altitude_masl": 2500.0, "atmospheric.dry_bulb_temp_c": 12.0,
        "thermal_params.virgin_rock_temp_c": 14.0,
        "thermal_params.geothermal_gradient_c_per_100m": 2.5,
        "thermal_params.heat_from_equipment_kw": 400.0,
        "thermal_params.heat_from_oxidation_kw": 50.0}
YEARS = [
    {**BASE, "year": 2028, "zone": "Level 3800", "q_supplied_m3min": 6000.0,
     "thermal_params.depth_below_surface_m": 400.0},
    {**BASE, "year": 2027, "zone": "Level 3800", "q_supplied_m3min": 6000.0,
     "thermal_params.depth_below_surface_m": 300.0},
    {**BASE, "year": 2027, "zone": "Level 3500", "q_supplied_m3min": 3000.0,
     "thermal_params.depth_below_surface_m": 600.0},
    {**BASE, "year": 2028, "zone": "Level 3500", "q_supplied_m3min": 3000.0,
     "thermal_params.depth_below_surface_m": 800.0},
]


def _core(row):
    p = ventpy.ThermalParams()
    p.virgin_rock_temp_c = 14.0
    p.geothermal_gradient_c_per_100m = 2.5
    p.heat_from_equipment_kw = 400.0
    p.heat_from_oxidation_kw = 50.0
    p.depth_below_surface_m = row["thermal_params.depth_below_surface_m"]
    a = ventpy.AtmosphericParams()
    a.altitude_masl, a.dry_bulb_temp_c = 2500.0, 12.0
    return ventpy.project_thermal(p, a, row["q_supplied_m3min"], ventpy.RegulatoryConfig.peru())


def test_core_projection_is_exposed():
    r = _core(YEARS[3])
    assert r.rock_temp_c == pytest.approx(34.0)
    assert r.inlet_temp_c == pytest.approx(19.84)
    assert r.air_temp_c == pytest.approx(19.84 + 9.815924337976215)
    assert r.band == "above 29 C"
    assert "Art. 104" in r.regulation_ref


def test_table_rows_match_the_core_and_come_sorted_by_year_and_zone():
    out = tables.temperature_table(YEARS)
    assert [(r["year"], r["zone"]) for r in out] == [
        (2027, "Level 3500"), (2027, "Level 3800"), (2028, "Level 3500"), (2028, "Level 3800")]
    for row in out:
        source = next(y for y in YEARS if (y["year"], y["zone"]) == (row["year"], row["zone"]))
        core = _core(source)
        assert row["depth_m"] == source["thermal_params.depth_below_surface_m"]
        assert row["rock_temp_c"] == pytest.approx(core.rock_temp_c)
        assert row["inlet_temp_c"] == pytest.approx(core.inlet_temp_c)
        assert row["heat_rise_c"] == pytest.approx(core.heat_rise_c)
        assert row["air_temp_c"] == pytest.approx(core.air_temp_c)
        assert row["band"] == core.band
        assert row["regulation_ref"] == core.regulation_ref
    assert list(out[0]) == ["year", "zone", "depth_m", "rock_temp_c", "inlet_temp_c",
                            "heat_rise_c", "air_temp_c", "band", "regulation_ref", "warnings"]


def test_dataframe_in_dataframe_out():
    pd = pytest.importorskip("pandas")
    out = tables.temperature_table(pd.DataFrame(YEARS))
    assert isinstance(out, pd.DataFrame) and len(out) == 4


def test_zone_is_optional():
    rows = [{k: v for k, v in y.items() if k != "zone"} for y in YEARS if y["zone"] == "Level 3500"]
    out = tables.temperature_table(rows)
    assert [r["zone"] for r in out] == ["", ""]


def test_missing_rock_data_uses_the_defaults_with_a_warning():
    row = {k: v for k, v in YEARS[0].items()
           if k not in ("thermal_params.virgin_rock_temp_c",
                        "thermal_params.geothermal_gradient_c_per_100m")}
    out = tables.temperature_table([row])[0]
    assert out["rock_temp_c"] == pytest.approx(25.0 + 1.0 * 4)
    assert "default" in out["warnings"] and "measured" in out["warnings"]
    assert "default" not in tables.temperature_table([YEARS[0]])[0]["warnings"]


@pytest.mark.parametrize("cambio, mensaje", [
    ({"year": "01/15/2027"}, "year"),
    ({"q_supplied_m3min": 0}, "q_supplied_m3min"),
    ({"q_supplied_m3min": None}, "q_supplied_m3min"),
    ({"thermal_params.heat_from_equipment_kw": -5}, "heat_from_equipment_kw"),
    ({"porosity": 3}, "unknown column 'porosity'"),
])
def test_invalid_rows(cambio, mensaje):
    with pytest.raises(ValueError, match=mensaje):
        tables.temperature_table([{**YEARS[0], **cambio}])


def test_repeated_year_and_zone_is_an_error():
    with pytest.raises(ValueError, match="repeated"):
        tables.temperature_table([YEARS[0], YEARS[0]])


def test_first_temperature_years_by_zone():
    first = tables.first_temperature_years(tables.temperature_table(YEARS))
    assert first == {"Level 3500": {"from_24_c": 2027, "above_29_c": 2028},
                     "Level 3800": {"from_24_c": None, "above_29_c": None}}


def test_other_standard_changes_the_citation():
    chile = tables.temperature_table(YEARS, standard="chile")
    assert all("DS" in r["regulation_ref"] for r in chile)
    assert chile[2]["regulation_ref"] != tables.temperature_table(YEARS)[2]["regulation_ref"]


# --- CLI ------------------------------------------------------------------------------
def _csv(tmp_path, filas):
    import csv
    path = tmp_path / "anios.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    return str(path)


def test_cli_temperature_prints_the_projection_and_saves_table_and_chart(tmp_path, capsys):
    pytest.importorskip("matplotlib")
    salida, grafico = tmp_path / "t.csv", tmp_path / "t.png"
    code = cli.main(["temperature", _csv(tmp_path, YEARS), "--out", str(salida),
                     "--plot", str(grafico)])
    out = capsys.readouterr().out
    assert code == 0
    assert "PROJECTION (engineering criterion)" in out
    assert "lower bound" in out
    assert "FIRST YEAR ABOVE 29 C" in out and "Level 3500: 2028" in out
    assert "compliant" not in out.lower()
    assert salida.read_text(encoding="utf-8-sig").splitlines()[0].startswith("year,zone,depth_m,")
    assert grafico.stat().st_size > 0


def test_cli_temperature_error_exits_1(tmp_path, capsys):
    code = cli.main(["temperature", _csv(tmp_path, [{**YEARS[0], "q_supplied_m3min": -1}])])
    assert code == 1
    assert "q_supplied_m3min" in capsys.readouterr().err


# --- gráfico ----------------------------------------------------------------------------
@pytest.mark.parametrize("tema", ["report", "editorial"])
@pytest.mark.parametrize("lang", ["en", "es"])
def test_plot_temperature_by_year(tema, lang):
    pytest.importorskip("matplotlib")
    from ventpy import visualization as viz
    fig, ax = viz.plot_temperature_by_year(tables.temperature_table(YEARS),
                                           style=getattr(viz.VentPyStyle, tema)(), lang=lang)
    assert len(ax.get_lines()) >= 4            # air and rock for each of the two zones
    import matplotlib.pyplot as plt
    plt.close(fig)
