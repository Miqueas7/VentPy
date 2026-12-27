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
    ("mexico-coal", True, False)])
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
