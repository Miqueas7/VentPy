"""Pruebas de los gráficos: lo dibujado debe coincidir con lo que calcula VentPy."""

import importlib.util

import pytest

pytestmark = pytest.mark.skipif(
    importlib.util.find_spec("matplotlib") is None, reason="matplotlib no instalado"
)

if importlib.util.find_spec("matplotlib") is not None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.image as mpimg
    import matplotlib.pyplot as plt

import ventpy
from ventpy import RegulatoryStandard


@pytest.fixture(autouse=True)
def _cerrar_figuras():
    yield
    plt.close("all")


@pytest.fixture
def viz():
    from ventpy import visualization

    return visualization


# --- Base común ---------------------------------------------------------------


def test_reexporta_api_anterior(viz):
    for nombre in ("plot_flow_comparison", "VentPyStyle", "savefig", "HAS_MATPLOTLIB",
                   "DEFAULT_STYLE", "create_dashboard", "generate_html_report"):
        assert hasattr(viz, nombre), nombre
        assert nombre in viz.__all__ or nombre == "HAS_MATPLOTLIB"


def test_savefig_width_cm_conserva_proporcion(viz, tmp_path):
    fig = plt.figure(figsize=(6, 8))
    fig.add_subplot().plot([0, 1], [0, 1])
    destino = tmp_path / "a.png"
    viz.savefig(str(destino), fig=fig, width_cm=16, dpi=100, bbox_inches=None)
    alto, ancho = mpimg.imread(str(destino)).shape[:2]
    assert ancho / alto == pytest.approx(6 / 8, rel=0.02)
    assert ancho == pytest.approx(16 / 2.54 * 100, abs=2)


def test_standard_label(viz):
    assert [viz.standard_label(s) for s in viz.ALL_STANDARDS] == [
        "Perú", "Chile", "Colombia", "México"]
    assert viz.ALL_STANDARDS[0] == RegulatoryStandard.DS024_Peru
