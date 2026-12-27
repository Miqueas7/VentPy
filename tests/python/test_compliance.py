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


# ---------------------------------------------------------------- Tarea 7
M = ventpy.MethaneSite
CW = ventpy.CoalAirway
Z = ventpy.ZoneType
WL = ventpy.Workload


def D(**k):
    return mk(ventpy.DustMeasurement, **k)


def H(**k):
    return mk(ventpy.HeatInput, **k)


def test_polvo():
    assert st(C.dust(D(inhalable_mgm3=10, respirable_mgm3=3.1), cfg("peru"))) == {
        "inhalable": S.Compliant, "respirable": S.NonCompliant}
    m = {c.check: c for c in C.dust(D(inhalable_mgm3=6, hours_day=12), cfg("mexico"))}
    assert m["inhalable"].limit == pytest.approx(5.0)                       # 10 x Fc 0.5
    assert "10.4.1" in m["inhalable"].notes
    p = {c.check: c for c in C.dust(D(inhalable_mgm3=6, hours_day=12), cfg("peru"))}
    assert p["inhalable"].limit == 10 and "no method" in p["inhalable"].notes
    assert C.dust(D(respirable_mgm3=1), cfg("colombia"))[0].status == S.NotRegulated
    ch = {c.check: c for c in C.dust(D(respirable_mgm3=1.0, hours_day=12, altitude_masl=3000),
                                     cfg("chile"))}
    assert ch["respirable"].limit == pytest.approx(2.4 * 0.5 * 0.69, abs=0.02)   # Fj x Fa
    assert st(C.dust(D(silica_mgm3=0.06), cfg("peru"))) == {"silica": S.NonCompliant}
    assert C.dust(D(), cfg("peru"))[0].status == S.InsufficientData


def test_metano():
    assert st(C.methane(M.Face, 0.99, False, cfg("colombia-coal"))) == {"ch4": S.Compliant}
    assert st(C.methane(M.Face, 1.0, False, cfg("colombia-coal"))) == {"ch4": S.NonCompliant}   # «a partir de»
    assert st(C.methane(M.StopeReturn, 1.6, False, cfg("colombia-coal"))) == {"ch4": S.NonCompliant}
    assert st(C.methane(M.Face, 0.5, True, cfg("colombia-coal"))) == {"ch4": S.NonCompliant}  # Art. 162
    assert st(C.methane(M.MainReturn, 1.5, False, cfg("mexico-coal"))) == {"ch4": S.NonCompliant}   # «se alcance»
    assert st(C.methane(M.Face, 0.5, True, cfg("mexico-coal"))) == {"ch4": S.Compliant}
    g = C.methane(M.Face, 0.6, False, cfg("peru-coal"))[0]
    assert g.status == S.NotRegulated and "gassy" in g.notes
    n = C.methane(M.Face, 0.6, False, cfg("colombia"))[0]
    assert n.status == S.NotRegulated and "colombia-coal" in n.notes
    ch = C.methane(M.Face, 2.1, False, cfg("chile"))[0]       # Art. 274: Título V, solo carbón
    assert ch.status == S.NotRegulated and "Título V" in ch.citation
    assert C.methane(M.Face, None, False, cfg("colombia-coal"))[0].status == S.InsufficientData


def test_velocidad_carbon():
    assert st(C.air_velocity(0.29, CW.AuxCoal, Z.DevelopmentFace, True,
                             cfg("colombia-coal")))["min"] == S.NonCompliant
    assert st(C.air_velocity(4.6, CW.Production, Z.Stope, True,
                             cfg("colombia-coal")))["max"] == S.NonCompliant
    assert st(C.air_velocity(0.5, None, Z.DevelopmentFace, True, cfg("mexico-coal"))) == {
        "min": S.Compliant, "max": S.Compliant}
    assert st(C.air_velocity(0.3, None, Z.DevelopmentFace, True, cfg("peru"))) == {
        "min": S.NonCompliant, "max": S.Compliant}                    # 18 < 20 m/min
    assert st(C.air_velocity(1.0, None, Z.DevelopmentFace, True, cfg("mexico")))["max"] == S.NotRegulated


def test_calor():
    c = {x.check: x for x in C.heat(H(wet_bulb_c=25, globe_c=35, workload=WL.Moderate), cfg("chile"))}
    assert c["wbgt"].measured == pytest.approx(28.0) and c["wbgt"].status == S.NonCompliant
    assert C.heat(H(wet_bulb_c=25, globe_c=35, metabolic_kcalh=300.0),
                  cfg("chile"))[0].status == S.Compliant                  # liviana: 30.0
    assert C.heat(H(wet_bulb_c=20, globe_c=25, workload=WL.Light, work_fraction=0.8),
                  cfg("peru"))[0].status == S.Compliant
    accion = C.heat(H(wet_bulb_c=26, globe_c=32, workload=WL.Light, work_fraction=0.8),
                    cfg("peru"))[0]                                       # 27.8: bajo el nivel de 28.0
    assert accion.status == S.Compliant
    sobre = C.heat(H(wet_bulb_c=27, globe_c=32, workload=WL.Light, work_fraction=0.8),
                   cfg("peru"))[0]                                        # 28.5: sobre la acción
    assert sobre.status == S.Compliant and "action level" in sobre.notes
    k = {x.check: x for x in C.heat(H(wet_bulb_c=26, dry_bulb_c=32, air_velocity_ms=1.0,
                                      exposure_hours=7), cfg("colombia"))}
    assert k["exposure_time"].status == S.Compliant                       # te 26.8: sin límite
    assert C.heat(H(wet_bulb_c=28, dry_bulb_c=34, air_velocity_ms=0.2, exposure_hours=5),
                  cfg("colombia"))[0].status == S.NonCompliant            # te 29.6 -> 4 h
    assert C.heat(H(wet_bulb_c=25, globe_c=35), cfg("chile"))[0].status == S.InsufficientData
    assert C.heat(H(workload=WL.Light), cfg("mexico"))[0].status == S.InsufficientData


# ---------------------------------------------------------------- auditoría normativa
def test_polvo_de_carbon():
    pe = {c.check: c for c in C.dust(D(respirable_mgm3=1.0), cfg("peru-coal"))}
    assert pe["respirable"].limit == 0.9 and pe["respirable"].status == S.NonCompliant
    assert "bituminous" in pe["respirable"].notes
    assert "fraction not stated" in pe["respirable"].citation
    an = {c.check: c for c in C.dust(D(respirable_mgm3=0.5, anthracite=True), cfg("mexico-coal"))}
    assert an["respirable"].limit == 0.4 and "143" in an["respirable"].citation


def test_silice_por_tipo():
    ST = ventpy.SilicaType
    c = C.dust(D(silica_mgm3=0.05, silica_type=ST.Cristobalite), cfg("chile"))[0]
    assert c.limit == pytest.approx(0.04) and c.status == S.NonCompliant
    t = C.dust(D(silica_mgm3=0.08, silica_type=ST.Tripoli), cfg("peru"))[0]
    assert t.limit == 0.1 and t.status == S.Compliant and "row 50" in t.citation
    assert C.dust(D(silica_mgm3=0.02, silica_type=ST.Tripoli), cfg("mexico"))[0].limit == 0.025


def test_metano_chile_antes_de_tronar_es_de_carbon():
    # DS 132, Art. 285 también está en el Título V (minas de carbón)
    c = C.methane(M.Face, 1.6, True, cfg("chile"))[0]
    assert c.status == S.NotRegulated and "285" in c.citation and "coal" in c.citation


def test_ducto_chile_solo_en_galerias_en_desarrollo():
    # DS 132, Art. 141: «En las galerías en desarrollo»; en tajos no fija distancia
    t = C.auxiliary_ventilation(X(duct_to_face_m=40, working=W.Stope), cfg("chile"))[0]
    assert t.status == S.NotRegulated and "Art. 141" in t.citation
    assert st(C.auxiliary_ventilation(X(duct_to_face_m=31, working=W.Preparation),
                                      cfg("chile")))["duct_to_face"] == S.NonCompliant


def test_zona_gaseada_peru_nombra_los_cuatro_literales():
    n = C.methane(M.Face, 0.6, False, cfg("peru-coal"))[0].notes
    assert "Art. 259 a" in n and all(f"{x})" in n for x in "bcd") and "evacuat" in n


def test_aforo_semanal_nom032():
    c = C.survey_interval(ventpy.SurveyKind.General, None, 8.0, None, cfg("mexico-coal"))[0]
    assert c.status == S.NonCompliant and "8.1.11.1" in c.citation


def test_citas_corregidas():
    aux = mk(ventpy.AuxVentilationInput, single_access=True, advance_m=12.0,
             has_auxiliary_fan=False)
    assert "Art. 55" in C.auxiliary_ventilation(aux, cfg("colombia"))[0].citation
    r = C.reentry(10.0, True, ventpy.Initiation.Other, True, None, cfg("colombia"))[0]
    assert "944" in r.citation
    assert "7.10" in C.methane(M.Face, 0.4, True, cfg("mexico-coal"))[0].citation


# ---------------------------------------------------------------- gases y polvo total (0.5.1)
G = ventpy.GasType


def GE(**k):
    return mk(ventpy.GasExposureMeasurement, **k)


def gx(medida, norma):
    return {c.check: c for c in C.gas_exposure(medida, cfg(norma))}


def test_gas_chile_fj_y_cita_doble():
    r = gx(GE(gas=G.CO, twa=32.0, hours_day=10), "chile")
    assert r["twa"].limit == pytest.approx(30.8) and r["twa"].status == S.NonCompliant
    assert "Art. 66" in r["twa"].citation and "Art. 62" in r["twa"].citation
    assert r["stel"].status == S.NotRegulated and r["ceiling"].status == S.NotRegulated
    assert gx(GE(gas=G.CO, twa=32.0), "chile")["twa"].limit == 44.0   # el LPP del CO es 44


def test_gas_colombia_brief_scala_y_peru_sin_metodo():
    r = gx(GE(gas=G.H2S, twa=0.6, stel=4.0, hours_day=12), "colombia")
    assert r["twa"].limit == pytest.approx(0.5) and r["twa"].status == S.NonCompliant
    assert r["stel"].limit == 5.0 and r["stel"].status == S.Compliant
    p = gx(GE(gas=G.NO2, twa=2.9, hours_day=12), "peru")
    assert p["twa"].limit == 3.0 and "no method" in p["twa"].notes
    m = gx(GE(gas=G.CO, twa=18.0, peak=60.0, hours_day=10), "mexico-coal")
    assert m["twa"].limit == pytest.approx(17.5) and m["ceiling"].limit == 50.0
    assert m["ceiling"].status == S.NonCompliant


def test_gas_excursiones():
    r = gx(GE(gas=G.CO, peak=230.0, excursions_per_day=5, min_gap_min=45.0), "chile")
    assert (r["excursion_peak"].limit, r["excursion_peak"].status) == (220.0, S.NonCompliant)
    assert "Art. 60" in r["excursion_peak"].citation
    assert r["excursions_per_day"].status == S.NonCompliant
    assert r["excursion_gap"].status == S.NonCompliant
    assert gx(GE(gas=G.NO2, peak=6.0), "chile")["excursion_peak"].limit == 5.0   # el LPT
    c = gx(GE(gas=G.CO2, excursions_per_day=4, min_gap_min=60.0), "colombia")
    assert c["excursions_per_day"].status == S.Compliant and "par. 3" in c["excursion_gap"].citation
    assert gx(GE(gas=G.CO, excursions_per_day=4), "colombia")["excursions_per_day"].status \
        == S.NotRegulated
    assert "excursion_peak" not in gx(GE(gas=G.CO, twa=10.0), "chile")


def test_gas_oxigeno_y_metano():
    p = gx(GE(gas=G.O2, lowest=19.0, peak=23.0), "peru")
    assert set(p) == {"min", "ceiling"} and p["min"].status == S.NonCompliant
    assert p["ceiling"].limit == 22.5 and p["min"].unit == "%"
    assert gx(GE(gas=G.O2, lowest=18.5), "mexico")["min"].limit == 18.0
    m, = C.gas_exposure(GE(gas=G.CH4, twa=0.3), cfg("colombia-coal"))
    assert m.status == S.NotRegulated and "methane" in m.notes
    with pytest.raises(ValueError):
        C.gas_exposure(GE(gas=G.CO, twa=-1.0), cfg("peru"))


def test_polvo_total_chile():
    r, = C.dust(D(total_mgm3=6.0, hours_day=10), cfg("chile"))
    assert r.check == "total" and r.limit == pytest.approx(5.6) and r.status == S.NonCompliant
    assert "Art. 66" in r.citation
    assert C.dust(D(total_mgm3=6.0), cfg("peru"))[0].status == S.NotRegulated
    assert "total" not in st(C.dust(D(respirable_mgm3=1.0), cfg("chile")))


def test_gas_metano_higienico_en_ppm():
    # Anexo 15 (techo 5000 ppm) y NOM-010 (VLE-PPT 1000 ppm) son límites de
    # exposición: se evalúan aquí; los % de explosividad van al tema methane.
    filas = {c.check: c for c in C.gas_exposure(GE(gas=G.CH4, peak=6000.0), cfg("peru"))}
    assert filas["ceiling"].status == S.NonCompliant and filas["ceiling"].limit == 5000.0
    filas = {c.check: c for c in C.gas_exposure(GE(gas=G.CH4, twa=1200.0), cfg("mexico"))}
    assert filas["twa"].status == S.NonCompliant and filas["twa"].limit == 1000.0
    m, = C.gas_exposure(GE(gas=G.CH4, twa=0.3), cfg("chile"))
    assert m.status == S.NotRegulated and "methane" in m.notes


# ---------------------------------------------------------------- chile-coal y lecturas de metano
def test_chile_carbon_metano_y_polvo():
    assert st(C.methane(M.Face, 2.0, False, cfg("chile-coal"))) == {"ch4": S.Compliant}
    assert st(C.methane(M.Face, 2.1, False, cfg("chile-coal"))) == {"ch4": S.NonCompliant}
    antes = C.methane(M.Face, 1.6, True, cfg("chile-coal"))[0]          # Art. 285: 1.5 %
    assert antes.status == S.NonCompliant and "Art. 285" in antes.citation
    assert "use chile-coal" in C.methane(M.Face, 1.0, False, cfg("chile"))[0].notes
    p = C.dust(D(respirable_mgm3=1.8), cfg("chile-coal"))[0]            # DS 594, Art. 66: 1.7
    assert p.limit == pytest.approx(1.7) and p.status == S.NonCompliant
    assert "DS 594" in p.citation and "DS 024" not in p.citation
    a = C.dust(D(respirable_mgm3=0.3, anthracite=True), cfg("chile-coal"))[0]
    assert a.status == S.NotRegulated and "anthracite" in a.citation


CC = ventpy.CoalCategory


def mon(nombre, interval=None, continuous=None, category=None, start=None, blast=None, ch4=None):
    return {c.check: c for c in C.methane_monitoring(interval, continuous, category, start,
                                                     blast, ch4, cfg(nombre))}


def test_categorias_de_carbon_exportadas():
    assert set(CC.__members__) == {"I", "II", "III"}
    assert "CoalCategory" in ventpy.__all__


def test_lecturas_de_metano_colombia():
    assert mon("colombia-coal", 60)["coal_category"].status == S.InsufficientData
    i = mon("colombia-coal", 300, category=CC.I, start=True, blast=False)
    assert i["at_shift_start"].status == S.Compliant and i["before_blasting"].status == S.NonCompliant
    assert i["interval"].status == S.NotRegulated
    ii = mon("colombia-coal", 121, category=CC.II, start=True, blast=True)
    assert ii["interval"].status == S.NonCompliant and ii["interval"].limit == 120
    iii = mon("colombia-coal", category=CC.III, continuous=True, start=True)
    assert iii["continuous"].status == S.Compliant and "Art. 60 num. 3" in iii["continuous"].citation


def test_lecturas_de_metano_chile_peru_mexico():
    ch = mon("chile-coal", 30, blast=True)
    assert ch["interval"].status == S.Compliant and "Art. 279" in ch["interval"].citation
    assert mon("chile-coal", 45)["interval"].status == S.NonCompliant
    assert mon("peru-coal", 61, ch4=0.6)["interval"].status == S.NonCompliant
    assert mon("peru-coal", 240, ch4=0.4)["interval"].status == S.NotRegulated
    assert mon("peru-coal", 30)["interval"].status == S.InsufficientData
    mx = mon("mexico-coal", start=True, blast=False)
    assert mx["at_shift_start"].status == S.Compliant and "8.2.13.2" in mx["at_shift_start"].citation
    assert mx["before_blasting"].status == S.NonCompliant


@pytest.mark.parametrize("nombre,coal", [("peru", "peru-coal"), ("chile", "chile-coal"),
                                         ("colombia", "colombia-coal"), ("mexico", "mexico-coal"),
                                         ("chile-small-mining", "chile-coal")])
def test_lecturas_de_metano_fuera_del_carbon(nombre, coal):
    r = C.methane_monitoring(30, True, CC.III, True, True, 2.0, cfg(nombre))
    assert len(r) == 1 and r[0].status == S.NotRegulated and f"use {coal}" in r[0].notes


def test_intervalo_negativo_es_error():
    with pytest.raises(ValueError, match="interval_min"):
        C.methane_monitoring(-5, None, None, None, None, None, cfg("chile-coal"))



def test_gas_metano_sin_trampa_de_unidades():
    # en carbón manda la explosividad: siempre el tema methane, aunque la tabla esté en ppm
    m, = C.gas_exposure(GE(gas=G.CH4, peak=0.6), cfg("peru-coal"))
    assert m.status == S.NotRegulated and "methane" in m.notes
    m, = C.gas_exposure(GE(gas=G.CH4, twa=0.6), cfg("mexico-coal"))
    assert m.status == S.NotRegulated
    # norma general: se evalúa en ppm y cada fila recuerda la unidad
    for fila in C.gas_exposure(GE(gas=G.CH4, peak=6000.0), cfg("peru")):
        assert "10,000 ppm" in fila.notes



def test_chile_carbon_retorno_de_tajo_no_regulado():
    # Art. 274 fija 2 % en frentes de arranque y 0,75 % en el retorno general; nada más
    for v in (0.7, 0.8):
        r, = C.methane(M.StopeReturn, v, False, cfg("chile-coal"))
        assert r.status == S.NotRegulated and "Art. 274" in r.citation
    assert C.methane(M.MainReturn, 0.8, False, cfg("chile-coal"))[0].status == S.NonCompliant
