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


# ---------------------------------------------------------------- Tarea 6
def mk(cls, **campos):
    obj = cls()
    for k, v in campos.items():
        setattr(obj, k, v)
    return obj


def E(**k):
    return mk(ventpy.ExhaustMeasurement, **k)


def A(**k):
    return mk(ventpy.AmbientDieselMeasurement, **k)


def X(**k):
    return mk(ventpy.AuxVentilationInput, **k)


W = ventpy.WorkingKind


def test_escape():
    assert st(C.diesel_exhaust(E(co_ppm=500, no2_ppm=100), cfg("peru"))) == {
        "co": S.NonCompliant, "no2": S.Compliant}                     # CO «por debajo de» 500
    assert st(C.diesel_exhaust(E(co_ppm=2000, nox_ppm=1001), cfg("chile"))) == {
        "co": S.Compliant, "nox": S.NonCompliant}
    m = {c.check: c for c in C.diesel_exhaust(
        E(co_ppm=100, no2_ppm=900, so2_ppm=900, aldehydes_ppm=11), cfg("mexico"))}
    assert m["co"].limit == 2500 and m["aldehydes"].status == S.NonCompliant
    assert m["so2"].status == S.Compliant and "8.11.6" in m["co"].citation
    k = {c.check: c for c in C.diesel_exhaust(E(co_ppm=100), cfg("mexico-coal"))}
    assert k["co"].limit == 25 and k["co"].status == S.NonCompliant and "0.0025" in k["co"].notes
    assert "13.5.15" in k["co"].citation
    assert C.diesel_exhaust(E(co_ppm=100), cfg("colombia"))[0].status == S.NotRegulated
    assert st(C.diesel_exhaust(E(so2_ppm=10), cfg("peru"))) == {"so2": S.NotRegulated}
    assert C.diesel_exhaust(E(), cfg("peru"))[0].status == S.InsufficientData


def test_ambiente():
    assert st(C.diesel_ambient(A(co_ppm=41, nox_ppm=20, formaldehyde_ppm=1.6), cfg("chile"))) == {
        "co": S.NonCompliant, "nox": S.Compliant, "formaldehyde": S.Compliant}
    assert st(C.diesel_ambient(A(co_ppm=25, no2_ppm=3.1), cfg("peru"))) == {
        "co": S.Compliant, "no2": S.NonCompliant}
    assert st(C.diesel_ambient(A(co_ppm=51), cfg("mexico-coal")))["co"] == S.NonCompliant
    assert st(C.diesel_ambient(A(co_ppm=51), cfg("mexico")))["co"] == S.NotRegulated
    assert st(C.diesel_ambient(A(co_ppm=51), cfg("colombia")))["co"] == S.NotRegulated


def test_auxiliar():
    r = st(C.auxiliary_ventilation(X(single_access=True, advance_m=61, has_auxiliary_fan=False,
                                     duct_to_face_m=15, working=W.Development), cfg("peru")))
    assert r == {"auxiliary_fan_required": S.NonCompliant, "duct_to_face": S.Compliant}
    assert st(C.auxiliary_ventilation(X(single_access=True, advance_m=60, has_auxiliary_fan=False),
                                      cfg("peru")))["auxiliary_fan_required"] == S.Compliant
    assert st(C.auxiliary_ventilation(X(duct_to_face_m=20, working=W.Stope),
                                      cfg("peru")))["duct_to_face"] == S.NotRegulated
    assert st(C.auxiliary_ventilation(X(duct_to_face_m=16, working=W.Preparation),
                                      cfg("peru")))["duct_to_face"] == S.NonCompliant
    assert st(C.auxiliary_ventilation(X(duct_to_face_m=30, working=W.Development),
                                      cfg("chile")))["duct_to_face"] == S.Compliant
    assert st(C.auxiliary_ventilation(X(duct_to_face_m=30, emergency_pipe_to_face_m=5,
                                        working=W.Development), cfg("mexico"))) == {
        "duct_to_face": S.NonCompliant, "emergency_pipe_to_face": S.NonCompliant}
    assert st(C.auxiliary_ventilation(X(single_access=True, advance_m=11, has_auxiliary_fan=False,
                                        working=W.Development),
                                      cfg("colombia")))["auxiliary_fan_required"] == S.NonCompliant
    assert st(C.auxiliary_ventilation(X(duct_to_face_m=10, working=W.Development),
                                      cfg("mexico-coal")))["duct_to_face"] == S.NotRegulated
    assert C.auxiliary_ventilation(X(), cfg("peru"))[0].status == S.InsufficientData
