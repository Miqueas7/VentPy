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


def _termico_con_ingreso(temperatura):
    th = ventpy.ThermalParams()
    th.heat_from_equipment_kw, th.face_area_m2 = 300.0, 10.0
    atm = ventpy.AtmosphericParams()
    atm.dry_bulb_temp_c = temperatura
    return ventpy.calculate_thermal_flow(th, atm, ventpy.RegulatoryConfig.peru())


def test_termico_avisa_cuando_el_margen_es_chico():
    # objetivo 28 C: con 27.49 C de ingreso el balance pide decenas de miles de m3/min
    justo = _termico_con_ingreso(27.49)
    assert justo.q_thermal > 20000 and justo.ventilation_feasible
    assert any("temperature margin" in w for w in justo.warnings)
    holgado = _termico_con_ingreso(20.0)
    assert not any("temperature margin" in w for w in holgado.warnings)


def test_solver_por_defecto_anula_un_circuito_sin_ventilador():
    sp = ventpy.SolverParams()
    assert (sp.tolerance_m3min, sp.max_iterations) == (0.006, 1000)
    red = ventpy.NetworkDefinition()
    ramales = []
    for i, (a, b, r) in enumerate([("A", "B", 0.5), ("B", "C", 0.8), ("C", "A", 0.3)]):
        x = ventpy.NetworkBranch()
        x.branch_id, x.from_node, x.to_node, x.r_manual = f"R{i}", a, b, r
        ramales.append(x)
    red.branches = ramales
    res = ventpy.NetworkSolver.solve(red, ventpy.AtmosphericParams(), sp)
    assert res.converged
    assert max(abs(b.q_m3min) for b in res.branches) < 0.05


def _personal_con_correccion(presion_kpa):
    inp = ventpy.VentilationInput()
    inp.zone_type = ventpy.ZoneType.DevelopmentFace
    inp.num_workers = 25
    inp.altitude_correction = True
    inp.atmospheric = ventpy.AtmosphericParams()
    inp.atmospheric.barometric_pressure_kpa = presion_kpa
    r = ventpy.VentilationGovernor(ventpy.RegulatoryConfig.peru()).calculate_total_demand(inp)
    return r.personnel.density_correction


def test_la_presion_medida_entra_en_la_correccion_opcional_de_personal():
    assert _personal_con_correccion(0.0) == pytest.approx(1.0, abs=1e-4)
    assert _personal_con_correccion(60.0) == pytest.approx(101.325 / 60.0, rel=1e-3)


def _demanda(trabajadores, factor_seguridad):
    inp = ventpy.VentilationInput()
    inp.zone_type = ventpy.ZoneType.DevelopmentFace
    inp.num_workers, inp.safety_factor, inp.leakage_factor = trabajadores, factor_seguridad, 0.0
    return ventpy.VentilationGovernor(ventpy.RegulatoryConfig.peru()).calculate_total_demand(inp)


@pytest.mark.parametrize("trabajadores, total", [(30, 99), (60, 198), (70, 231), (110, 363)])
def test_factor_de_seguridad_no_suma_un_metro_cubico(trabajadores, total):
    # 90 x 1.1 da 99.00000000000001 en binario: el techo no debe llevarlo a 100
    assert _demanda(trabajadores, 1.1).q_total_m3min == total


def test_cobertura_de_mina_y_de_zona_dan_el_mismo_veredicto():
    vi = ventpy.VentilationInput()
    vi.zone_type, vi.num_workers, vi.leakage_factor = ventpy.ZoneType.DevelopmentFace, 18, 0.0
    st = ventpy.AirflowStation()
    # 45 m/min, dentro de los límites; 1.2 x 0.75 x 60 = 53.99999999999999 m3/min
    st.station_id, st.area_m2, st.velocity_mps = "E1", 1.2, 0.75
    medida = ventpy.ZoneMeasurement()
    medida.stations = [st]
    z = ventpy.ZoneSurvey()
    z.zone_name, z.input, z.measurement = "Frente", vi, medida
    r = ventpy.CoverageCalculator.analyze_survey([z], ventpy.RegulatoryConfig.peru())
    assert r.zones[0].compliant and r.global_compliant and r.compliant
    assert r.deficit_total_m3min == 0


def test_la_tabla_de_cobertura_no_acepta_una_norma_por_fila():
    # un aforo es de una sola mina: la norma va en el argumento, no en una columna
    fila = {"zone_name": "Rampa", "zone_type": "Ramp", "num_workers": 10,
            "q_measured_m3min": 80.0, "standard": "chile"}
    with pytest.raises(ValueError, match="standard"):
        ventpy.tables.coverage_table([fila])


def test_el_aviso_del_factor_de_seguridad_no_trae_ceros_de_relleno():
    assert "Safety factor 1.1 applied" in _demanda(30, 1.1).warnings


def _gobernante(cfg):
    return ventpy.VentilationGovernor(cfg)


def test_polvo_sin_supresion_con_agua_por_defecto():
    # el 70 % de supresión por defecto bajaba el caudal a 300 sin que nadie lo pidiera
    d = ventpy.DustParams()
    assert not d.water_suppression
    d.dust_generation_rate_mg_s = 50.0
    inp = ventpy.VentilationInput()
    inp.zone_type, inp.dust_params = ventpy.ZoneType.DevelopmentFace, d
    cfg = ventpy.RegulatoryConfig.peru()
    assert _gobernante(cfg).calculate_total_demand(inp).q_dust_m3min == 1000


def _termico_a(temperatura):
    th = ventpy.ThermalParams()
    th.heat_from_equipment_kw, th.target_effective_temp_c, th.face_area_m2 = 10.0, 35.0, 12.0
    atm = ventpy.AtmosphericParams()
    atm.dry_bulb_temp_c = temperatura
    return ventpy.calculate_thermal_flow(th, atm, ventpy.RegulatoryConfig.peru())


def test_el_piso_termico_de_velocidad_sigue_sobre_29_grados():
    # a 29.01 C el caudal caía de 360 a 86: aire más caliente no puede pedir menos
    assert _termico_a(29.0).q_thermal == 360
    caliente = _termico_a(29.01)
    assert caliente.q_thermal == 360
    assert any("engineering criterion" in w for w in caliente.warnings)
    assert not any("engineering criterion" in w for w in _termico_a(29.0).warnings)


@pytest.mark.parametrize("norma, diesel, esperado", [
    ("chile", False, 300),     # DS 132, Art. 138: 15 m/min x 20 m2 (antes 18 m/min, 360)
    ("mexico", True, 305),     # NOM-023-STPS-2012, 8.4.4 b: 15.24 m/min
    ("peru", False, 400),      # DS 024-2016-EM: 20 m/min
])
def test_q_vel_usa_la_velocidad_minima_de_la_norma(norma, diesel, esperado):
    inp = ventpy.VentilationInput()
    inp.zone_type, inp.num_workers, inp.face_area_m2 = ventpy.ZoneType.Ramp, 2, 20.0
    if diesel:
        flota = ventpy.DieselFleet()
        flota.add_equipment("LHD", 20.0, 0.5, 0.5)
        inp.diesel_fleet = flota
    cfg = getattr(ventpy.RegulatoryConfig, norma)()
    assert _gobernante(cfg).calculate_total_demand(inp).q_velocity_m3min == esperado


def _personal(actividad):
    p = ventpy.PersonnelParams()
    p.num_workers, p.activity = 10, actividad
    inp = ventpy.VentilationInput()
    inp.zone_type, inp.altitude_masl, inp.personnel = ventpy.ZoneType.DevelopmentFace, 4200.0, p
    return _gobernante(ventpy.RegulatoryConfig.peru()).calculate_total_demand(inp).personnel


def test_la_cita_de_personal_dice_cuando_el_caudal_sube_por_criterio_de_ingenieria():
    pesado, moderado = _personal(ventpy.ActivityLevel.Heavy), _personal(ventpy.ActivityLevel.Moderate)
    assert (pesado.q_personnel, moderado.q_personnel) == (78, 60)   # la norma da 60
    assert "engineering criterion" in pesado.regulation_ref
    assert "engineering criterion" not in moderado.regulation_ref


def test_la_velocidad_justo_en_el_limite_no_avisa():
    # 3000 m3/min en 12 m2 son 250.00000000000003 m/min: el máximo es 250
    p = ventpy.AirwayParams()
    p.length_m, p.area_m2, p.perimeter_m, p.atkinson_k = 100.0, 12.0, 14.0, 0.012
    r = ventpy.AtkinsonCalculator.calculate(p, ventpy.AtmosphericParams(), 3000.0)
    assert not any("outside the range" in w for w in r.warnings)


@pytest.mark.parametrize("area", [-5.0, float("nan")])
def test_una_seccion_negativa_o_no_numerica_es_un_error(area):
    inp = ventpy.VentilationInput()
    inp.zone_type, inp.num_workers, inp.face_area_m2 = ventpy.ZoneType.DevelopmentFace, 5, area
    with pytest.raises(ValueError, match="face_area_m2"):
        _gobernante(ventpy.RegulatoryConfig.peru()).calculate_total_demand(inp)


# --- Revisión final de la rama (24-dic) ---

def test_piso_termico_sobre_29_con_balance_infactible_no_cita_el_252d():
    # meta 28 C con entrada a 31 C: balance infactible; el piso sigue, pero como criterio
    th = ventpy.ThermalParams()
    th.heat_from_equipment_kw, th.target_effective_temp_c, th.face_area_m2 = 10.0, 28.0, 12.0
    atm = ventpy.AtmosphericParams()
    atm.dry_bulb_temp_c = 31.0
    r = ventpy.calculate_thermal_flow(th, atm, ventpy.RegulatoryConfig.peru())
    assert r.q_thermal == 360
    assert any("engineering criterion" in w for w in r.warnings)
    assert "252.d" not in r.regulation_ref


def test_el_aviso_del_piso_termico_solo_sale_si_el_piso_manda():
    th = ventpy.ThermalParams()
    th.heat_from_equipment_kw, th.target_effective_temp_c, th.face_area_m2 = 500.0, 35.0, 12.0
    atm = ventpy.AtmosphericParams()
    atm.dry_bulb_temp_c = 30.0
    r = ventpy.calculate_thermal_flow(th, atm, ventpy.RegulatoryConfig.peru())
    assert r.q_thermal > 360
    assert not any("velocity floor" in w for w in r.warnings)


def test_la_demanda_justo_en_la_velocidad_maxima_no_avisa():
    # 3000 m3/min en 12 m2 = 250 m/min: en el límite, no sobre él
    inp = ventpy.VentilationInput()
    inp.zone_type, inp.num_workers = ventpy.ZoneType.DevelopmentFace, 1000
    inp.face_area_m2, inp.leakage_factor = 12.0, 0.0
    r = _gobernante(ventpy.RegulatoryConfig.peru()).calculate_total_demand(inp)
    assert r.q_governing_m3min == 3000
    assert not any("> maximum" in w for w in r.warnings)


def test_el_caudal_de_personal_no_sube_uno_por_redondeo_binario():
    # 30 personas x 3.9 m3/min = 117 exactos (salía 118 por 3.9000000000000004)
    inp = ventpy.VentilationInput()
    inp.num_workers = 30
    pp = ventpy.PersonnelParams()
    pp.num_workers, pp.activity = 30, ventpy.ActivityLevel.Heavy
    inp.personnel = pp
    r = _gobernante(ventpy.RegulatoryConfig.peru()).calculate_total_demand(inp)
    assert r.q_personnel_m3min == 117


def test_importar_el_modulo_main_no_termina_el_proceso():
    import importlib
    importlib.import_module("ventpy.__main__")


# --- velocity_ok sigue a la norma y formato de avisos (24-dic) ---

def _labor(zona, area, trabajadores=1):
    inp = ventpy.VentilationInput()
    inp.zone_type, inp.num_workers, inp.face_area_m2 = zona, trabajadores, area
    inp.leakage_factor = 0.0
    return inp


def test_velocity_ok_sigue_la_minima_de_la_norma_y_el_criterio_queda_de_aviso():
    # rampa de 20 m2 con DS 132: Q_Vel da 15 m/min (Art. 138); los 18 m/min son criterio
    r = _gobernante(ventpy.RegulatoryConfig.chile()).calculate_total_demand(
        _labor(ventpy.ZoneType.Ramp, 20.0))
    assert r.q_governing_m3min == 300
    assert r.velocity_ok
    assert any("< minimum 18 m/min (engineering criterion" in w for w in r.warnings)


def test_velocity_ok_donde_la_norma_no_fija_minima():
    # NOM-023 sin diésel no fija mínima: 2 m3/min en 12 m2 solo avisa por criterio
    r = _gobernante(ventpy.RegulatoryConfig.mexico()).calculate_total_demand(
        _labor(ventpy.ZoneType.Stope, 12.0))
    assert r.velocity_ok
    assert any("engineering criterion" in w for w in r.warnings)


def test_velocity_ok_es_falso_sobre_la_maxima_de_la_norma():
    # 1001 x 3 = 3003 m3/min en 12 m2 = 250.25 m/min, sobre los 250 del Art. 248
    r = _gobernante(ventpy.RegulatoryConfig.peru()).calculate_total_demand(
        _labor(ventpy.ZoneType.DevelopmentFace, 12.0, 1001))
    assert any("> maximum 250 m/min" in w for w in r.warnings)
    assert not r.velocity_ok


def test_el_aviso_de_velocidad_minima_sale_redondeado():
    r = _gobernante(ventpy.RegulatoryConfig.mexico()).calculate_total_demand(
        _labor(ventpy.ZoneType.Stope, 12.0))
    assert any(w.startswith("Velocity 0.17 m/min < minimum 12 m/min") for w in r.warnings)


def test_los_textos_del_termico_infactible_son_ascii():
    # una consola cp1252 no puede escribir la letra delta
    r = _termico(800.0)
    assert r.regulation_ref.isascii()
    assert r.warnings and all(w.isascii() for w in r.warnings)


def test_el_titulo_xv_y_la_tabla_van_con_su_nombre_oficial():
    chica = ventpy.RegulatoryConfig.chile_small_mining()
    assert "Título XV" in ventpy.calculate_personnel_flow(15, 2600.0, chica).regulation_ref
    co = ventpy.lmp_for(ventpy.RegulatoryStandard.NOM023_Mexico, ventpy.GasType.CO)
    assert "Tabla I.1" in co.regulation_ref
    mx = ventpy.calculate_personnel_flow(15, 2600.0, ventpy.RegulatoryConfig.mexico())
    assert "numeral 8.4.4 a) 1)" in mx.regulation_ref


def test_demand_en_texto_lista_los_avisos_con_guion(tmp_path, capsys):
    import json
    from ventpy import cli
    archivo = tmp_path / "in.json"
    archivo.write_text(json.dumps(
        {"zone_type": "Stope", "num_workers": 1, "face_area_m2": 12.0}), encoding="utf-8")
    assert cli.main(["demand", str(archivo), "--standard", "mexico"]) == 0
    salida = capsys.readouterr().out
    assert "- [0]" not in salida
    assert "  - Velocity 0.17 m/min" in salida


def test_save_report_acepta_el_estilo(tmp_path):
    from ventpy import visualization as viz
    r = _gobernante(ventpy.RegulatoryConfig.peru()).calculate_total_demand(
        _labor(ventpy.ZoneType.DevelopmentFace, 12.0, 10))
    destino = tmp_path / "r.html"
    viz.save_report(r, str(destino), include_charts=False, style=viz.DEFAULT_STYLE)
    assert destino.read_text(encoding="utf-8").startswith("<!DOCTYPE html>")


@pytest.mark.parametrize("fila, par", [
    ({"num_workers": 5, "personnel.num_workers": 8}, "'num_workers' or 'personnel.num_workers'"),
    ({"altitude_masl": 4200, "atmospheric.altitude_masl": 3000},
     "'altitude_masl' or 'atmospheric.altitude_masl'"),
    ({"num_workers": 5, "leakage_factor": 0.1, "duct_params.duct_length_m": 200},
     "'leakage_factor' or 'duct_params'"),
])
def test_el_atajo_y_su_bloque_juntos_son_un_error(fila, par):
    from ventpy import tables
    with pytest.raises(ValueError, match=f"give {par}, not both"):
        tables.demand_table([fila])


def test_una_columna_anidada_desconocida_lista_los_campos_de_su_bloque():
    from ventpy import tables
    with pytest.raises(ValueError) as error:
        tables.demand_table([{"num_workers": 5, "blasting_params.kg": 50}])
    assert "blasting_params.explosive_kg" in str(error.value)
    assert "blasting_params.dilution_time_min" in str(error.value)


def test_simple_personnel_citation_carries_the_altitude_scale():
    # 6 m3/min per person at 4200 m a.s.l.: the citation must say where the 6 comes from
    simple = ventpy.calculate_personnel_flow(15, 4200.0, ventpy.RegulatoryConfig.peru())
    assert simple.flow_per_person_base == 6.0
    assert "Art. 247 altitude scale (>=4000 m a.s.l.)" in simple.regulation_ref
    assert simple.regulation_ref.endswith("[Governing: regulatory]")
    low = ventpy.calculate_personnel_flow(15, 1000.0, ventpy.RegulatoryConfig.peru())
    assert "altitude scale" not in low.regulation_ref
    chile = ventpy.calculate_personnel_flow(15, 4200.0, ventpy.RegulatoryConfig.chile())
    assert chile.regulation_ref == "DS 132, Art. 138 [Governing: regulatory]"


@pytest.mark.parametrize("table", [{"num_workers": [6, 7]}, "scenarios.csv", None, 5])
def test_a_table_that_is_not_rows_says_what_a_table_is(table):
    from ventpy import tables
    with pytest.raises(ValueError, match="pandas DataFrame or a list of dicts, one per row"):
        tables.demand_table(table)


def test_a_null_input_is_a_clear_error():
    from ventpy import _schema
    with pytest.raises(ValueError, match="expected an object"):
        _schema._build_ventilation_input(None)


def test_fan_report_carries_the_required_stall_margin():
    from ventpy import _schema
    curve = _schema._build_fan_curve({"points": [[1200.0, 900.0], [3600.0, 200.0]]})
    result = ventpy.FanCalculator.operating_point(
        curve, 0.08, ventpy.AtmosphericParams(), ventpy.FanOperatingParams())
    assert _schema._fan_operating_report(result)["stall_margin_required"] == 0.10


# --- una estación fuera de los límites de velocidad: la zona no cumple (24-dic) ---


def _zona_con_estacion(velocidad_mps, area=12.0):
    m = ventpy.ZoneMeasurement()
    m.zone_name = "Z"
    e = ventpy.AirflowStation()
    e.station_id, e.area_m2, e.velocity_mps = "E-1", area, velocidad_mps
    m.stations = [e]
    return m


def test_a_station_below_the_minimum_velocity_makes_the_zone_non_compliant():
    from ventpy import _schema
    # 18 m/min < 20 (DS 024, Art. 248) aunque el caudal sobra: 216 >= 100
    r = ventpy.CoverageCalculator.compare_zone(100.0, _zona_con_estacion(0.30))
    assert r.velocity_ok is False
    assert r.compliant is False
    assert r.deficit_m3min == 0.0
    assert _schema._zone_coverage_report(r)["status"] == "VELOCITY"


def test_a_zone_within_the_velocity_limits_keeps_its_verdict():
    ok = ventpy.CoverageCalculator.compare_zone(100.0, _zona_con_estacion(1.0))
    assert ok.velocity_ok and ok.compliant
    directa = ventpy.ZoneMeasurement()
    directa.zone_name, directa.q_measured_m3min = "Z", 150.0
    assert ventpy.CoverageCalculator.compare_zone(100.0, directa).velocity_ok
