"""compliance_table: una fila por tema, una o más comprobaciones por fila."""
import datetime

import pytest

from ventpy import tables

FILAS = [
    {"id": "B1", "topic": "air_balance", "q_in_m3min": 1000, "q_out_m3min": 880},
    {"id": "D1", "topic": "diesel_exhaust", "co_ppm": 450, "no2_ppm": 90},
    {"id": "A1", "topic": "survey_interval", "survey": "general", "last_survey": "05/01/2026"},
]
COLUMNAS = ["id", "topic", "check", "measured", "limit", "unit", "comparison", "status",
            "margin", "citation", "notes"]


def test_tabla_de_cumplimiento():
    out = tables.compliance_table(FILAS, standard="peru", as_of="12/26/2026")
    assert [(r["id"], r["check"], r["status"]) for r in out] == [
        ("B1", "balance", "non_compliant"), ("D1", "co", "compliant"),
        ("D1", "no2", "compliant"), ("A1", "interval", "non_compliant")]   # 7.8 meses > 6
    assert list(out[0]) == COLUMNAS
    assert out[3]["measured"] == pytest.approx(7 + 25 / 31)


def test_tema_desconocido_para_antes_de_calcular():
    with pytest.raises(ValueError, match="air_balance"):
        tables.compliance_table([{"id": "X", "topic": "airbalance"}])


def test_columna_de_otro_tema_es_error():
    with pytest.raises(ValueError, match="co_ppm"):
        tables.compliance_table([{"id": "B", "topic": "air_balance", "co_ppm": 5}])


def test_celda_vacia_es_dato_insuficiente():
    out = tables.compliance_table(
        [{"id": "B", "topic": "air_balance", "q_in_m3min": 1000, "q_out_m3min": None}])
    assert out[0]["status"] == "insufficient_data" and out[0]["measured"] is None


def test_meses_de_calendario():
    out = tables.compliance_table([{"id": "A", "topic": "survey_interval", "survey": "general",
                                    "last_survey": "06/26/2026"}], standard="peru",
                                  as_of=datetime.date(2026, 12, 26))
    assert out[0]["status"] == "compliant" and out[0]["measured"] == 6.0   # 6 meses exactos


def test_texto_de_csv_y_enums():
    out = tables.compliance_table([
        {"id": "R", "topic": "reentry", "minutes_since_blast": "20", "initiation": "fuse",
         "misfire": "false", "gases_below_limits": "yes"},
        {"id": "V", "topic": "air_velocity", "velocity_ms": "0.29", "coal_airway": "aux_coal"},
        {"id": "H", "topic": "heat", "wet_bulb_c": 25, "globe_c": 35, "workload": "moderate"},
    ], standard="colombia-coal")
    estado = {(r["id"], r["check"]): r["status"] for r in out}
    assert estado[("V", "min")] == "non_compliant"
    assert ("H", "exposure_time") in estado          # Colombia: tiempo de permanencia
    with pytest.raises(ValueError, match="row 1"):
        tables.compliance_table([{"id": "R", "topic": "reentry", "misfire": "maybe"}])


def test_dataframe_entra_y_sale():
    pd = pytest.importorskip("pandas")
    out = tables.compliance_table(pd.DataFrame(FILAS[:2]), as_of="12/26/2026")
    assert isinstance(out, pd.DataFrame) and list(out.columns) == COLUMNAS


# --- revisión temprana ----------------------------------------------------------------
import math

import ventpy


def test_mediciones_negativas_son_error():
    for fila in ({"id": "E", "topic": "diesel_exhaust", "co_ppm": -5},
                 {"id": "D", "topic": "dust", "respirable_mgm3": -1},
                 {"id": "S", "topic": "survey_interval", "survey": "general",
                  "months_elapsed": -3},
                 {"id": "X", "topic": "auxiliary_ventilation", "single_access": True,
                  "advance_m": -5, "has_auxiliary_fan": False},
                 {"id": "F", "topic": "main_fan_panel", "fan_q_m3min": -10,
                  "has_control_panel": False},
                 {"id": "H", "topic": "heat", "wet_bulb_c": -300, "globe_c": 20,
                  "workload": "light"}):
        with pytest.raises(ValueError, match="row 1"):
            tables.compliance_table([fila], standard="peru")
    with pytest.raises(ValueError, match="row 1"):
        tables.compliance_table([{"id": "M", "topic": "methane", "ch4_percent": -2}],
                                standard="colombia-coal")
    # El signo no se pierde en |entrada - salida| ni detrás de un «no regulado».
    with pytest.raises(ValueError, match="row 1"):
        tables.compliance_table([{"id": "B", "topic": "air_balance", "q_in_m3min": -1000,
                                  "q_out_m3min": 900}], standard="peru")
    with pytest.raises(ValueError, match="row 1"):
        tables.compliance_table([{"id": "D", "topic": "dust", "respirable_mgm3": -1}],
                                standard="colombia")


def test_colombia_calor_sin_limite_hasta_28():
    out = tables.compliance_table([{"id": "H", "topic": "heat", "wet_bulb_c": 26,
                                    "dry_bulb_c": 30, "air_velocity_ms": 0.5,
                                    "exposure_hours": 12}], standard="colombia")
    assert out[0]["status"] == "compliant" and "no stay limit" in out[0]["notes"]
    assert math.isinf(ventpy.heat_limit("colombia", "moderate", index_c=28).max_hours)


def test_colombia_carbon_velocidad_sin_via_es_dato_insuficiente():
    out = tables.compliance_table([{"id": "V", "topic": "air_velocity", "velocity_ms": 1.0}],
                                  standard="colombia-coal")
    fila = next(r for r in out if r["check"] == "min")
    assert fila["status"] == "insufficient_data" and "coal_airway" in fila["notes"]


def test_calor_con_nan_es_dato_insuficiente():
    h = ventpy.HeatInput()
    h.wet_bulb_c, h.dry_bulb_c, h.air_velocity_ms, h.exposure_hours = math.nan, 30, 0.5, 2
    c = ventpy.ComplianceCalculator.heat(h, ventpy.RegulatoryConfig.colombia())[0]
    assert c.status == ventpy.ComplianceStatus.InsufficientData


def test_jornada_de_24_horas_es_error():
    with pytest.raises(ValueError):
        ventpy.shift_factor("chile", 24)


def test_celdas_de_texto_vacias_son_vacias():
    out = tables.compliance_table([{"id": "D", "topic": "dust", "respirable_mgm3": "1.0",
                                    "q_in_m3min": "", "misfire": " "}], standard="peru")
    assert {r["check"] for r in out} == {"respirable"}


def test_exposicion_a_gases_y_polvo_total():
    out = tables.compliance_table([
        {"id": "G1", "topic": "gas_exposure", "gas": "co", "twa": 32, "hours_day": 10},
        {"id": "G2", "topic": "gas_exposure", "gas": "O2", "lowest": 19.0},
        {"id": "G3", "topic": "gas_exposure", "gas": "no2", "peak": 6, "excursions_per_day": 2,
         "min_gap_min": 90},
        {"id": "P1", "topic": "dust", "total_mgm3": 9}], standard="chile")
    filas = {(r["id"], r["check"]): r for r in out}
    assert filas[("G1", "twa")]["limit"] == pytest.approx(30.8)
    assert filas[("G1", "twa")]["status"] == "non_compliant"
    assert filas[("G2", "min")]["status"] == "non_compliant"
    assert filas[("G3", "excursions_per_day")]["status"] == "compliant"
    assert filas[("P1", "total")]["limit"] == 8.0
    with pytest.raises(ValueError, match="gas"):
        tables.compliance_table([{"id": "X", "topic": "gas_exposure", "gas": "xx", "twa": 1}])
    with pytest.raises(ValueError, match="gas"):
        tables.compliance_table([{"id": "X", "topic": "gas_exposure", "twa": 1}])
    with pytest.raises(ValueError, match="excursions_per_day"):
        tables.compliance_table([{"id": "X", "topic": "gas_exposure", "gas": "co",
                                  "excursions_per_day": 2.5}])


def test_norma_sin_importar_mayusculas_ni_espacios():
    base = tables.compliance_table(FILAS, standard="peru", as_of="12/26/2026")
    for nombre in ("Peru", " PERU ", "peru\t"):
        assert tables.compliance_table(FILAS, standard=nombre, as_of="12/26/2026") == base
    assert tables.compliance_table([{"id": "D", "topic": "dust", "respirable_mgm3": 1.0}],
                                   standard="Chile-Coal")[0]["limit"] == 1.7
    with pytest.raises(ValueError, match="unknown standard 'Bolivia'"):
        tables.compliance_table(FILAS, standard="Bolivia")


def test_datos_de_carbon_y_polvo_vacio_en_la_tabla():
    out = tables.compliance_table([
        {"id": "A", "topic": "dust", "respirable_mgm3": 1.0, "anthracite": True},
        {"id": "V", "topic": "air_velocity", "velocity_ms": 0.5, "coal_airway": "production"},
        {"id": "N", "topic": "dust", "respirable_mgm3": float("nan")},
    ], standard="peru")
    fila = {(r["id"], r["check"]): r for r in out}
    assert fila[("A", "respirable")]["status"] == "compliant"
    assert "anthracite applies only with peru-coal" in fila[("A", "respirable")]["notes"]
    assert "coal_airway applies only with colombia" in fila[("V", "min")]["notes"]
    assert fila[("N", "respirable")]["status"] == "insufficient_data"
    assert fila[("N", "inhalable")]["status"] == "insufficient_data"
    iii = tables.compliance_table([{"id": "M", "topic": "methane_monitoring",
                                    "coal_category": "III", "continuous": True,
                                    "at_shift_start": True, "interval_min": 30}],
                                  standard="colombia-coal")
    assert {r["check"]: r["status"] for r in iii}["interval"] == "not_regulated"


def test_lecturas_de_metano_en_la_tabla():
    out = tables.compliance_table([
        {"id": "M1", "topic": "methane_monitoring", "interval_min": "150", "coal_category": "ii",
         "at_shift_start": "yes", "before_blasting": "true"},
        {"id": "M2", "topic": "methane_monitoring", "coal_category": "III", "continuous": "no",
         "at_shift_start": True},
    ], standard="colombia-coal")
    estado = {(r["id"], r["check"]): r["status"] for r in out}
    assert estado[("M1", "interval")] == "non_compliant"
    assert estado[("M1", "at_shift_start")] == "compliant"
    assert estado[("M2", "continuous")] == "non_compliant"
    with pytest.raises(ValueError, match="coal_category"):
        tables.compliance_table([{"id": "M", "topic": "methane_monitoring",
                                  "coal_category": "IV"}], standard="colombia-coal")
