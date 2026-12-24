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
