"""Núcleo de cumplimiento (0.5.1): una comprobación por tema y norma, con
cita del artículo o la declaración de que la norma no fija el valor."""
import math

import pytest

import ventpy
from ventpy import _schema

C = ventpy.ComplianceCalculator
S = ventpy.ComplianceStatus
K = ventpy.SurveyKind
I = ventpy.Initiation


def cfg(nombre):
    return _schema._standard(nombre)


def st(checks):
    return {c.check: c.status for c in checks}


# ---------------------------------------------------------------- Tarea 5
def test_balance():
    r, = C.air_balance(1000, 905, cfg("peru"))
    assert (r.status, r.limit, r.unit) == (S.Compliant, 10.0, "%")
    assert r.measured == pytest.approx(9.5) and r.margin == pytest.approx(0.05)
    assert "Art. 252" in r.citation and "engineering criterion" in r.notes
    assert C.air_balance(1000, 880, cfg("peru"))[0].status == S.NonCompliant
    r, = C.air_balance(1000, 860, cfg("chile"))
    assert (r.status, r.limit) == (S.Compliant, 15.0) and "Art. 139" in r.citation
    assert C.air_balance(1000, 800, cfg("colombia"))[0].status == S.NotRegulated
    assert C.air_balance(1000, 800, cfg("mexico-coal"))[0].status == S.NotRegulated
    assert C.air_balance(1000, 800, cfg("chile-small-mining"))[0].status == S.NotRegulated
    r, = C.air_balance(None, 800, cfg("peru"))
    assert r.status == S.InsufficientData and math.isnan(r.measured)


def test_balance_con_ingreso_cero_es_dato_insuficiente():
    assert C.air_balance(0, 0, cfg("peru"))[0].status == S.InsufficientData


def test_aforos():
    assert C.survey_interval(K.General, 6.0, None, None, cfg("peru"))[0].status == S.Compliant
    assert C.survey_interval(K.General, 6.1, None, None, cfg("peru"))[0].status == S.NonCompliant
    assert C.survey_interval(K.InletOutlet, 3.2, None, None, cfg("chile"))[0].status == S.NonCompliant
    assert C.survey_interval(K.General, 5.0, None, None, cfg("chile"))[0].status == S.Compliant
    assert C.survey_interval(K.General, 11.0, None, 1500, cfg("chile-small-mining"))[0].status == S.Compliant
    assert C.survey_interval(K.General, 11.0, None, 800, cfg("chile-small-mining"))[0].status == S.NotRegulated
    assert C.survey_interval(K.General, 11.0, None, None,
                             cfg("chile-small-mining"))[0].status == S.InsufficientData
    assert C.survey_interval(K.General, None, 8, None, cfg("colombia"))[0].status == S.NonCompliant
    assert C.survey_interval(K.InletOutlet, None, 7, None, cfg("colombia"))[0].status == S.Compliant
    assert C.survey_interval(K.General, 9.0, None, None, cfg("mexico"))[0].status == S.NotRegulated
    assert C.survey_interval(K.General, None, None, None, cfg("peru"))[0].status == S.InsufficientData


def test_panel():
    r, = C.main_fan_panel(2831, False, cfg("peru"))
    assert r.status == S.NonCompliant and "Art. 251" in r.citation
    assert C.main_fan_panel(2830, False, cfg("peru"))[0].status == S.Compliant
    assert C.main_fan_panel(5000, True, cfg("peru"))[0].status == S.Compliant
    assert C.main_fan_panel(5000, None, cfg("peru"))[0].status == S.InsufficientData
    assert C.main_fan_panel(5000, False, cfg("chile"))[0].status == S.NotRegulated


def test_reingreso():
    checks = {c.check: c for c in C.reentry(20, True, I.Other, False, None, cfg("colombia"))}
    assert checks["wait_time"].status == S.Compliant and checks["wait_time"].limit == 15
    assert "Art. 157" in checks["wait_time"].citation
    falla = {c.check: c for c in C.reentry(20, True, I.Other, True, None, cfg("colombia"))}
    assert falla["wait_time"].status == S.NonCompliant and falla["wait_time"].limit == 30
    assert st(C.reentry(10, True, I.Other, False, None, cfg("peru")))["wait_time"] == S.NotRegulated
    assert st(C.reentry(10, False, I.Other, False, None, cfg("peru")))["gases"] == S.NonCompliant
    assert st(C.reentry(29, True, I.Other, True, None, cfg("peru")))["wait_time"] == S.NonCompliant
    assert st(C.reentry(29, True, I.Fuse, False, None, cfg("chile")))["wait_time"] == S.NonCompliant
    assert st(C.reentry(29, True, I.Other, False, None, cfg("chile")))["wait_time"] == S.NotRegulated
    assert st(C.reentry(30, True, I.Other, False, False, cfg("mexico")))["no_smoke"] == S.NonCompliant
    assert st(C.reentry(30, True, I.Other, False, True, cfg("mexico-coal")))["wait_time"] == S.Compliant
    assert st(C.reentry(None, None, I.Other, False, None, cfg("colombia")))["wait_time"] == S.InsufficientData
