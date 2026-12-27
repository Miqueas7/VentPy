"""Normas de minas de carbón (0.5.1): presets peru_coal, colombia_coal y
mexico_coal (NOM-032-STPS-2008) y sus nombres en tablas y CLI."""
import pytest

import ventpy
from ventpy import _schema


def test_presets_de_carbon():
    p = ventpy.RegulatoryConfig.peru_coal()
    assert p.coal and p.standard == ventpy.RegulatoryStandard.DS024_Peru
    assert (p.min_flow_per_person, p.flow_above_threshold_1,
            p.flow_above_threshold_2, p.flow_above_threshold_3) == pytest.approx(
                (4.5, 6.3, 7.65, 9.0))
    c = ventpy.RegulatoryConfig.colombia_coal()
    assert c.coal and c.standard == ventpy.RegulatoryStandard.D1886_Colombia
    m = ventpy.RegulatoryConfig.mexico_coal()
    assert m.coal and m.standard == ventpy.RegulatoryStandard.NOM032_Mexico
    assert m.min_flow_per_person == 3.0 and m.flow_above_threshold_3 == 3.0
    assert m.diesel_hp_factor == 6.0
    assert "NOM-032-STPS-2008" in m.standard_name
    assert ventpy.RegulatoryConfig.for_standard(
        ventpy.RegulatoryStandard.NOM032_Mexico).coal
    for general in (ventpy.RegulatoryConfig.peru(), ventpy.RegulatoryConfig.chile(),
                    ventpy.RegulatoryConfig.colombia(), ventpy.RegulatoryConfig.mexico()):
        assert not general.coal


@pytest.mark.parametrize("name,coal,small", [
    ("peru", False, False), ("chile", False, False), ("colombia", False, False),
    ("mexico", False, False), ("chile-small-mining", False, True),
    ("peru-coal", True, False), ("colombia-coal", True, False),
    ("mexico-coal", True, False), ("chile-coal", True, False)])
def test_nombres_de_norma(name, coal, small):
    cfg = _schema._standard(name)
    assert cfg.coal == coal and cfg.small_mining == small


def test_nombre_desconocido_lista_los_validos():
    with pytest.raises(ValueError, match="mexico-coal"):
        _schema._standard("mexico_coal")


def test_mexico_carbon_nunca_cita_la_nom023():
    m = ventpy.RegulatoryConfig.mexico_coal()
    for topic in ventpy.RegulatoryTopic.__members__.values():
        cita = ventpy.regulation_reference(topic, m)
        assert "NOM-023" not in cita, topic
    for limite in ventpy.gas_limits(ventpy.RegulatoryStandard.NOM032_Mexico):
        assert "NOM-023" not in limite.regulation_ref
        assert "NOM-032" in limite.regulation_ref


def test_peru_carbon_cita_el_art_258():
    p = ventpy.RegulatoryConfig.peru_coal()
    assert "Art. 258" in ventpy.regulation_reference(
        ventpy.RegulatoryTopic.PersonnelFlow, p)


def test_metano_mexico_carbon_cita_la_nom032():
    p = ventpy.MethaneParams()
    p.production_t_day, p.specific_emission_m3_t = 1000.0, 5.0
    r = ventpy.project_methane(p, ventpy.RegulatoryConfig.mexico_coal())
    assert r.limit_pct == 1.0 and "NOM-032" in r.regulation_ref


def test_metano_nom032_una_sola_cita_en_frentes():
    cita = "NOM-032-STPS-2008, numerales 8.1.4 and 8.1.10.1 c) (1.0% at the faces)"
    p = ventpy.MethaneParams()
    p.production_t_day, p.specific_emission_m3_t = 1000.0, 5.0
    for cfg in (ventpy.RegulatoryConfig.mexico(), ventpy.RegulatoryConfig.mexico_coal()):
        assert ventpy.project_methane(p, cfg).regulation_ref == cita
    ch4 = next(g for g in ventpy.gas_limits(ventpy.RegulatoryStandard.NOM032_Mexico)
               if g.gas == ventpy.GasType.CH4)
    assert "numerales 8.1.4 and 8.1.10.1 c)" in ch4.regulation_ref
    assert "8.1.10.3" not in ch4.regulation_ref


def test_chile_pequena_mineria_cita_el_art_627_en_velocidad():
    T = ventpy.RegulatoryTopic.AirVelocityLimits
    cita = ventpy.regulation_reference(T, ventpy.RegulatoryConfig.chile_small_mining())
    assert "Art. 627" in cita and "Título XV" in cita and "Art. 138" not in cita
    assert "15 and 150 m/min" in cita
    assert "Art. 138 inc. 3" in ventpy.regulation_reference(T, ventpy.RegulatoryConfig.chile())
    # la demanda la toma de la configuración: 12 m2 x 15 m/min
    r = _demanda("chile-small-mining", workers=1, area=12.0)
    assert r.q_velocity_m3min == pytest.approx(180.0)


# ---------------------------------------------------------------------------
# Reglas de carbón en la demanda (Tarea 2)
# ---------------------------------------------------------------------------
def _demanda(norma, workers=10, altitud=1000.0, area=0.0, zona=None, fleet_hp=None, **campos):
    inp = ventpy.VentilationInput()
    inp.num_workers = workers
    inp.atmospheric.altitude_masl = altitud
    inp.face_area_m2 = area
    if zona is not None:
        inp.zone_type = zona
    if fleet_hp:
        f = ventpy.DieselFleet()
        f.add_equipment("LHD", fleet_hp, 1.0, 1.0)
        inp.diesel_fleet = f
    for k, v in campos.items():
        setattr(inp, k, v)
    return ventpy.VentilationGovernor(_schema._standard(norma)).calculate_total_demand(inp)


@pytest.mark.parametrize("altitud,q", [(1000, 45.0), (2000, 63.0), (3500, 77.0), (4200, 90.0)])
def test_peru_carbon_por_persona_y_altitud(altitud, q):
    assert _demanda("peru-coal", altitud=altitud).q_personnel_m3min == pytest.approx(q)


def test_peru_zona_gaseada_dobla_el_escalado():
    assert _demanda("peru-coal", altitud=2000, ch4_percent=0.6).q_personnel_m3min == 126.0
    r = _demanda("peru-coal", altitud=2000, ch4_percent=0.5)   # «superior a 0.5 %»
    assert r.q_personnel_m3min == 63.0
    avisos = _demanda("peru-coal", ch4_percent=0.6).warnings
    assert any("Art. 259" in w for w in avisos)
    gas = next(w for w in avisos if "Gassy zone" in w)
    assert "c)" in gas and "d)" in gas and "evacuat" in gas        # Art. 259 c) y d)


def test_colombia_carbon_factor_diesel_por_co_del_escape():
    q = lambda **k: _demanda("colombia-coal", workers=0, fleet_hp=100.0, **k).q_diesel_m3min
    assert q(diesel_exhaust_co_ppm=800.0) == 400.0
    assert q(diesel_exhaust_co_ppm=1200.0) == 600.0
    assert q() == 600.0
    r = _demanda("colombia-coal", workers=0, fleet_hp=100.0, diesel_exhaust_co_ppm=1500.0)
    assert r.q_diesel_m3min == 600.0
    assert any("0.12%" in w for w in r.warnings)
    assert not any("ignored" in w for w in r.warnings)


def test_colombia_general_tambien_usa_el_co_del_escape():
    # el Art. 54 es del capítulo general: rige en toda mina subterránea con diésel
    r = _demanda("colombia", workers=0, fleet_hp=100.0, diesel_exhaust_co_ppm=800.0)
    assert r.q_diesel_m3min == 400.0
    assert any("Art. 54" in w for w in r.warnings)
    assert not any("ignored" in w for w in r.warnings)
    r = _demanda("colombia", workers=0, fleet_hp=100.0, diesel_exhaust_co_ppm=1500.0)
    assert r.q_diesel_m3min == 600.0 and any("0.12%" in w for w in r.warnings)


@pytest.mark.parametrize("norma", ["peru", "peru-coal", "chile", "chile-small-mining",
                                   "chile-coal", "mexico", "mexico-coal"])
def test_co_del_escape_fuera_de_colombia_se_ignora_con_aviso(norma):
    r = _demanda(norma, workers=0, fleet_hp=100.0, diesel_exhaust_co_ppm=800.0)
    assert any("diesel_exhaust_co_ppm" in w and "ignored" in w for w in r.warnings)
    assert r.q_diesel_m3min == _demanda(norma, workers=0, fleet_hp=100.0).q_diesel_m3min


@pytest.mark.parametrize("via,v_mpm", [
    (ventpy.CoalAirway.Trolley, 60.0), (ventpy.CoalAirway.Production, 30.0),
    (ventpy.CoalAirway.AuxCoal, 18.0), (ventpy.CoalAirway.AuxUp, 30.0),
    (ventpy.CoalAirway.AuxDown, 12.0), (ventpy.CoalAirway.AuxRock, 12.0)])
def test_colombia_carbon_velocidad_minima_por_via(via, v_mpm):
    r = _demanda("colombia-coal", workers=1, area=10.0, coal_airway=via)
    assert r.q_velocity_m3min == pytest.approx(v_mpm * 10.0)


def test_colombia_carbon_sin_via_avisa():
    r = _demanda("colombia-coal", workers=1, area=10.0)
    assert r.q_velocity_m3min == 0.0
    assert any("coal_airway" in w for w in r.warnings)


def test_colombia_carbon_tajo_maximo_270_sin_bandera():
    r = _demanda("colombia-coal", workers=1200, area=12.0, zona=ventpy.ZoneType.Stope)
    assert any("maximum 270" in w for w in r.warnings)


def test_mexico_carbon():
    r = _demanda("mexico-coal", workers=10, fleet_hp=100.0, area=10.0)
    assert r.q_personnel_m3min == 30.0 and r.q_diesel_m3min == 600.0
    assert r.q_velocity_m3min == pytest.approx(300.0)          # 0.5 m/s x 10 m2
    assert ventpy.max_air_velocity_mpm(ventpy.RegulatoryStandard.NOM032_Mexico) == 480.0


@pytest.mark.parametrize("norma", ["colombia-coal", "mexico-coal"])
def test_metano_sobre_frente_avisa(norma):
    assert any("1.0%" in w for w in _demanda(norma, ch4_percent=1.2).warnings)
    assert not any("1.0%" in w for w in _demanda(norma, ch4_percent=0.9).warnings)


def test_datos_de_carbon_con_norma_general_avisan():
    assert any("ch4_percent" in w for w in _demanda("peru", ch4_percent=0.6).warnings)
    assert _demanda("peru", ch4_percent=0.6).q_personnel_m3min == 30.0


@pytest.mark.parametrize("campo,valor", [("ch4_percent", -0.1), ("ch4_percent", 101.0),
                                         ("diesel_exhaust_co_ppm", -1.0)])
def test_datos_de_carbon_fuera_de_dominio(campo, valor):
    with pytest.raises(ValueError):
        _demanda("peru-coal", **{campo: valor})


def test_tabla_de_demanda_con_columnas_de_carbon():
    out = ventpy.tables.demand_table([
        {"scenario": "A", "num_workers": 10, "face_area_m2": 10.0,
         "coal_airway": "trolley", "ch4_percent": 0.2, "diesel_exhaust_co_ppm": 700.0}],
        standard="colombia-coal")
    assert out[0]["q_velocity_m3min"] == pytest.approx(600.0)


# ---------------------------------------------------------------------------
# chile-coal: DS 132, Título V (sin caudales propios, Art. 266)
# ---------------------------------------------------------------------------
def test_chile_carbon_preset_igual_a_chile_salvo_el_carbon():
    c, g = ventpy.RegulatoryConfig.chile_coal(), ventpy.RegulatoryConfig.chile()
    assert c.coal and not c.small_mining and c.standard == ventpy.RegulatoryStandard.DS132_Chile
    assert (c.min_flow_per_person, c.flow_above_threshold_3, c.diesel_hp_factor) == (
        g.min_flow_per_person, g.flow_above_threshold_3, g.diesel_hp_factor)
    cita = ventpy.regulation_reference(ventpy.RegulatoryTopic.PersonnelFlow, c)
    assert "Art. 138" in cita and "Art. 266" in cita
    assert _demanda("chile-coal").q_personnel_m3min == _demanda("chile").q_personnel_m3min


def test_chile_mina_de_carbon_con_norma_general_apunta_a_chile_coal():
    assert any("chile-coal" in w for w in _demanda("chile", coal_mine=True).warnings)


def test_chile_carbon_metano_avisa_sobre_dos_por_ciento():
    assert not any("Methane" in w for w in _demanda("chile-coal", ch4_percent=1.5).warnings)
    assert any("> 2.0%" in w and "Art. 274" in w
               for w in _demanda("chile-coal", ch4_percent=2.1).warnings)
    assert any("chile-coal" in w for w in _demanda("chile", ch4_percent=1.5).warnings)
