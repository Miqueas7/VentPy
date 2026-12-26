"""Los gráficos dicen lo mismo que el núcleo: factor de seguridad y unidades."""

import re

import pytest

import ventpy
from test_viz_themes import _textos


@pytest.fixture
def viz():
    import matplotlib.pyplot as plt
    from ventpy import visualization
    yield visualization
    plt.close("all")


def _entrada():
    inp = ventpy.VentilationInput()
    inp.zone_type = ventpy.ZoneType.DevelopmentFace
    inp.num_workers, inp.altitude_masl, inp.face_area_m2 = 15, 4200.0, 12.0
    inp.leakage_factor, inp.safety_factor = 0.15, 1.25
    flota = ventpy.DieselFleet()
    flota.add_equipment("LHD", 150.0, 0.85, 0.70)
    inp.diesel_fleet = flota
    return inp


def _resultado():
    r = ventpy.VentilationGovernor(ventpy.RegulatoryConfig.peru()).calculate_total_demand(
        _entrada())
    assert (r.q_governing_m3min, r.q_total_m3min) == (358.0, 515)
    return r


def _leido(fig):
    return " | ".join(x.get_text() for x in _textos(fig))


@pytest.mark.parametrize("estilo", ["report", "editorial"])
def test_dashboard_con_factor_de_seguridad_suma_lo_que_dice(viz, estilo):
    fig, _ = viz.create_dashboard(_resultado(), style=getattr(viz.VentPyStyle, estilo)())
    texto = _leido(fig) + " | " + fig.get_suptitle()
    # 358 x 1.25 = 447.5; las fugas (67.1) son el 15 % de eso, no el 19 % de 358
    assert "447.5" in texto and "1.25" in texto
    assert "19 %" not in texto


def test_fugas_no_cargan_con_el_factor_de_seguridad(viz):
    fig, _ = viz.plot_leakage(_entrada(), ventpy.RegulatoryConfig.peru())
    texto = _leido(fig)
    assert "157" not in texto and "67" in texto


def test_comparacion_en_cfm_convierte_los_valores(viz):
    r = _resultado()
    fig, _ = viz.plot_flow_comparison(r, unit="CFM")
    cifras = re.sub(r"[^0-9|.]", "", _leido(fig))
    assert f"{r.q_total_m3min * 35.3147:.0f}" in cifras   # 18 187 CFM, no «515 CFM»


def test_la_tarjeta_de_normativa_va_en_el_idioma_de_la_figura(viz):
    fig, _ = viz.create_dashboard(_resultado(), lang="es")
    assert "(Peru)" not in _leido(fig) and "(Perú)" in _leido(fig)


def _ramal(i, desde, hasta, r, fan=0.0):
    b = ventpy.NetworkBranch()
    b.branch_id, b.from_node, b.to_node, b.r_manual, b.fan_pressure_pa = i, desde, hasta, r, fan
    return b


def _red(orden=(0, 1, 2, 3, 4), iteraciones=1000):
    ramales = [_ramal("F", "S", "A", 0.05, 900.0), _ramal("P1", "A", "C", 0.1),
               _ramal("P2", "A", "B", 0.8), _ramal("R", "B", "S", 0.1),
               _ramal("P1b", "C", "B", 0.1)]
    d = ventpy.NetworkDefinition()
    d.branches = [ramales[i] for i in orden]
    sp = ventpy.SolverParams()
    sp.max_iterations = iteraciones
    return ventpy.NetworkSolver.solve(d, ventpy.AtmosphericParams(), sp)


def test_el_caudal_total_de_la_red_no_depende_del_orden_de_los_ramales(viz):
    # con el ramal C-B primero el total era solo el de esa rama
    r = _red(orden=(4, 0, 1, 2, 3))
    del_ventilador = max(abs(b.q_m3min) for b in r.branches)
    fig, _ = viz.plot_network(r)
    # la leyenda de grosores también trae el máximo: se lee la cifra que sigue al rótulo
    leido = _leido(fig).replace("\u2009", "").replace(" ", "")
    assert f"TOTALAIRFLOW|{del_ventilador:.0f}" in leido
    assert "leavingnodeC" not in leido     # de C solo sale el ramal P1b


def test_una_raiz_que_no_existe_es_un_error(viz):
    with pytest.raises(ValueError, match="ZZ"):
        viz.plot_network(_red(), root="ZZ")


def test_perdidas_y_perfil_avisan_si_la_red_no_convergio(viz):
    r = _red(iteraciones=1)
    assert not r.converged
    for fig, _ in (viz.plot_pressure_losses(r), viz.plot_pressure_profile(r, ["S", "A", "B"])):
        assert "did not converge" in " ".join((fig.get_suptitle() + " " + _leido(fig)).split())


def test_el_limite_de_bombeo_es_el_del_calculo(viz):
    curva = ventpy.FanCurve()
    curva.fan_id = "AX-1"
    puntos = []
    for q, p in [(600.0, 850.0), (1200.0, 900.0), (1800.0, 800.0), (2400.0, 650.0)]:
        fp = ventpy.FanCurvePoint()
        fp.q_m3min, fp.pressure_pa = q, p
        puntos.append(fp)
    curva.points = puntos
    params = ventpy.FanOperatingParams()
    params.stall_margin = 0.25
    r = ventpy.FanCalculator.operating_point(curva, 1.6, ventpy.AtmosphericParams(), params)
    assert 1.10 < r.q_m3min / r.q_peak_m3min < 1.25 and not r.stall_ok
    fig, _ = viz.plot_fan_operating_point(curva, r, r_system_ns2m8=1.6)
    texto = _leido(fig)
    assert "+25 %" in texto and "+10 %" not in texto


def test_una_estacion_bajo_el_minimo_de_su_zona_no_se_marca_sobre_el_maximo(viz):
    # con ANFO el mínimo sube a 25 m/min: 22 está bajo el mínimo aunque el gráfico use 20
    vi = ventpy.VentilationInput()
    vi.zone_type, vi.num_workers, vi.face_area_m2 = ventpy.ZoneType.DevelopmentFace, 10, 12.0
    st = ventpy.AirflowStation()
    st.station_id, st.area_m2, st.velocity_mps = "E1", 12.0, 22.0 / 60
    medida = ventpy.ZoneMeasurement()
    medida.stations = [st]
    z = ventpy.ZoneSurvey()
    z.zone_name, z.input, z.measurement = "Frente", vi, medida
    cfg = ventpy.RegulatoryConfig.peru()
    params = ventpy.CoverageParams()
    params.anfo_or_blasting_agents = True
    r = ventpy.CoverageCalculator.analyze_survey([z], cfg, params)
    assert not r.zones[0].stations[0].velocity_ok and r.velocity_min_mpm == 25
    fig, _ = viz.plot_station_velocities(r, cfg)
    assert "▲" not in _leido(fig) and "▼" in _leido(fig) and "25" in _leido(fig)


@pytest.mark.parametrize("grafico", ["plot_flow_comparison", "plot_flow_breakdown"])
def test_el_total_con_factor_de_seguridad_lo_dice_en_una_linea(viz, grafico):
    texto = _leido(getattr(viz, grafico)(_resultado())[0])
    assert "governing × 1.25 + 15 % leakage" in texto


def test_el_reporte_html_en_espanol_cita_la_norma_en_espanol(viz):
    html = viz.generate_html_report(_resultado(), lang="es", include_charts=False)
    assert "(Perú)" in html and "(Peru)" not in html


def test_el_factor_de_seguridad_tambien_se_lee_en_el_tema_editorial(viz):
    fig, _ = viz.plot_flow_comparison(_resultado(), style=viz.VentPyStyle.editorial())
    assert "× 1.25" in _leido(fig)


def test_el_titular_de_mina_no_habla_de_frente_cuando_gobierna_la_voladura(viz):
    inp = ventpy.VentilationInput()
    inp.zone_type, inp.num_workers = ventpy.ZoneType.GeneralMine, 5
    bp = ventpy.BlastingParams()
    bp.face_area_m2, bp.explosive_kg, bp.blasting_levels = 15.0, 200.0, 2
    inp.blasting_params = bp
    r = ventpy.VentilationGovernor(ventpy.RegulatoryConfig.peru()).calculate_total_demand(inp)
    assert "Q_Ex" in r.governing_factor
    assert "face requires" not in viz.create_dashboard(r)[0].get_suptitle()
