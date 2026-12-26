"""P6: pronóstico de gases a corto plazo con el monitoreo continuo (`gas_forecast`)."""
import datetime as dt
import math

import pytest

import ventpy
from ventpy import cli, tables

START = dt.datetime(2027, 3, 2, 8, 0)


def _readings(values, sensor="Level 3300", gas="CO", step_min=5, start=START, **extra):
    return [{"time": f"{start + dt.timedelta(minutes=step_min * i):%m/%d/%Y %H:%M}",
             "sensor": sensor, "gas": gas, "value": v, **extra}
            for i, v in enumerate(values)]


# Datos sintéticos: el CO de un sensor sube en línea recta, 0.5 ppm cada 5 minutos.
CO_LINE = _readings([10 + 0.5 * i for i in range(24)])


def test_core_is_exposed():
    r = ventpy.forecast_gas([10 + 2.0 * i for i in range(20)], 5, 0.95)
    assert isinstance(r, ventpy.GasForecast)
    assert r.forecast[0] == pytest.approx(50.0)
    assert r.trend == pytest.approx(2.0)


def test_table_forecasts_the_next_hour():
    out = tables.gas_forecast(CO_LINE)            # last reading 09:55, every 5 min
    assert len(out) == 12
    assert out[0]["time"] == "03/02/2027 10:00" and out[-1]["time"] == "03/02/2027 10:55"
    assert [r["step"] for r in out] == list(range(1, 13))
    assert out[0]["forecast"] == pytest.approx(22.0)   # 10 + 0.5 × 24
    assert out[0]["upper"] == pytest.approx(22.0)      # an exact line has no band
    assert out[0]["limit"] == 25.0 and out[0]["limit_kind"] == "TWA 8 h"
    assert out[0]["unit"] == "ppm" and out[0]["readings_used"] == 24
    assert "not an alarm" in out[0]["warnings"]
    assert "8-hour average" in out[0]["warnings"]
    assert list(out[0]) == ["sensor", "gas", "time", "step", "forecast", "lower", "upper",
                            "limit", "limit_kind", "unit", "alpha", "beta", "readings_used",
                            "regulation_ref", "warnings"]


def test_first_crossings_by_sensor_and_gas():
    out = tables.gas_forecast(CO_LINE)
    # 22 + 0.5 × (h − 1) >= 25 -> h = 7 -> 09:55 + 35 min
    assert tables.first_gas_crossings(out) == {
        "Level 3300": {"CO": {"forecast": "03/02/2027 10:30", "upper": "03/02/2027 10:30"}}}


def test_short_term_limit_is_used_when_there_is_one():
    no2 = _readings([1.0 + 0.05 * i for i in range(24)], gas="NO2")
    out = tables.gas_forecast(no2)
    assert out[0]["limit"] == 5.0 and out[0]["limit_kind"] == "STEL"
    assert "8-hour average" not in out[0]["warnings"]


def test_methane_in_percent_is_converted_to_the_unit_of_the_limit():
    ch4 = _readings([0.20 + 0.01 * i for i in range(24)], gas="CH4", unit="%")
    out = tables.gas_forecast(ch4)                 # Peru: ceiling 5000 ppm (0.5 %)
    assert out[0]["unit"] == "ppm" and out[0]["limit"] == 5000.0
    assert out[0]["forecast"] == pytest.approx(4400.0)
    assert tables.first_gas_crossings(out)["Level 3300"]["CH4"]["forecast"] == "03/02/2027 10:30"


def test_several_series_come_sorted_and_dataframe_in_dataframe_out():
    pd = pytest.importorskip("pandas")
    rows = _readings([10 + 0.5 * i for i in range(24)], sensor="Level 3600") + CO_LINE
    out = tables.gas_forecast(pd.DataFrame(rows), horizon_min=30)
    assert isinstance(out, pd.DataFrame) and len(out) == 12
    assert list(out["sensor"].unique()) == ["Level 3300", "Level 3600"]


def test_datetime_objects_are_accepted():
    rows = [{**r, "time": START + dt.timedelta(minutes=5 * i)} for i, r in enumerate(CO_LINE)]
    assert tables.gas_forecast(rows)[0]["time"] == "03/02/2027 10:00"


def test_gap_keeps_only_the_readings_after_it():
    rows = (_readings([5.0] * 10)
            + _readings([10 + 0.5 * i for i in range(20)],
                        start=START + dt.timedelta(minutes=80)))
    out = tables.gas_forecast(rows)
    assert out[0]["readings_used"] == 20
    assert "gap" in out[0]["warnings"]


@pytest.mark.parametrize("cambio, mensaje", [
    ({"time": "2027-03-02 08:00"}, "MM/DD/YYYY HH:MM"),
    ({"time": "13/02/2027 08:00"}, "DD/MM/YYYY"),
    ({"gas": "O2"}, "O2"),
    ({"gas": "Radon"}, "gas"),
    ({"value": -1}, "value"),
    ({"unit": "mg/m3"}, "unit"),
    ({"humidity": 80}, "unknown column 'humidity'"),
])
def test_invalid_readings(cambio, mensaje):
    rows = [dict(r) for r in CO_LINE]
    rows[3].update(cambio)
    with pytest.raises(ValueError, match=mensaje):
        tables.gas_forecast(rows)


def test_unknown_column_lists_only_the_valid_columns():
    rows = [dict(r, depth=3) for r in CO_LINE]
    with pytest.raises(ValueError) as error:
        tables.gas_forecast(rows)
    assert str(error.value) == ("unknown column 'depth' in the readings table "
                                "(valid: gas, sensor, time, unit, value)")


def test_repeated_time_is_an_error():
    rows = CO_LINE + [CO_LINE[-1]]
    with pytest.raises(ValueError, match="repeated"):
        tables.gas_forecast(rows)


def test_too_few_readings_or_too_long_horizon():
    with pytest.raises(ValueError, match="12 readings"):
        tables.gas_forecast(CO_LINE[:11])
    with pytest.raises(ValueError, match="horizon"):
        tables.gas_forecast(CO_LINE, horizon_min=180)


# --- CLI --------------------------------------------------------------------------------
def _csv(tmp_path, filas):
    import csv
    path = tmp_path / "lecturas.csv"
    columnas = list(dict.fromkeys(k for f in filas for k in f))
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, columnas)
        w.writeheader()
        w.writerows(filas)
    return str(path)


def test_cli_gas_forecast_prints_the_projection_and_saves_table_and_chart(tmp_path, capsys):
    pytest.importorskip("matplotlib")
    salida, grafico = tmp_path / "f.csv", tmp_path / "f.png"
    code = cli.main(["gas-forecast", _csv(tmp_path, CO_LINE), "--horizon", "60",
                     "--out", str(salida), "--plot", str(grafico)])
    out = capsys.readouterr().out
    assert code == 0
    assert "SHORT-TERM FORECAST (engineering criterion)" in out
    assert "not an alarm system" in out
    assert "FIRST CROSSING" in out and "Level 3300 CO: 03/02/2027 10:30" in out
    assert salida.read_text(encoding="utf-8-sig").splitlines()[0].startswith("sensor,gas,time,")
    assert grafico.stat().st_size > 0


def test_cli_gas_forecast_error_exits_1(tmp_path, capsys):
    code = cli.main(["gas-forecast", _csv(tmp_path, CO_LINE[:5])])
    assert code == 1
    assert "12 readings" in capsys.readouterr().err


# --- gráfico ----------------------------------------------------------------------------
@pytest.mark.parametrize("tema", ["report", "editorial"])
@pytest.mark.parametrize("lang", ["en", "es"])
def test_plot_gas_forecast(tema, lang):
    pytest.importorskip("matplotlib")
    from ventpy import visualization as viz
    no2 = _readings([1.0 + 0.05 * i + 0.2 * math.sin(i) for i in range(24)], gas="NO2")
    readings = CO_LINE + no2
    fig, ax = viz.plot_gas_forecast(readings, tables.gas_forecast(readings),
                                    style=getattr(viz.VentPyStyle, tema)(), lang=lang)
    assert len(ax.get_lines()) >= 5           # readings + forecast of 2 series, and the limit
    assert len(ax.collections) >= 2           # one band per series
    import matplotlib.pyplot as plt
    plt.close(fig)
