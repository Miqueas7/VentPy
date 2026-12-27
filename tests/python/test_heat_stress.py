"""Carga térmica (0.5.1): TGBH de Chile (DS 594 Art. 96), México (NOM-015
9.4.1 y Tabla 1) y Perú (Guía N.º 2 del DS 024, Tabla 1); temperatura
efectiva de Colombia (Decreto 1886 Arts. 217 y 218)."""
import math

import pytest

import ventpy


def test_tgbh_interior_y_exterior():
    assert ventpy.heat_index("chile", 25, 35).index_c == pytest.approx(28.0)   # 0.7*25 + 0.3*35
    assert ventpy.heat_index("chile", 25, 35, dry_bulb_c=30, solar=True).index_c == pytest.approx(27.5)
    assert ventpy.heat_index("peru", 25, 35, dry_bulb_c=30, solar=True).index_c == pytest.approx(27.5)
    assert ventpy.heat_index("mexico-coal", 25, 35).index_c == pytest.approx(28.0)
    assert "Art. 96" in ventpy.heat_index("chile", 25, 35).citation


def test_cita_peru_tabla_1_nombra_el_anexo_13():
    # Art. 104: los valores son los del Anexo N.º 13; la Guía N.º 2 es el método
    cita = ventpy.heat_limit("peru", "moderate", 0.8).citation
    assert "Art. 104" in cita and "Anexo 13" in cita and "Guía N.º 2" in cita


def test_tgbh_necesita_el_globo():
    with pytest.raises(ValueError):
        ventpy.heat_index("chile", 25, None)
    with pytest.raises(ValueError):
        ventpy.heat_index("chile", 25, 35, solar=True)   # con sol falta la seca


def test_colombia_temperatura_efectiva():
    r = ventpy.heat_index("colombia", 26, None, dry_bulb_c=32, air_velocity_ms=1.0)
    assert r.index_c == pytest.approx(0.7 * 26 + 0.3 * 32 - 1.0)              # 26.8
    assert ventpy.heat_limit("colombia", "moderate", index_c=28).max_hours == float("inf")   # Art. 218: sin límite
    assert ventpy.heat_limit("colombia", "moderate", index_c=29.4).max_hours == 4   # fila superior
    assert ventpy.heat_limit("colombia", "moderate", index_c=31).max_hours == 2
    assert ventpy.heat_limit("colombia", "moderate", index_c=32).max_hours == 0
    assert any("rescue" in n for n in ventpy.heat_limit("colombia", "light", index_c=31.5).notes)
    with pytest.raises(ValueError):
        ventpy.heat_limit("colombia", "light")           # sin te no hay tiempo


def test_limites_tgbh():
    assert ventpy.heat_limit("chile", "moderate", 1.0).limit_c == 26.7
    assert ventpy.heat_limit("chile", "heavy", 0.25).limit_c == 30.0
    assert ventpy.heat_limit("chile", "light", 0.6).limit_c == 30.6            # 60 % -> régimen 75 %
    assert ventpy.heat_limit("mexico", "moderate", 0.75).limit_c == 27.8
    assert ventpy.heat_limit("mexico", "light", 0.5).limit_c == 31.7
    r = ventpy.heat_limit("peru", "moderate", 0.6)
    assert (r.limit_c, r.action_level_c) == (29.0, 26.0)
    assert ventpy.heat_limit("peru", "very_heavy", 0.1).limit_c == 30.0
    assert not ventpy.heat_limit("peru", "heavy", 0.9).allowed                 # «—» en la tabla
    assert math.isnan(ventpy.heat_limit("chile", "light").action_level_c)
    with pytest.raises(ValueError):
        ventpy.heat_limit("chile", "very_heavy")
    with pytest.raises(ValueError):
        ventpy.heat_limit("mexico", "light", 1.2)


def test_carga_por_metabolismo_chile():
    assert ventpy.workload_from_metabolic_chile(374) == ventpy.Workload.Light
    assert ventpy.workload_from_metabolic_chile(375) == ventpy.Workload.Moderate
    assert ventpy.workload_from_metabolic_chile(450) == ventpy.Workload.Moderate
    assert ventpy.workload_from_metabolic_chile(451) == ventpy.Workload.Heavy


def test_la_demanda_termica_remite_a_la_funcion_de_cada_pais():
    for norma, marca in (("peru", "Guía N.º 2"), ("chile", "Arts. 96 to 98"),
                         ("colombia", "Arts. 217 and 218"), ("mexico", "NOM-015")):
        cita = ventpy.regulation_reference(ventpy.RegulatoryTopic.ThermalStressReferral,
                                           ventpy.tables._s._standard(norma))
        assert marca in cita and "heat_index" in cita, (norma, cita)
