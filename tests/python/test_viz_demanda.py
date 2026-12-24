"""Pruebas del marco común en los gráficos de demanda: distribución, altitud, personal,
diésel y sensibilidad, en los dos temas."""

import importlib.util
import os
import warnings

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
from test_viz_themes import (ESTILOS, _colores, _demanda, _sin_cortes_ni_superposiciones,
                             _textos)


@pytest.fixture(autouse=True)
def _cerrar_figuras():
    yield
    plt.close("all")


@pytest.fixture
def viz():
    from ventpy import visualization

    return visualization


# --- Casos sintéticos ---------------------------------------------------------------

_BASE = {"Workers": 15.0, "Power [HP]": 150.0, "Altitude [m a.s.l.]": 4200.0}


def _frente(p):
    vi = ventpy.VentilationInput()
    vi.zone_type = ventpy.ZoneType.DevelopmentFace
    vi.num_workers = int(round(p["Workers"]))
    vi.altitude_masl, vi.face_area_m2 = p["Altitude [m a.s.l.]"], 12.0
    flota = ventpy.DieselFleet()
    flota.add_equipment("Scoop LHD", p["Power [HP]"], 0.85, 0.70)
    vi.diesel_fleet = flota
    return vi


def _sensibilidad(viz, **kw):
    return viz.plot_demand_sensitivity(_frente, _BASE, ventpy.RegulatoryConfig.peru(), **kw)


PIEZAS = {
    "distribucion": lambda viz, **kw: viz.plot_flow_breakdown(_demanda(), **kw),
    "altitud": lambda viz, **kw: viz.plot_altitude_corrections(num_points=21, **kw),
    "personal": lambda viz, **kw: viz.plot_personnel_flow_vs_altitude(num_points=41, **kw),
    "diesel": lambda viz, **kw: viz.plot_diesel_flow(num_points=5, **kw),
    "diesel_altitud": lambda viz, **kw: viz.plot_diesel_flow(num_points=5,
                                                             altitude_masl=4200.0, **kw),
    "sensibilidad": _sensibilidad,
}
CON_AX = ("distribucion", "personal", "diesel", "diesel_altitud", "sensibilidad")


def _todos(fig):
    return [t.get_text().replace("\n", " ") for t in _textos(fig)]


def _usados(fig):
    usados = _colores(fig) | {to_rgba(l.get_color()) for ax in fig.axes for l in ax.get_lines()}
    return usados | {to_rgba(t.get_color()) for t in _textos(fig)}


# --- Los dos temas, los dos idiomas, 16 cm y la fuente de respaldo -------------------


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
def test_marco_completo(viz, tema, pieza):
    estilo = getattr(viz.VentPyStyle, tema)()
    fig, _ = PIEZAS[pieza](viz, style=estilo, lang="es")
    assert hasattr(fig, "_ventpy_frame")
    textos = _todos(fig)
    assert "VentPy" in textos
    assert textos.count(fig.get_suptitle()) == 1                     # un solo título
    assert len(fig._ventpy_frame._header["subtitle"]) > 20
    if pieza != "altitud":       # las normas van al pie, sin traducir
        assert "DS 024" in fig._ventpy_cita[0] and "[" not in fig._ventpy_cita[0]
    fig, _ = PIEZAS[pieza](viz, style=estilo, title="Nivel 4200")
    assert fig.get_suptitle() == "Nivel 4200"


@pytest.mark.parametrize("tema", ["report", "editorial"])
@pytest.mark.parametrize("pieza", sorted(PIEZAS))
def test_los_colores_propios_llegan_al_grafico(viz, tema, pieza):
    propio = dict(primary="#5B2A86", accent="#E0A100", background="#FAF7FF")
    fig, _ = PIEZAS[pieza](viz, style=getattr(viz.VentPyStyle, tema)(**propio))
    assert fig.get_facecolor() == to_rgba("#FAF7FF")
    usados = _usados(fig)
    assert to_rgba("#5B2A86") in usados
    if pieza not in ("personal", "diesel", "diesel_altitud"):   # las normas van en la serie
        assert to_rgba("#E0A100") in usados
    base = getattr(viz.VentPyStyle, tema)()
    assert to_rgba(base.accent) not in usados
    if base.primary != base.text:
        assert to_rgba(base.primary) not in usados


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_la_serie_propia_colorea_las_normas(viz, tema):
    serie = ("#111111", "#AA2222", "#22AA22", "#2222AA")
    estilo = getattr(viz.VentPyStyle, tema)(series=serie)
    for pieza in ("personal", "diesel"):
        fig, ax = PIEZAS[pieza](viz, style=estilo)
        assert [to_rgba(l.get_color()) for l in ax.get_lines()] == [to_rgba(c) for c in serie]


@pytest.mark.parametrize("tema", ["report", "editorial"])
@pytest.mark.parametrize("pieza", sorted(PIEZAS))
def test_ingles_por_defecto_y_cifras_en_sans(viz, tema, pieza):
    from test_english_only import spanish_hits
    dejavu = dict(font_family=("DejaVu Sans",), serif_family=("DejaVu Serif",))
    estilo = getattr(viz.VentPyStyle, tema)(**dejavu)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        fig, _ = PIEZAS[pieza](viz, style=estilo)
        fig.canvas.draw()
    textos = _textos(fig)
    cita = getattr(fig, "_ventpy_cita", (None, None))[1]     # las normas no se traducen
    assert spanish_hits(" ".join(t.get_text() for t in textos if t is not cita)
                        .replace("O₂", "")) == []
    for t in textos:
        if any(c.isdecimal() for c in t.get_text()):
            assert t.get_fontname() == "DejaVu Sans", t.get_text()
    es, _ = PIEZAS[pieza](viz, style=estilo, lang="es")
    es.canvas.draw()
    assert len(_textos(es)) == len(textos)


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_con_ax_no_hay_marco(viz, tema):
    estilo = getattr(viz.VentPyStyle, tema)(primary="#5B2A86", accent="#E0A100")
    titulos = dict(distribucion="Ventilation demand breakdown",
                   personal="Airflow per person versus altitude",
                   diesel="Diesel airflow versus power",
                   diesel_altitud="Diesel airflow versus power",
                   sensibilidad="Total airflow sensitivity")
    for pieza in CON_AX:
        fig, ax = plt.subplots(figsize=(7, 5))
        f, a = PIEZAS[pieza](viz, style=estilo, ax=ax)
        assert f is fig and a is ax and fig.axes == [ax], pieza
        assert not hasattr(fig, "_ventpy_frame")
        assert ax.get_title() == titulos[pieza]
        assert ax.title.get_color() == estilo.text
    # la sensibilidad en un eje ajeno también deja los colores chillones
    usados = {p.get_facecolor() for p in ax.patches}
    assert usados == {to_rgba("#5B2A86"), to_rgba("#E0A100")}


def test_savefig_16_cm_conserva_lo_del_usuario(viz):
    fig, ax = PIEZAS["personal"](viz)
    mia = ax.axhline(2.0, color="#FF00FF", label="mine")
    viz.savefig(os.devnull, fig=fig, width_cm=16, dpi=60, format="png")
    assert mia in ax.get_lines() and len(ax.get_lines()) == 5


# --- Lo propio de cada gráfico -------------------------------------------------------


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_distribucion_cifra_central_y_termino_mayor(viz, tema):
    estilo = getattr(viz.VentPyStyle, tema)()
    r = _demanda()
    fig, ax = viz.plot_flow_breakdown(r, style=estilo, lang="es")
    textos = _todos(fig)
    assert f"{r.q_governing_m3min:.1f}" in textos                 # el centro del anillo
    parte = 100 * r.q_diesel_m3min / r.q_governing_m3min
    assert any(f"{parte:.1f} %" in s for s in textos)
    assert {"Diésel", "Q_Eq", "Personal", "Q_Per"} <= set(textos)
    porciones = [p for p in ax.patches if p.get_label() in ("Personal (Q_Per)", "Diésel (Q_Eq)")]
    assert len(porciones) == 2
    angulos = {p.get_label(): p.theta2 - p.theta1 for p in porciones}
    assert angulos["Diésel (Q_Eq)"] == pytest.approx(3.6 * parte)
    # el término mayor lleva el acento; el otro, un tono distinto
    colores = {p.get_label(): p.get_facecolor() for p in porciones}
    assert colores["Diésel (Q_Eq)"] == to_rgba(estilo.accent) != colores["Personal (Q_Per)"]


@pytest.mark.parametrize("tema", ["report", "editorial"])
@pytest.mark.parametrize("figsize", [(8, 8), (10, 6), (6, 6)])
def test_distribucion_con_otros_datos_y_tamanos(viz, tema, figsize):
    estilo = getattr(viz.VentPyStyle, tema)()
    solo = _demanda(trabajadores=1, hp=0)                 # gobierna un solo término
    varios = {"q_personnel_m3min": 45.0, "q_diesel_m3min": 267.0, "q_blasting_m3min": 50.0,
              "q_dust_m3min": 30.0, "q_thermal_m3min": 12.0, "q_timber_m3min": 8.0,
              "q_temperature_m3min": 5.0, "q_governing_m3min": 300.0,
              "q_leakage_m3min": 50.0, "q_total_m3min": 350.0}
    simple = {"q_personnel_m3min": 60.0, "q_governing_m3min": 60.0, "q_total_m3min": 69.0}
    for resultado in (_demanda(), solo, varios, simple):
        fig, ax = viz.plot_flow_breakdown(resultado, style=estilo, figsize=figsize, lang="es")
        _sin_cortes_ni_superposiciones(fig)
        viz.savefig(os.devnull, fig=fig, width_cm=16, dpi=50, format="png")
        _sin_cortes_ni_superposiciones(fig)
    # sin términos que sumen el gobernante se dibujan todos los criterios, en siete colores
    fig, ax = viz.plot_flow_breakdown(varios, style=estilo, figsize=figsize)
    assert len({p.get_facecolor() for p in ax.patches if not p.get_label().startswith("_")}) == 7


def test_distribucion_compacta_y_sin_datos(viz):
    fig, ax = viz.plot_flow_breakdown(_demanda(), compact=True)
    assert ax.get_legend() is not None and not hasattr(fig, "_ventpy_frame")
    with pytest.warns(UserWarning, match="No positive flow"):
        fig, ax = viz.plot_flow_breakdown({"q_total_m3min": 0.0}, lang="es")
    assert "Sin datos" in [t.get_text() for t in ax.texts]


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_altitud_lecturas_a_la_altitud_de_referencia(viz, tema):
    estilo = getattr(viz.VentPyStyle, tema)()
    fig, axes = viz.plot_altitude_corrections(style=estilo, lang="es")
    assert axes.shape == (2, 2)
    textos = " ".join(_todos(fig))
    assert "4\u2009000 msnm" in textos
    for valor in (f"{ventpy.calculate_volume_correction_factor(4000.0):.2f}",
                  f"{ventpy.calculate_density_ratio(4000.0):.2f}",
                  f"{100 * ventpy.calculate_diesel_derate_factor(4000.0, True):.0f} %",
                  f"{100 * ventpy.calculate_diesel_derate_factor(4000.0, False):.0f} %",
                  f"{ventpy.calculate_o2_partial_pressure_kpa(4000.0):.1f} kPa"):
        assert valor in textos, valor
    # fuera del rango, la lectura va al extremo superior
    fig, axes = viz.plot_altitude_corrections((0, 3000), style=estilo, lang="es")
    textos = " ".join(_todos(fig))
    assert "3\u2009000 msnm" in textos and "4\u2009000 msnm" not in textos
    assert f"{ventpy.calculate_volume_correction_factor(3000.0):.2f}" in textos
    _sin_cortes_ni_superposiciones(fig)


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_personal_nombra_cada_norma_una_vez_y_da_el_maximo(viz, tema):
    estilo = getattr(viz.VentPyStyle, tema)()
    fig, ax = viz.plot_personnel_flow_vs_altitude(style=estilo, lang="es")
    textos = _todos(fig)
    for pais in ("Perú", "Chile", "Colombia", "México"):
        assert textos.count(pais) == 1, pais
    assert len(ax.get_lines()) == 4
    maximo = max(max(l.get_ydata()) for l in ax.get_lines())
    assert maximo == 6.0 and any(s.startswith("6") for s in textos)
    # una sola norma: sin superposiciones y con su nombre
    fig, ax = viz.plot_personnel_flow_vs_altitude(
        standards=(ventpy.RegulatoryStandard.DS132_Chile,), style=estilo, lang="es")
    assert _todos(fig).count("Chile") == 1
    _sin_cortes_ni_superposiciones(fig)


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_diesel_un_nombre_por_pais_y_su_factor(viz, tema):
    estilo = getattr(viz.VentPyStyle, tema)()
    fig, ax = viz.plot_diesel_flow(num_points=5, altitude_masl=4200.0, style=estilo, lang="es")
    textos = _todos(fig)
    for pais in ("Perú", "Chile", "Colombia", "México"):
        assert textos.count(pais) == 1, pais          # antes: ocho etiquetas, el país repetido
    assert len(ax.get_lines()) == 8
    flota = ventpy.DieselFleet()
    flota.add_equipment("EQ", 100.0, 1.0, 1.0)
    todo = " ".join(textos)
    for cfg in (ventpy.RegulatoryConfig.peru(), ventpy.RegulatoryConfig.colombia()):
        assert f"{ventpy.calculate_diesel_flow(flota, cfg).hp_factor_base:.2f}" in todo
    assert "Factor de la norma" in textos
    assert "Corregido por altitud (4200 msnm)" in textos
    assert "el motor rinde 0.8" in todo
    # sin altitud no se habla de corrección
    fig, ax = viz.plot_diesel_flow(num_points=5, style=estilo, lang="es")
    assert len(ax.get_lines()) == 4 and "Factor de la norma" not in _todos(fig)
    fig, ax = viz.plot_diesel_flow(num_points=5, style=estilo, altitude_masl=4200.0,
                                   standards=(ventpy.RegulatoryStandard.NOM023_Mexico,))
    _sin_cortes_ni_superposiciones(fig)


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_sensibilidad_colores_del_tema_y_caudal_base(viz, tema):
    estilo = getattr(viz.VentPyStyle, tema)()
    fig, ax = _sensibilidad(viz, style=estilo, lang="es")
    assert {p.get_facecolor() for p in ax.patches} == {to_rgba(estilo.primary),
                                                       to_rgba(estilo.accent)}
    q0 = ventpy.VentilationGovernor(ventpy.RegulatoryConfig.peru()).calculate_total_demand(
        _frente(_BASE)).q_total_m3min
    textos = _todos(fig)
    assert any(f"{q0:.1f}" in s for s in textos)
    assert "−20 %" in textos and "+20 %" in textos
    assert [t.get_text() for t in ax.get_yticklabels()][-1] == "Power [HP]"
    # un parámetro que no mueve el total y nombres largos
    base = {"Workers": 15.0, "A parameter with quite a long name [unit]": 150.0}

    def entrada(p):
        return _frente({**_BASE, "Workers": p["Workers"]})

    fig, ax = viz.plot_demand_sensitivity(entrada, base, ventpy.RegulatoryConfig.peru(),
                                          style=estilo, lang="es")
    _sin_cortes_ni_superposiciones(fig)
    viz.savefig(os.devnull, fig=fig, width_cm=16, dpi=50, format="png")
    _sin_cortes_ni_superposiciones(fig)


def test_reporte_html_sigue_la_paleta(viz):
    datos = {"q_personnel_m3min": 60.0, "q_governing_m3min": 60.0, "q_leakage_m3min": 9.0,
             "q_total_m3min": 69.0}
    propio = viz.VentPyStyle.report(primary="#5B2A86", accent="#E0A100", background="#FAF7FF")
    html = viz.generate_html_report(datos, include_charts=False, style=propio)
    assert "#5B2A86" in html and "#E0A100" in html and "#FAF7FF" in html
    for fijo in ("#0B3C5D", "#155C80", "#EAF2F6", "#1C2B33"):
        assert fijo not in html
    editorial = viz.generate_html_report(datos, include_charts=False,
                                         style=viz.VentPyStyle.editorial())
    assert "#F5EFE4" in editorial and "#C4451C" in editorial and "Georgia" in editorial
    assert "Georgia" not in viz.generate_html_report(datos, include_charts=False)
    # sin estilo, el del tema por defecto
    assert viz.DEFAULT_STYLE.primary in viz.generate_html_report(datos, include_charts=False)
    assert "data:image/png;base64," in viz.generate_html_report(datos, style=propio)


def test_personal_solo_se_separan_las_lineas_que_coinciden(viz):
    # Perú y Colombia coinciden con Chile abajo y entre sí arriba; México no toca a ninguna
    assert viz.demanda._apart([[3.0, 6.0], [3.0, 3.0], [3.0, 6.0], [1.5, 1.5]]) == [
        1.0, 0.0, -1.0, 0.0]
    assert viz.demanda._apart([[1.0, 2.0]]) == [0.0]
    fig, ax = viz.plot_personnel_flow_vs_altitude(num_points=11)
    mexico = next(l for l in ax.get_lines() if l.get_label() == "Mexico")
    fig.canvas.draw()
    en_px = mexico.get_transform().transform((0.0, 1.5))
    assert en_px[1] == pytest.approx(ax.transData.transform((0.0, 1.5))[1])


def test_diesel_la_figura_crece_con_las_citas(viz):
    # cuatro normas traen citas largas; una sola cabe en el pie de siempre
    una, _ = viz.plot_diesel_flow(num_points=3, standards=(ventpy.RegulatoryStandard.DS024_Peru,))
    cuatro, _ = viz.plot_diesel_flow(num_points=3)
    assert tuple(una.get_size_inches()) == (10.0, 6.0)
    assert cuatro.get_figwidth() == 10.0 and cuatro.get_figheight() > 6.0
