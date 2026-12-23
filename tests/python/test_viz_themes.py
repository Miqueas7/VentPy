"""Pruebas del rediseño de gráficos: paleta por roles, temas y marco común."""

import importlib.util
import inspect
import os
import types
import warnings

import pytest

pytestmark = pytest.mark.skipif(
    importlib.util.find_spec("matplotlib") is None, reason="matplotlib no instalado"
)

if importlib.util.find_spec("matplotlib") is not None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.image as mpimg
    import matplotlib.pyplot as plt
    from matplotlib.colors import to_rgba
    from matplotlib.text import Text

import ventpy


@pytest.fixture(autouse=True)
def _cerrar_figuras():
    yield
    plt.close("all")


@pytest.fixture
def viz():
    from ventpy import visualization

    return visualization


# --- Casos sintéticos (los de los ejemplos 1 y 4) --------------------------------


def _demanda(trabajadores=15, hp=150.0):
    vi = ventpy.VentilationInput()
    vi.zone_type = ventpy.ZoneType.DevelopmentFace
    vi.num_workers, vi.altitude_masl, vi.face_area_m2 = trabajadores, 4200.0, 12.0
    if hp:
        flota = ventpy.DieselFleet()
        flota.add_equipment("Scoop ST7", hp, 0.85, 0.70)
        vi.diesel_fleet = flota
    return ventpy.VentilationGovernor(ventpy.RegulatoryConfig.peru()).calculate_total_demand(vi)


def _ventilador(r_sistema=0.5, altitud=4000.0):
    curva = ventpy.FanCurve()
    curva.fan_id = "PICO"
    puntos = []
    for q, p in [(600.0, 1500.0), (1200.0, 2000.0), (1800.0, 1900.0), (2400.0, 1200.0),
                 (3000.0, 400.0)]:
        fp = ventpy.FanCurvePoint()
        fp.q_m3min, fp.pressure_pa = q, p
        puntos.append(fp)
    curva.points = puntos
    atm = ventpy.AtmosphericParams()
    atm.altitude_masl = altitud
    return curva, ventpy.FanCalculator.operating_point(curva, r_sistema, atm)


PIEZAS = {
    "comparacion": lambda viz, **kw: viz.plot_flow_comparison(_demanda(), **kw),
    "ventilador": lambda viz, **kw: viz.plot_fan_operating_point(*_ventilador(), **kw),
    "tablero": lambda viz, **kw: viz.create_dashboard(_demanda(), **kw),
}

_DEJAVU = dict(font_family=("DejaVu Sans",), serif_family=("DejaVu Serif",))
ESTILOS = {
    "report": lambda viz: viz.VentPyStyle.report(),
    "editorial": lambda viz: viz.VentPyStyle.editorial(),
    "report_propio": lambda viz: viz.VentPyStyle.report(primary="#5B2A86", accent="#E0A100"),
    "editorial_propio": lambda viz: viz.VentPyStyle.editorial(accent="#0E5A6B",
                                                              background="#FFFFFF"),
    "report_dejavu": lambda viz: viz.VentPyStyle.report(**_DEJAVU),
    "editorial_dejavu": lambda viz: viz.VentPyStyle.editorial(**_DEJAVU),
}


def _textos(fig):
    """Textos que se dibujan: sin los vacíos ni los números de marcas fuera del eje."""
    fuera = set()
    for ax in fig.axes:
        for eje in (ax.xaxis, ax.yaxis):
            bajo, alto = sorted(eje.get_view_interval())
            holgura = 1e-9 * max(abs(bajo), abs(alto), 1.0)
            for marca in eje.get_major_ticks() + eje.get_minor_ticks():
                if not bajo - holgura <= marca.get_loc() <= alto + holgura or not ax.axison:
                    fuera |= {id(marca.label1), id(marca.label2)}
    return [t for t in fig.findobj(Text)
            if t.get_visible() and t.get_text().strip() and id(t) not in fuera]


def _sin_cortes_ni_superposiciones(fig):
    """Ningún texto se sale del lienzo ni pisa a otro (cajas del texto, sin flechas)."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    cajas = [(t.get_text(), Text.get_window_extent(t, r)) for t in _textos(fig)]
    assert len(cajas) > 5
    lienzo = fig.bbox
    for texto, c in cajas:
        assert c.x0 >= lienzo.x0 - 1 and c.x1 <= lienzo.x1 + 1, f"cortado a lo ancho: {texto!r}"
        assert c.y0 >= lienzo.y0 - 1 and c.y1 <= lienzo.y1 + 1, f"cortado a lo alto: {texto!r}"
    for i, (ta, a) in enumerate(cajas):
        for tb, b in cajas[i + 1:]:
            # dos cajas que apenas se rozan (menos de 1 px) no se pisan
            ancho = min(a.x1, b.x1) - max(a.x0, b.x0)
            alto = min(a.y1, b.y1) - max(a.y0, b.y0)
            assert not (ancho > 1 and alto > 1), f"se pisan: {ta!r} y {tb!r}"


def _colores(fig):
    """Colores de relleno de todos los parches visibles de la figura."""
    return {p.get_facecolor() for ax in fig.axes for p in ax.patches if p.get_visible()}


# --- Paleta por roles -------------------------------------------------------------


def test_el_estilo_por_defecto_es_el_tema_report(viz):
    estilo = viz.VentPyStyle()
    assert estilo.theme == "report" == viz.DEFAULT_STYLE.theme
    assert estilo.background == "#FFFFFF" and estilo.figure_facecolor == "#FFFFFF"
    assert viz.VentPyStyle.editorial().theme == "editorial"
    assert viz.VentPyStyle.editorial().background != "#FFFFFF"


def test_los_campos_anteriores_salen_de_los_roles(viz):
    estilo = viz.VentPyStyle.report(primary="#5B2A86", accent="#E0A100", text="#101010",
                                    muted="#505050", ok="#008000", alert="#AA0000",
                                    series=("#111111", "#222222", "#333333", "#444444"))
    assert estilo.colors["total"] == "#5B2A86" and estilo.colors["governing"] == "#E0A100"
    assert estilo.text_color == "#101010" and estilo.muted_text_color == "#505050"
    assert estilo.status_colors["ok"] == "#008000"
    assert estilo.status_colors["deficit"] == "#AA0000"
    assert tuple(estilo.cycle_colors) == ("#111111", "#222222", "#333333", "#444444")
    assert estilo.standard_colors[ventpy.RegulatoryStandard.DS132_Chile] == "#222222"
    assert set(viz.DEFAULT_STYLE.colors) == set(estilo.colors)
    assert len(estilo.altitude_colors) == 5
    # los tonos derivados siguen al acento
    assert estilo.tint != viz.VentPyStyle.report().tint
    assert estilo.track != estilo.surface


def test_quien_arma_el_estilo_a_mano_sigue_funcionando(viz):
    estilo = viz.VentPyStyle(colors={"total": "#000000"}, text_color="#111111",
                             title_fontsize=14)
    assert estilo.colors["total"] == "#000000"
    assert estilo.colors["governing"] == viz.DEFAULT_STYLE.colors["governing"]
    assert estilo.text_color == "#111111" and estilo.title_fontsize == 14
    fig, ax = viz.plot_flow_comparison(_demanda(), style=estilo)
    assert to_rgba("#000000") in _colores(fig)


@pytest.mark.parametrize("malo", ["azul", "#12345", "#GGGGGG", "1F6FEB", 5])
def test_hex_invalido_da_error_claro(viz, malo):
    with pytest.raises(ValueError, match="accent must be a hex colour like '#1F6FEB'"):
        viz.VentPyStyle.report(accent=malo)


def test_serie_y_tema_invalidos_dan_error(viz):
    with pytest.raises(ValueError, match=r"series\[1\] must be a hex colour"):
        viz.VentPyStyle.editorial(series=("#112233", "rojo"))
    with pytest.raises(ValueError, match="theme must be 'report' or 'editorial'"):
        viz.VentPyStyle(theme="oscuro")


@pytest.mark.parametrize("tema", ["report", "editorial"])
@pytest.mark.parametrize("pieza", sorted(PIEZAS))
def test_los_colores_propios_llegan_al_grafico(viz, tema, pieza):
    propio = dict(primary="#5B2A86", accent="#E0A100", background="#FAF7FF")
    estilo = getattr(viz.VentPyStyle, tema)(**propio)
    fig, _ = PIEZAS[pieza](viz, style=estilo)
    assert fig.get_facecolor() == to_rgba("#FAF7FF")
    usados = _colores(fig) | {to_rgba(l.get_color()) for ax in fig.axes for l in ax.get_lines()}
    usados |= {to_rgba(t.get_color()) for t in _textos(fig)}
    assert to_rgba("#5B2A86") in usados and to_rgba("#E0A100") in usados
    # y no queda nada de los colores por defecto del tema
    base = getattr(viz.VentPyStyle, tema)()
    assert to_rgba(base.accent) not in usados
    if base.primary != base.text:   # en el editorial la tinta del texto es la misma
        assert to_rgba(base.primary) not in usados


def test_set_default_style_lo_usan_todas_sin_pasar_style(viz):
    objeto = viz.DEFAULT_STYLE
    try:
        viz.set_default_style(viz.VentPyStyle.editorial(background="#FFF8E7"))
        assert viz.DEFAULT_STYLE is objeto and objeto.theme == "editorial"
        for figura in (viz.plot_flow_comparison(_demanda())[0],
                       viz.plot_diesel_flow(num_points=3)[0],
                       viz.quick_dashboard(_demanda())[0]):
            assert figura.get_facecolor() == to_rgba("#FFF8E7")
    finally:
        viz.set_default_style()
    assert objeto.theme == "report" and objeto.background == "#FFFFFF"
    assert viz.plot_flow_comparison(_demanda())[0].get_facecolor() == to_rgba("#FFFFFF")
    assert "set_default_style" in viz.__all__


# --- Los dos temas en las tres piezas ----------------------------------------------


@pytest.mark.parametrize("lang", ["en", "es"])
@pytest.mark.parametrize("estilo", sorted(ESTILOS))
@pytest.mark.parametrize("pieza", sorted(PIEZAS))
def test_sin_textos_superpuestos_ni_cortados(viz, pieza, estilo, lang):
    fig, _ = PIEZAS[pieza](viz, style=ESTILOS[estilo](viz), lang=lang)
    _sin_cortes_ni_superposiciones(fig)
    # y tampoco al llevarla a los 16 cm de una hoja
    viz.savefig(os.devnull, fig=fig, width_cm=16, dpi=50, format="png")
    _sin_cortes_ni_superposiciones(fig)


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_sin_superposicion_con_otros_datos(viz, tema):
    estilo = getattr(viz.VentPyStyle, tema)()
    solo_velocidad = _demanda(trabajadores=1, hp=0)        # gobierna un solo término
    assert solo_velocidad.governing_factor == "minimum air velocity (Q_Vel)"
    for resultado in (solo_velocidad, {"q_personnel_m3min": 60.0, "q_governing_m3min": 60.0,
                                       "q_leakage_m3min": 9.0, "q_total_m3min": 69.0}):
        for dibujar in (viz.plot_flow_comparison, viz.create_dashboard):
            fig, _ = dibujar(resultado, style=estilo, lang="es")
            _sin_cortes_ni_superposiciones(fig)
    # ventilador en zona de stall y fuera de la curva
    for r in (6.0, 50.0):
        fig, _ = viz.plot_fan_operating_point(*_ventilador(r), style=estilo, lang="es")
        _sin_cortes_ni_superposiciones(fig)


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_comparacion_destaca_lo_que_gobierna_y_marca_los_ceros(viz, tema):
    estilo = getattr(viz.VentPyStyle, tema)()
    r = _demanda()
    fig, ax = viz.plot_flow_comparison(r, style=estilo)
    barras = {p.get_label(): p.get_facecolor() for p in ax.patches
              if not p.get_label().startswith("_")}
    assert barras["Personnel (Q_Per)"] == barras["Diesel (Q_Eq)"] == to_rgba(estilo.accent)
    assert barras["Total"] == to_rgba(estilo.primary)
    assert barras["Minimum velocity (Q_Vel)"] not in (to_rgba(estilo.accent),
                                                      to_rgba(estilo.primary))
    assert "Blasting (Q_Exp)" not in barras            # un término en cero no lleva barra
    textos = [t.get_text() for t in _textos(fig)]
    assert textos.count("–") == 3                      # voladura, polvo y térmico
    assert f"{r.q_governing_m3min:.1f}" in " ".join(textos)
    assert "0.0" not in textos
    assert fig.get_suptitle() == "Ventilation airflow comparison"
    fig, _ = viz.plot_flow_comparison(r, style=estilo, title="Nivel 4200")
    assert fig.get_suptitle() == "Nivel 4200"


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_pie_con_la_norma_y_la_marca(viz, tema):
    estilo = getattr(viz.VentPyStyle, tema)()
    fig, _ = viz.plot_flow_comparison(_demanda(), style=estilo, lang="es")
    textos = [t.get_text() for t in _textos(fig)]
    assert "VentPy" in textos
    # el nombre de la norma no se traduce; el país, sí
    assert any("DS 024-2016-EM / DS 023-2017-EM (Perú)" in s for s in textos)
    curva, r = _ventilador()
    fig, _ = viz.plot_fan_operating_point(curva, r, style=estilo)
    assert "McPherson" in fig._ventpy_cita[0] and "[" not in fig._ventpy_cita[0]


def test_tablero_titular_desde_los_datos(viz):
    frente = _demanda()
    assert viz.create_dashboard(frente)[0].get_suptitle() == "The face requires 412 m³/min of air"
    assert viz.create_dashboard(frente, lang="es")[0].get_suptitle() == (
        "El frente requiere 412 m³/min de aire")
    vi = ventpy.VentilationInput()
    vi.zone_type = ventpy.ZoneType.GeneralMine
    vi.num_workers, vi.face_area_m2, vi.altitude_masl, vi.hot_levels = 20, 16.0, 4000.0, 0
    mina = ventpy.VentilationGovernor(ventpy.RegulatoryConfig.peru()).calculate_total_demand(vi)
    assert mina.governing_factor == "summation (mine total)"
    titular = viz.create_dashboard(mina, lang="es")[0].get_suptitle()
    assert titular == f"La mina requiere {mina.q_total_m3min:.0f} m³/min de aire"
    assert viz.create_dashboard(frente, title="Nivel 4200")[0].get_suptitle() == "Nivel 4200"
    # un dict no dice qué se calculó: título descriptivo
    datos = {"q_personnel_m3min": 60.0, "q_governing_m3min": 60.0, "q_total_m3min": 69.0}
    assert viz.create_dashboard(datos)[0].get_suptitle() == "Ventilation summary"
    # en el tema editorial el titular va en serif y no lleva cifras
    editorial = viz.create_dashboard(frente, style=viz.VentPyStyle.editorial())[0]
    assert editorial.get_suptitle() == "Ventilation summary"


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_tablero_muestra_avisos_y_notas(viz, tema):
    estilo = getattr(viz.VentPyStyle, tema)()
    r = types.SimpleNamespace(q_personnel_m3min=60.0, q_governing_m3min=60.0,
                              q_leakage_m3min=9.0, q_total_m3min=69.0,
                              warnings=["Q_Th: INFEASIBLE by ventilation alone " * 4], notes="n1")
    fig, _ = viz.create_dashboard(r, style=estilo, lang="es")
    textos = " ".join(t.get_text().replace("\n", " ") for t in _textos(fig))
    assert "ADVERTENCIAS" in textos and "Q_Th: INFEASIBLE by ventilation alone" in textos
    assert "Notas: n1" in textos
    _sin_cortes_ni_superposiciones(fig)
    fig, _ = viz.create_dashboard(_demanda(), style=estilo)
    assert "No warnings" in [t.get_text() for t in _textos(fig)]


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_ventilador_lectura_del_punto(viz, tema):
    estilo = getattr(viz.VentPyStyle, tema)()
    curva, r = _ventilador()
    fig, ax = viz.plot_fan_operating_point(curva, r, style=estilo, lang="es")
    textos = " ".join(t.get_text().replace("\n", " ") for t in _textos(fig))
    assert f"{r.pressure_pa:.0f} Pa" in textos.replace("\u2009", "")
    assert f"margen de stall {100 * r.stall_margin_actual:+.0f} %" in textos
    assert "Zona de inestabilidad (stall)" in textos and "PICO" in textos
    punto = next(l for l in ax.get_lines() if l.get_label() == "Punto de operación")
    assert to_rgba(punto.get_markerfacecolor()) == to_rgba(
        estilo.ok if tema == "report" else estilo.accent)
    # en zona de stall el punto va en el color de alerta
    curva, malo = _ventilador(6.0)
    assert not malo.stall_ok
    fig, ax = viz.plot_fan_operating_point(curva, malo, style=estilo)
    punto = next(l for l in ax.get_lines() if l.get_label() == "Operating point")
    assert to_rgba(punto.get_markerfacecolor()) == to_rgba(estilo.alert)


# --- ax=, tamaño y fuentes ---------------------------------------------------------


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_con_ax_no_hay_marco(viz, tema):
    estilo = getattr(viz.VentPyStyle, tema)(accent="#E0A100")
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 5))
    f1, r1 = viz.plot_flow_comparison(_demanda(), style=estilo, ax=a1)
    f2, r2 = viz.plot_fan_operating_point(*_ventilador(), style=estilo, ax=a2)
    assert f1 is fig and f2 is fig and r1 is a1 and r2 is a2
    assert fig.axes == [a1, a2]                      # ni lienzo ni ejes de más
    assert to_rgba("#E0A100") in {p.get_facecolor() for p in a1.patches}
    assert a1.get_title() == "Ventilation airflow comparison"
    assert "Personnel (Q_Per)" in [t.get_text() for t in a1.get_yticklabels()]
    assert a2.get_title() == "Fan operating point" and a2.get_legend() is not None
    assert a1.title.get_color() == estilo.text


def test_savefig_16_cm_escala_el_marco_y_conserva_lo_del_usuario(viz, tmp_path):
    fig, ax = viz.plot_fan_operating_point(*_ventilador())
    mia = ax.axhline(700.0, color="#FF00FF", label="mine")
    titulo = fig._suptitle.get_fontsize()
    ancho = fig.get_figwidth()
    ruta = tmp_path / "v.png"
    viz.savefig(str(ruta), fig=fig, width_cm=16, dpi=100)
    assert abs(mpimg.imread(str(ruta)).shape[1] - 16 / 2.54 * 100) <= 1
    assert mia in ax.get_lines()
    assert fig._suptitle.get_fontsize() == pytest.approx(titulo * (16 / 2.54) / ancho)
    assert sum(l.get_label() == "Operating point" for l in ax.get_lines()) == 1


def test_respaldo_de_fuente(viz, caplog):
    from ventpy.visualization._base import _families
    assert _families(("No Such Font", "DejaVu Sans")) == ("DejaVu Sans",)
    estilo = viz.VentPyStyle()
    assert estilo.font_family[-1] == "DejaVu Sans" and "Arial" in estilo.font_family
    assert tuple(estilo.serif_family) == ("Georgia", "Cambria", "DejaVu Serif")
    # una familia que no existe no da avisos ni errores: se usa la siguiente
    for tema in ("report", "editorial"):
        raro = getattr(viz.VentPyStyle, tema)(font_family=("No Such Font", "DejaVu Sans"),
                                              serif_family=("No Such Serif", "DejaVu Serif"))
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            fig, _ = viz.create_dashboard(_demanda(), style=raro)
            fig.canvas.draw()
        usadas = {t.get_fontname() for t in _textos(fig)}
        assert usadas <= {"DejaVu Sans", "DejaVu Serif"}
    # DejaVu no trae seminegrita ni fina: se pide el peso que sí tiene, sin avisos de findfont
    assert not [r for r in caplog.records if "findfont" in r.getMessage()]


def test_las_cifras_no_van_en_serif(viz):
    # Georgia dibuja el cero como una «o»: los datos van en la sans
    estilo = viz.VentPyStyle.editorial(**_DEJAVU)
    for pieza in PIEZAS.values():
        fig, _ = pieza(viz, style=estilo)
        for t in _textos(fig):
            if any(c.isdecimal() for c in t.get_text()):
                assert t.get_fontname() == "DejaVu Sans", t.get_text()


@pytest.mark.parametrize("tema", ["report", "editorial"])
@pytest.mark.parametrize("pieza", sorted(PIEZAS))
def test_por_defecto_todo_el_texto_sale_en_ingles(viz, tema, pieza):
    from test_english_only import spanish_hits
    fig, _ = PIEZAS[pieza](viz, style=getattr(viz.VentPyStyle, tema)())
    textos = [t.get_text() for t in _textos(fig)]
    assert spanish_hits(" ".join(textos)) == []
    es, _ = PIEZAS[pieza](viz, style=getattr(viz.VentPyStyle, tema)(), lang="es")
    assert len(_textos(es)) == len(textos)       # los mismos textos, en el otro idioma


def test_sin_api_privada_de_matplotlib(viz):
    for modulo in (viz.demanda, viz.ventilador, viz._base, viz._frame):
        assert "_get_wrap_line_width" not in inspect.getsource(modulo)
