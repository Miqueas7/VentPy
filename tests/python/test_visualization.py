"""Pruebas de los gráficos: lo dibujado debe coincidir con lo que calcula VentPy."""

import importlib.util

import pytest

pytestmark = pytest.mark.skipif(
    importlib.util.find_spec("matplotlib") is None, reason="matplotlib no instalado"
)

if importlib.util.find_spec("matplotlib") is not None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.image as mpimg
    import matplotlib.pyplot as plt

import ventpy
from ventpy import RegulatoryStandard


@pytest.fixture(autouse=True)
def _cerrar_figuras():
    yield
    plt.close("all")


@pytest.fixture
def viz():
    from ventpy import visualization

    return visualization


# --- Base común ---------------------------------------------------------------


def test_reexporta_api_anterior(viz):
    for nombre in ("plot_flow_comparison", "VentPyStyle", "savefig", "HAS_MATPLOTLIB",
                   "DEFAULT_STYLE", "create_dashboard", "generate_html_report"):
        assert hasattr(viz, nombre), nombre
        assert nombre in viz.__all__ or nombre == "HAS_MATPLOTLIB"


def test_savefig_width_cm_conserva_proporcion(viz, tmp_path):
    fig = plt.figure(figsize=(6, 8))
    fig.add_subplot().plot([0, 1], [0, 1])
    destino = tmp_path / "a.png"
    viz.savefig(str(destino), fig=fig, width_cm=16, dpi=100, bbox_inches=None)
    alto, ancho = mpimg.imread(str(destino)).shape[:2]
    assert ancho / alto == pytest.approx(6 / 8, rel=0.02)
    assert ancho == pytest.approx(16 / 2.54 * 100, abs=2)


def test_standard_label(viz):
    assert [viz.standard_label(s) for s in viz.ALL_STANDARDS] == [
        "Perú", "Chile", "Colombia", "México"]
    assert viz.ALL_STANDARDS[0] == RegulatoryStandard.DS024_Peru


# --- Demanda, personal y diésel -------------------------------------------------


def _entrada_base(num_workers=20, face_area_m2=16.0):
    vi = ventpy.VentilationInput()
    vi.zone_type = ventpy.ZoneType.GeneralMine
    vi.num_workers = num_workers
    vi.face_area_m2 = face_area_m2
    vi.altitude_masl = 4000.0
    vi.hot_levels = 0
    return vi


def test_extract_incluye_anexo_38(viz):
    vi = _entrada_base()
    vi.production_t_per_shift = 100.0
    vi.timber_consumption_pct = 30.0
    r = ventpy.VentilationGovernor(ventpy.RegulatoryConfig.peru()).calculate_total_demand(vi)
    datos = viz.extract_flow_data(r)
    assert datos["timber"] == r.q_timber_m3min > 0
    assert datos["temperature"] == r.q_temperature_m3min
    etiquetas = viz.get_flow_labels()
    assert etiquetas["timber"] == "Madera (Q_Ma)"
    assert etiquetas["diesel"] == "Diésel (Q_Eq)"
    fig, ax = viz.plot_flow_comparison(r)
    assert "Madera (Q_Ma)" in [t.get_text() for t in ax.get_xticklabels()]


def _linea(ax, etiqueta):
    return next(l for l in ax.get_lines() if l.get_label() == etiqueta)


def test_altitud_usa_la_libreria(viz):
    fig, axes = viz.plot_altitude_corrections(num_points=51)
    turbo = _linea(axes[1, 0], "Turboalimentado")
    i = list(turbo.get_xdata()).index(4000.0)
    assert turbo.get_ydata()[i] == pytest.approx(
        100 * ventpy.calculate_diesel_derate_factor(4000.0, True), abs=1e-9)
    natural = _linea(axes[1, 0], "Aspiración natural")
    assert natural.get_ydata()[i] == pytest.approx(
        100 * ventpy.calculate_diesel_derate_factor(4000.0, False), abs=1e-9)
    densidad = _linea(axes[0, 0], "Densidad ρ/ρ₀")
    assert densidad.get_ydata()[i] == pytest.approx(ventpy.calculate_density_ratio(4000.0))
    o2 = axes[1, 1].get_lines()[0]
    assert o2.get_ydata()[i] == pytest.approx(ventpy.calculate_o2_partial_pressure_kpa(4000.0))


def test_html_nombra_la_norma_del_resultado(viz):
    chile = ventpy.RegulatoryConfig.chile()
    r = ventpy.VentilationGovernor(chile).calculate_total_demand(_entrada_base())
    html = viz.generate_html_report(r, include_charts=False)
    assert f"<strong>Normativa:</strong> {chile.standard_name}" in html
    assert "Normativa:</strong> DS 024" not in html
    fig, axes = viz.create_dashboard(r)
    textos = " ".join(t.get_text() for t in axes[3].texts)
    assert f"Normativa: {chile.standard_name}" in textos
    assert "Normativa: DS 024" not in textos


def test_personal_por_altitud_sigue_escalones(viz):
    fig, ax = viz.plot_personnel_flow_vs_altitude()
    assert len(ax.get_lines()) == 4
    peru = _linea(ax, "Perú")
    x, y = list(peru.get_xdata()), list(peru.get_ydata())
    assert y[x.index(0.0)] == 3.0 and y[x.index(4500.0)] == 6.0
    assert set(_linea(ax, "México").get_ydata()) == {
        ventpy.calculate_personnel_flow(1, 0.0, ventpy.RegulatoryConfig.mexico()).flow_per_person_base}


def test_diesel_por_hp(viz):
    fig, ax = viz.plot_diesel_flow(hp_range=(100.0, 1000.0), num_points=10)
    chile = _linea(ax, "Chile")
    x = list(chile.get_xdata())
    flota = ventpy.DieselFleet()
    flota.add_equipment("EQ", 500.0, 1.0, 1.0)
    assert chile.get_ydata()[x.index(500.0)] == ventpy.calculate_diesel_flow(
        flota, ventpy.RegulatoryConfig.chile()).q_diesel


def _builder(p):
    return _entrada_base(num_workers=int(round(p["num_workers"])), face_area_m2=p["face_area_m2"])


def test_sensibilidad_ordena_por_amplitud(viz):
    cfg = ventpy.RegulatoryConfig.peru()
    base = {"num_workers": 40.0, "face_area_m2": 16.0}
    fig, ax = viz.plot_demand_sensitivity(_builder, base, cfg, variation=0.25)
    gov = ventpy.VentilationGovernor(cfg)

    def q(**cambio):
        return gov.calculate_total_demand(_builder({**base, **cambio})).q_total_m3min

    q0 = q()
    extremos = {k: (q(**{k: v * 0.75}), q(**{k: v * 1.25})) for k, v in base.items()}
    amplitud = {k: abs(b - a) for k, (a, b) in extremos.items()}
    etiquetas = [t.get_text() for t in ax.get_yticklabels()]
    assert etiquetas[-1] == max(amplitud, key=amplitud.get)   # la mayor arriba
    tramos = {}
    for barra in ax.patches:   # dos semibarras por variable: al bajar y al subir
        clave = etiquetas[round(barra.get_y() + barra.get_height() / 2)]
        tramos.setdefault(clave, []).extend([barra.get_x(), barra.get_x() + barra.get_width()])
    assert set(tramos) == set(base)
    for clave, xs in tramos.items():
        assert min(xs) == pytest.approx(min(q0, *extremos[clave]))
        assert max(xs) == pytest.approx(max(q0, *extremos[clave]))


def test_sensibilidad_variacion_invalida(viz):
    cfg = ventpy.RegulatoryConfig.peru()
    with pytest.raises(ValueError):
        viz.plot_demand_sensitivity(_builder, {"num_workers": 10.0, "face_area_m2": 9.0}, cfg,
                                    variation=1.5)
    with pytest.raises(ValueError):
        viz.plot_demand_sensitivity(_builder, {}, cfg)


def _sin_superposicion(fig, cita):
    """La cita al pie no se monta sobre ningún eje (incluidas sus etiquetas)."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    caja = cita.get_window_extent(r)
    for ax in fig.axes:
        assert not caja.overlaps(ax.get_tightbbox(r)), ax.get_title()


def test_cita_no_tapa_el_eje_ni_al_cambiar_el_ancho(viz, tmp_path):
    fig, ax = viz.plot_diesel_flow(num_points=5)
    cita = fig._ventpy_cita[1]
    _sin_superposicion(fig, cita)
    viz.savefig(str(tmp_path / "d.png"), fig=fig, width_cm=16, dpi=80)
    _sin_superposicion(fig, cita)
