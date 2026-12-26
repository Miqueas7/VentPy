"""Pruebas del marco común en los gráficos de ventilador según la altitud y de ducto."""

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

    from test_viz_themes import (ESTILOS, _DEJAVU, _colores, _sin_cortes_ni_superposiciones,
                                 _textos, _ventilador)

import ventpy


@pytest.fixture(autouse=True)
def _cerrar_figuras():
    yield
    plt.close("all")


@pytest.fixture
def viz():
    from ventpy import visualization

    return visualization


# --- Casos sintéticos ---------------------------------------------------------------


def _ducto(economico=True, v_max=25.0, presion=0.0, diametros=None):
    p = ventpy.DuctSizingParams()
    p.q_m3min, p.length_m = 1200.0, 400.0
    p.duct_lining = ventpy.AirwayLining.DuctFlexibleSpiral
    p.max_velocity_mps = v_max
    p.available_pressure_pa = presion
    if diametros:
        p.diameters_m = diametros
    if not economico:
        return ventpy.DuctSizingCalculator.calculate(p, ventpy.AtmosphericParams())
    e = ventpy.EconomicParams()
    e.energy_cost_per_kwh, e.duct_cost_per_m_per_m_diam = 0.12, 40.0
    e.operating_hours, e.fan_efficiency = 4000.0, 0.65
    return ventpy.DuctSizingCalculator.calculate_full(p, ventpy.AtmosphericParams(), e)


def _sin_viable(viz, **kw):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        return viz.plot_duct_options(_ducto(False, v_max=0.5), max_velocity_mps=0.5, **kw)


PIEZAS = {
    "altitud": lambda viz, **kw: viz.plot_fan_altitude(_ventilador()[0], **kw),
    "altitud_dos": lambda viz, **kw: viz.plot_fan_altitude(
        _ventilador()[0], altitudes_masl=(0, 4000), **kw),
    "ducto": lambda viz, **kw: viz.plot_duct_options(_ducto(), max_velocity_mps=25.0, **kw),
    "ducto_tecnico": lambda viz, **kw: viz.plot_duct_options(
        _ducto(False), max_velocity_mps=25.0, **kw),
    "ducto_sin_viable": _sin_viable,
}


def _plano(fig):
    return " ".join(t.get_text().replace("\n", " ") for t in _textos(fig)).replace("\u2009", "")


# --- Los dos temas, los dos idiomas -------------------------------------------------


@pytest.mark.parametrize("lang", ["en", "es"])
@pytest.mark.parametrize("estilo", sorted(ESTILOS))
@pytest.mark.parametrize("pieza", sorted(PIEZAS))
def test_sin_textos_superpuestos_ni_cortados(viz, pieza, estilo, lang):
    fig, _ = PIEZAS[pieza](viz, style=ESTILOS[estilo](viz), lang=lang)
    _sin_cortes_ni_superposiciones(fig)
    viz.savefig(os.devnull, fig=fig, width_cm=16, dpi=50, format="png")
    _sin_cortes_ni_superposiciones(fig)


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_sin_superposicion_con_otros_datos(viz, tema):
    estilo = getattr(viz.VentPyStyle, tema)()
    curva = _ventilador()[0]
    for altitudes in ((3000,), (4800, 0, 1000, 2000, 3000, 3500, 4000, 4400), (4000, 4000)):
        fig, _ = viz.plot_fan_altitude(curva, altitudes_masl=altitudes, style=estilo, lang="es")
        _sin_cortes_ni_superposiciones(fig)
    casos = [_ducto(presion=6000.0),                       # rechazos por velocidad y por presión
             _ducto(False, presion=6000.0),
             _ducto(diametros=[1.07, 1.22]),               # todo viable
             _ducto(diametros=[0.91, 1.07]),               # un rechazado, un viable
             _ducto(diametros=[1.22])]
    assert {o.pressure_ok for o in casos[0].options} == {True, False}
    for r in casos:
        fig, _ = viz.plot_duct_options(r, style=estilo, lang="es")
        _sin_cortes_ni_superposiciones(fig)
        viz.savefig(os.devnull, fig=fig, width_cm=16, dpi=50, format="png")
        _sin_cortes_ni_superposiciones(fig)


@pytest.mark.parametrize("tema", ["report", "editorial"])
@pytest.mark.parametrize("pieza", ["altitud", "altitud_dos", "ducto", "ducto_tecnico"])
def test_los_colores_propios_llegan_al_grafico(viz, tema, pieza):
    propio = dict(primary="#5B2A86", accent="#E0A100", background="#FAF7FF")
    fig, _ = PIEZAS[pieza](viz, style=getattr(viz.VentPyStyle, tema)(**propio))
    assert fig.get_facecolor() == to_rgba("#FAF7FF")
    usados = _colores(fig) | {to_rgba(t.get_color()) for t in _textos(fig)}
    usados |= {t.get_bbox_patch().get_facecolor() for t in _textos(fig) if t.get_bbox_patch()}
    for ax in fig.axes:
        for linea in ax.get_lines():
            usados |= {to_rgba(linea.get_color()), to_rgba(linea.get_markerfacecolor())}
    assert to_rgba("#5B2A86") in usados and to_rgba("#E0A100") in usados
    base = getattr(viz.VentPyStyle, tema)()
    assert to_rgba(base.accent) not in usados
    if base.primary != base.text:
        assert to_rgba(base.primary) not in usados


@pytest.mark.parametrize("tema", ["report", "editorial"])
@pytest.mark.parametrize("pieza", sorted(PIEZAS))
def test_por_defecto_todo_el_texto_sale_en_ingles(viz, tema, pieza):
    from test_english_only import spanish_hits
    fig, _ = PIEZAS[pieza](viz, style=getattr(viz.VentPyStyle, tema)())
    textos = [t.get_text() for t in _textos(fig)]
    assert spanish_hits(" ".join(textos)) == []
    assert "VentPy" in textos
    es, _ = PIEZAS[pieza](viz, style=getattr(viz.VentPyStyle, tema)(), lang="es")
    assert len(_textos(es)) == len(textos)


def test_las_cifras_no_van_en_serif(viz):
    estilo = viz.VentPyStyle.editorial(**_DEJAVU)
    for pieza in PIEZAS.values():
        fig, _ = pieza(viz, style=estilo, lang="es")
        for t in _textos(fig):
            if any(c.isdecimal() for c in t.get_text()):
                assert t.get_fontname() == "DejaVu Sans", t.get_text()


# --- Ventilador según la altitud ----------------------------------------------------


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_altitud_marco_y_perdida_de_presion(viz, tema):
    estilo = getattr(viz.VentPyStyle, tema)()
    curva = _ventilador()[0]
    fig, ax = viz.plot_fan_altitude(curva, altitudes_masl=(4500, 0, 3000), style=estilo,
                                    lang="es")
    assert fig.get_suptitle() == "Curva del ventilador según la altitud"
    assert fig._ventpy_frame.ax is ax
    plano = _plano(fig)
    perdida = 100 * (1 - ventpy.calculate_density_kg_m3(4500.0, 15.0)
                     / ventpy.calculate_density_kg_m3(0.0, 15.0))
    assert f"\u2212{perdida:.0f}" in plano and "4500 msnm" in plano and "0 msnm" in plano
    assert "15 °C" in plano and "PICO" in plano and "VentPy" in plano
    assert "McPherson" in fig._ventpy_cita[0]
    # una curva por altitud, con su nombre al final y de claro a oscuro
    lineas = {l.get_label(): l for l in ax.get_lines() if "msnm" in l.get_label()}
    assert sorted(lineas) == ["0 msnm", "3000 msnm", "4500 msnm"]
    nombres = [t.get_text().replace("\u2009", "") for t in ax.texts]
    assert all(n in nombres for n in lineas)

    def luz(linea):
        r, g, b, _ = to_rgba(linea.get_color())
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    assert luz(lineas["0 msnm"]) > luz(lineas["3000 msnm"]) > luz(lineas["4500 msnm"])
    assert to_rgba(lineas["4500 msnm"].get_color()) == to_rgba(estilo.primary)
    if tema == "report":   # la ficha de densidades
        assert f"{ventpy.calculate_density_kg_m3(3000.0, 15.0):.3f} kg/m³" in plano


def test_altitud_una_sola_no_muestra_perdida(viz):
    fig, ax = viz.plot_fan_altitude(_ventilador()[0], altitudes_masl=(3000,))
    plano = _plano(fig)
    assert "\u2212" not in plano and "3000 m a.s.l." in plano
    assert f"{ventpy.calculate_density_kg_m3(3000.0, 15.0):.3f}" in plano


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_altitud_con_ax_no_hay_marco(viz, tema):
    estilo = getattr(viz.VentPyStyle, tema)(primary="#5B2A86")
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 5))
    f, r = viz.plot_fan_altitude(_ventilador()[0], altitudes_masl=(0, 4000), style=estilo,
                                 ax=a2, lang="es")
    assert f is fig and r is a2 and fig.axes == [a1, a2]
    assert a2.get_title() == "Curva del ventilador según la altitud"
    assert a2.get_legend().get_title().get_text() == "Aire a 15 °C"
    assert [t.get_text() for t in a2.get_legend().get_texts()] == ["0 msnm", "4000 msnm"]
    assert to_rgba(a2.get_lines()[1].get_color()) == to_rgba("#5B2A86")
    assert not hasattr(fig, "_ventpy_frame")


def test_altitud_conserva_lo_del_usuario_a_16_cm(viz):
    fig, ax = viz.plot_fan_altitude(_ventilador()[0])
    mia = ax.axhline(700.0, color="#FF00FF", label="mine")
    viz.savefig(os.devnull, fig=fig, width_cm=16, dpi=50, format="png")
    assert mia in ax.get_lines()
    assert sum(l.get_label() == "4500 m a.s.l." for l in ax.get_lines()) == 1


# --- Selección de ducto --------------------------------------------------------------


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_ducto_ficha_de_seleccion(viz, tema):
    estilo = getattr(viz.VentPyStyle, tema)()
    r = _ducto()
    fig, (ax_cost, ax_hyd) = viz.plot_duct_options(r, style=estilo, max_velocity_mps=25.0,
                                                   lang="es")
    elegido = next(o for o in r.options if o.diameter_m == r.selected_diameter_m)
    plano = _plano(fig)
    assert fig.get_suptitle() == "Selección de ducto"
    # el panel: diámetro elegido, costos, caída de presión y velocidad
    for cifra in ("DIÁMETRO ELEGIDO", f"{elegido.diameter_m:.2f}", f"{elegido.total_cost:.0f}",
                  f"{elegido.energy_cost:.0f}", f"{elegido.capital_cost:.0f}",
                  f"{elegido.pressure_drop_pa:.0f} Pa", f"{elegido.velocity_mps:.1f} m/s",
                  "2 de 8", "Rechazados: velocidad sobre el máximo"):
        assert cifra in plano, cifra
    assert "Económico: costo total mínimo" in fig._ventpy_cita[0]    # la cita, en el idioma
    # la información por diámetro sigue en los ejes
    costos = {l.get_label(): list(l.get_ydata()) for l in ax_cost.get_lines()}
    assert costos["Energía"] == [o.energy_cost for o in r.options]
    assert costos["Capital"] == [o.capital_cost for o in r.options]
    assert costos["Total"] == [o.total_cost for o in r.options]
    assert list(ax_hyd.get_lines()[0].get_ydata()) == [o.velocity_mps for o in r.options]
    caida = fig.axes[2]
    assert caida.get_ylabel() == "Caída de presión [Pa]"
    assert list(caida.get_lines()[0].get_ydata()) == [o.pressure_drop_pa for o in r.options]
    assert [t.get_text() for t in ax_hyd.get_xticklabels()] == [
        f"{o.diameter_m:.2f}" for o in r.options]
    # sin rayado: las rechazadas van atenuadas
    assert not any(p.get_hatch() for ax in fig.axes for p in ax.patches)
    marcas = [l for l in ax_hyd.get_lines() if l.get_label() == "_options"]
    assert len(marcas) == len(r.options)
    viables = {to_rgba(l.get_markerfacecolor()) for l, o in zip(marcas, r.options)
               if not o.rejection_reason}
    rechazadas = {to_rgba(l.get_markerfacecolor()) for l, o in zip(marcas, r.options)
                  if o.rejection_reason}
    assert len(rechazadas) == 1 and not viables & rechazadas
    assert to_rgba(estilo.ok if tema == "report" else estilo.accent) in viables


def test_ducto_motivo_por_presion_y_modo_tecnico(viz):
    r = _ducto(False, presion=6000.0)
    fig, (ax_cost, ax_hyd) = viz.plot_duct_options(r, max_velocity_mps=25.0)
    plano = _plano(fig)
    assert "Technical selection: no costs" in [t.get_text() for t in ax_cost.texts]
    assert "TECHNICAL CRITERION" in plano and "Total cost" not in plano
    assert f"{r.selected_diameter_m:.2f}" in plano
    assert sum(not o.pressure_ok and o.velocity_ok for o in r.options) == 1
    assert "Above avail. pressure" in plano and "Above max. velocity" in plano
    assert not ax_cost.get_lines()


def test_ducto_sin_viable(viz):
    r = _ducto(False, v_max=0.5)
    with pytest.warns(UserWarning, match="No feasible option") as avisos:
        fig, (ax_cost, ax_hyd) = viz.plot_duct_options(r, max_velocity_mps=0.5, lang="es")
        viz.savefig(os.devnull, fig=fig, width_cm=16, dpi=50, format="png")
    assert len(avisos) == 1                    # redibujar el marco no repite el aviso
    plano = _plano(fig)
    assert "Sin opción viable" in plano and "0 de 8" in plano
    assert "elegido" not in plano
    # con costos pedidos, el criterio sigue siendo el económico aunque no haya qué elegir
    with pytest.warns(UserWarning, match="No feasible option"):
        fig, _ = viz.plot_duct_options(_ducto(True, v_max=0.5), lang="es")
    assert "CRITERIO ECONÓMICO" in _plano(fig) and "Costo total" not in _plano(fig)


def _todos_los_textos(fig):
    from matplotlib.text import Text
    return " ".join(t.get_text().replace("\n", " ") for t in fig.findobj(Text)).replace("\u2009", "")


def test_ducto_los_costos_llevan_moneda(viz):
    fig, _ = viz.plot_duct_options(_ducto(), currency="USD")
    textos = _todos_los_textos(fig)
    assert "Cost [USD]" in textos
    assert "82101 USD" in textos and "62581 USD" in textos and "19520 USD" in textos


def test_ducto_sin_moneda_lo_dice_el_eje(viz):
    textos = _todos_los_textos(viz.plot_duct_options(_ducto(), lang="es")[0])
    assert "Costo [moneda de los datos]" in textos
    assert "82101" in textos and "USD" not in textos
