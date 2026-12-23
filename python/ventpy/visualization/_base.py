"""Shared style and helpers for VentPy charts."""

from __future__ import annotations

import re
import textwrap
import warnings
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .._ventpy_core import RegulatoryStandard
from ._i18n import t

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
        'velocity': '#4A7C8C',       # Teal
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
    RegulatoryStandard.DS024_Peru: "std.peru",
    RegulatoryStandard.DS132_Chile: "std.chile",
    RegulatoryStandard.D1886_Colombia: "std.colombia",
    RegulatoryStandard.NOM023_Mexico: "std.mexico",
}


def standard_label(standard, *, lang: str = "en") -> str:
    """Short country name of a standard (for legends)."""
    return t(_STANDARD_LABELS[standard], lang)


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
    """Return (fig, ax): the given ax, or a new figure with the style."""
    if ax is not None:
        return ax.figure, ax
    fig, ax = plt.subplots(figsize=figsize, facecolor=style.figure_facecolor,
                           layout='constrained')
    ax.set_facecolor(style.axes_facecolor)
    return fig, ax


def _style_axes(ax, style: VentPyStyle, title: str, xlabel: str, ylabel: str) -> None:
    """Title, labels and grid in the VentPy style."""
    ax.set_title(title, fontsize=style.title_fontsize, fontweight='bold',
                 color=style.text_color)
    ax.set_xlabel(xlabel, fontsize=style.label_fontsize)
    ax.set_ylabel(ylabel, fontsize=style.label_fontsize)
    ax.tick_params(labelsize=style.tick_fontsize)
    ax.grid(True, color=style.grid_color, linewidth=0.8)
    ax.set_axisbelow(True)


def _cite(fig, text: str, style: VentPyStyle = DEFAULT_STYLE) -> None:
    """Regulatory or bibliographic citation in the footer, clear of the axes.

    Drops the library's bracketed notes ([Governing: …], [WARNING: …]): they are
    calculation diagnostics, not part of the citation.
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
    """Wrap the citation to the current width and reserve room for it at the bottom."""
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


def _no_data(ax, lang: str, key: str = "no_data") -> None:
    """Mark an empty chart with a text (in ``lang``) and a warning, without raising."""
    ax.text(0.5, 0.5, t(key, lang), ha='center', va='center', fontsize=12,
            transform=ax.transAxes, color='#757575')
    warnings.warn(t(key, "en"), UserWarning, stacklevel=3)


def show():
    """Display all current figures (wrapper for plt.show())."""
    _check_matplotlib()
    plt.show()


def savefig(filepath: str, fig=None, width_cm: Optional[float] = None, dpi: int = 300,
            **kwargs) -> None:
    """Save a figure for reports.

    Without ``fig`` it saves the current figure. With ``width_cm`` (for example 16 for
    an A4 Word page) it rescales the figure to that exact width, keeping the aspect
    ratio; without ``width_cm`` it trims the blank margins (``bbox_inches='tight'``).
    """
    _check_matplotlib()
    fig = fig if fig is not None else plt.gcf()
    if width_cm is not None:
        if width_cm <= 0:
            raise ValueError("width_cm must be positive")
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
