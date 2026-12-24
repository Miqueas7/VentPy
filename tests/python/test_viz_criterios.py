"""Pruebas de los gráficos de criterios (voladura, polvo, térmico, fugas, gases) en el marco común."""

import importlib.util
import os

import pytest

pytestmark = pytest.mark.skipif(
    importlib.util.find_spec("matplotlib") is None, reason="matplotlib no instalado"
)

if importlib.util.find_spec("matplotlib") is not None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import to_rgba

import ventpy
from test_viz_themes import ESTILOS, _DEJAVU, _colores, _sin_cortes_ni_superposiciones, _textos

PERU = ventpy.RegulatoryStandard.DS024_Peru


@pytest.fixture(autouse=True)
def _cerrar_figuras():
    yield
    plt.close("all")


@pytest.fixture
def viz():
    from ventpy import visualization

    return visualization


# --- Casos sintéticos (los del ejemplo 6) -------------------------------------------


def _voladura(minutos=30.0):
    bp = ventpy.BlastingParams()
    bp.explosive_kg, bp.dilution_time_min = 100.0, minutos
    return bp


def _polvo():
    dp = ventpy.DustParams()
    dp.dust_generation_rate_mg_s, dp.silica_content_percent = 50.0, 5.0
    return dp


def _termico():
    tp = ventpy.ThermalParams()
    tp.virgin_rock_temp_c, tp.depth_below_surface_m, tp.heat_from_equipment_kw = 35.0, 800.0, 200.0
    return tp


def _atm(seco=20.0):
    atm = ventpy.AtmosphericParams()
    atm.altitude_masl, atm.dry_bulb_temp_c = 3000.0, seco
    return atm


def _frente():
    vi = ventpy.VentilationInput()
    vi.zone_type = ventpy.ZoneType.DevelopmentFace
    vi.num_workers, vi.altitude_masl, vi.face_area_m2 = 15, 4200.0, 12.0
    flota = ventpy.DieselFleet()
    flota.add_equipment("Scoop LHD", 150.0, 0.85, 0.70)
    vi.diesel_fleet = flota
    return vi


def _cfg():
    return ventpy.RegulatoryConfig.peru()


PIEZAS = {
    "voladura": lambda viz, **kw: viz.plot_blasting_flow_vs_time(_voladura(), _cfg(), **kw),
    "polvo": lambda viz, **kw: viz.plot_dust_flow(_polvo(), _cfg(), **kw),
    "termico": lambda viz, **kw: viz.plot_thermal_flow_vs_temperature(
        _termico(), _atm(), _cfg(), **kw),
    "termico_frio": lambda viz, **kw: viz.plot_thermal_flow_vs_temperature(
        _termico(), _atm(12.0), _cfg(), **kw),
    "fugas": lambda viz, **kw: viz.plot_leakage(_frente(), _cfg(), **kw),
    "gases": lambda viz, **kw: viz.plot_gas_limits(**kw),
}


def _linea(ax, etiqueta):
    return next(l for l in ax.get_lines() if l.get_label() == etiqueta)


def _todo(fig):
    return " ".join(t.get_text().replace("\n", " ") for t in _textos(fig)).replace("\u2009", "")


# --- Los dos temas, los dos idiomas, 16 cm -------------------------------------------


@pytest.mark.parametrize("lang", ["en", "es"])
@pytest.mark.parametrize("estilo", sorted(ESTILOS))
@pytest.mark.parametrize("pieza", sorted(PIEZAS))
def test_sin_textos_superpuestos_ni_cortados(viz, pieza, estilo, lang):
    fig, _ = PIEZAS[pieza](viz, style=ESTILOS[estilo](viz), lang=lang)
    _sin_cortes_ni_superposiciones(fig)
    viz.savefig(os.devnull, fig=fig, width_cm=16, dpi=50, format="png")
    _sin_cortes_ni_superposiciones(fig)


@pytest.mark.parametrize("tema", ["report", "editorial"])
@pytest.mark.parametrize("pieza", sorted(PIEZAS))
def test_los_colores_propios_llegan_al_grafico(viz, tema, pieza):
    propio = dict(primary="#5B2A86", accent="#E0A100", background="#FAF7FF")
    fig, _ = PIEZAS[pieza](viz, style=getattr(viz.VentPyStyle, tema)(**propio))
    assert fig.get_facecolor() == to_rgba("#FAF7FF")
    usados = _colores(fig) | {to_rgba(l.get_color()) for ax in fig.axes for l in ax.get_lines()}
    usados |= {tuple(c) for ax in fig.axes for col in ax.collections for c in col.get_facecolor()}
    usados |= {to_rgba(t.get_color()) for t in _textos(fig)}
    assert to_rgba("#5B2A86") in usados
    if pieza != "termico":      # sin punto alcanzable no hay nada que destacar
        assert to_rgba("#E0A100") in usados
    base = getattr(viz.VentPyStyle, tema)()
    assert to_rgba(base.accent) not in usados
    if base.primary != base.text:
        assert to_rgba(base.primary) not in usados


@pytest.mark.parametrize("tema", ["report", "editorial"])
@pytest.mark.parametrize("pieza", sorted(PIEZAS))
def test_marco_completo(viz, tema, pieza):
    fig, _ = PIEZAS[pieza](viz, style=getattr(viz.VentPyStyle, tema)(), lang="es")
    assert hasattr(fig, "_ventpy_frame") and fig.get_suptitle()
    textos = [t.get_text() for t in _textos(fig)]
    assert "VentPy" in textos
    cita = fig._ventpy_cita[0]
    assert cita and "[" not in cita
    assert any(s in cita for s in ("DS 024-2016-EM", "NOM-023"))   # la norma no se traduce
    fig, _ = PIEZAS[pieza](viz, style=getattr(viz.VentPyStyle, tema)(), title="Nivel 4200")
    assert fig.get_suptitle().startswith("Nivel 4200")


@pytest.mark.parametrize("tema", ["report", "editorial"])
@pytest.mark.parametrize("pieza", sorted(PIEZAS))
def test_ingles_por_defecto_y_cifras_en_sans(viz, tema, pieza):
    from test_english_only import spanish_hits
    estilo = getattr(viz.VentPyStyle, tema)(**_DEJAVU)
    fig, _ = PIEZAS[pieza](viz, style=estilo)
    textos = _textos(fig)
    assert spanish_hits(_todo(fig).replace("O₂", "")) == []
    for t in textos:
        if any(c.isdecimal() for c in t.get_text()):
            assert t.get_fontname() == "DejaVu Sans", t.get_text()
    es, _ = PIEZAS[pieza](viz, style=estilo, lang="es")
    assert len(_textos(es)) == len(textos)


# --- La cifra clave de cada gráfico ---------------------------------------------------


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_voladura_caudal_al_tiempo_dado_y_gas_que_gobierna(viz, tema):
    estilo = getattr(viz.VentPyStyle, tema)()
    r = ventpy.calculate_blasting_flow(_voladura(), _cfg())
    fig, ax = viz.plot_blasting_flow_vs_time(_voladura(), _cfg(), style=estilo, lang="es")
    textos = _todo(fig)
    assert f"{r.q_blasting:.0f}" in textos and "30 min" in textos
    assert r.q_for_nox_dilution > r.q_for_co_dilution and "Dilución de NOx" in textos
    assert "100 kg de explosivo" in textos.lower()
    assert "Gobierna: Dilución de NOx" in textos
    punto = next(c for c in ax.collections if c.get_label() == "A los 30 min")
    assert punto.get_offsets().tolist() == [[30.0, r.q_blasting]]
    # el gas que gobierna va en el acento
    assert to_rgba(_linea(ax, "Dilución de NOx").get_color()) == to_rgba(estilo.accent)
    assert to_rgba(_linea(ax, "Dilución de CO").get_color()) != to_rgba(estilo.accent)
    fig, _ = viz.plot_blasting_flow_vs_time(_voladura(45.0), _cfg(), style=estilo, lang="es")
    _sin_cortes_ni_superposiciones(fig)
    if tema == "report":
        assert "En el plazo" in textos and "Fuera de plazo" in _todo(fig)


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_polvo_caudal_de_la_norma_y_de_las_otras(viz, tema):
    estilo = getattr(viz.VentPyStyle, tema)()
    fig, (ax_ef, ax_si) = viz.plot_dust_flow(_polvo(), _cfg(), style=estilo, lang="es")
    textos = _todo(fig)
    assert f"{ventpy.calculate_dust_flow(_polvo(), _cfg()).q_dust:.0f} m³/min" in textos
    assert "Según la supresión" in textos and "Según el contenido de sílice" in textos
    assert len(ax_si.get_lines()) == 4 and len(ax_ef.get_lines()) == 1
    assert ax_ef.get_lines()[0].get_color() == estilo.standard_colors[PERU]
    if tema == "report":
        for s in viz.ALL_STANDARDS:
            q = ventpy.calculate_dust_flow(_polvo(), ventpy.RegulatoryConfig.for_standard(s)).q_dust
            assert f"{q:.0f} m³/min" in textos


def test_polvo_cita_corta_y_el_grafico_conserva_su_alto(viz):
    fig, (ax_ef, _) = viz.plot_dust_flow(_polvo(), _cfg())
    cita = fig._ventpy_cita[0]
    assert "(" not in cita and all(s in cita for s in ("Peru:", "Chile:", "Colombia:", "Mexico:"))
    assert all(s in cita for s in ("DS 024-2016-EM, Anexo 15", "DS 594, Art. 66",
                                   "Decreto 1886 de 2015, Art. 74", "NOM-010-STPS-2014"))
    viz.savefig(os.devnull, fig=fig, width_cm=16, dpi=50, format="png")
    assert fig._ventpy_cita[1].get_text().count("\n") <= 3
    assert ax_ef.get_position().height > 0.25         # el pie no aplasta el gráfico


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_termico_dice_si_el_punto_dado_es_alcanzable(viz, tema, monkeypatch):
    import types
    real = viz.criterios.calculate_thermal_flow

    def simulado(params, atm, config):   # el binario de las pruebas puede avisar en español
        r = real(params, atm, config)
        return types.SimpleNamespace(
            inlet_temp_c=r.inlet_temp_c, q_thermal=r.q_thermal, regulation_ref=r.regulation_ref,
            target_temp_c=r.target_temp_c, total_heat_load_kw=r.total_heat_load_kw,
            warnings=[w.replace("INFACTIBLE", "INFEASIBLE") for w in r.warnings])

    monkeypatch.setattr(viz.criterios, "calculate_thermal_flow", simulado)
    estilo = getattr(viz.VentPyStyle, tema)()
    frio = ventpy.calculate_thermal_flow(_termico(), _atm(12.0), _cfg())
    fig, ax = viz.plot_thermal_flow_vs_temperature(_termico(), _atm(12.0), _cfg(), style=estilo,
                                                   lang="es")
    textos = _todo(fig)
    assert frio.q_thermal > 0 and f"{frio.q_thermal:.0f}" in textos
    assert f"{frio.inlet_temp_c:.1f} °C" in textos and "No alcanzable por ventilación" in textos
    assert 0.0 not in list(ax.get_lines()[0].get_ydata())
    # a 20 °C en superficie el aire llega a 27.8 °C: el objetivo ya no se alcanza
    fig, ax = viz.plot_thermal_flow_vs_temperature(_termico(), _atm(), _cfg(), style=estilo,
                                                   lang="es")
    if tema == "report":
        assert "No alcanzable" in [t.get_text() for t in _textos(fig)]
        assert "28 °C" in _todo(fig)                  # la temperatura objetivo
    _sin_cortes_ni_superposiciones(fig)


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_fugas_caudal_en_el_ventilador_con_el_factor_dado(viz, tema):
    estilo = getattr(viz.VentPyStyle, tema)()
    r = ventpy.VentilationGovernor(_cfg()).calculate_total_demand(_frente())
    assert round(r.q_at_fan_m3min) == 412
    fig, ax = viz.plot_leakage(_frente(), _cfg(), style=estilo, lang="es")
    textos = _todo(fig)
    assert "412" in textos and "15 %" in textos and f"{r.q_governing_m3min:.0f}" in textos
    assert "54 m³/min" in textos                      # las fugas, en caudal
    punto = next(c for c in ax.collections if c.get_label() == "Punto de diseño")
    assert punto.get_offsets().tolist() == [[15.0, r.q_at_fan_m3min]]
    vi = _frente()
    vi.leakage_factor = 0.30
    fig, _ = viz.plot_leakage(vi, _cfg(), style=estilo, lang="es")
    assert "30 %" in _todo(fig) and vi.leakage_factor == 0.30
    _sin_cortes_ni_superposiciones(fig)


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_gases_tabla_con_el_limite_mas_estricto_destacado(viz, tema):
    estilo = getattr(viz.VentPyStyle, tema)()
    fig, axes = viz.plot_gas_limits(style=estilo, lang="es")
    assert len(axes) == 2
    ppm = {t.get_text().replace("\u2009", ""): t for t in axes[0].texts}
    assert {"25", "44", "5000", "4375", "0.2", "s/v", "CO₂", "Perú", "México"} <= set(ppm)
    barras = {p.get_label(): p for p in axes[0].patches if ":" in p.get_label()}
    assert "Perú:CO" in barras and "Chile:CH4" not in barras
    acento = to_rgba(estilo.accent)
    assert barras["Colombia:NO2"].get_facecolor() == acento       # 0.2 ppm, el más estricto
    assert barras["Perú:NO2"].get_facecolor() != acento
    assert barras["Chile:CO"].get_facecolor() != acento == barras["Perú:CO"].get_facecolor()
    assert barras["Chile:CO"].get_width() > barras["Perú:CO"].get_width()
    o2 = [p for p in axes[1].patches if ":" in p.get_label()]
    assert len(o2) == 4 and acento not in {p.get_facecolor() for p in o2}   # las cuatro piden 19.5
    assert "Límite más estricto" in _todo(fig) and "mínimo" in _todo(fig)


def test_gases_convierte_al_pasar_de_unidad_y_acepta_subconjuntos(viz):
    # el techo de CH4 es 5000 ppm en Perú y 0.75 % en volumen en Chile: una sola unidad por fila
    fig, axes = viz.plot_gas_limits(limit="ceiling", gases=[ventpy.GasType.CH4],
                                    standards=(PERU, ventpy.RegulatoryStandard.DS132_Chile))
    assert len(axes) == 1
    textos = [t.get_text().replace("\u2009", "") for t in axes[0].texts]
    assert "5000" in textos and "7500" in textos
    _sin_cortes_ni_superposiciones(fig)
    fig, axes = viz.plot_gas_limits(standards=(PERU,), style=viz.VentPyStyle.editorial())
    _sin_cortes_ni_superposiciones(fig)
    with pytest.raises(ValueError):
        viz.plot_gas_limits(limit="xx")


# --- Sin datos y con ax= --------------------------------------------------------------


@pytest.mark.filterwarnings("ignore:.*skipped:UserWarning")
@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_sin_datos_conserva_el_marco(viz, tema):
    estilo = getattr(viz.VentPyStyle, tema)()
    bp = _voladura()
    bp.explosive_kg = 0.0
    with pytest.warns(UserWarning, match="No data"):
        fig, ax = viz.plot_blasting_flow_vs_time(bp, _cfg(), times_min=[10.0, 20.0], style=estilo)
    assert "No data" in [t.get_text() for t in ax.texts] and "VentPy" in _todo(fig)
    with pytest.warns(UserWarning, match="No data"):
        fig, ax = viz.plot_leakage(_frente(), _cfg(), leakage_factors=[-0.5, 5.0], style=estilo)
    assert "No data" in [t.get_text() for t in ax.texts]
    tp = _termico()
    tp.depth_below_surface_m = -1.0
    with pytest.warns(UserWarning, match="No data"):
        fig, ax = viz.plot_thermal_flow_vs_temperature(tp, _atm(), _cfg(), temps_c=[15.0, 20.0],
                                                       style=estilo)
    assert "No data" in [t.get_text() for t in ax.texts]


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_con_ax_no_hay_marco(viz, tema):
    estilo = getattr(viz.VentPyStyle, tema)(accent="#E0A100")
    fig, (a1, a2, a3) = plt.subplots(1, 3, figsize=(15, 5))
    f1, r1 = viz.plot_blasting_flow_vs_time(_voladura(), _cfg(), style=estilo, ax=a1)
    f2, r2 = viz.plot_thermal_flow_vs_temperature(_termico(), _atm(), _cfg(), style=estilo, ax=a2)
    f3, r3 = viz.plot_leakage(_frente(), _cfg(), style=estilo, ax=a3)
    assert f1 is f2 is f3 is fig and (r1, r2, r3) == (a1, a2, a3)
    assert fig.axes == [a1, a2, a3] and not hasattr(fig, "_ventpy_frame")
    assert a1.get_title() == "Blasting airflow versus dilution time"
    assert a3.get_title() == "Airflow at the fan versus leakage"
    assert all(a.get_legend() is not None for a in (a1, a2, a3))
    assert to_rgba(a1.get_lines()[0].get_color()) == to_rgba("#E0A100")
    assert a1.title.get_color() == estilo.text


def test_savefig_conserva_lo_que_agrega_el_usuario(viz, tmp_path):
    fig, ax = viz.plot_leakage(_frente(), _cfg())
    mia = ax.axhline(300.0, color="#FF00FF", label="mine")
    viz.savefig(str(tmp_path / "f.png"), fig=fig, width_cm=16, dpi=60)
    assert mia in ax.get_lines()
    assert sum(l.get_label() == "Q at the fan" for l in ax.get_lines()) == 1
