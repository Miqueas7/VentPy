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


def test_plot_compliance_crece_con_las_filas_y_rotulos_legibles():
    pytest.importorskip("matplotlib")
    import matplotlib.pyplot as plt
    from ventpy import visualization as viz
    filas = [{"id": f"E{i}", "topic": "diesel_exhaust", "co_ppm": 100 + 10 * i}
             for i in range(20)] + [{"id": "X1", "topic": "auxiliary_ventilation",
                                     "single_access": True, "advance_m": 80,
                                     "has_auxiliary_fan": True}]
    fig, ax = viz.plot_compliance(tables.compliance_table(filas))
    assert fig.get_size_inches()[1] > 8                  # 21 filas no caben en 8 in
    rotulos = [x.get_text() for x in ax.get_yticklabels()]
    assert all("_" not in r for r in rotulos)
    fig.canvas.draw()
    caja = ax.get_tightbbox(fig.canvas.get_renderer())
    assert caja.x0 >= 0                                  # el rótulo más largo no se sale
    plt.close(fig)


def _textos(tabla):
    import matplotlib.pyplot as plt
    from ventpy import visualization as viz
    fig, ax = viz.plot_compliance(tabla)
    textos = {x.get_text(): x for x in ax.texts}
    return fig, ax, textos


def test_limite_estricto_alcanzado_no_se_lee_como_margen_positivo():
    pytest.importorskip("matplotlib")
    import matplotlib.pyplot as plt
    from matplotlib.colors import to_hex
    from ventpy import visualization as viz
    tabla = tables.compliance_table([{"id": "D1", "topic": "diesel_exhaust", "co_ppm": 500}])
    co = next(r for r in tabla if r["check"] == "co")
    assert co["margin"] == 0.0 and co["status"] == "non_compliant"   # DS 024: CO < 500
    fig, ax, textos = _textos(tabla)
    assert "+0 %" not in textos
    assert to_hex(textos["0 %"].get_color()) == to_hex(viz.DEFAULT_STYLE.status_colors["deficit"])
    plt.close(fig)


def test_un_margen_enorme_no_aplasta_las_demas_barras():
    pytest.importorskip("matplotlib")
    import matplotlib.pyplot as plt
    tabla = tables.compliance_table([
        {"id": "V1", "topic": "air_velocity", "velocity_ms": 4.0},   # 240 m/min contra 20
        {"id": "B1", "topic": "air_balance", "q_in_m3min": 1000, "q_out_m3min": 880},
    ])
    r1 = next(r for r in tabla if r["id"] == "V1" and r["check"] == "min")
    assert r1["margin"] > 10                         # +1100 %
    fig, ax, textos = _textos(tabla)
    izq, der = ax.get_xlim()
    assert der <= 400 and izq >= -400                # eje recortado a ±200 % más la holgura
    assert max(p.get_width() for p in ax.patches) <= 200   # la barra se corta en el borde
    rotulo = f"{100 * r1['margin']:+.0f} %"
    assert rotulo in textos                          # con su valor real
    assert textos[rotulo].get_position()[0] <= der
    plt.close(fig)
