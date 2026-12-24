"""Arreglos del núcleo en la 0.5.0 que salieron de probar la librería a mano."""

import pytest

import ventpy


def _voladura(tiempo, area=0.0, kg=50.0):
    p = ventpy.BlastingParams()
    p.explosive_kg, p.dilution_time_min = kg, tiempo
    p.face_area_m2, p.face_length_m = area, (10.0 if area else 0.0)
    return p


def _termico(profundidad):
    th = ventpy.ThermalParams()
    th.virgin_rock_temp_c, th.depth_below_surface_m = 35.0, profundidad
    th.heat_from_equipment_kw = 200.0
    atm = ventpy.AtmosphericParams()
    atm.altitude_masl = 3000.0
    return ventpy.calculate_thermal_flow(th, atm, ventpy.RegulatoryConfig.peru())


def test_termico_dice_si_la_ventilacion_alcanza():
    alcanza, no_alcanza = _termico(400.0), _termico(800.0)
    assert alcanza.ventilation_feasible and alcanza.q_thermal > 0
    # sin margen de temperatura el caudal es 0, pero no porque no haga falta aire
    assert no_alcanza.delta_t_available <= 0.5
    assert not no_alcanza.ventilation_feasible


def test_voladura_sin_tiempo_toma_el_de_la_configuracion():
    peru = ventpy.RegulatoryConfig.peru()
    sin_tiempo = ventpy.calculate_blasting_flow(_voladura(0.0), peru)
    con_30 = ventpy.calculate_blasting_flow(_voladura(30.0), peru)
    assert peru.max_dilution_time == 30.0
    assert sin_tiempo.dilution_time_min == 30.0
    assert sin_tiempo.q_blasting == con_30.q_blasting > 0


def test_voladura_tiempo_negativo_no_se_acepta():
    with pytest.raises(ValueError):
        ventpy.calculate_blasting_flow(_voladura(-5.0), ventpy.RegulatoryConfig.peru())


@pytest.mark.parametrize("area", [9.0, 12.0, 16.0, 20.0, 36.0, 44.0])
def test_piso_de_velocidad_con_anfo_no_suma_un_metro_cubico(area):
    # 25 m/min x área es exacto; el redondeo hacia arriba no debe pasar al entero siguiente
    r = ventpy.calculate_blasting_flow(_voladura(30.0, area, kg=0.001),
                                       ventpy.RegulatoryConfig.peru())
    assert r.governing_criterion == "minimum velocity"
    assert r.q_blasting == area * 25.0


def test_altitud_fuera_de_la_troposfera_no_se_recorta_en_silencio():
    assert ventpy.calculate_pressure_kpa(11000.0) == pytest.approx(22.62, abs=0.01)
    with pytest.raises(ValueError):
        ventpy.calculate_pressure_kpa(11000.5)
    with pytest.raises(ValueError):
        ventpy.calculate_volume_correction_factor(20000.0)


def test_factor_volumetrico_informado_es_el_que_se_aplica():
    # al nivel del mar no hay corrección, sea cual sea la temperatura del aire
    for temperatura in (5.0, 20.0, 35.0):
        atm = ventpy.AtmosphericParams()
        atm.dry_bulb_temp_c = temperatura
        c = ventpy.calculate_atmospheric_corrections(atm)
        assert c.volume_correction_factor == pytest.approx(1.0, abs=1e-4)
    atm = ventpy.AtmosphericParams()
    atm.altitude_masl = 4000.0
    c = ventpy.calculate_atmospheric_corrections(atm)
    assert c.volume_correction_factor == pytest.approx(
        ventpy.calculate_volume_correction_factor(4000.0))


def _demanda_con_voladura(presion_kpa):
    inp = ventpy.VentilationInput()
    inp.zone_type = ventpy.ZoneType.DevelopmentFace
    inp.num_workers = 5
    inp.atmospheric = ventpy.AtmosphericParams()
    inp.atmospheric.barometric_pressure_kpa = presion_kpa
    inp.blasting_params = _voladura(30.0)
    return ventpy.VentilationGovernor(ventpy.RegulatoryConfig.peru()).calculate_total_demand(inp)


def test_la_presion_medida_corrige_la_dilucion_de_la_voladura():
    sin_medir, medida = _demanda_con_voladura(0.0), _demanda_con_voladura(60.0)
    # con 60 kPa medidos el mismo gas ocupa 101.325 / 60 veces más volumen
    assert medida.blasting.q_for_nox_dilution == pytest.approx(
        sin_medir.blasting.q_for_nox_dilution * 101.325 / 60.0, rel=1e-3)


def test_flota_acepta_el_nivel_de_emisiones():
    flota = ventpy.DieselFleet()
    flota.add_equipment("LHD", 150.0, 0.85, 0.70, ventpy.EngineEmissionTier.Tier2, True)
    flota.add_equipment("Jumbo", 90.0, 0.85, 0.50, ventpy.EngineEmissionTier.Tier3)
    assert flota.size() == 2


def test_perimetro_menor_que_el_de_un_circulo_avisa():
    p = ventpy.AirwayParams()
    p.length_m, p.area_m2, p.atkinson_k = 100.0, 12.0, 0.012
    p.perimeter_m = 5.0            # el círculo de 12 m2 ya mide 12.28 m
    r = ventpy.AtkinsonCalculator.calculate_resistance(p, ventpy.AtmosphericParams())
    assert any("perimeter_m" in w and "circle" in w for w in r.warnings)
    p.perimeter_m = 14.0
    r = ventpy.AtkinsonCalculator.calculate_resistance(p, ventpy.AtmosphericParams())
    assert not any("circle" in w for w in r.warnings)
