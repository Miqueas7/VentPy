"""La cita al pie de una figura en español se lee en español.

El núcleo escribe las citas en inglés; ``cite_text`` las pasa al español para las
figuras con ``lang="es"`` sin tocar los nombres oficiales de las normas.
"""

import re

import matplotlib
import pytest

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

import ventpy  # noqa: E402
from ventpy import visualization as viz  # noqa: E402
from ventpy.visualization._i18n import cite_text  # noqa: E402

NORMAS = list(ventpy.RegulatoryStandard.__members__)
# Palabras que delatan una cita a medio traducir
INGLES = re.compile(r"\b(the|sets|refers|requires|engineering|criterion|coverage|working|"
                    r"blasting|re-entry|only|with|and|of|per|row|section|sections|"
                    r"Standard|Peru|Mexico|Physics|Ch\.|eq\.|use)\b")


def _entrada(hp=150.0):
    inp = ventpy.VentilationInput()
    inp.zone_type = ventpy.ZoneType.DevelopmentFace
    inp.num_workers = 15
    inp.altitude_masl = 4200.0
    inp.face_area_m2 = 12.0
    if hp:
        fleet = ventpy.DieselFleet()
        fleet.add_equipment("LHD", hp, 0.85, 0.70)
        inp.diesel_fleet = fleet
    return inp


def _cita(fig):
    texto = fig._ventpy_cita[0]
    plt.close(fig)
    return texto


def test_en_ingles_no_cambia():
    cita = "DS 024-2016-EM (as amended by DS 023-2017-EM), Art. 252 lit. g"
    assert cite_text(cita, "en") == cita


def test_los_nombres_oficiales_no_se_traducen():
    es = cite_text("DS 024-2016-EM (as amended by DS 023-2017-EM), Art. 252 lit. g - "
                   "coverage of the airflow demand per working", "es")
    assert es == ("DS 024-2016-EM (modificado por el DS 023-2017-EM), Art. 252 lit. g - "
                  "cobertura de la demanda de aire por labor")


def test_la_guia_corriente_de_chile():
    es = cite_text("DS 132, Arts. 156, 571 and 585 (re-entry after blasting; the 30 min of "
                   "Art. 585 apply only with safety fuse)", "es")
    assert es == ("DS 132, Arts. 156, 571 y 585 (reingreso después de la voladura; los 30 min "
                  "del Art. 585 rigen solo con guía corriente)")


def test_lo_que_no_esta_en_el_glosario_queda_como_vino():
    assert cite_text("Agricola (1556), Book VI", "es") == "Agricola (1556), Book VI"


def _figuras(cfg, lang):
    inp = _entrada()
    yield viz.plot_leakage(inp, cfg, lang=lang)[0]
    b = ventpy.BlastingParams()
    b.explosive_kg, b.dilution_time_min = 100.0, 30.0
    yield viz.plot_blasting_flow_vs_time(b, cfg, lang=lang)[0]
    d = ventpy.DustParams()
    d.dust_generation_rate_mg_s, d.silica_content_percent = 50.0, 5.0
    yield viz.plot_dust_flow(d, cfg, lang=lang)[0]
    th = ventpy.ThermalParams()
    th.virgin_rock_temp_c, th.depth_below_surface_m = 35.0, 800.0
    th.heat_from_equipment_kw = 200.0
    atm = ventpy.AtmosphericParams()
    atm.altitude_masl = 3000.0
    yield viz.plot_thermal_flow_vs_temperature(th, atm, cfg, lang=lang)[0]
    zonas = []
    for nombre, q in (("A", 350.0), ("B", 100.0)):
        z, m = ventpy.ZoneSurvey(), ventpy.ZoneMeasurement()
        m.q_measured_m3min = q
        z.zone_name, z.input, z.measurement = nombre, _entrada(), m
        zonas.append(z)
    yield viz.plot_coverage(ventpy.CoverageCalculator.analyze_survey(zonas, cfg), lang=lang)[0]
    r = ventpy.VentilationGovernor(cfg).calculate_total_demand(inp)
    yield viz.plot_flow_comparison(r, lang=lang)[0]


@pytest.mark.parametrize("norma", NORMAS)
def test_citas_de_las_cuatro_normas_sin_ingles(norma):
    cfg = ventpy.RegulatoryConfig.for_standard(getattr(ventpy.RegulatoryStandard, norma))
    for fig in _figuras(cfg, "es"):
        cita = _cita(fig)
        assert not INGLES.search(cita), cita


def test_citas_sin_norma_sin_ingles():
    for fig in (viz.plot_diesel_flow(altitude_masl=4200.0, lang="es")[0],
                viz.plot_personnel_flow_vs_altitude(lang="es")[0]):
        cita = _cita(fig)
        assert not INGLES.search(cita), cita


def test_cita_del_ventilador_y_del_ducto_en_espanol():
    fig = viz.plot_fan_altitude(_curva(), lang="es")[0]
    assert "leyes de los ventiladores" in _cita(fig)
    duct = ventpy.DuctSizingParams()
    duct.q_m3min, duct.length_m = 1200.0, 400.0
    duct.duct_lining = ventpy.AirwayLining.DuctFlexibleSpiral
    eco = ventpy.EconomicParams()
    eco.energy_cost_per_kwh, eco.duct_cost_per_m_per_m_diam = 0.12, 40.0
    eco.operating_hours, eco.fan_efficiency = 4000.0, 0.65
    sel = ventpy.DuctSizingCalculator.calculate_full(duct, ventpy.AtmosphericParams(), eco)
    cita = _cita(viz.plot_duct_options(sel, lang="es")[0])
    assert "costo total mínimo entre las opciones factibles" in cita
    assert not INGLES.search(cita), cita


def test_en_ingles_la_figura_no_cambia():
    cfg = ventpy.RegulatoryConfig.peru()
    cita = _cita(viz.plot_leakage(_entrada(), cfg)[0])
    assert cita == cfg.standard_name


def _curva():
    curva = ventpy.FanCurve()
    curva.fan_id = "V1"
    puntos = []
    for q, p in [(1200.0, 900.0), (1800.0, 800.0), (2400.0, 650.0), (3000.0, 450.0),
                 (3600.0, 200.0)]:
        fp = ventpy.FanCurvePoint()
        fp.q_m3min, fp.pressure_pa = q, p
        puntos.append(fp)
    curva.points = puntos
    return curva


def test_las_cifras_en_espanol_usan_un_solo_separador_decimal():
    # todas las cifras de las figuras van con punto: una sola con coma confunde
    from ventpy.visualization._i18n import t
    assert t("decimal_sep", "es") == "."


def test_la_cita_empieza_con_mayuscula():
    from ventpy.visualization._i18n import cite_text
    assert cite_text("economic: minimum total cost", "en").startswith("Economic")
    assert cite_text("DS 024-2016-EM, Art. 247", "es").startswith("DS 024")
