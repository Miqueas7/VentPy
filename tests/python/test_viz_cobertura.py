"""Pruebas del rediseño de cobertura, estaciones de aforo y balance por año."""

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


@pytest.fixture(autouse=True)
def _cerrar_figuras():
    yield
    plt.close("all")


@pytest.fixture
def viz():
    from ventpy import visualization

    return visualization


# --- Casos sintéticos --------------------------------------------------------------


def _zona(nombre, q=None, velocidades=(), diesel=False):
    vi = ventpy.VentilationInput()
    vi.zone_type = ventpy.ZoneType.DevelopmentFace
    vi.num_workers, vi.altitude_masl, vi.face_area_m2 = 10, 4200.0, 12.0   # requerido = 276
    if diesel:   # la NOM-023 exige su mínimo solo donde opera maquinaria diésel
        flota = ventpy.DieselFleet()
        flota.add_equipment("Scoop LHD", 150.0, 0.85, 0.70)
        vi.diesel_fleet = flota
    medida = ventpy.ZoneMeasurement()
    if q is not None:
        medida.q_measured_m3min = q
    else:
        estaciones = []
        for i, vel in enumerate(velocidades):
            st = ventpy.AirflowStation()
            st.station_id, st.area_m2, st.velocity_mps = f"E{i + 1}", 12.0, vel / 60
            estaciones.append(st)
        medida.stations = estaciones
    z = ventpy.ZoneSurvey()
    z.zone_name, z.input, z.measurement = nombre, vi, medida
    return z


def _cobertura(cfg=None):
    """Cuatro zonas, una por estado: cumple, cerca del déficit, déficit y sobreventilada."""
    zonas = [_zona("Rampa 4200", 350.0), _zona("Crucero 380", 280.0), _zona("Frente N-02", 210.0),
             _zona("Tajo 3", 730.0)]
    r = ventpy.CoverageCalculator.analyze_survey(zonas, cfg or ventpy.RegulatoryConfig.peru())
    assert [(z.compliant, z.near_deficit_warning, z.overventilated) for z in r.zones] == [
        (True, False, False), (True, True, False), (False, False, False), (True, False, True)]
    return r


def _aforo(cfg, diesel=False):
    zonas = [_zona("Rampa 4200", velocidades=[25.0, 32.0, 60.0], diesel=diesel),
             _zona("Frente N-02", velocidades=[10.0, 22.0], diesel=diesel),
             _zona("Tajo 3", velocidades=[200.0, 90.0], diesel=diesel)]
    return ventpy.CoverageCalculator.analyze_survey(zonas, cfg)


_LARGOS = ["Rampa principal Nv. 4200 Norte", "Crucero de ventilación 380 Este",
           "Frente de desarrollo N-02", "Tajo de producción 3 Sur"]


def _muchas(n, velocidades=False):
    zonas = []
    for i in range(n):
        nombre = f"{_LARGOS[i % 4]} ({i + 1})"
        if velocidades:
            zonas.append(_zona(nombre, velocidades=[12.0 + 9 * i, 40.0 + 14 * i, 150.0 - 6 * i]))
        else:
            zonas.append(_zona(nombre, 150.0 + 55.0 * i))
    return zonas


_CHILE = ventpy.RegulatoryConfig.chile
_ANIOS = ([2027, 2028, 2029, 2030], [900, 1200, 1500, 1400], [950, 1140, 1560, 1410])

PIEZAS = {
    "cobertura": lambda viz, **kw: viz.plot_coverage(_cobertura(), **kw),
    "estaciones": lambda viz, **kw: viz.plot_station_velocities(_aforo(_CHILE()), _CHILE(), **kw),
    "estaciones_sin_maximo": lambda viz, **kw: viz.plot_station_velocities(
        _aforo(ventpy.RegulatoryConfig.mexico(), diesel=True), ventpy.RegulatoryConfig.mexico(),
        **kw),
    "balance": lambda viz, **kw: viz.plot_balance_by_year(*_ANIOS, target_range=(100, 105), **kw),
}


def _texto(fig):
    return " ".join(t.get_text().replace("\n", " ") for t in _textos(fig)).replace("\u2009", "")


def _usados(fig):
    usados = _colores(fig) | {to_rgba(l.get_color()) for ax in fig.axes for l in ax.get_lines()}
    for ax in fig.axes:
        for c in ax.collections:
            usados |= {tuple(f) for f in c.get_facecolor()}
    return usados | {to_rgba(t.get_color()) for t in _textos(fig)}


# --- Los dos temas, los dos idiomas, 16 cm ------------------------------------------


@pytest.mark.parametrize("lang", ["en", "es"])
@pytest.mark.parametrize("estilo", sorted(ESTILOS))
@pytest.mark.parametrize("pieza", sorted(PIEZAS))
def test_sin_textos_superpuestos_ni_cortados(viz, pieza, estilo, lang):
    fig, _ = PIEZAS[pieza](viz, style=ESTILOS[estilo](viz), lang=lang)
    _sin_cortes_ni_superposiciones(fig)
    viz.savefig(os.devnull, fig=fig, width_cm=16, dpi=50, format="png")
    _sin_cortes_ni_superposiciones(fig)


@pytest.mark.parametrize("tema", ["report", "editorial"])
@pytest.mark.parametrize("n", [1, 3, 12])
def test_muchas_zonas_con_nombres_largos(viz, tema, n):
    estilo = getattr(viz.VentPyStyle, tema)(**_DEJAVU)
    peru = ventpy.RegulatoryConfig.peru()
    figuras = [
        viz.plot_coverage(ventpy.CoverageCalculator.analyze_survey(_muchas(n), peru),
                          style=estilo, lang="es")[0],
        viz.plot_station_velocities(
            ventpy.CoverageCalculator.analyze_survey(_muchas(n, velocidades=True), peru), peru,
            style=estilo, lang="es")[0],
    ]
    for fig in figuras:
        viz.savefig(os.devnull, fig=fig, width_cm=16, dpi=50, format="png")
        _sin_cortes_ni_superposiciones(fig)
        assert f"({n})" in _texto(fig)          # la última zona también se nombra


@pytest.mark.parametrize("tema", ["report", "editorial"])
@pytest.mark.parametrize("n", [1, 2, 17])
def test_balance_con_pocos_y_muchos_anios(viz, tema, n):
    anios = list(range(2027, 2027 + n))
    requerido = [1000.0 + 40 * i for i in range(n)]
    suministrado = [q * (0.93 + 0.012 * i) for i, q in enumerate(requerido)]
    for meta in (None, (100, 105)):
        fig, _ = viz.plot_balance_by_year(anios, requerido, suministrado, target_range=meta,
                                          style=getattr(viz.VentPyStyle, tema)(**_DEJAVU),
                                          lang="es")
        viz.savefig(os.devnull, fig=fig, width_cm=16, dpi=50, format="png")
        _sin_cortes_ni_superposiciones(fig)


@pytest.mark.parametrize("tema", ["report", "editorial"])
@pytest.mark.parametrize("pieza", sorted(PIEZAS))
def test_los_colores_propios_llegan_al_grafico(viz, tema, pieza):
    propio = dict(primary="#5B2A86", accent="#0077B6", background="#FAF7FF", ok="#2E8B57",
                  alert="#D00000")
    fig, _ = PIEZAS[pieza](viz, style=getattr(viz.VentPyStyle, tema)(**propio))
    assert fig.get_facecolor() == to_rgba("#FAF7FF")
    usados = _usados(fig)
    assert to_rgba("#5B2A86") in usados and to_rgba("#D00000") in usados
    if pieza != "estaciones_sin_maximo":     # ahí nada usa el acento salvo el marco
        assert to_rgba("#0077B6") in usados or tema == "report" and pieza == "estaciones"
    base = getattr(viz.VentPyStyle, tema)()
    for rol in ("accent", "ok", "alert"):
        assert to_rgba(getattr(base, rol)) not in usados, rol


@pytest.mark.parametrize("tema", ["report", "editorial"])
@pytest.mark.parametrize("pieza", sorted(PIEZAS))
def test_marco_completo(viz, tema, pieza):
    fig, _ = PIEZAS[pieza](viz, style=getattr(viz.VentPyStyle, tema)(), lang="es")
    textos = [t.get_text() for t in _textos(fig)]
    assert "VentPy" in textos and fig.get_suptitle()
    assert hasattr(fig, "_ventpy_frame")
    fig, _ = PIEZAS[pieza](viz, style=getattr(viz.VentPyStyle, tema)(), title="Nivel 4200")
    assert fig.get_suptitle() == "Nivel 4200"


def test_las_cifras_no_van_en_serif(viz):
    estilo = viz.VentPyStyle.editorial(**_DEJAVU)
    for pieza in PIEZAS.values():
        fig, _ = pieza(viz, style=estilo, lang="es")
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
    assert len(_textos(es)) == len(textos)


# --- Cobertura por zona --------------------------------------------------------------


@pytest.mark.parametrize("estilo", sorted(ESTILOS))
def test_cobertura_cuatro_estados_distintos_y_con_texto(viz, estilo):
    st = ESTILOS[estilo](viz)
    r = _cobertura()
    fig, ax = viz.plot_coverage(r, style=st, lang="es")
    barras = {p.get_label(): p for p in ax.patches if p.get_label() and p.get_label()[0] != "_"}
    assert list(barras) == [z.zone_name for z in r.zones]
    colores = [barras[z.zone_name].get_facecolor() for z in r.zones]
    assert len(set(colores)) == 4
    assert colores[0] == to_rgba(st.ok) and colores[1] == to_rgba(st.warning)
    assert colores[2] == to_rgba(st.alert)
    # «sobreventilada» no es la tinta del texto ni se confunde con otro estado
    assert colores[3] not in (to_rgba(st.text), to_rgba(st.primary))
    # la barra mide lo medido y la marca, lo requerido
    for z in r.zones:
        assert barras[z.zone_name].get_x() == 0
        assert barras[z.zone_name].get_width() == pytest.approx(z.q_measured_m3min)
    marcas = [l.get_xdata()[0] for l in ax.get_lines() if l.get_label() == "Requerido"]
    assert marcas == pytest.approx([z.q_required_m3min for z in r.zones])
    # el estado va también en texto: símbolo junto al porcentaje y nombre en la clave
    texto = _texto(fig)
    for trozo in ("127 %", "! 101 %", "▼ 76 %", "▲ 264 %", "Cumple", "Cerca del déficit",
                  "Déficit", "Sobreventilada"):
        assert trozo in texto, trozo


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_cobertura_cifras_clave(viz, tema):
    r = _cobertura()
    fig, _ = viz.plot_coverage(r, style=getattr(viz.VentPyStyle, tema)(), lang="es")
    texto = _texto(fig)
    medido = sum(z.q_measured_m3min for z in r.zones)
    requerido = sum(z.q_required_m3min for z in r.zones)
    assert "Cobertura global" in texto or "COBERTURA GLOBAL" in texto
    assert f"{100 * medido / requerido:.0f}" in texto
    assert "1 de 4" in texto                      # zonas en déficit
    assert "DS 024-2016-EM" in fig._ventpy_cita[0]
    # sin déficit, el estado global dice que cumple
    bien = ventpy.CoverageCalculator.analyze_survey(
        [_zona("Rampa 4200", 350.0)], ventpy.RegulatoryConfig.peru())
    texto = _texto(viz.plot_coverage(bien, style=getattr(viz.VentPyStyle, tema)(), lang="es")[0])
    assert "0 de 1" in texto and "Cumple" in texto


def test_cobertura_color_propio_de_sobreventilada(viz):
    st = viz.VentPyStyle.editorial(status_colors={"over": "#00AACC"})
    fig, ax = viz.plot_coverage(_cobertura(), style=st)
    assert to_rgba("#00AACC") in {p.get_facecolor() for p in ax.patches}


# --- Estaciones de aforo --------------------------------------------------------------


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_estaciones_franja_puntos_y_fuera_de_rango(viz, tema):
    st = getattr(viz.VentPyStyle, tema)()
    chile = _CHILE()
    r = _aforo(chile)
    fig, ax = viz.plot_station_velocities(r, chile, style=st, lang="es")
    franja = next(p for p in ax.patches if p.get_label().startswith("Rango"))
    assert (franja.get_x(), franja.get_x() + franja.get_width()) == (15.0, 150.0)
    puntos = ax.collections[0]
    assert list(puntos.get_offsets()[:, 0]) == [25.0, 32.0, 60.0, 10.0, 22.0, 200.0, 90.0]
    caras = [tuple(c) for c in puntos.get_facecolor()]
    assert caras[3] == caras[5] == to_rgba(st.alert) and caras[0] == to_rgba(st.ok)
    texto = _texto(fig)
    assert "Fuera de rango" in texto or "FUERA DE RANGO" in texto
    assert "2 de 7 estaciones" in texto.replace("  ", " ")
    # la estación fuera de rango se nombra, con símbolo además del color
    assert "E1 ▼ 10" in texto and "E1 ▲ 200" in texto
    assert ax.get_xlabel() == "Velocidad [m/min]"
    assert "Chile" in fig._ventpy_cita[0]


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_estaciones_sin_maximo_y_sin_estaciones(viz, tema):
    st = getattr(viz.VentPyStyle, tema)()
    mexico = ventpy.RegulatoryConfig.mexico()
    fig, ax = viz.plot_station_velocities(_aforo(mexico, diesel=True), mexico, style=st)
    franja = next(p for p in ax.patches if p.get_label().startswith("Minimum"))
    assert franja.get_x() == pytest.approx(15.24) and franja.get_width() < 1e6
    assert "Out of range" in _texto(fig) or "OUT OF RANGE" in _texto(fig)
    # zonas aforadas por caudal, sin estaciones: no revienta
    fig, ax = viz.plot_station_velocities(_cobertura(), mexico, style=st)
    assert len(ax.collections[0].get_offsets()) == 0


# --- Balance por año -------------------------------------------------------------------


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_balance_primer_anio_en_deficit(viz, tema):
    st = getattr(viz.VentPyStyle, tema)()
    fig, (ax_q, ax_pct) = viz.plot_balance_by_year(*_ANIOS, target_range=(100, 105), style=st,
                                                   lang="es")
    assert ax_q in fig.axes and ax_pct in fig.axes and ax_q is not ax_pct
    linea = next(l for l in ax_pct.get_lines() if l.get_label() == "Cobertura")
    assert list(linea.get_ydata()) == pytest.approx([105.56, 95.0, 104.0, 100.71], abs=0.01)
    columnas = {p.get_label(): p for p in ax_q.patches if p.get_label() and p.get_label()[0] != "_"}
    assert list(columnas) == ["2027", "2028", "2029", "2030"]
    assert columnas["2028"].get_facecolor() == to_rgba(st.alert)
    assert columnas["2027"].get_facecolor() != to_rgba(st.alert)
    texto = _texto(fig)
    assert "Primer año en déficit" in texto or "PRIMER AÑO EN DÉFICIT" in texto
    assert "2028" in texto and "cobertura 95 %" in texto and "▼ 95 %" in texto
    assert [t.get_text() for t in ax_pct.get_xticklabels()] == ["2027", "2028", "2029", "2030"]
    assert ax_q.get_ylabel() == "Caudal [m³/min]" and ax_pct.get_ylabel() == "Cobertura [%]"


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_balance_sin_deficit_da_el_margen_minimo(viz, tema):
    st = getattr(viz.VentPyStyle, tema)()
    fig, _ = viz.plot_balance_by_year([2027, 2028], [100, 200], [103, 220], style=st, lang="es")
    texto = _texto(fig)
    assert "Margen mínimo" in texto or "MARGEN MÍNIMO" in texto
    assert "+3" in texto and "en 2027" in texto
    assert "▼" not in texto


# --- Con ax= no hay marco --------------------------------------------------------------


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_con_ax_no_hay_marco(viz, tema):
    estilo = getattr(viz.VentPyStyle, tema)()
    chile = _CHILE()
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 5))
    r = _cobertura()
    f1, r1 = viz.plot_coverage(r, style=estilo, ax=a1)
    f2, r2 = viz.plot_station_velocities(_aforo(chile), chile, style=estilo, ax=a2, lang="es")
    assert f1 is fig and f2 is fig and r1 is a1 and r2 is a2
    assert fig.axes == [a1, a2] and not hasattr(fig, "_ventpy_frame")
    assert a1.get_title() == "Coverage by zone" and a1.get_legend() is not None
    requerido, medido = a1.containers[0], a1.containers[1]
    assert [b.get_height() for b in requerido] == [z.q_required_m3min for z in r.zones]
    assert [b.get_height() for b in medido] == [z.q_measured_m3min for z in r.zones]
    assert len({b.get_facecolor() for b in medido}) == 4
    assert medido.patches[3].get_facecolor() != to_rgba(estilo.text)
    assert a2.get_title() == "Velocidad en estaciones de aforo"
    assert list(a2.collections[0].get_offsets()[:, 1]) == [25.0, 32.0, 60.0, 10.0, 22.0, 200.0,
                                                           90.0]


def _todos_los_textos(fig):
    from matplotlib.text import Text
    return " ".join(t.get_text().replace("\n", " ") for t in fig.findobj(Text)).replace("\u2009", "")


def test_balance_cita_la_formula_o_la_fuente_del_usuario(viz):
    fig, _ = viz.plot_balance_by_year(*_ANIOS, lang="es")
    assert "Cobertura = caudal suministrado / caudal requerido × 100" in _todos_los_textos(fig)
    fig, _ = viz.plot_balance_by_year(*_ANIOS, cite="Estudio de ventilación 2026, cuadro 4.1")
    textos = _todos_los_textos(fig)
    assert "Estudio de ventilación 2026, cuadro 4.1" in textos
    assert "Coverage = supplied airflow" not in textos


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_cobertura_velocidad_fuera_de_rango_no_es_deficit(viz, tema):
    """Una zona con caudal suficiente y una estación lenta es «velocidad», no déficit."""
    r = ventpy.CoverageCalculator.analyze_survey(
        [_zona("Frente N-02", 210.0), _zona("Tajo 3", velocidades=[10.0, 30.0])],
        ventpy.RegulatoryConfig.peru())
    assert r.zones[1].deficit_m3min == 0 and not r.zones[1].compliant
    texto = _texto(viz.plot_coverage(r, style=getattr(viz.VentPyStyle, tema)(), lang="es")[0])
    assert "1 de 2" in texto                       # solo una zona en déficit
    assert "−" not in texto and "-390" not in texto
    assert "◆" in texto
    if tema == "report":
        assert "66 m³/min" in texto                # aire faltante: solo la zona en déficit
        assert "Velocidad fuera de rango" in texto


def test_las_mayusculas_del_antetitulo_respetan_las_unidades():
    from ventpy.visualization._frame import caps
    assert caps("50 mg/s de polvo · Ventilador AX-001") == "50 mg/s DE POLVO · VENTILADOR AX-001"
    assert caps("100 kg de explosivo") == "100 kg DE EXPLOSIVO"
    assert caps("aire a 0.739 kg/m³") == "AIRE A 0.739 kg/m³"
    assert caps("15 trabajadores a 4200 msnm") == "15 TRABAJADORES A 4200 msnm"
