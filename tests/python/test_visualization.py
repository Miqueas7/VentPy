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
    assert [viz.standard_label(s, lang="es") for s in viz.ALL_STANDARDS] == [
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
    etiquetas = viz.get_flow_labels(lang="es")
    assert etiquetas["timber"] == "Madera (Q_Ma)"
    assert etiquetas["diesel"] == "Diésel (Q_Eq)"
    fig, ax = viz.plot_flow_comparison(r, lang="es")
    # barras horizontales: una fila por término, con su nombre y su símbolo
    assert {"Madera", "Q_Ma"} <= set(_textos_de(ax))


def _textos_de(*ejes):
    """Textos dibujados en esos ejes, con los saltos de línea como espacios."""
    return [t.get_text().replace("\n", " ") for ax in ejes for t in ax.texts]


def _linea(ax, etiqueta):
    return next(l for l in ax.get_lines() if l.get_label() == etiqueta)


def test_altitud_usa_la_libreria(viz):
    fig, axes = viz.plot_altitude_corrections(num_points=51, lang="es")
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
    assert f"<strong>Standard:</strong> {chile.standard_name}" in html
    assert "Standard:</strong> DS 024" not in html
    assert f"<strong>Normativa:</strong> {chile.standard_name}" in viz.generate_html_report(
        r, include_charts=False, lang="es")
    fig, axes = viz.create_dashboard(r)
    textos = " ".join(_textos_de(*axes))
    assert f"Standard: {chile.standard_name}" in textos
    assert "Standard: DS 024" not in textos
    fig, axes = viz.create_dashboard(r, lang="es")
    assert f"Normativa: {chile.standard_name}" in " ".join(_textos_de(*axes))


def test_personal_por_altitud_sigue_escalones(viz):
    fig, ax = viz.plot_personnel_flow_vs_altitude(lang="es")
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
    marco = getattr(fig, "_ventpy_frame", None)
    for ax in fig.axes:
        if marco is not None and ax is marco.canvas:   # el lienzo del marco lleva la propia cita
            continue
        assert not caja.overlaps(ax.get_tightbbox(r)), ax.get_title()


def test_cita_no_tapa_el_eje_ni_al_cambiar_el_ancho(viz, tmp_path):
    fig, ax = viz.plot_diesel_flow(num_points=5)
    cita = fig._ventpy_cita[1]
    _sin_superposicion(fig, cita)
    viz.savefig(str(tmp_path / "d.png"), fig=fig, width_cm=16, dpi=80)
    _sin_superposicion(fig, fig._ventpy_cita[1])   # el marco vuelve a escribir la cita


# --- Criterios por separado y gases --------------------------------------------


def _voladura():
    bp = ventpy.BlastingParams()
    bp.explosive_kg = 100.0
    bp.dilution_time_min = 30.0
    return bp


def test_voladura_restaura_params_y_coincide(viz):
    cfg = ventpy.RegulatoryConfig.peru()
    bp = _voladura()
    bp.dilution_time_min = 45.0
    fig, ax = viz.plot_blasting_flow_vs_time(bp, cfg, lang="es")
    assert bp.dilution_time_min == 45.0
    linea = _linea(ax, "Q voladura")
    x = list(linea.get_xdata())
    bp2 = _voladura()
    assert linea.get_ydata()[x.index(30.0)] == ventpy.calculate_blasting_flow(bp2, cfg).q_blasting
    assert max(x) == 2 * cfg.max_dilution_time


def test_voladura_omite_punto_invalido(viz):
    bp = _voladura()
    with pytest.warns(UserWarning):
        fig, ax = viz.plot_blasting_flow_vs_time(bp, ventpy.RegulatoryConfig.peru(),
                                                 times_min=[0.0, 30.0])
    assert list(_linea(ax, "Q blasting").get_xdata()) == [30.0]
    assert bp.dilution_time_min == 30.0


def _polvo():
    dp = ventpy.DustParams()
    dp.dust_generation_rate_mg_s = 50.0
    dp.silica_content_percent = 5.0
    return dp


def test_polvo_silice_por_norma(viz):
    dp = _polvo()
    fig, (ax_ef, ax_si) = viz.plot_dust_flow(dp, ventpy.RegulatoryConfig.peru(), lang="es")
    assert dp.silica_content_percent == 5.0 and dp.suppression_efficiency == 0.7
    assert len(ax_si.get_lines()) == 4
    peru = _linea(ax_si, "Perú")
    x = list(peru.get_xdata())
    ref = _polvo()
    ref.silica_content_percent = 8.0
    assert peru.get_ydata()[x.index(8.0)] == ventpy.calculate_dust_flow(
        ref, ventpy.RegulatoryConfig.peru()).q_dust


def _termico():
    tp = ventpy.ThermalParams()
    tp.virgin_rock_temp_c = 35.0
    tp.depth_below_surface_m = 800.0
    tp.heat_from_equipment_kw = 200.0
    return tp


def test_termico_x_es_temperatura_de_ingreso(viz):
    cfg = ventpy.RegulatoryConfig.peru()
    tp, atm = _termico(), ventpy.AtmosphericParams()
    atm.altitude_masl = 3000.0
    fig, ax = viz.plot_thermal_flow_vs_temperature(tp, atm, cfg, temps_c=[14.0, 16.0, 18.0])
    assert atm.dry_bulb_temp_c == 20.0
    linea = ax.get_lines()[0]
    esperado = []
    for t in (14.0, 16.0, 18.0):
        a = ventpy.AtmosphericParams()
        a.altitude_masl, a.dry_bulb_temp_c = 3000.0, t
        esperado.append(ventpy.calculate_thermal_flow(_termico(), a, cfg))
    assert list(linea.get_xdata()) == [r.inlet_temp_c for r in esperado]
    assert list(linea.get_ydata()) == [r.q_thermal for r in esperado]


def test_fugas_restaura_y_ventilador_mayor_que_frente(viz):
    vi = _entrada_base()
    vi.leakage_factor = 0.15
    fig, ax = viz.plot_leakage(vi, ventpy.RegulatoryConfig.peru(), lang="es")
    assert vi.leakage_factor == 0.15
    ventilador = _linea(ax, "Q en el ventilador").get_ydata()
    frente = _linea(ax, "Q requerido").get_ydata()
    assert all(a >= b for a, b in zip(ventilador, frente))
    assert ventilador[0] == pytest.approx(frente[0])   # sin fugas coinciden


def test_gases_alturas_y_unidades(viz):
    fig, axes = viz.plot_gas_limits()
    unidades = {g.unit for g in ventpy.gas_limits(RegulatoryStandard.DS024_Peru)}
    assert len(axes) == len(unidades)
    co_peru = ventpy.lmp_for(RegulatoryStandard.DS024_Peru, ventpy.GasType.CO).twa_8h
    # con el marco, cada límite es una celda: su cifra y una barra relativa al mayor del gas
    celdas = [p for p in axes[0].patches if p.get_label() == "Peru:CO"]
    assert len(celdas) == 1 and f"{co_peru:g}" in [t.get_text() for t in axes[0].texts]
    with pytest.raises(ValueError):
        viz.plot_gas_limits(limit="xx")


def _avisos_del_nucleo_en_ingles(viz, monkeypatch):
    """El gráfico reconoce el aviso del núcleo por su texto en inglés. El binario con que
    corren estas pruebas puede emitirlo aún en español, así que se le entrega una copia del
    resultado con el aviso ya en inglés."""
    import types
    real = viz.criterios.calculate_thermal_flow

    def simulado(params, atm, config):
        r = real(params, atm, config)
        return types.SimpleNamespace(
            inlet_temp_c=r.inlet_temp_c, q_thermal=r.q_thermal, regulation_ref=r.regulation_ref,
            warnings=[w.replace("INFACTIBLE", "INFEASIBLE") for w in r.warnings])

    monkeypatch.setattr(viz.criterios, "calculate_thermal_flow", simulado)


def test_termico_no_alcanzable_no_se_dibuja_como_cero(viz, monkeypatch):
    _avisos_del_nucleo_en_ingles(viz, monkeypatch)
    cfg = ventpy.RegulatoryConfig.peru()
    atm = ventpy.AtmosphericParams()
    atm.altitude_masl = 3000.0
    fig, ax = viz.plot_thermal_flow_vs_temperature(_termico(), atm, cfg)
    assert 0.0 not in list(ax.get_lines()[0].get_ydata())
    assert any(p.get_label() == "Not achievable by ventilation" for p in ax.patches)
    fig, ax = viz.plot_thermal_flow_vs_temperature(_termico(), atm, cfg, lang="es")
    assert any(p.get_label() == "No alcanzable por ventilación" for p in ax.patches)


def test_cita_sin_notas_entre_corchetes(viz):
    fig, ax = viz.plot_blasting_flow_vs_time(_voladura(), ventpy.RegulatoryConfig.peru())
    texto = fig._ventpy_cita[0]
    assert "DS 024-2016-EM, Art. 240" in texto
    assert "[" not in texto


# --- Ventilador y ducto ---------------------------------------------------------


def _curva_pico():
    c = ventpy.FanCurve()
    c.fan_id = "PICO"
    pts = []
    for q, p in [(600.0, 1500.0), (1200.0, 2000.0), (1800.0, 1900.0),
                 (2400.0, 1200.0), (3000.0, 400.0)]:
        fp = ventpy.FanCurvePoint()
        fp.q_m3min, fp.pressure_pa = q, p
        pts.append(fp)
    c.points = pts
    return c


def _atm(altitud):
    a = ventpy.AtmosphericParams()
    a.altitude_masl = altitud
    return a


def test_ventilador_punto_y_curva_de_sitio(viz):
    curva = _curva_pico()
    r = ventpy.FanCalculator.operating_point(curva, 0.5, _atm(4000.0))
    fig, ax = viz.plot_fan_operating_point(curva, r, r_system_ns2m8=0.5, lang="es")
    punto = _linea(ax, "Punto de operación")
    assert (punto.get_xdata()[0], punto.get_ydata()[0]) == (r.q_m3min, r.pressure_pa)
    sitio = _linea(ax, f"Curva a {r.air_density_kg_m3:.3f} kg/m³")
    x = list(sitio.get_xdata())
    assert sitio.get_ydata()[x.index(1800.0)] == pytest.approx(
        ventpy.FanCalculator.pressure_at(curva, 1800.0, r.air_density_kg_m3))
    sistema = _linea(ax, "Sistema (R = 0.5)")
    xs, ys = sistema.get_xdata(), sistema.get_ydata()
    assert ys[-1] == pytest.approx(0.5 * (xs[-1] / 60) ** 2)


def test_ventilador_altitud_baja_la_presion(viz):
    fig, ax = viz.plot_fan_altitude(_curva_pico(), altitudes_masl=(0, 4000), lang="es")
    baja, alta = _linea(ax, "0 msnm").get_ydata(), _linea(ax, "4000 msnm").get_ydata()
    assert all(a < b for a, b in zip(alta, baja))


def _ducto():
    p = ventpy.DuctSizingParams()
    p.q_m3min = 1200.0
    p.length_m = 400.0
    p.duct_lining = ventpy.AirwayLining.DuctFlexibleSpiral
    p.max_velocity_mps = 25.0
    e = ventpy.EconomicParams()
    e.energy_cost_per_kwh = 0.12
    e.duct_cost_per_m_per_m_diam = 40.0
    e.operating_hours = 4000.0
    e.fan_efficiency = 0.65
    return p, e


def test_ducto_marca_elegido_y_rechazados(viz):
    p, e = _ducto()
    r = ventpy.DuctSizingCalculator.calculate_full(p, ventpy.AtmosphericParams(), e)
    fig, (ax_cost, ax_hyd) = viz.plot_duct_options(r)
    # los costos van en líneas (energía, capital y total), una marca por diámetro
    energia = _linea(ax_cost, "Energy")
    assert list(energia.get_ydata()) == pytest.approx([op.energy_cost for op in r.options])
    # las rechazadas van atenuadas (marca hueca), sin rayado
    assert not any(p.get_hatch() for ax in fig.axes for p in ax.patches)
    from matplotlib.colors import to_rgba
    marcas = [l for l in ax_hyd.get_lines() if l.get_label() == "_options"]
    assert len(marcas) == len(r.options)
    huecas = [to_rgba(m.get_markerfacecolor()) == to_rgba(viz.DEFAULT_STYLE.surface)
              for m in marcas]
    assert huecas == [bool(op.rejection_reason) for op in r.options]
    assert any(f"{r.selected_diameter_m:.2f} m" in t.get_text() for t in ax_cost.texts)


def test_ducto_tecnico_sin_costos(viz):
    p, _ = _ducto()
    r = ventpy.DuctSizingCalculator.calculate(p, ventpy.AtmosphericParams())
    fig, (ax_cost, ax_hyd) = viz.plot_duct_options(r, lang="es")
    assert "Selección técnica: sin costos" in [t.get_text() for t in ax_cost.texts]
    velocidad = ax_hyd.get_lines()[0]
    assert list(velocidad.get_ydata()) == [op.velocity_mps for op in r.options]


# --- Cobertura y balance por año ------------------------------------------------


def _zona(nombre, q=None, velocidades=()):
    vi = ventpy.VentilationInput()
    vi.zone_type = ventpy.ZoneType.DevelopmentFace
    vi.num_workers = 10
    vi.altitude_masl = 4200.0
    vi.face_area_m2 = 12.0   # requerido = 12 m2 x 20 m/min x 1.15 = 276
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


def test_cobertura_colores_por_estado(viz):
    from matplotlib.colors import to_rgba
    r = ventpy.CoverageCalculator.analyze_survey(
        [_zona("Rampa 4200", 350.0), _zona("Frente N-02", 210.0)], ventpy.RegulatoryConfig.peru())
    fig, ax = viz.plot_coverage(r)
    # con el marco: una barra horizontal por zona (lo medido) y una marca en lo requerido
    medido = [p for p in ax.patches if p.get_label() in ("Rampa 4200", "Frente N-02")]
    requerido = [l.get_xdata()[0] for l in ax.get_lines() if l.get_label() == "Required"]
    assert requerido == [z.q_required_m3min for z in r.zones]
    assert [b.get_width() for b in medido] == pytest.approx(
        [z.q_measured_m3min for z in r.zones])
    frente = medido[1]
    assert not r.zones[1].compliant
    assert frente.get_facecolor() == to_rgba(viz.DEFAULT_STYLE.status_colors["deficit"])
    z0 = r.zones[0]
    assert z0.compliant and not z0.near_deficit_warning and not z0.overventilated
    assert medido[0].get_facecolor() == to_rgba(viz.DEFAULT_STYLE.status_colors["ok"])


def test_estaciones_franja_de_la_norma(viz):
    chile = ventpy.RegulatoryConfig.chile()
    r = ventpy.CoverageCalculator.analyze_survey(
        [_zona("Tajo", velocidades=[25.0, 10.0, 200.0])], chile)
    fig, ax = viz.plot_station_velocities(r, chile, lang="es")
    franja = next(p for p in ax.patches if p.get_label().startswith("Rango"))
    # con el marco la velocidad va en el eje horizontal: una fila por zona
    x0, x1 = franja.get_x(), franja.get_x() + franja.get_width()
    assert (x0, x1) == ventpy.CoverageCalculator.velocity_limits(ventpy.CoverageParams(), chile)
    puntos = ax.collections[0]
    assert list(puntos.get_offsets()[:, 0]) == [25.0, 10.0, 200.0]
    assert [t.get_text() for t in ax.texts] == ["Tajo", "E1 25", "E2 ▼ 10", "E3 ▲ 200"]


def test_estaciones_mexico_sin_maximo(viz):
    mexico = ventpy.RegulatoryConfig.mexico()
    r = ventpy.CoverageCalculator.analyze_survey([_zona("Tajo", velocidades=[25.0])], mexico)
    fig, ax = viz.plot_station_velocities(r, mexico)
    assert all(abs(p.get_height()) < 1e6 for p in ax.patches)


def test_balance_porcentaje_y_validaciones(viz):
    fig, (ax_q, ax_pct) = viz.plot_balance_by_year(
        [2027, 2028, 2029], [100, 200, 300], [101, 190, 330], target_range=(100, 105), lang="es")
    cobertura = _linea(ax_pct, "Cobertura")
    assert list(cobertura.get_ydata()) == pytest.approx([101.0, 95.0, 110.0])
    with pytest.raises(ValueError):
        viz.plot_balance_by_year([2027, 2028], [100, 200, 300], [1, 2, 3])
    with pytest.raises(ValueError):
        viz.plot_balance_by_year([2027], [0], [10])


# --- Resistencia, red y perfil de presión ---------------------------------------


def _ramal(i, desde, hasta, r=None, fan=0.0, airway=None):
    b = ventpy.NetworkBranch()
    b.branch_id, b.from_node, b.to_node, b.fan_pressure_pa = i, desde, hasta, fan
    if airway is not None:
        b.airway = airway
    else:
        b.r_manual = r
    return b


def _red_dos_mallas():
    d = ventpy.NetworkDefinition()
    d.branches = [_ramal("F", "S", "A", 0.05, 500.0), _ramal("P1", "A", "B", 0.2),
                  _ramal("P2", "A", "B", 0.8), _ramal("R", "B", "S", 0.1)]
    return ventpy.NetworkSolver.solve(d, ventpy.AtmosphericParams())


def _galeria():
    p = ventpy.AirwayParams()
    p.airway_id, p.length_m, p.perimeter_m, p.area_m2 = "GAL", 100.0, 15.0, 14.0
    p.lining, p.atkinson_k = ventpy.AirwayLining.Manual, 0.012
    return p


def _red_galeria_chile():
    atm = ventpy.AtmosphericParams()
    r_gal = ventpy.AtkinsonCalculator.calculate_resistance(_galeria(), atm).r_total
    d = ventpy.NetworkDefinition()
    d.branches = [_ramal("FAN", "S", "A", 0.001, (r_gal + 0.001) * (2800.0 / 60.0) ** 2),
                  _ramal("GAL", "A", "S", airway=_galeria())]
    sp = ventpy.SolverParams()
    sp.tolerance_m3min, sp.max_iterations = 0.006, 1000
    return ventpy.NetworkSolver.solve(d, atm, sp, ventpy.RegulatoryConfig.chile())


def test_curvas_sistema_formula(viz):
    fig, ax = viz.plot_system_curves({"Galería": 0.02}, q_max_m3min=1200.0)
    linea = _linea(ax, "Galería (R = 0.02)")
    assert linea.get_ydata()[-1] == pytest.approx(0.02 * 20 ** 2)
    with pytest.raises(ValueError):
        viz.plot_system_curves({"Mala": 0.0}, q_max_m3min=1200.0)
    with pytest.raises(ValueError):
        viz.plot_system_curves({"Galería": 0.02}, q_max_m3min=0.0)


def test_perdidas_pareto_ordenado(viz):
    r = _red_dos_mallas()
    fig, ax = viz.plot_pressure_losses(r, lang="es")
    # con el marco, una fila por ramal: barras horizontales, de arriba abajo
    barras = sorted((p for p in ax.patches if p.get_gid()), key=lambda p: p.get_y())
    alturas = [b.get_width() for b in barras]
    assert alturas == sorted(alturas, reverse=True)
    assert sorted(alturas) == pytest.approx(sorted(abs(b.pressure_drop_pa) for b in r.branches))
    acumulado = _linea(fig.axes[2], "% acumulado").get_xdata()
    assert acumulado[-1] == pytest.approx(100.0, abs=1e-9)


def test_perdidas_friccion_y_choque(viz):
    p = _galeria()
    salida = ventpy.AirwaySingularity()
    salida.type = ventpy.SingularityType.Exit
    p.singularities = [salida]
    r = ventpy.AtkinsonCalculator.calculate(p, ventpy.AtmosphericParams(), 3000.0)
    fig, ax = viz.plot_pressure_losses([r])
    friccion = next(p for p in ax.patches if p.get_gid() == "GAL:friction")
    choque = next(p for p in ax.patches if p.get_gid() == "GAL:shock")
    assert friccion.get_width() + choque.get_width() == pytest.approx(r.pressure_drop_pa)
    assert choque.get_width() > 0


def test_red_ramal_con_aviso_en_rojo(viz):
    from matplotlib.colors import to_rgba
    r = _red_galeria_chile()
    fig, ax = viz.plot_network(r)
    rojo = to_rgba(viz.DEFAULT_STYLE.status_colors["deficit"])
    gal = next(p for p in ax.patches if p.get_gid() == "GAL")
    fan = next(p for p in ax.patches if p.get_gid() == "FAN")
    assert gal.get_linestyle() == "--" and fan.get_linestyle() == "-"
    assert gal.get_edgecolor() != rojo          # conserva el color de su velocidad
    etiqueta = next(t for t in ax.texts if t.get_text() == "GAL")
    assert to_rgba(etiqueta.get_color()) == rojo
    with pytest.raises(ValueError):
        viz.plot_network(r, color_by="xx")
    with pytest.raises(ValueError, match="'A'"):
        viz.plot_network(r, coordinates={"S": (0.0, 0.0)})


def test_red_sin_area_va_en_gris_y_no_convergida(viz):
    from matplotlib.colors import to_rgba
    d = ventpy.NetworkDefinition()
    d.branches = [_ramal("F", "S", "A", 0.05, 500.0), _ramal("P1", "A", "B", 0.2),
                  _ramal("P2", "A", "B", 0.8), _ramal("R", "B", "S", 0.1)]
    sp = ventpy.SolverParams()
    sp.max_iterations = 1
    r = ventpy.NetworkSolver.solve(d, ventpy.AtmosphericParams(), sp)
    # con marco, el título es el de la figura
    assert "no convergió" in viz.plot_network(r, lang="es")[0].get_suptitle()
    fig, ax = viz.plot_network(r)
    assert "did not converge" in fig.get_suptitle()
    p1 = next(p for p in ax.patches if p.get_gid() == "P1")
    assert p1.get_edgecolor() == to_rgba(viz.DEFAULT_STYLE.neutral)


def test_perfil_serie_suma_caidas(viz):
    r = _red_dos_mallas()
    fig, ax = viz.plot_pressure_profile(r, ["S", "A", "B", "S"])
    por_id = {b.branch_id: b for b in r.branches}
    y = ax.get_lines()[0].get_ydata()
    assert y[0] == 0.0
    assert y[1] == pytest.approx(por_id["F"].fan_pressure_pa - por_id["F"].pressure_drop_pa)
    assert y[-1] == pytest.approx(por_id["F"].fan_pressure_pa - sum(
        por_id[k].pressure_drop_pa for k in ("F", "P1", "R")))
    with pytest.raises(ValueError, match="'A'.*'Z'"):
        viz.plot_pressure_profile(r, ["S", "A", "Z"])
    with pytest.raises(ValueError):
        viz.plot_pressure_profile(r, ["S"])


def test_red_capas_siguen_el_flujo_y_la_salida_va_a_la_derecha(viz):
    r = _red_dos_mallas()
    fig, ax = viz.plot_network(r)
    nodos = {t.get_text(): t.get_position() for t in ax.texts if t.get_text() in "SAB"}
    # S entra por la izquierda; el retorno a S se dibuja en una copia a la derecha
    copias = [t.get_position() for t in ax.texts if t.get_text() == "S"]
    assert len(copias) == 2
    xs = sorted(p[0] for p in copias)
    assert xs[0] < nodos["A"][0] < nodos["B"][0] < xs[1]


def test_red_ramal_casi_sin_flujo_no_alinea_los_nodos(viz):
    d = ventpy.NetworkDefinition()
    d.branches = [_ramal("F", "S", "N2", 0.05, 600.0), _ramal("GA", "N2", "N3", 0.2),
                  _ramal("GB", "N2", "N4", 0.2), _ramal("TA", "N3", "N5", 0.1),
                  _ramal("TB", "N4", "N5", 0.1), _ramal("CR", "N3", "N4", 5.0),
                  _ramal("R", "N5", "S", 0.05)]
    r = ventpy.NetworkSolver.solve(d, ventpy.AtmosphericParams())
    fig, ax = viz.plot_network(r)
    pos = {t.get_text(): t.get_position() for t in ax.texts if t.get_text().startswith("N")}
    assert pos["N3"][0] == pos["N4"][0]          # en paralelo: misma columna
    assert pos["N3"][1] != pos["N4"][1]


# --- Revisión final -------------------------------------------------------------


def test_ventilador_fuera_de_la_curva_no_revienta(viz):
    curva = _curva_pico()
    r = ventpy.FanCalculator.operating_point(curva, 50.0, _atm(4000.0))
    assert r.q_m3min == 0 and not r.in_curve_range
    # con marco, el título es el de la figura
    titulo = viz.plot_fan_operating_point(curva, r, lang="es")[0].get_suptitle()
    assert "fuera de la curva" in " ".join(titulo.split())   # el corte de línea depende de la letra
    fig, ax = viz.plot_fan_operating_point(curva, r)
    assert "outside the curve" in fig.get_suptitle()
    assert not any(l.get_label().startswith("System") for l in ax.get_lines())


def test_ducto_sin_opcion_viable_avisa(viz):
    p, _ = _ducto()
    p.max_velocity_mps = 0.5
    r = ventpy.DuctSizingCalculator.calculate(p, ventpy.AtmosphericParams())
    assert not r.feasible
    # el aviso de Python va en inglés; el texto dibujado, en el idioma pedido
    with pytest.warns(UserWarning, match="No feasible option"):
        fig, (ax_cost, ax_hyd) = viz.plot_duct_options(r, lang="es")
    textos = [t.get_text() for t in ax_cost.texts]
    assert "Sin opción viable" in textos
    assert "Selección técnica: sin costos" not in textos


def test_dos_graficos_en_una_figura_juntan_sus_citas(viz):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 5))
    viz.plot_personnel_flow_vs_altitude(standards=(RegulatoryStandard.DS024_Peru,), ax=a1)
    viz.plot_diesel_flow(num_points=5, standards=(RegulatoryStandard.NOM023_Mexico,), ax=a2)
    assert len(fig.texts) == 1
    texto = fig.texts[0].get_text().replace("\n", " ")
    assert "DS 024" in texto and "NOM-023" in texto
    _sin_superposicion(fig, fig.texts[0])


def test_polvo_omite_eficiencia_invalida(viz):
    dp = _polvo()
    with pytest.warns(UserWarning, match="skipped"):
        fig, (ax_ef, ax_si) = viz.plot_dust_flow(dp, ventpy.RegulatoryConfig.peru(),
                                                 efficiencies=[0.0, 0.5, 1.0])
    assert list(ax_ef.get_lines()[0].get_xdata()) == [0.0, 50.0]
    assert dp.suppression_efficiency == 0.7


def test_html_incluye_madera_y_temperatura(viz):
    vi = _entrada_base()
    vi.timber_consumption_pct = 30.0
    vi.production_t_per_shift = 100.0
    r = ventpy.VentilationGovernor(ventpy.RegulatoryConfig.peru()).calculate_total_demand(vi)
    assert r.q_timber_m3min > 0
    assert "Timber (Q_Ma)" in viz.generate_html_report(r)
    assert "Madera (Q_Ma)" in viz.generate_html_report(r, lang="es")


def test_velocidad_minima_aparece_cuando_gobierna(viz):
    # 1 trabajador en un tajeo de 12 m2: Q_Vel = 12 x 20 = 240 gobierna
    vi = ventpy.VentilationInput()
    vi.zone_type = ventpy.ZoneType.Stope
    vi.num_workers = 1
    vi.face_area_m2 = 12.0
    r = ventpy.VentilationGovernor(ventpy.RegulatoryConfig.peru()).calculate_total_demand(vi)
    assert r.governing_factor == "minimum air velocity (Q_Vel)"
    fig, ax = viz.plot_flow_comparison(r)
    assert {"Minimum velocity", "Q_Vel"} <= set(_textos_de(ax))
    assert "Velocidad mínima (Q_Vel)" in viz.generate_html_report(r, lang="es")
    # sin el término, la barra no aparece
    fig, ax = viz.plot_flow_comparison(
        ventpy.VentilationGovernor(ventpy.RegulatoryConfig.peru()).calculate_total_demand(
            _entrada_base()))
    assert "Minimum velocity" not in _textos_de(ax) and "Q_Vel" not in _textos_de(ax)


def test_el_termino_que_gobierna_se_destaca(viz):
    from matplotlib.colors import to_rgba
    estilo = viz.DEFAULT_STYLE
    acento, tenue = to_rgba(estilo.colors["governing"]), to_rgba(estilo.muted_color)

    def colores(resultado):
        # cada barra lleva de etiqueta el nombre de su término; las pistas no tienen
        fig, ax = viz.plot_flow_comparison(resultado)
        return {b.get_label(): b.get_facecolor() for b in ax.patches
                if not b.get_label().startswith("_")}, ax

    # gobierna la velocidad mínima: solo esa barra lleva el acento
    vi = ventpy.VentilationInput()
    vi.zone_type, vi.num_workers, vi.face_area_m2 = ventpy.ZoneType.Stope, 1, 12.0
    r = ventpy.VentilationGovernor(ventpy.RegulatoryConfig.peru()).calculate_total_demand(vi)
    barras, ax = colores(r)
    assert barras["Minimum velocity (Q_Vel)"] == acento
    assert barras["Personnel (Q_Per)"] == tenue
    # la marca dice cuánto gobierna y el panel lateral, qué término
    assert f"governs {r.q_governing_m3min:.1f}" in _textos_de(ax)
    assert "Q_Vel" in _textos_de(ax.figure.axes[0])
    # y la distribución muestra ese término, no los que no gobiernan
    fig, ax = viz.plot_flow_breakdown(r)
    # (con el marco, el nombre y el símbolo de cada término van en textos separados)
    assert [t.get_text() for t in ax.texts if "Q_" in t.get_text()] == ["Q_Vel"]
    assert "Minimum velocity" in _textos_de(ax) and "Personnel" not in _textos_de(ax)
    # gobierna la suma personal + diésel: las dos barras, y la velocidad queda tenue
    vi.num_workers = 15
    flota = ventpy.DieselFleet()
    flota.add_equipment("Scoop", 150.0, 0.85, 0.70)
    vi.diesel_fleet = flota
    r = ventpy.VentilationGovernor(ventpy.RegulatoryConfig.peru()).calculate_total_demand(vi)
    assert r.q_governing_m3min == r.q_personnel_m3min + r.q_diesel_m3min
    barras, ax = colores(r)
    assert barras["Personnel (Q_Per)"] == barras["Diesel (Q_Eq)"] == acento
    assert barras["Minimum velocity (Q_Vel)"] == tenue
    assert viz.demanda._governing_terms({"governing": 0.0, "personnel": 5.0}) == []


def test_los_nombres_junto_a_las_lineas_no_se_pisan(viz):
    separadas = viz._base._spread([10.0, 10.0, 11.0, 80.0], gap=12.0, low=0.0, high=100.0)
    assert all(b - a >= 12.0 - 1e-6 for a, b in zip(sorted(separadas), sorted(separadas)[1:]))
    assert min(separadas) >= 0.0 and separadas[3] == 80.0   # la que no estorba no se mueve
    fig, ax = viz.plot_fan_altitude(_curva_pico())
    viz.savefig(str(__import__("os").devnull), fig=fig, width_cm=16, dpi=60, format="png")
    fig.canvas.draw()   # se mide a la resolución de la figura, no a la del archivo
    r = fig.canvas.get_renderer()
    from matplotlib.text import Text   # la caja del texto solo, sin su línea guía
    cajas = [Text.get_window_extent(t, r) for t in ax.texts]
    assert len(cajas) == 6                       # cinco nombres y la pérdida de presión
    for i, a in enumerate(cajas):
        assert a.x1 <= fig.bbox.x1 + 1          # ninguna se sale del lienzo
        assert not any(a.overlaps(b) for b in cajas[i + 1:])


# --- Antes de la 0.4.0: textos, ancho exacto, barridos vacíos y lo que faltaba ---


def test_textos_del_reporte_y_dashboard_con_tildes(viz):
    r = ventpy.VentilationGovernor(ventpy.RegulatoryConfig.peru()).calculate_total_demand(
        _entrada_base())
    html = viz.generate_html_report(r, lang="es")
    for bien in ("<h1>Reporte de ventilación</h1>", "Resultados principales", "<h2>Gráficos</h2>",
                 "m³/min"):
        assert bien in html
    for mal in ("Graficos", "grafico", "m3/min", "High-performance"):
        assert mal not in html
    fig, axes = viz.create_dashboard(r, lang="es")
    textos = _textos_de(*axes)
    assert any(s.startswith("RESUMEN DE VENTILACIÓN") for s in textos)
    assert "VELOCIDAD EN EL FRENTE" in textos or "FACTOR GOBERNANTE" in textos
    assert "m³/min" in textos and not any("m3/min" in s for s in textos)


def test_savefig_width_cm_exacto_con_bbox_por_defecto(viz, tmp_path):
    fig, ax = viz.plot_diesel_flow(num_points=5)
    ruta = tmp_path / "d.png"
    viz.savefig(str(ruta), fig=fig, width_cm=16, dpi=100)
    # 16 cm a 100 dpi son 629,9 px y matplotlib trunca; con bbox 'tight' salían 641
    assert abs(mpimg.imread(str(ruta)).shape[1] - 16 / 2.54 * 100) <= 1


def test_savefig_width_cm_no_corta_etiquetas_de_figuras_sin_layout(viz, tmp_path):
    vi = _entrada_base()
    f = ventpy.DieselFleet()
    f.add_equipment("Scoop", 300.0, 1.0, 1.0)
    vi.diesel_fleet = f
    r = ventpy.VentilationGovernor(ventpy.RegulatoryConfig.peru()).calculate_total_demand(vi)
    fig, ax = viz.plot_flow_comparison(r)
    viz.savefig(str(tmp_path / "c.png"), fig=fig, width_cm=16, dpi=100)
    render = fig.canvas.get_renderer()
    lienzo = fig.bbox
    nombres = ax.texts               # nombres a la izquierda, valores a la derecha
    assert "Personnel" in [t.get_text() for t in nombres]
    for t in nombres:
        caja = t.get_window_extent(render)
        assert caja.x0 >= lienzo.x0 - 1 and caja.x1 <= lienzo.x1 + 1, t.get_text()


@pytest.mark.filterwarnings("ignore:.*skipped:UserWarning")
def test_barridos_sin_puntos_validos_dicen_sin_datos(viz):
    cfg = ventpy.RegulatoryConfig.peru()
    bp = _voladura()
    bp.explosive_kg = 0.0
    with pytest.warns(UserWarning, match="No data"):
        fig, ax = viz.plot_blasting_flow_vs_time(bp, cfg, times_min=[10.0, 20.0])
    assert "No data" in [t.get_text() for t in ax.texts]
    with pytest.warns(UserWarning, match="No data"):
        fig, ax = viz.plot_leakage(_entrada_base(), cfg, leakage_factors=[-0.5, 5.0], lang="es")
    assert "Sin datos" in [t.get_text() for t in ax.texts]
    tp = _termico()
    tp.depth_below_surface_m = -1.0
    with pytest.warns(UserWarning, match="No data"):
        fig, ax = viz.plot_thermal_flow_vs_temperature(tp, ventpy.AtmosphericParams(), cfg,
                                                       temps_c=[15.0, 20.0])
    assert "No data" in [t.get_text() for t in ax.texts]


def test_balance_vacio_da_error_claro(viz):
    with pytest.raises(ValueError, match="at least one year"):
        viz.plot_balance_by_year([], [], [])


def test_termico_un_solo_punto_no_alcanzable_se_ve(viz, monkeypatch):
    _avisos_del_nucleo_en_ingles(viz, monkeypatch)
    atm = ventpy.AtmosphericParams()
    atm.altitude_masl = 3000.0
    fig, ax = viz.plot_thermal_flow_vs_temperature(_termico(), atm, ventpy.RegulatoryConfig.peru(),
                                                   temps_c=[18.0, 19.0, 20.0])
    franja = next(p for p in ax.patches if p.get_label() == "Not achievable by ventilation")
    fig.canvas.draw()
    assert franja.get_window_extent().width > 1


def test_diesel_a_la_altitud_usa_el_factor_corregido_del_governor(viz):
    peru = RegulatoryStandard.DS024_Peru
    fig, ax = viz.plot_diesel_flow(num_points=3, standards=(peru,), altitude_masl=4500.0,
                                   lang="es")
    vi = ventpy.VentilationInput()
    vi.zone_type, vi.num_workers, vi.altitude_masl = ventpy.ZoneType.GeneralMine, 1, 4500.0
    vi.altitude_correction = True   # la curva punteada es la opcion de ingenieria
    f = ventpy.DieselFleet()
    f.add_equipment("EQ", 100.0, 1.0, 1.0)
    vi.diesel_fleet = f
    d = ventpy.VentilationGovernor(ventpy.RegulatoryConfig.peru()).calculate_total_demand(vi).diesel
    alta = _linea(ax, "Perú a 4500 msnm")
    xs, ys = alta.get_xdata(), alta.get_ydata()
    assert list(ys) == pytest.approx([x * d.hp_factor_corrected for x in xs])
    assert _linea(ax, "Perú").get_ydata()[0] < ys[0]
    # con el marco, la nota del motor va en el panel lateral (antes, en el título de la leyenda)
    nota = next(s for s in _textos_de(*fig.axes) if s.startswith("A 4500 msnm el motor rinde"))
    assert f"{d.altitude_derate_factor:.2f}" in nota


def test_ducto_dibuja_la_velocidad_maxima(viz):
    p, e = _ducto()
    r = ventpy.DuctSizingCalculator.calculate_full(p, ventpy.AtmosphericParams(), e)
    fig, (ax_cost, ax_hyd) = viz.plot_duct_options(r, max_velocity_mps=p.max_velocity_mps,
                                                   lang="es")
    limite = _linea(ax_hyd, "Velocidad máxima (25 m/s)")
    assert list(limite.get_ydata()) == [25.0, 25.0]


def test_ventilador_muestra_el_margen_de_stall(viz):
    curva = _curva_pico()
    r = ventpy.FanCalculator.operating_point(curva, 0.5, _atm(4000.0))
    fig, ax = viz.plot_fan_operating_point(curva, r, r_system_ns2m8=0.5, lang="es")
    limite = _linea(ax, "Límite de stall (+10 %)")
    assert limite.get_xdata()[0] == pytest.approx(r.q_peak_m3min * 1.10)
    assert any(f"{100 * r.stall_margin_actual:+.0f} %" in t.get_text() for t in ax.texts)


# --- Idioma de los gráficos: inglés por defecto, español con lang="es" ----------


def _demanda():
    return ventpy.VentilationGovernor(ventpy.RegulatoryConfig.peru()).calculate_total_demand(
        _entrada_base())


def _levantamiento(cfg):
    return ventpy.CoverageCalculator.analyze_survey([_zona("Z1", velocidades=[25.0, 30.0])], cfg)


def _punto_de_operacion():
    curva = _curva_pico()
    return curva, ventpy.FanCalculator.operating_point(curva, 0.5, _atm(4000.0))


# Cada caso devuelve la figura; **kw lleva solo `lang` (o nada).
CASOS = {
    "plot_flow_comparison": lambda viz, **kw: viz.plot_flow_comparison(_demanda(), **kw)[0],
    "plot_flow_breakdown": lambda viz, **kw: viz.plot_flow_breakdown(_demanda(), **kw)[0],
    "plot_altitude_corrections": lambda viz, **kw: viz.plot_altitude_corrections(
        num_points=11, **kw)[0],
    "create_dashboard": lambda viz, **kw: viz.create_dashboard(_demanda(), **kw)[0],
    "quick_bar": lambda viz, **kw: viz.quick_bar(_demanda(), **kw)[0],
    "quick_pie": lambda viz, **kw: viz.quick_pie(_demanda(), **kw)[0],
    "quick_dashboard": lambda viz, **kw: viz.quick_dashboard(_demanda(), **kw)[0],
    "plot_personnel_flow_vs_altitude": lambda viz, **kw: viz.plot_personnel_flow_vs_altitude(
        num_points=11, **kw)[0],
    "plot_diesel_flow": lambda viz, **kw: viz.plot_diesel_flow(
        num_points=3, altitude_masl=4500.0, **kw)[0],
    "plot_demand_sensitivity": lambda viz, **kw: viz.plot_demand_sensitivity(
        _builder, {"num_workers": 40.0, "face_area_m2": 16.0}, ventpy.RegulatoryConfig.peru(),
        **kw)[0],
    "plot_blasting_flow_vs_time": lambda viz, **kw: viz.plot_blasting_flow_vs_time(
        _voladura(), ventpy.RegulatoryConfig.peru(), **kw)[0],
    "plot_dust_flow": lambda viz, **kw: viz.plot_dust_flow(
        _polvo(), ventpy.RegulatoryConfig.peru(), **kw)[0],
    "plot_thermal_flow_vs_temperature": lambda viz, **kw: viz.plot_thermal_flow_vs_temperature(
        _termico(), _atm(3000.0), ventpy.RegulatoryConfig.peru(), temps_c=[14.0, 16.0], **kw)[0],
    "plot_leakage": lambda viz, **kw: viz.plot_leakage(
        _entrada_base(), ventpy.RegulatoryConfig.peru(), **kw)[0],
    "plot_gas_limits": lambda viz, **kw: viz.plot_gas_limits(**kw)[0],
    "plot_coverage": lambda viz, **kw: viz.plot_coverage(
        _levantamiento(ventpy.RegulatoryConfig.peru()), **kw)[0],
    "plot_station_velocities": lambda viz, **kw: viz.plot_station_velocities(
        _levantamiento(ventpy.RegulatoryConfig.chile()), ventpy.RegulatoryConfig.chile(),
        **kw)[0],
    "plot_station_velocities_mexico": lambda viz, **kw: viz.plot_station_velocities(
        _levantamiento(ventpy.RegulatoryConfig.mexico()), ventpy.RegulatoryConfig.mexico(),
        **kw)[0],
    "plot_balance_by_year": lambda viz, **kw: viz.plot_balance_by_year(
        [2027, 2028], [100, 200], [101, 190], target_range=(100, 105), **kw)[0],
    "plot_system_curves": lambda viz, **kw: viz.plot_system_curves(
        {"Drift": 0.02}, q_max_m3min=1200.0, fan_curve=_curva_pico(), **kw)[0],
    "plot_pressure_losses": lambda viz, **kw: viz.plot_pressure_losses(
        _red_dos_mallas(), **kw)[0],
    "plot_pressure_losses_labores": lambda viz, **kw: viz.plot_pressure_losses(
        [ventpy.AtkinsonCalculator.calculate(_galeria(), ventpy.AtmosphericParams(), 3000.0)],
        **kw)[0],
    "plot_network": lambda viz, **kw: viz.plot_network(_red_dos_mallas(), **kw)[0],
    "plot_pressure_profile": lambda viz, **kw: viz.plot_pressure_profile(
        _red_dos_mallas(), ["S", "A", "B", "S"], **kw)[0],
    "plot_fan_operating_point": lambda viz, **kw: viz.plot_fan_operating_point(
        *_punto_de_operacion(), **kw)[0],
    "plot_fan_altitude": lambda viz, **kw: viz.plot_fan_altitude(
        _curva_pico(), altitudes_masl=(0, 4000), **kw)[0],
    "plot_duct_options": lambda viz, **kw: viz.plot_duct_options(
        ventpy.DuctSizingCalculator.calculate_full(_ducto()[0], ventpy.AtmosphericParams(),
                                                   _ducto()[1]),
        max_velocity_mps=25.0, **kw)[0],
}

# Títulos y etiquetas de ejes tal como salían antes de existir `lang` (capturados del código).
# Con el marco común, el título va en la figura y los paneles ya no tienen ejes con nombre.
TITULOS_ES = {'create_dashboard': ['La mina requiere 138 m³/min de aire'],
 'plot_altitude_corrections': ['Factores de corrección por altitud'],
 'plot_balance_by_year': ['Balance de aire por año', 'Caudal [m³/min]', 'Año', 'Cobertura [%]'],
 'plot_blasting_flow_vs_time': ['Caudal de voladura según el tiempo de dilución',
                                'Tiempo de dilución [min]',
                                'Caudal [m³/min]'],
 'plot_coverage': ['Cobertura por zona'],
 'plot_demand_sensitivity': ['Sensibilidad del caudal total', 'Caudal total [m³/min]'],
 'plot_diesel_flow': ['Caudal diésel según la potencia',
                      'Potencia del equipo [HP]',
                      'Caudal [m³/min]'],
 'plot_duct_options': ['Selección de ducto',
                       'Costo [moneda de los datos]',
                       'Caída de presión [Pa]',
                       'Diámetro [m]',
                       'Velocidad [m/s]'],
 'plot_dust_flow': ['Caudal de polvo',
                    'Eficiencia de supresión [%]',
                    'Caudal [m³/min]',
                    'Sílice cristalina [%]'],
 'plot_fan_altitude': ['Curva del ventilador según la altitud', 'Caudal [m³/min]', 'Presión [Pa]'],
 'plot_fan_operating_point': ['Punto de operación del ventilador',
                              'Caudal [m³/min]',
                              'Presión [Pa]'],
 'plot_flow_breakdown': ['Distribución de la demanda de ventilación'],
 'plot_flow_comparison': ['Comparación de caudales de ventilación'],
 'plot_gas_limits': ['Límites de exposición por norma (8 horas)'],
 'plot_leakage': ['Caudal en el ventilador según las fugas',
                  'Factor de fugas [%]',
                  'Caudal [m³/min]'],
 'plot_network': ['Red de ventilación'],
 'plot_personnel_flow_vs_altitude': ['Caudal por persona según la altitud',
                                     'Altitud [msnm]',
                                     'Caudal por persona [m³/min]'],
 'plot_pressure_losses': ['Caída de presión por ramal', 'Caída de presión [Pa]', '% acumulado'],
 'plot_pressure_losses_labores': ['Caída de presión por ramal', 'Caída de presión [Pa]'],
 'plot_pressure_profile': ['Perfil de presión', 'Nodo del recorrido', 'Presión relativa [Pa]'],
 'plot_station_velocities': ['Velocidad en estaciones de aforo', 'Velocidad [m/min]'],
 'plot_station_velocities_mexico': ['Velocidad en estaciones de aforo', 'Velocidad [m/min]'],
 'plot_system_curves': ['Curvas del sistema', 'Caudal [m³/min]', 'Presión [Pa]'],
 'plot_thermal_flow_vs_temperature': ['Caudal térmico según la temperatura',
                                      'Temperatura de ingreso [°C]',
                                      'Caudal [m³/min]'],
 'quick_bar': ['Comparación de caudales de ventilación'],
 'quick_dashboard': ['La mina requiere 138 m³/min de aire'],
 'quick_pie': ['Distribución de la demanda de ventilación']}


def _hits(texto):
    """Restos de español en un texto; el símbolo O₂ no cuenta (su «O» no es la conjunción)."""
    from test_english_only import spanish_hits
    return spanish_hits(texto.replace("O₂", ""))


def _titulos_y_ejes(fig):
    """Título general y, por cada eje, su título y sus etiquetas x e y (sin los vacíos)."""
    textos = [fig.get_suptitle()]
    for ax in fig.axes:
        textos += [ax.get_title(), ax.get_xlabel(), ax.get_ylabel()]
    return [s for s in textos if s]


def _leyendas(fig):
    textos = []
    for ax in fig.axes:
        leyenda = ax.get_legend()
        if leyenda is not None:
            textos += [leyenda.get_title().get_text()] + [t.get_text() for t in leyenda.get_texts()]
    return [s for s in textos if s]


@pytest.mark.parametrize("nombre", sorted(CASOS))
def test_lang_es_conserva_titulos_y_ejes(viz, nombre):
    assert _titulos_y_ejes(CASOS[nombre](viz, lang="es")) == TITULOS_ES[nombre]


@pytest.mark.parametrize("nombre", sorted(CASOS))
def test_por_defecto_los_graficos_salen_en_ingles(viz, nombre):
    fig = CASOS[nombre](viz)
    titulos = _titulos_y_ejes(fig)
    assert titulos
    assert _hits(" ".join(titulos + _leyendas(fig))) == []
    assert _titulos_y_ejes(CASOS[nombre](viz, lang="en")) == titulos


@pytest.mark.parametrize("nombre", sorted(CASOS))
def test_lang_desconocido_da_error(viz, nombre):
    with pytest.raises(ValueError, match="lang must be 'en' or 'es'"):
        CASOS[nombre](viz, lang="fr")


def test_textos_mismas_claves_y_mismos_campos_en_los_dos_idiomas():
    from string import Formatter
    from ventpy.visualization._i18n import TEXTS, t
    assert TEXTS["en"].keys() == TEXTS["es"].keys()
    assert set(TEXTS) == {"en", "es"}

    def campos(texto):
        return sorted(c for _, c, _, _ in Formatter().parse(texto) if c)

    for clave in TEXTS["en"]:
        assert campos(TEXTS["en"][clave]) == campos(TEXTS["es"][clave]), clave
        assert _hits(TEXTS["en"][clave]) == [], clave
    assert t("no_data", "es") == "Sin datos" and t("no_data", "en") == "No data"
    assert t("stations.range", "es", v_min=15, v_max=150.5) == "Rango 15–150.5 m/min"
    with pytest.raises(ValueError, match="lang must be 'en' or 'es'"):
        t("no_data", "fr")
    with pytest.raises(KeyError):
        t("clave que no existe", "en")


def test_etiquetas_de_caudal_y_de_pais_por_idioma(viz):
    assert viz.get_flow_labels(lang="es") == {
        'personnel': 'Personal (Q_Per)', 'diesel': 'Diésel (Q_Eq)',
        'blasting': 'Voladura (Q_Exp)', 'dust': 'Polvo (Q_Dust)', 'thermal': 'Térmico (Q_Th)',
        'timber': 'Madera (Q_Ma)', 'temperature': 'Temperatura (Q_Te)',
        'velocity': 'Velocidad mínima (Q_Vel)',
        'leakage': 'Fugas (Q_Fug)', 'governing': 'Gobernante', 'total': 'Total'}
    en = viz.get_flow_labels()
    assert en.keys() == viz.get_flow_labels(lang="es").keys()
    assert en["timber"] == "Timber (Q_Ma)" and en["leakage"] == "Leakage (Q_Fug)"
    assert _hits(" ".join(en.values())) == []
    assert [viz.standard_label(s) for s in viz.ALL_STANDARDS] == [
        "Peru", "Chile", "Colombia", "Mexico"]
    for llamada in (viz.get_flow_labels, lambda **kw: viz.standard_label(
            RegulatoryStandard.DS024_Peru, **kw)):
        with pytest.raises(ValueError, match="lang must be 'en' or 'es'"):
            llamada(lang="fr")


_CAUDALES = {"q_personnel_m3min": 60.0, "q_governing_m3min": 60.0, "q_leakage_m3min": 9.0,
             "q_total_m3min": 69.0}


def test_reporte_html_por_idioma(viz, tmp_path):
    en = viz.generate_html_report(_CAUDALES, include_charts=False)
    assert "<html lang='en'>" in en and "<h1>Ventilation report</h1>" in en
    assert "<td>Personnel (Q_Per)</td>" in en
    assert _hits(en) == []
    es = viz.generate_html_report(_CAUDALES, include_charts=False, lang="es")
    for texto in ("<html lang='es'>", "<h1>Reporte de ventilación</h1>",
                  "<h2>Resultados principales</h2>", "<h2>Desglose de caudales</h2>",
                  "<th>Componente</th><th>Caudal (m³/min)</th><th>Caudal (CFM)</th>"
                  "<th>% del gobernante</th>", "<td>Personal (Q_Per)</td>",
                  "<p>Generado con VentPy: cálculo de ventilación de minas subterráneas</p>"):
        assert texto in es, texto
    con_graficos = viz.generate_html_report(_CAUDALES, lang="es")
    assert "<h2>Gráficos</h2>" in con_graficos and "alt='Gráfico de barras'" in con_graficos
    assert "alt='Bar chart'" in viz.generate_html_report(_CAUDALES)
    viz.save_report(_CAUDALES, str(tmp_path / "r.html"), include_charts=False, lang="es")
    assert (tmp_path / "r.html").read_text(encoding="utf-8") == es
    with pytest.raises(ValueError, match="lang must be 'en' or 'es'"):
        viz.generate_html_report(_CAUDALES, include_charts=False, lang="fr")
    with pytest.raises(ValueError, match="lang must be 'en' or 'es'"):
        viz.save_report(_CAUDALES, str(tmp_path / "x.html"), lang="fr")


def test_dashboard_panel_de_avisos_por_idioma(viz):
    import types
    # Resultado simulado: el aviso llega del núcleo ya en inglés y se muestra tal cual.
    r = types.SimpleNamespace(q_personnel_m3min=60.0, q_governing_m3min=60.0,
                              q_leakage_m3min=9.0, q_total_m3min=69.0,
                              warnings=["Q_Th: INFEASIBLE by ventilation alone"], notes="n1")
    for lang, esperado in (("en", ["Warnings: 1", "WARNINGS",
                                   "! Q_Th: INFEASIBLE by ventilation alone", "Notes: n1"]),
                           ("es", ["Advertencias: 1", "ADVERTENCIAS",
                                   "! Q_Th: INFEASIBLE by ventilation alone", "Notas: n1"])):
        fig, axes = viz.create_dashboard(r, lang=lang)
        textos = _textos_de(*axes)
        # la tarjeta de avisos: rótulo, aviso y nota, en ese orden, uno debajo del otro
        lugares = [textos.index(s) for s in esperado]
        assert lugares[1:] == sorted(lugares[1:])
        assert "No warnings" not in textos and "Sin advertencias" not in textos
    fig, axes = viz.create_dashboard(_CAUDALES)
    textos = _textos_de(*axes)
    assert "No warnings" in textos and "WARNINGS" not in textos
    assert "TOTAL" in textos and "69" in textos


def test_cita_quita_las_notas_en_ingles_del_nucleo(viz):
    fig = plt.figure()
    viz._base._cite(fig, "DS 024-2016-EM, Art. 252 [Governing: CO dilution] [WARNING: x]")
    assert fig._ventpy_cita[0] == "DS 024-2016-EM, Art. 252"


def test_textos_con_valores_por_idioma(viz):
    curva, r = _punto_de_operacion()
    fig, ax = viz.plot_fan_operating_point(curva, r, r_system_ns2m8=0.5)
    assert _linea(ax, "Operating point") and _linea(ax, "Stall limit (+10 %)")
    assert _linea(ax, f"Curve at {r.air_density_kg_m3:.3f} kg/m³")
    assert any(f"stall margin {100 * r.stall_margin_actual:+.0f} %" in t.get_text()
               for t in ax.texts)
    fig, ax = viz.plot_fan_altitude(curva, altitudes_masl=(0, 4000))
    assert _linea(ax, "4000 m a.s.l.")
    # con marco, la condición del aire va en la bajada; con ax=, en el título de la leyenda
    assert any("air at 15 °C" in t.get_text() for t in fig.findobj(matplotlib.text.Text))
    _, suelto = plt.subplots()
    viz.plot_fan_altitude(curva, altitudes_masl=(0, 4000), ax=suelto)
    assert suelto.get_legend().get_title().get_text() == "Air at 15 °C"
    peru = RegulatoryStandard.DS024_Peru
    fig, ax = viz.plot_diesel_flow(num_points=3, standards=(peru,), altitude_masl=4500.0)
    assert _linea(ax, "Peru at 4500 m a.s.l.")
    # con el marco, la nota del motor va en el panel lateral (antes, en el título de la leyenda)
    nota = next(s for s in _textos_de(*fig.axes) if s.startswith("At 4500 m a.s.l."))
    assert nota.startswith("At 4500 m a.s.l. the engine delivers 0.") and "," not in nota
    assert "Altitude correction at 4500 m a.s.l.: optional engineering criterion" in (
        fig._ventpy_cita[0])
    # sin raíz indicada, el esquema reconoce el nodo de superficie en cualquiera de los idiomas
    for raiz in ("surface", "superficie"):
        d = ventpy.NetworkDefinition()
        d.branches = [_ramal("R", "B", raiz, 0.1), _ramal("F", raiz, "A", 0.05, 500.0),
                      _ramal("P", "A", "B", 0.2)]
        fig, ax = viz.plot_network(ventpy.NetworkSolver.solve(d, ventpy.AtmosphericParams()))
        xs = sorted(t.get_position()[0] for t in ax.texts if t.get_text() == raiz)
        assert len(xs) == 2 and xs[0] == 0.0


def test_tablero_en_espanol_traduce_el_factor_que_gobierna(viz):
    r = ventpy.VentilationGovernor(ventpy.RegulatoryConfig.peru()).calculate_total_demand(
        _entrada_base())
    fig, axes = viz.create_dashboard(r, lang="es")
    textos = " ".join(t.get_text().replace("\n", " ") for t in axes[1].texts)
    assert r.governing_factor not in textos
    assert "sumatoria (total de mina)" in textos
    fig, axes = viz.create_dashboard(r)
    assert r.governing_factor in " ".join(
        t.get_text().replace("\n", " ") for t in axes[1].texts)


def test_balance_un_102_no_se_rotula_sobre_la_linea_del_100(viz):
    # 102 % entre dos años más altos: bajo el punto caería encima de la línea del 100 %
    for estilo in (viz.VentPyStyle.report(), viz.VentPyStyle.editorial()):
        fig, (_, ax_pct) = viz.plot_balance_by_year(
            [2027, 2028, 2029], [1000, 1000, 1000], [1150, 1020, 1150], style=estilo)
        fig.canvas.draw()
        caja = next(a for a in ax_pct.texts if a.get_text() == "102 %").get_window_extent()
        y100 = ax_pct.transData.transform((0, 100))[1]
        assert caja.y0 > y100, (estilo.theme, caja.y0, y100)
