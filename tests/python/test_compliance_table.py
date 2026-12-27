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
