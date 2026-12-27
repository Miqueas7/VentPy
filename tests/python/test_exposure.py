"""Corrección de límites por jornada (0.5.1): Fj de Chile (DS 594 Art. 62),
Brief y Scala de Colombia (Decreto 1886 Art. 39 par. 2), NOM-010 10.4.1 y
Perú sin método (Anexo 15)."""
import pytest

import ventpy


def test_chile_fj():
    assert ventpy.shift_factor("chile", 12).factor == 0.50          # (8/12)*(12/16)
    assert ventpy.shift_factor("chile", 10).factor == 0.70
    assert ventpy.shift_factor("chile", 9).factor == 0.83           # 0.8333 a dos decimales
    assert ventpy.shift_factor("chile", 8, 48).factor == 0.90       # Art. 62 inc. 2
    assert ventpy.shift_factor("chile", 8, 45).factor == 1.0
    corta = ventpy.shift_factor("chile", 7, 46)                     # inc. 2: solo jornadas de 8 h
    assert corta.factor == 1.0 and corta.method == "none"
    assert ventpy.shift_factor("chile-small-mining", 12).factor == 0.50
    assert "Art. 62" in ventpy.shift_factor("chile", 12).citation
    assert ventpy.altitude_factor_chile(456.0) == pytest.approx(0.60)


def test_chile_fa_con_dos_decimales():
    # DS 594, Art. 63: «El factor "Fa" deberá expresarse con dos decimales»
    assert ventpy.altitude_factor_chile(600.0) == 0.79      # 0.7895 sin redondear
    assert ventpy.altitude_factor_chile(500.0) == 0.66      # 0.6579
    assert ventpy.altitude_factor_chile(760.0) == 1.0


def test_chile_mas_de_48_horas_con_jornada_de_8_no_tiene_factor():
    with pytest.raises(ValueError):
        ventpy.shift_factor("chile", 8, 50)


def test_colombia_brief_scala():
    assert ventpy.shift_factor("colombia", 12).factor == pytest.approx(0.5)
    assert ventpy.shift_factor("colombia", 8, 48).factor == pytest.approx((40 / 48) * (120 / 128))
    assert ventpy.shift_factor("colombia", 12, 48).factor == pytest.approx(0.5)   # el menor
    assert ventpy.shift_factor("colombia", 8).factor == 1.0
    assert "Art. 39" in ventpy.shift_factor("colombia-coal", 12).citation


def test_jornada_corta_no_relaja_el_limite():
    r = ventpy.shift_factor("colombia", 6)
    assert r.factor == 1.0 and r.notes


def test_mexico_nom010():
    assert ventpy.shift_factor("mexico", 10).factor == pytest.approx(0.7)
    assert ventpy.shift_factor("mexico", 8, 48).factor == pytest.approx((40 / 48) * (120 / 128))
    with pytest.raises(ValueError):
        ventpy.shift_factor("mexico", 13)
    with pytest.raises(ValueError):
        ventpy.shift_factor("mexico", 5)
    with pytest.raises(ValueError):
        ventpy.shift_factor("mexico", 8, 70)
    assert "10.4.1" in ventpy.shift_factor("mexico-coal", 10).citation


def test_peru_sin_metodo():
    r = ventpy.shift_factor("peru", 12)
    assert r.factor == 1.0 and any("no method" in n for n in r.notes)
    assert ventpy.shift_factor("peru", 12, brief_scala=True).factor == pytest.approx(0.5)
    assert "engineering criterion" in ventpy.shift_factor("peru", 12, brief_scala=True).citation


@pytest.mark.parametrize("horas,semana", [(0, None), (25, None), (8, 0), (8, 169)])
def test_horas_fuera_de_dominio(horas, semana):
    with pytest.raises(ValueError):
        ventpy.shift_factor("colombia", horas, semana)


def test_acepta_el_enum_de_la_norma():
    assert ventpy.shift_factor(ventpy.RegulatoryStandard.DS132_Chile, 12).factor == 0.5
