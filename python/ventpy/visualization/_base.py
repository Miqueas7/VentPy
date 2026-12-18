"""Estilo y utilidades comunes de los gráficos de VentPy."""

from __future__ import annotations

import re
import textwrap
import warnings
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .._ventpy_core import RegulatoryStandard

# Optional imports with graceful fallback
try:
    import matplotlib.pyplot as plt
    import matplotlib.patches as mpatches
    from matplotlib.figure import Figure
    from matplotlib.axes import Axes
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False
    plt = None
    mpatches = None
    Figure = None
    Axes = None

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False
    np = None


# =============================================================================
# Color Schemes and Styling
# =============================================================================

@dataclass
class VentPyStyle:
    """Style configuration for VentPy charts."""

    # Primary colors for flow components
    colors: Dict[str, str] = field(default_factory=lambda: {
        'personnel': '#2E86AB',      # Blue
        'diesel': '#A23B72',         # Magenta
        'blasting': '#F18F01',       # Orange
        'dust': '#C73E1D',           # Red
        'thermal': '#3B1F2B',        # Dark
        'timber': '#8B5E34',         # Brown
        'temperature': '#E76F51',    # Coral
        'leakage': '#95A3A4',        # Gray
        'total': '#1B4332',          # Dark Green
        'governing': '#2D6A4F',      # Green
    })

    # Color palette for altitude zones
    altitude_colors: List[str] = field(default_factory=lambda: [
        '#4CAF50',  # 0-2000m (green - comfortable)
        '#FFC107',  # 2000-3000m (yellow - moderate)
        '#FF9800',  # 3000-4000m (orange - elevated)
        '#F44336',  # 4000-4500m (red - high)
        '#9C27B0',  # >4500m (purple - extreme)
    ])

    # Estado de cobertura de una zona
    status_colors: Dict[str, str] = field(default_factory=lambda: {
        'ok': '#2D6A4F',
        'near': '#F0A500',
        'deficit': '#C73E1D',
        'over': '#2E86AB',
    })

    # Un color por norma
    standard_colors: Dict[Any, str] = field(default_factory=lambda: {
        RegulatoryStandard.DS024_Peru: '#C73E1D',
        RegulatoryStandard.DS132_Chile: '#2E86AB',
        RegulatoryStandard.D1886_Colombia: '#F0A500',
        RegulatoryStandard.NOM023_Mexico: '#2D6A4F',
    })

    # Figure styling
    figure_facecolor: str = '#FAFAFA'
    axes_facecolor: str = '#FFFFFF'
    grid_color: str = '#E0E0E0'
    text_color: str = '#212121'

    # Font sizes
    title_fontsize: int = 14
    label_fontsize: int = 11
    tick_fontsize: int = 10
    legend_fontsize: int = 10

    # Bar chart
    bar_width: float = 0.6
    bar_edgecolor: str = '#333333'
    bar_linewidth: float = 1.0


# Default style
DEFAULT_STYLE = VentPyStyle()

ALL_STANDARDS: Tuple[Any, ...] = (
    RegulatoryStandard.DS024_Peru,
    RegulatoryStandard.DS132_Chile,
    RegulatoryStandard.D1886_Colombia,
    RegulatoryStandard.NOM023_Mexico,
)

_STANDARD_LABELS = {
    RegulatoryStandard.DS024_Peru: "Perú",
    RegulatoryStandard.DS132_Chile: "Chile",
    RegulatoryStandard.D1886_Colombia: "Colombia",
    RegulatoryStandard.NOM023_Mexico: "México",
}


def standard_label(standard) -> str:
    """Nombre corto del país de una norma (para leyendas)."""
    return _STANDARD_LABELS[standard]


# =============================================================================
# Utility Functions
# =============================================================================

def _check_matplotlib():
    """Check if matplotlib is available."""
    if not HAS_MATPLOTLIB:
        raise ImportError(
            "matplotlib is required for visualization. "
            "Install it with: pip install matplotlib"
        )


def _check_numpy():
    """Check if numpy is available."""
    if not HAS_NUMPY:
        raise ImportError(
            "numpy is required for this function. "
            "Install it with: pip install numpy"
        )


def _axes(ax, figsize, style: VentPyStyle):
    """Devuelve (fig, ax): usa el ax recibido o crea una figura nueva con el estilo."""
    if ax is not None:
        return ax.figure, ax
    fig, ax = plt.subplots(figsize=figsize, facecolor=style.figure_facecolor,
                           layout='constrained')
    ax.set_facecolor(style.axes_facecolor)
    return fig, ax


def _style_axes(ax, style: VentPyStyle, title: str, xlabel: str, ylabel: str) -> None:
    """Título, etiquetas y rejilla con el estilo de VentPy."""
    ax.set_title(title, fontsize=style.title_fontsize, fontweight='bold',
                 color=style.text_color)
    ax.set_xlabel(xlabel, fontsize=style.label_fontsize)
    ax.set_ylabel(ylabel, fontsize=style.label_fontsize)
    ax.tick_params(labelsize=style.tick_fontsize)
    ax.grid(True, color=style.grid_color, linewidth=0.8)
    ax.set_axisbelow(True)


def _cite(fig, text: str, style: VentPyStyle = DEFAULT_STYLE) -> None:
    """Cita normativa o bibliográfica al pie, sin tapar los ejes.

    Quita las notas entre corchetes de la librería ([Gobernante: …], [ADVERTENCIA: …]):
    son diagnóstico del cálculo, no parte de la cita.
    """
    text = re.sub(r"\s*\[[^\]]*\]", "", text or "").strip()
    if not text:
        return
    previa = getattr(fig, '_ventpy_cita', None)
    if previa is not None:  # varios gráficos en una figura: una sola cita, sin repetidos
        anterior, t = previa
        if text not in anterior.split(" · "):
            text = f"{anterior} · {text}"
        else:
            text = anterior
    else:
        t = fig.text(0.01, 0.01, text, ha='left', va='bottom', fontsize=8,
                     color=style.text_color, alpha=0.8)
    fig._ventpy_cita = (text, t)
    _fit_cite(fig)


def _fit_cite(fig) -> None:
    """Reparte la cita en líneas según el ancho actual y le reserva espacio abajo."""
    cita = getattr(fig, '_ventpy_cita', None)
    if cita is None:
        return
    text, t = cita
    w, h = fig.get_size_inches()
    t.set_text(textwrap.fill(text, max(40, int(w * 72 / (0.56 * 8)))))
    lineas = t.get_text().count("\n") + 1
    frac = min(0.45, (lineas * 8 * 1.3 + 8) / (h * 72))
    engine = fig.get_layout_engine()
    if engine is not None and hasattr(engine, 'set') and 'rect' in engine.get():
        engine.set(rect=(0, frac, 1, 1 - frac))
    else:
        fig.subplots_adjust(bottom=max(fig.subplotpars.bottom, frac + 0.08))


def _no_data(ax, message: str = "Sin datos") -> None:
    """Marca un gráfico vacío con un texto y un aviso, sin lanzar excepción."""
    ax.text(0.5, 0.5, message, ha='center', va='center', fontsize=12,
            transform=ax.transAxes, color='#757575')
    warnings.warn(message, UserWarning, stacklevel=3)


def show():
    """Display all current figures (wrapper for plt.show())."""
    _check_matplotlib()
    plt.show()


def savefig(filepath: str, fig=None, width_cm: Optional[float] = None, dpi: int = 300,
            **kwargs) -> None:
    """Guarda una figura para informes.

    Sin ``fig`` guarda la figura actual. Con ``width_cm`` (por ejemplo 16 para una
    página A4 de Word) la reescala a ese ancho exacto conservando la proporción; sin
    ``width_cm`` recorta los bordes en blanco (``bbox_inches='tight'``).
    """
    _check_matplotlib()
    fig = fig if fig is not None else plt.gcf()
    if width_cm is not None:
        if width_cm <= 0:
            raise ValueError("width_cm debe ser positivo")
        w, h = fig.get_size_inches()
        ancho = width_cm / 2.54
        fig.set_size_inches(ancho, ancho * h / w)
        # sin ajuste automático (incluye el que deja plt.tight_layout): reacomodar al nuevo ancho
        from matplotlib.layout_engine import ConstrainedLayoutEngine
        if not isinstance(fig.get_layout_engine(), ConstrainedLayoutEngine):
            fig.tight_layout()
        _fit_cite(fig)
    # 'tight' recorta o agranda el lienzo y el ancho pedido dejaría de ser exacto
    kwargs.setdefault('bbox_inches', None if width_cm is not None else 'tight')
    fig.savefig(filepath, dpi=dpi, **kwargs)


__all__ = [
    'VentPyStyle',
    'DEFAULT_STYLE',
    'HAS_MATPLOTLIB',
    'HAS_NUMPY',
    'ALL_STANDARDS',
    'standard_label',
    'show',
    'savefig',
]
