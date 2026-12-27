"""Gráfico de cumplimiento: una barra por comprobación con margen."""
import pytest

from ventpy import tables

FILAS = [
    {"id": "B1", "topic": "air_balance", "q_in_m3min": 1000, "q_out_m3min": 880},
    {"id": "D1", "topic": "diesel_exhaust", "co_ppm": 450, "no2_ppm": 90},
    {"id": "P1", "topic": "main_fan_panel", "fan_q_m3min": 3000, "has_control_panel": True},
    {"id": "R1", "topic": "reentry", "minutes_since_blast": 20},
    {"id": "X1", "topic": "dust", "respirable_mgm3": None},
]


def _tabla():
    return tables.compliance_table(FILAS, standard="peru", as_of="12/26/2026")


@pytest.mark.parametrize("tema", ["report", "editorial"])
@pytest.mark.parametrize("lang", ["en", "es"])
def test_plot_compliance(tema, lang):
    pytest.importorskip("matplotlib")
    import matplotlib.pyplot as plt
    from matplotlib.colors import to_hex
    from ventpy import visualization as viz
    style = getattr(viz.VentPyStyle, tema)()
    tabla = _tabla()
    fig, ax = viz.plot_compliance(tabla, style=style, lang=lang)
    con_margen = [r for r in tabla if r["margin"] is not None]
    assert len(ax.patches) == len(con_margen)            # B1, D1 co, D1 no2
    colores = [to_hex(p.get_facecolor()) for p in ax.patches]
    esperado = [style.status_colors["ok" if r["status"] == "compliant" else "deficit"]
                for r in con_margen]
    assert colores == [to_hex(c) for c in esperado]
    textos = " ".join(x.get_text() for x in ax.texts)
    sin_dato = "No data" if lang == "en" else "Sin dato"
    regulado = "Not regulated" if lang == "en" else "No regulado"
    assert sin_dato in textos and regulado in textos
    plt.close(fig)


def test_plot_compliance_rechaza_otra_tabla():
    pytest.importorskip("matplotlib")
    from ventpy import visualization as viz
    with pytest.raises(ValueError, match="compliance_table"):
        viz.plot_compliance([{"year": 2027}])
