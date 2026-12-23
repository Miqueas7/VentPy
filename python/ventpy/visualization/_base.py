"""Shared style and helpers for VentPy charts."""

from __future__ import annotations

import functools
import inspect
import math
import re
import textwrap
import warnings
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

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
    """Style configuration for VentPy charts.

    The palettes were checked for colour-vision deficiencies (deuteranopia, protanopia,
    tritanopia) and for contrast on a white page. Charts never rely on colour alone:
    lines are named at their ends and states carry a symbol.
    """

    # Un color por término de la demanda (identidad, en la distribución)
    colors: Dict[str, str] = field(default_factory=lambda: {
        'personnel': '#1B5FA8',      # Blue
        'diesel': '#9C2F5F',         # Wine
        'blasting': '#C9961A',       # Ochre
        'dust': '#1FA391',           # Teal
        'thermal': '#E56B6F',        # Coral
        'timber': '#8F5512',         # Brown
        'temperature': '#7B5FD0',    # Violet
        'velocity': '#4FA3D9',       # Sky
        'leakage': '#7A8791',        # Gray
        'total': '#0B3C5D',          # Petrol (the brand ink)
        'governing': '#E8751A',      # Orange (the accent: what governs)
    })

    # Rampa de un solo tono, de claro a oscuro: altitudes y escalas continuas
    altitude_colors: List[str] = field(default_factory=lambda: [
        '#7DBBD0',  # lowest
        '#4E9DBB',
        '#2C7FA3',
        '#155C80',
        '#0B3C5D',  # highest
    ])

    # Estado de cobertura de una zona
    status_colors: Dict[str, str] = field(default_factory=lambda: {
        'ok': '#2E8B57',
        'near': '#D99A00',
        'deficit': '#C8322B',
        'over': '#3A78C2',
    })

    # Un color por norma (los cuatro se distinguen entre sí con daltonismo)
    standard_colors: Dict[Any, str] = field(default_factory=lambda: {
        RegulatoryStandard.DS024_Peru: '#1B5FA8',
        RegulatoryStandard.DS132_Chile: '#E8751A',
        RegulatoryStandard.D1886_Colombia: '#1FA391',
        RegulatoryStandard.NOM023_Mexico: '#9C2F5F',
    })

    # Figure styling
    figure_facecolor: str = '#FFFFFF'
    axes_facecolor: str = '#FFFFFF'
    grid_color: str = '#E6E9EC'
    text_color: str = '#1C2B33'

    # Font sizes (points; a 16 cm figure in a report prints them at this size)
    title_fontsize: int = 12
    label_fontsize: int = 9
    tick_fontsize: int = 9
    legend_fontsize: int = 9

    # Bar chart: sin borde; un filete del color del fondo separa las barras vecinas
    bar_width: float = 0.6
    bar_edgecolor: str = '#FFFFFF'
    bar_linewidth: float = 1.0

    # Tinta secundaria (ejes, citas), eje y marcas que no se destacan
    muted_text_color: str = '#5B6770'
    axis_color: str = '#AAB4BB'
    muted_color: str = '#C3CCD3'

    # Primera familia instalada; DejaVu Sans viene con matplotlib
    font_family: Tuple[str, ...] = ('Segoe UI', 'Helvetica Neue', 'DejaVu Sans')

    # Series sin significado propio (curvas del sistema), en este orden
    cycle_colors: Tuple[str, ...] = ('#1B5FA8', '#E8751A', '#1FA391', '#9C2F5F',
                                     '#7B5FD0', '#C9961A', '#4FA3D9', '#8F5512')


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


@functools.lru_cache(maxsize=None)
def _families(wanted: Tuple[str, ...]) -> Tuple[str, ...]:
    """The installed families of ``wanted``, in order (asking for a missing one warns)."""
    from matplotlib import font_manager
    installed = set(font_manager.get_font_names())
    return tuple(f for f in wanted if f in installed) or ('sans-serif',)


def _rc(style: VentPyStyle) -> Dict[str, Any]:
    """Matplotlib settings of the style, applied only while a VentPy chart is drawn."""
    from cycler import cycler
    return {
        'font.family': list(_families(tuple(style.font_family))),
        'text.color': style.text_color,
        'figure.facecolor': style.figure_facecolor,
        'axes.facecolor': style.axes_facecolor,
        'axes.edgecolor': style.axis_color,
        'axes.labelcolor': style.muted_text_color,
        'axes.linewidth': 0.8,
        'axes.spines.top': False,
        'axes.spines.right': False,
        'axes.axisbelow': True,
        'axes.prop_cycle': cycler(color=list(style.cycle_colors)),
        'grid.color': style.grid_color,
        'grid.linewidth': 0.7,
        'grid.linestyle': '-',
        'lines.linewidth': 2.0,
        'lines.solid_capstyle': 'round',
        'lines.solid_joinstyle': 'round',
        'lines.markersize': 6.0,
        'lines.markeredgecolor': style.axes_facecolor,
        'lines.markeredgewidth': 1.2,
        'hatch.linewidth': 0.6,
        'legend.frameon': True,
        'legend.framealpha': 0.9,
        'legend.facecolor': style.axes_facecolor,
        'legend.edgecolor': 'none',
        'legend.fancybox': False,
        'legend.fontsize': style.legend_fontsize,
        'legend.title_fontsize': style.legend_fontsize,
        'legend.handlelength': 1.8,
        'legend.borderaxespad': 0.3,
    }


def _styled(func):
    """Draw ``func`` with the settings of its ``style`` (the global ones are left alone)."""
    firma = inspect.signature(func)

    @functools.wraps(func)
    def envoltura(*args, **kwargs):
        _check_matplotlib()
        style = firma.bind_partial(*args, **kwargs).arguments.get('style', DEFAULT_STYLE)
        with plt.rc_context(_rc(style)):
            return func(*args, **kwargs)
    return envoltura


def _figure(style: VentPyStyle, figsize, nrows: int = 1, ncols: int = 1, **kwargs):
    """New figure in the style, with automatic layout; it is marked as VentPy's own."""
    fig, axes = plt.subplots(nrows, ncols, figsize=figsize, layout='constrained',
                             facecolor=style.figure_facecolor, **kwargs)
    fig.get_layout_engine().set(w_pad=0.08, h_pad=0.08)
    fig._ventpy_own = True
    return fig, axes


def _axes(ax, figsize, style: VentPyStyle):
    """Return (fig, ax): the given ax, or a new figure with the style."""
    if ax is not None:
        return ax.figure, ax
    return _figure(style, figsize)


def _own(ax) -> bool:
    """Was the figure made by VentPy? Only then is there room outside the axes."""
    return getattr(ax.figure, '_ventpy_own', False)


def _number(x, _pos=None) -> str:
    """Tick number; from 10 000 on, thousands are split by a thin space (as in SI)."""
    texto = f"{x:,.10g}"
    return texto.replace(",", "\u2009") if abs(x) >= 10000 else texto.replace(",", "")


def _log_scale(axis) -> None:
    """Logarithmic scale with plain numbers (20, 50, 100) while they stay short."""
    from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter
    axis.axes.set_yscale('log') if axis.axis_name != 'x' else axis.axes.set_xscale('log')
    bajo, alto = sorted(axis.get_view_interval())
    if bajo <= 0 or alto >= 1e5 or bajo < 1e-3:
        return
    decadas = math.log10(alto / bajo)
    axis.set_major_locator(LogLocator(base=10, subs=(1, 2, 5) if decadas < 2 else (1,)))
    axis.set_major_formatter(FuncFormatter(_number))
    axis.set_minor_formatter(NullFormatter())


def _ticks(ax, style: VentPyStyle) -> None:
    """Tick labels in the secondary ink and the style font, without tick marks."""
    from matplotlib.ticker import FuncFormatter, ScalarFormatter
    familia = _families(tuple(style.font_family))[0]
    for eje in (ax.xaxis, ax.yaxis):
        eje.set_tick_params(which='both', length=0, labelsize=style.tick_fontsize,
                            labelcolor=style.muted_text_color)
        try:   # las marcas se crean al dibujar: la fuente se fija en el eje (matplotlib 3.8)
            eje.set_tick_params(labelfontfamily=familia)
        except (AttributeError, ValueError):
            pass
        if type(eje.get_major_formatter()) is ScalarFormatter:
            eje.set_major_formatter(FuncFormatter(_number))


def _title(ax, style: VentPyStyle, title: str, size: Optional[float] = None,
           pad: float = 10) -> None:
    """Title flush with the left edge of the axes."""
    ax.set_title(title, fontsize=size or style.title_fontsize, fontweight='bold',
                 color=style.text_color, pad=pad)
    ax.title.set_x(0.0)
    ax.title.set_horizontalalignment('left')
    # en un eje ajeno el título ya existía con la fuente de quien lo creó
    ax.title.set_fontfamily(list(_families(tuple(style.font_family))))


def _suptitle(fig, style: VentPyStyle, title: str, extra: float = 0.0) -> None:
    """Figure title, flush left."""
    fig.suptitle(title, fontsize=style.title_fontsize + extra, fontweight='bold',
                 color=style.text_color)
    fig._suptitle.set_x(0.012)
    fig._suptitle.set_horizontalalignment('left')


def _style_axes(ax, style: VentPyStyle, title: str, xlabel: str, ylabel: str,
                grid: str = "h", title_size: Optional[float] = None) -> None:
    """Title, labels and grid in the VentPy style.

    ``grid``: horizontal lines ("h", values read on the vertical axis), vertical lines
    ("v", horizontal bars), "both" or "none". Only the axis the marks stand on is drawn.
    """
    _title(ax, style, title, title_size)
    familias = list(_families(tuple(style.font_family)))
    ax.set_xlabel(xlabel, fontsize=style.label_fontsize, color=style.muted_text_color,
                  fontfamily=familias)
    ax.set_ylabel(ylabel, fontsize=style.label_fontsize, color=style.muted_text_color,
                  fontfamily=familias)
    _ticks(ax, style)
    ax.grid(False)
    ax.xaxis.grid(grid in ("v", "both"))
    ax.yaxis.grid(grid in ("h", "both"))
    ax.spines['left'].set_visible(grid == "v")
    ax.spines['bottom'].set_visible(grid != "v")
    ax.set_axisbelow(True)


def _halo(texto, style: VentPyStyle, width: float = 2.5):
    """Outline a text with the background colour so it stays readable over a line."""
    from matplotlib import patheffects
    texto.set_path_effects([patheffects.withStroke(linewidth=width,
                                                   foreground=style.axes_facecolor)])
    return texto


def _ink_on(color) -> str:
    """Near-black or white, whichever reads better over a fill of ``color``."""
    from matplotlib.colors import to_rgb
    r, g, b = to_rgb(color)
    return '#1C2B33' if 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.45 else '#FFFFFF'


def _on_resize(fig, ajuste) -> None:
    """Run ``ajuste`` now and again whenever ``savefig`` changes the size of the figure."""
    if not hasattr(fig, '_ventpy_adjust'):
        fig._ventpy_adjust = []
    fig._ventpy_adjust.append(ajuste)
    ajuste()


def _readjust(fig) -> None:
    """Run the adjustments that depend on the final size of the figure."""
    for ajuste in getattr(fig, '_ventpy_adjust', []):
        ajuste()


def _spread(posiciones: Sequence[float], gap: float, low: float, high: float) -> List[float]:
    """Move the positions as little as possible so they are ``gap`` apart, within the range."""
    orden = sorted(range(len(posiciones)), key=lambda i: posiciones[i])
    ys = [posiciones[i] for i in orden]
    for _ in range(100):
        movido = False
        for i in range(len(ys) - 1):
            falta = gap - (ys[i + 1] - ys[i])
            if falta > 1e-6:
                ys[i] -= falta / 2
                ys[i + 1] += falta / 2
                movido = True
        if not movido:
            break
    # dentro del eje, sin perder la separación
    if ys and gap * (len(ys) - 1) <= high - low:
        ys[0] = max(ys[0], low)
        for i in range(1, len(ys)):
            ys[i] = max(ys[i], ys[i - 1] + gap)
        ys[-1] = min(ys[-1], high)
        for i in range(len(ys) - 2, -1, -1):
            ys[i] = min(ys[i], ys[i + 1] - gap)
    salida = [0.0] * len(ys)
    for lugar, i in enumerate(orden):
        salida[i] = ys[lugar]
    return salida


def _name_lines(ax, style: VentPyStyle, lines: Optional[Sequence[Any]] = None,
                texts: Optional[Sequence[str]] = None, **legend_kwargs) -> None:
    """Name each line next to its right end, with a short guide in the line's colour.

    Names that would overlap are spread out and their guides slant. In a figure that is
    not VentPy's own (the caller passed ``ax``) there is no room outside the axes: the
    names go in a legend, which takes ``legend_kwargs``.
    """
    if lines is None:
        lines = [l for l in ax.get_lines() if not getattr(l, '_ventpy_ref', False)]
    lines = [l for l in lines if len(l.get_xdata()) and not l.get_label().startswith('_')]
    if texts is None:
        texts = [l.get_label() for l in lines]
    if not lines:
        return
    if not _own(ax):
        ax.legend(fontsize=style.legend_fontsize, **legend_kwargs)
        return
    fig = ax.figure
    notas, con_nota = [], []
    x0, x1 = sorted(ax.get_xlim())
    for linea, texto in zip(lines, texts):
        # el último punto a la vista: fuera del eje el nombre quedaría lejos de su línea
        visibles = [(float(x), float(y)) for x, y in zip(linea.get_xdata(), linea.get_ydata())
                    if x0 <= x <= x1 and math.isfinite(y)]
        if not visibles:
            continue
        xy = visibles[-1]
        con_nota.append(linea)
        notas.append(ax.annotate(
            texto, xy=xy, xytext=(20, 0), textcoords='offset points', ha='left', va='center',
            fontsize=style.tick_fontsize, color=style.text_color, annotation_clip=False,
            arrowprops=dict(arrowstyle='-', color=linea.get_color(), linewidth=1.3,
                            shrinkA=2, shrinkB=3)))

    def ajustar():
        for nota in notas:
            nota.xyann = (20, 0)
        fig.draw_without_rendering()
        escala = fig.dpi / 72
        # con la transformación de cada línea: si va corrida, su nombre sigue ese orden
        en_px = [l.get_transform().transform(n.xy)[1] for l, n in zip(con_nota, notas)]
        caja = ax.get_window_extent()
        nuevas = _spread(en_px, style.tick_fontsize * 1.45 * escala, caja.y0, caja.y1)
        for nota, antes, ahora in zip(notas, en_px, nuevas):
            nota.xyann = (20, (ahora - antes) / escala)

    _on_resize(fig, ajustar)


def _reference(ax, style: VentPyStyle, value: float, label: str, vertical: bool = False,
               color: Optional[str] = None, note: bool = True, **text_kwargs):
    """Limit or target: a dashed line in the secondary ink that carries its own name."""
    color = color or style.muted_text_color
    trazo = dict(color=color, linewidth=1.2, linestyle=(0, (5, 3)), label=label, zorder=2.5)
    linea = ax.axvline(value, **trazo) if vertical else ax.axhline(value, **trazo)
    linea._ventpy_ref = True
    if note:
        if vertical:
            opciones = dict(xy=(value, 1.0), xycoords=ax.get_xaxis_transform(), xytext=(5, -4),
                            ha='left', va='top')
        else:
            opciones = dict(xy=(1.0, value), xycoords=ax.get_yaxis_transform(), xytext=(-4, 4),
                            ha='right', va='bottom')
        opciones.update(text_kwargs)
        _halo(ax.annotate(label, textcoords='offset points', fontsize=style.tick_fontsize - 1,
                          color=color, **opciones), style)
    return linea


_CITE_SIZE = 7.5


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
        t = fig.text(0.012, 0.012, text, ha='left', va='bottom', fontsize=_CITE_SIZE,
                     color=style.muted_text_color, linespacing=1.25)
    fig._ventpy_cita = (text, t)
    _fit_cite(fig)


def _fit_cite(fig) -> None:
    """Wrap the citation to the current width and reserve room for it at the bottom."""
    cita = getattr(fig, '_ventpy_cita', None)
    if cita is None:
        return
    text, t = cita
    w, h = fig.get_size_inches()
    t.set_text(textwrap.fill(text, max(40, int(w * 72 / (0.56 * _CITE_SIZE)))))
    lineas = t.get_text().count("\n") + 1
    frac = min(0.45, (lineas * _CITE_SIZE * 1.3 + 10) / (h * 72))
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
        _readjust(fig)   # las etiquetas junto a las líneas dependen del tamaño final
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
