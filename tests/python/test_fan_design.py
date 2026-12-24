"""Diseño del ventilador por semejanza (0.5.0): núcleo, tablas, gráfico y CLI."""

import pytest

import ventpy
from ventpy import tables

Q = [600.0, 1200.0, 1800.0, 2400.0, 3000.0]
P = [2000.0, 1800.0, 1400.0, 800.0, 200.0]
E = [0.55, 0.72, 0.80, 0.70, 0.40]


def _filas(fan_id="A-30", escala=1.0, menos_eta=0.0):
    return [{"fan_id": fan_id, "q_m3min": q, "pressure_pa": p * escala,
             "efficiency": e - menos_eta} for q, p, e in zip(Q, P, E)]


def _familia():
    return tables.fan_family_from_table(
        _filas("A-25", 0.8, 0.05) + _filas("A-30"), diameter_m=1.0, speed_rpm=1000.0)


def test_familia_desde_tabla_agrupa_por_fan_id_en_orden():
    familia = _familia()
    assert [c.fan_id for c in familia] == ["A-25", "A-30"]
    assert familia[1].diameter_m == 1.0 and familia[1].speed_rpm == 1000.0
    assert [p.efficiency for p in familia[1].points] == E


def test_familia_sin_columna_fan_id_es_un_error_claro():
    filas = [{"q_m3min": q, "pressure_pa": p} for q, p in zip(Q, P)]
    with pytest.raises(ValueError, match="fan_id"):
        tables.fan_family_from_table(filas, diameter_m=1.0, speed_rpm=1000.0)


def test_curva_desde_tabla_acepta_eficiencia_y_tamano():
    filas = [{k: v for k, v in f.items() if k != "fan_id"} for f in _filas()]
    curva = tables.fan_curve_from_table(filas, fan_id="A-30", diameter_m=1.0, speed_rpm=1000.0)
    assert curva.diameter_m == 1.0
    assert curva.points[2].efficiency == 0.80


def test_eficiencia_en_por_ciento_es_un_error_claro():
    filas = _filas()
    filas[2]["efficiency"] = 80.0
    with pytest.raises(ValueError, match="fraction"):
        tables.fan_family_from_table(filas, diameter_m=1.0, speed_rpm=1000.0)


def test_diseno_libre_desde_python():
    params = ventpy.FanDesignParams()
    params.motors_kw = [160.0, 200.0, 250.0]
    r = ventpy.FanCalculator.design(_familia(), 3600.0, 2800.0, params)
    assert r.fan_id == "A-30" and r.design_index == 1
    assert r.diameter_m == pytest.approx(2 ** 0.25)
    assert r.speed_rpm == pytest.approx(1000 * 2 ** 0.25)
    assert r.shaft_power_kw == pytest.approx(210.0)
    assert r.motor_kw == 250.0
    assert len(r.curves) == 2
    assert ventpy.FanCalculator.pressure_at(r.curves[1], 3600.0, 1.2) == pytest.approx(2800.0)


def test_escalar_curva_desde_python():
    base = _familia()[1]
    s = ventpy.FanCalculator.scale_curve(base, 1.2, 1200.0)
    assert s.points[0].q_m3min == pytest.approx(600.0 * 1.2 ** 4)
    assert s.points[0].efficiency == base.points[0].efficiency


# --- Gráfico ------------------------------------------------------------------------

def _diseno(**kw):
    params = ventpy.FanDesignParams()
    params.motors_kw = [160.0, 200.0, 250.0]
    for k, v in kw.items():
        setattr(params, k, v)
    return ventpy.FanCalculator.design(_familia(), 3600.0, 2800.0, params)


@pytest.fixture
def viz():
    pytest.importorskip("matplotlib")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from ventpy import visualization
    yield visualization
    plt.close("all")


@pytest.mark.parametrize("tema", ["report", "editorial"])
@pytest.mark.parametrize("lang", ["en", "es"])
def test_grafico_del_diseno_muestra_la_familia_y_el_punto(viz, tema, lang):
    from test_viz_themes import _sin_cortes_ni_superposiciones, _textos
    r = _diseno(air_density_kg_m3=0.9)
    fig, _ = viz.plot_fan_design(r, style=getattr(viz.VentPyStyle, tema)(), lang=lang)
    _sin_cortes_ni_superposiciones(fig)
    textos = " ".join(t.get_text() for t in _textos(fig))
    assert "A-25" in textos and "A-30" in textos
    assert ("Diseño" if lang == "es" else "design") in textos
    assert "rpm" in textos and "kW" in textos


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_grafico_del_diseno_con_colores_propios(viz, tema):
    from matplotlib.colors import to_rgba
    propio = dict(primary="#5B2A86", accent="#E0A100", background="#FAF7FF")
    fig, _ = viz.plot_fan_design(_diseno(), style=getattr(viz.VentPyStyle, tema)(**propio))
    assert fig.get_facecolor() == to_rgba("#FAF7FF")
    lineas = {to_rgba(l.get_color()) for ax in fig.axes for l in ax.get_lines()}
    assert to_rgba("#5B2A86") in lineas


def test_grafico_del_diseno_en_un_eje_propio(viz):
    import matplotlib.pyplot as plt
    _, ax = plt.subplots()
    fig, eje = viz.plot_fan_design(_diseno(), ax=ax)
    assert eje is ax and len(ax.get_lines()) >= 3   # dos curvas, el sistema y el punto


def test_grafico_del_diseno_avisa_sin_motor(viz):
    from test_viz_themes import _textos
    r = _diseno(motors_kw=[75.0])
    assert r.motor_kw == 0.0
    fig, _ = viz.plot_fan_design(r, lang="es")
    assert any("Sin motor" in t.get_text() for t in _textos(fig))


def test_la_cita_del_diseno_va_traducida_al_espanol():
    from ventpy.visualization._i18n import cite_text
    es = cite_text(_diseno().biblio_ref, "es")
    assert es == ("McPherson (2009), cap. 10 'Fans': sec. 10.4 (leyes de los ventiladores, "
                  "semejanza), ec. 10.28 (densidad)")
