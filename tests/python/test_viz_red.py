"""Pruebas de los gráficos de resistencia y red en el marco común (temas report y editorial)."""

import importlib.util
import inspect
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

    from test_viz_themes import ESTILOS, _colores, _sin_cortes_ni_superposiciones, _textos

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


def _ramal(i, desde, hasta, r, fan=0.0):
    b = ventpy.NetworkBranch()
    b.branch_id, b.from_node, b.to_node, b.r_manual, b.fan_pressure_pa = i, desde, hasta, r, fan
    return b


def _resolver(ramales, iteraciones=None):
    d = ventpy.NetworkDefinition()
    d.branches = ramales
    sp = ventpy.SolverParams()
    sp.tolerance_m3min = 0.006
    sp.max_iterations = iteraciones or 1000
    return ventpy.NetworkSolver.solve(d, ventpy.AtmosphericParams(), sp)


def _red(iteraciones=None):
    """La red del ejemplo: ventilador, dos ramales en paralelo y retorno."""
    return _resolver([_ramal("F", "S", "A", 0.05, 900.0), _ramal("P1", "A", "B", 0.2),
                      _ramal("P2", "A", "B", 0.8), _ramal("R", "B", "S", 0.1)], iteraciones)


def _red_grande():
    """Mina de tres niveles: 16 ramales."""
    ramales = [_ramal("Pique", "superficie", "N1", 0.02, 1800.0)]
    for i, r in enumerate((0.05, 0.08, 0.12), start=1):
        ramales += [_ramal(f"Rampa {i}", "N1", f"A{i}", r),
                    _ramal(f"Galería {i}N", f"A{i}", f"B{i}", 0.6),
                    _ramal(f"Galería {i}S", f"A{i}", f"B{i}", 0.9),
                    _ramal(f"Chimenea {i}", f"B{i}", "RB", 0.1 * i)]
    ramales += [_ramal("Cruce 1-2", "A1", "A2", 4.0), _ramal("Cruce 2-3", "A2", "A3", 4.0),
                _ramal("Retorno", "RB", "superficie", 0.03)]
    assert len(ramales) == 16
    return _resolver(ramales)


def _curva():
    curva = ventpy.FanCurve()
    curva.fan_id = "AX-001"
    puntos = []
    for q, p in [(1200.0, 900.0), (1800.0, 800.0), (2400.0, 650.0), (3000.0, 450.0),
                 (3600.0, 200.0)]:
        fp = ventpy.FanCurvePoint()
        fp.q_m3min, fp.pressure_pa = q, p
        puntos.append(fp)
    curva.points = puntos
    return curva


def _labores():
    labores = []
    for nombre, largo in (("GAL-100", 100.0), ("RP-200", 260.0)):
        p = ventpy.AirwayParams()
        p.airway_id, p.length_m, p.perimeter_m, p.area_m2 = nombre, largo, 15.0, 14.0
        p.lining, p.atkinson_k = ventpy.AirwayLining.Manual, 0.012
        salida = ventpy.AirwaySingularity()
        salida.type = ventpy.SingularityType.Exit
        p.singularities = [salida]
        labores.append(ventpy.AtkinsonCalculator.calculate(p, ventpy.AtmosphericParams(), 3000.0))
    return labores


_RESISTENCIAS = {"Branch P1": 0.2, "Branch P2": 0.8, "Return R": 0.1}

PIEZAS = {
    "sistema": lambda viz, **kw: viz.plot_system_curves(_RESISTENCIAS, 3600.0, fan_curve=_curva(),
                                                        **kw),
    "sistema_solo": lambda viz, **kw: viz.plot_system_curves(_RESISTENCIAS, 3600.0, **kw),
    "perdidas": lambda viz, **kw: viz.plot_pressure_losses(_red(), **kw),
    "perdidas_grande": lambda viz, **kw: viz.plot_pressure_losses(_red_grande(), **kw),
    "perdidas_labores": lambda viz, **kw: viz.plot_pressure_losses(_labores(), **kw),
    "red": lambda viz, **kw: viz.plot_network(_red(), color_by="q", **kw),
    "red_grande": lambda viz, **kw: viz.plot_network(_red_grande(), color_by="pressure", **kw),
    "perfil": lambda viz, **kw: viz.plot_pressure_profile(_red(), ["S", "A", "B", "S"], **kw),
}


def _todo(fig):
    return " ".join(t.get_text().replace("\n", " ") for t in _textos(fig)).replace("\u2009", "")


# --- Marco, temas e idiomas -----------------------------------------------------------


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
def test_marco_completo_y_colores_propios(viz, tema, pieza):
    propio = dict(primary="#5B2A86", accent="#E0A100", background="#FAF7FF")
    estilo = getattr(viz.VentPyStyle, tema)(**propio)
    fig, ax = PIEZAS[pieza](viz, style=estilo, lang="es")
    assert fig.get_facecolor() == to_rgba("#FAF7FF")
    assert fig.get_suptitle() and ax is fig._ventpy_frame.ax
    assert "VentPy" in [t.get_text() for t in _textos(fig)]
    usados = _colores(fig) | {to_rgba(l.get_color()) for a in fig.axes for l in a.get_lines()}
    usados |= {to_rgba(t.get_color()) for t in _textos(fig)}
    usados |= {to_rgba(p.get_edgecolor()) for a in fig.axes for p in a.patches}
    assert to_rgba("#5B2A86") in usados and to_rgba("#E0A100") in usados
    base = getattr(viz.VentPyStyle, tema)()
    assert to_rgba(base.accent) not in usados
    # ningún fondo blanco fijo: todo sale del estilo
    assert to_rgba("#FFFFFF") not in {p.get_facecolor() for p in ax.patches}
    for t in _textos(fig):
        caja = t.get_bbox_patch()
        assert caja is None or caja.get_facecolor()[:3] != (1.0, 1.0, 1.0), t.get_text()


@pytest.mark.parametrize("tema", ["report", "editorial"])
@pytest.mark.parametrize("pieza", sorted(PIEZAS))
def test_ingles_por_defecto_y_cifras_en_sans(viz, tema, pieza):
    from test_english_only import spanish_hits
    dejavu = dict(font_family=("DejaVu Sans",), serif_family=("DejaVu Serif",))
    estilo = getattr(viz.VentPyStyle, tema)(**dejavu)
    fig, _ = PIEZAS[pieza](viz, style=estilo)
    textos = _textos(fig)
    # los nombres de ramales y labores los pone quien llama (aquí, en español)
    propios = [t.get_text() for t in textos if not any(
        s in t.get_text() for s in ("Galería", "Chimenea", "Rampa", "Cruce", "Retorno", "Pique",
                                    "superficie"))]
    assert spanish_hits(" ".join(propios)) == []
    for t in textos:
        if any(c.isdecimal() for c in t.get_text()):
            assert t.get_fontname() == "DejaVu Sans", t.get_text()
    es, _ = PIEZAS[pieza](viz, style=estilo, lang="es")
    assert len(_textos(es)) == len(textos)


def test_con_ax_no_hay_marco(viz):
    estilo = viz.VentPyStyle.editorial(accent="#E0A100")
    fig, ejes = plt.subplots(2, 3, figsize=(15, 8))
    ejes = list(ejes.flat)
    viz.plot_system_curves(_RESISTENCIAS, 3600.0, fan_curve=_curva(), style=estilo, ax=ejes[0])
    viz.plot_pressure_losses(_labores(), style=estilo, ax=ejes[1])
    viz.plot_pressure_profile(_red(), ["S", "A", "B", "S"], style=estilo, ax=ejes[2])
    f, a = viz.plot_network(_red(), style=estilo, ax=ejes[3])
    assert f is fig and a is ejes[3]
    assert not hasattr(fig, "_ventpy_frame")
    assert [e.get_title() for e in ejes[:4]] == ["System curves", "Pressure drop by branch",
                                                 "Pressure profile", "Ventilation network"]
    assert ejes[0].get_legend() is not None or len(ejes[0].get_lines()) == 4
    antes = len(fig.axes)
    viz.plot_pressure_losses(_red(), style=estilo, ax=ejes[4])   # Pareto: suma su eje gemelo
    assert len(fig.axes) == antes + 1
    assert "'white'" not in inspect.getsource(viz.red)


# --- La cifra clave de cada gráfico ---------------------------------------------------


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_red_cifras_y_estado(viz, tema):
    estilo = getattr(viz.VentPyStyle, tema)()
    r = _red()
    total = max(abs(b.q_m3min) for b in r.branches)
    fig, ax = viz.plot_network(r, color_by="q", style=estilo, lang="es")
    textos = _todo(fig)
    assert f"{total:.0f}" in textos and "Caudal total" in textos.replace("CAUDAL TOTAL",
                                                                         "Caudal total")
    assert {p.get_gid() for p in ax.patches} >= {"F", "P1", "P2", "R"}
    # el grosor sigue al caudal
    ancho = {p.get_gid(): p.get_linewidth() for p in ax.patches if p.get_gid()}
    assert ancho["F"] > ancho["P1"] > ancho["P2"]
    if tema == "report":
        assert "Convergió" in textos and str(r.iterations) in textos
    malo = _red(iteraciones=1)
    assert not malo.converged
    fig, _ = viz.plot_network(malo, style=estilo, lang="es")
    assert "no convergió" in fig.get_suptitle()
    if tema == "report":
        pildora = next(t for t in _textos(fig) if t.get_text() == "No convergió")
        assert pildora.get_bbox_patch().get_facecolor() == to_rgba(estilo.alert)


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_red_grande_todos_los_ramales_con_nombre(viz, tema):
    r = _red_grande()
    fig, ax = viz.plot_network(r, style=getattr(viz.VentPyStyle, tema)())
    nombres = [t.get_text() for t in ax.texts]
    for b in r.branches:
        assert b.branch_id in nombres
    assert nombres.count("superficie") == 2           # entrada y copia de salida


def test_perdidas_total_y_mayor_ramal(viz):
    r = _red()
    caidas = {b.branch_id: abs(b.pressure_drop_pa) for b in r.branches}
    mayor = max(caidas, key=caidas.get)
    fig, ax = viz.plot_pressure_losses(r, lang="es")
    textos = _todo(fig)
    assert "SUMA DE CAÍDAS" in textos and f"{sum(caidas.values()):.0f}" in textos
    assert "MAYOR PÉRDIDA" in textos and f"{caidas[mayor]:.0f}" in textos
    barras = {p.get_gid(): p.get_width() for p in ax.patches if p.get_gid()}
    assert barras == pytest.approx(caidas)
    # con `top` quedan solo los mayores
    fig, ax = viz.plot_pressure_losses(r, top=2)
    assert len([p for p in ax.patches if p.get_gid()]) == 2


def test_perdidas_labores_friccion_y_choque(viz):
    labores = _labores()
    for tema in ("report", "editorial"):
        fig, ax = viz.plot_pressure_losses(labores, style=getattr(viz.VentPyStyle, tema)())
        anchos = {p.get_gid(): p.get_width() for p in ax.patches if p.get_gid()}
        for r in labores:
            assert anchos[f"{r.airway_id}:friction"] + anchos[f"{r.airway_id}:shock"] == (
                pytest.approx(r.pressure_drop_pa))
        assert "Friction" in _todo(fig) and "Shock" in _todo(fig)


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_perfil_presion_maxima(viz, tema):
    r = _red()
    fig, ax = viz.plot_pressure_profile(r, ["S", "A", "B", "S"],
                                        style=getattr(viz.VentPyStyle, tema)(), lang="es")
    y = list(ax.get_lines()[0].get_ydata())
    textos = _todo(fig)
    assert "presión máxima" in textos.lower() and f"{max(y):.0f} Pa" in textos
    assert [t.get_text() for t in ax.get_xticklabels()] == ["S", "A", "B", "S"]
    # un recorrido sin ventilador solo baja: la cifra es la presión mínima
    fig, ax = viz.plot_pressure_profile(r, ["A", "B", "S"],
                                        style=getattr(viz.VentPyStyle, tema)(), lang="es")
    assert "presión mínima" in _todo(fig).lower()


@pytest.mark.parametrize("tema", ["report", "editorial"])
def test_sistema_cruce_con_el_ventilador(viz, tema):
    fig, ax = viz.plot_system_curves(_RESISTENCIAS, 3600.0, fan_curve=_curva(),
                                     style=getattr(viz.VentPyStyle, tema)())
    curva = _curva()
    cruces = [l for l in ax.get_lines() if l.get_gid() == "crossing"]
    assert len(cruces) == 3
    for l in cruces:
        q, p = l.get_xdata()[0], l.get_ydata()[0]
        assert ventpy.FanCalculator.pressure_at(curva, float(q), 1.2) == pytest.approx(p, rel=0.02)
        assert f"{q:.0f}" in _todo(fig)
    # sin ventilador, la presión que pide la mayor resistencia al caudal máximo
    fig, ax = viz.plot_system_curves(_RESISTENCIAS, 3600.0, style=getattr(viz.VentPyStyle, tema)())
    assert not [l for l in ax.get_lines() if l.get_gid() == "crossing"]
    if tema == "report":
        assert f"{0.8 * 60 ** 2:.0f}" in _todo(fig)


def test_perdidas_con_muchos_ramales_muestra_los_doce_mayores(viz):
    red = _red_grande()
    fig, ax = viz.plot_pressure_losses(red)
    barras = [p for p in ax.patches if p.get_gid()]
    assert len(barras) == 12
    assert "the 12 largest are shown" in _todo(fig)
    fig, ax = viz.plot_pressure_losses(red, top=16)
    assert len([p for p in ax.patches if p.get_gid()]) == 16
