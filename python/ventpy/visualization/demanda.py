"""
VentPy Visualization Module.

Provides plotting and reporting capabilities for mine ventilation calculations.

Features:
- Bar charts comparing Q_Per, Q_Eq, Q_Exp, Q_Dust, Q_Thermal, Q_Ma, Q_Te
- Ring charts showing distribution of ventilation demand
- Altitude correction curves
- Summary dashboards
- Report generation (HTML/PDF-ready)

Requires: matplotlib, numpy (optional: plotly for interactive charts)

Each result carries its own regulatory citation; charts print it from the result.

Copyright 2026 VentPy Project
"""

from __future__ import annotations

import io
import itertools
import math
import re
import textwrap
import warnings
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

from .._ventpy_core import (
    DieselFleet,
    RegulatoryConfig,
    VentilationGovernor,
    VentilationInput,
    ZoneType,
    calculate_diesel_flow,
    calculate_personnel_flow,
    calculate_density_ratio,
    calculate_diesel_derate_factor,
    calculate_o2_partial_pressure_kpa,
    calculate_pressure_kpa,
    calculate_volume_correction_factor,
)
from ._base import (
    ALL_STANDARDS,
    DEFAULT_STYLE,
    HAS_MATPLOTLIB,
    HAS_NUMPY,
    VentPyStyle,
    _check_matplotlib,
    _check_numpy,
    _figure,
    _halo,
    _ink_on,
    _name_lines,
    _on_resize,
    _mix,
    _own,
    _styled,
    _suptitle,
    _title,
    standard_label,
    _axes,
    _cite,
    _style_axes,
    mpatches,
    np,
    plt,
)
from ._i18n import CIRCLE, TEXTS, t
from ._frame import WIDTH, Frame, thousands


# =============================================================================
# Data Extraction Helpers
# =============================================================================

def _standard_name(result) -> str:
    """Name of the result's standard; empty if the result does not carry it (a dict)."""
    standard = getattr(result, 'standard', None)
    return RegulatoryConfig.for_standard(standard).standard_name if standard is not None else ""


def extract_flow_data(result) -> Dict[str, float]:
    """
    Extract flow values from a VentilationDemandResult.
    
    Args:
        result: VentilationDemandResult from VentPy calculation
        
    Returns:
        Dictionary with flow component names and values in m3/min
    """
    data = {}
    
    # Try to get values (handle both object and dict)
    if hasattr(result, 'q_personnel_m3min'):
        data['personnel'] = getattr(result, 'q_personnel_m3min', 0.0) or 0.0
        data['diesel'] = getattr(result, 'q_diesel_m3min', 0.0) or 0.0
        data['blasting'] = getattr(result, 'q_blasting_m3min', 0.0) or 0.0
        data['dust'] = getattr(result, 'q_dust_m3min', 0.0) or 0.0
        data['thermal'] = getattr(result, 'q_thermal_m3min', 0.0) or 0.0
        data['timber'] = getattr(result, 'q_timber_m3min', 0.0) or 0.0
        data['temperature'] = getattr(result, 'q_temperature_m3min', 0.0) or 0.0
        data['velocity'] = getattr(result, 'q_velocity_m3min', 0.0) or 0.0
        data['leakage'] = getattr(result, 'q_leakage_m3min', 0.0) or 0.0
        data['governing'] = getattr(result, 'q_governing_m3min', 0.0) or 0.0
        data['total'] = getattr(result, 'q_total_m3min', 0.0) or 0.0
    elif isinstance(result, dict):
        data = {
            'personnel': result.get('q_personnel_m3min', 0.0) or 0.0,
            'diesel': result.get('q_diesel_m3min', 0.0) or 0.0,
            'blasting': result.get('q_blasting_m3min', 0.0) or 0.0,
            'dust': result.get('q_dust_m3min', 0.0) or 0.0,
            'thermal': result.get('q_thermal_m3min', 0.0) or 0.0,
            'timber': result.get('q_timber_m3min', 0.0) or 0.0,
            'temperature': result.get('q_temperature_m3min', 0.0) or 0.0,
            'velocity': result.get('q_velocity_m3min', 0.0) or 0.0,
            'leakage': result.get('q_leakage_m3min', 0.0) or 0.0,
            'governing': result.get('q_governing_m3min', 0.0) or 0.0,
            'total': result.get('q_total_m3min', 0.0) or 0.0,
        }
    else:
        raise ValueError("Result must be VentilationDemandResult or dict")
    
    return data


_FLOW_COMPONENTS = ('personnel', 'diesel', 'blasting', 'dust', 'thermal', 'timber',
                    'temperature', 'velocity', 'leakage', 'governing', 'total')


def get_flow_labels(*, lang: str = "en") -> Dict[str, str]:
    """Get display labels for flow components, in the language ``lang``."""
    return {c: t(f"flow.{c}", lang) for c in _FLOW_COMPONENTS}


# =============================================================================
# Bar Chart Functions
# =============================================================================

_CRITERIA = ('personnel', 'diesel', 'blasting', 'dust', 'thermal', 'timber', 'temperature',
             'velocity')


def _governing_terms(data: Dict[str, float]) -> List[str]:
    """Terms whose sum is the governing airflow (empty when it cannot be told).

    The rule depends on the zone and the standard (the largest criterion, personnel plus
    diesel, or the mine total), so the terms are found from the numbers themselves.
    """
    objetivo = data.get('governing', 0.0)
    activos = [c for c in _CRITERIA if data.get(c, 0.0) > 0]
    if objetivo <= 0 or not activos:
        return []

    def suma_objetivo(terminos):
        return bool(terminos) and math.isclose(sum(data[c] for c in terminos), objetivo,
                                               rel_tol=1e-9, abs_tol=1e-6)

    candidatos = [[c for c in ('personnel', 'diesel') if c in activos]]
    candidatos += [[c] for c in activos]
    for n in range(len(activos), 1, -1):
        candidatos += [list(s) for s in itertools.combinations(activos, n)]
    return next((c for c in candidatos if suma_objetivo(c)), [])


def _symbol(label: str) -> str:
    """'Q_Per' from 'Personnel (Q_Per)'; the whole label when it has no symbol."""
    hallado = re.search(r"\(([^)]+)\)", label)
    return hallado.group(1) if hallado else label


class _Rows:
    """Rows of the comparison: the criteria, then leakage and total."""

    def __init__(self, data: Dict[str, float], lang: str, show_leakage: bool = True,
                 show_total: bool = True):
        etiquetas = get_flow_labels(lang=lang)
        self.components = ['personnel', 'diesel', 'blasting', 'dust', 'thermal']
        self.components += [c for c in ('timber', 'temperature', 'velocity')
                            if data.get(c, 0.0) > 0]
        self.criteria = len(self.components)
        if show_leakage:
            self.components.append('leakage')
        if show_total:
            self.components.append('total')
        self.values = [data.get(c, 0.0) for c in self.components]
        self.labels = [etiquetas.get(c, c) for c in self.components]
        self.governing = _governing_terms(data)
        self.q_governing = data.get('governing', 0.0)
        self.governing_label = etiquetas['governing']
        self.sum = " + ".join(_symbol(etiquetas[c]) for c in self.governing)
        # la línea del gobernante también debe caber en la escala
        self.top = max(max(self.values), self.q_governing if self.governing else 0.0, 1e-9)

    def color(self, style: VentPyStyle, component: str) -> str:
        # por los campos de siempre: quien armó `colors` a mano conserva sus colores
        if component in ('total', 'leakage'):
            return style.colors[component]
        return style.colors['governing'] if component in self.governing else style.muted_color

    def strong(self, component: str) -> bool:
        return component in self.governing or component == 'total'


def _name(label: str) -> str:
    """'Personnel' from 'Personnel (Q_Per)'."""
    return re.sub(r"\s*\([^)]*\)", "", label)


def _figure_text(value: float, whole: bool = False) -> str:
    """A key figure: one decimal (none for a whole total), thin space in thousands."""
    if value <= 0:
        return "–"
    return thousands(value, 0 if whole and float(value).is_integer() else 1)


def _share(part: float, whole: float) -> float:
    return 100 * part / whole if whole > 0 else 0.0


@_styled
def plot_flow_comparison(
    result,
    title: Optional[str] = None,
    unit: str = "m³/min",
    show_total: bool = True,
    show_leakage: bool = True,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (10, 6),
    ax: Optional[Any] = None,
    *,
    lang: str = "en",
) -> Tuple[Any, Any]:
    """
    Create a bar chart comparing ventilation flow components.

    Bars are horizontal, one row per term. The terms that add up to the governing
    airflow are drawn in the accent colour and a dashed line marks that airflow;
    leakage and the total go below a rule. A term that does not apply shows a dash.

    The chart comes in the frame of the style's theme: in the report theme, rounded
    bars on a card and a side panel with the governing and total airflow; in the
    editorial theme, a ruled sheet. With ``ax`` there is no frame: only the bars are
    drawn on that axes, in the colours and fonts of the style.

    Args:
        result: VentilationDemandResult or dict with flow values
        title: Chart title (default: the standard title in ``lang``)
        unit: Unit label (m3/min, CFM, etc.)
        show_total: Whether to show total flow bar
        show_leakage: Whether to show leakage bar
        style: VentPyStyle configuration
        figsize: Figure size (width, height)
        ax: Existing axes to plot on (optional)
        lang: Language of the chart texts: English (default) or Spanish, as a two-letter ISO code

    Returns:
        Tuple of (figure, axes)
    """
    data = extract_flow_data(result)
    if title is None:
        title = t("comparison.title", lang)
    filas = _Rows(data, lang, show_leakage, show_total)
    if ax is not None:
        return _comparison_on_axes(ax, filas, title, unit, style, lang)
    norma = _standard_name(result)
    reporte = style.theme == 'report'

    def pintar(m):
        if not reporte:
            _bars_editorial(m, m.body, filas, unit, lang)
            return
        _bars_report(m, m.body, filas, lang)
        x, y, w, h = m.side
        alto = min(1.5, 0.52 * (h - 0.1))
        lineas = [filas.sum] if filas.sum else []
        factor = _factor(result, lang)
        if factor:
            lineas.append(re.sub(r"\s*\(Q_[^)]*\)", "", factor))
        m.stat(x, y + h - alto, w, alto, t("comparison.governing_block", lang),
               [(_figure_text(filas.q_governing), unit)], lineas)
        _, _, suave = m.tone('primary')
        for i, icono in enumerate(c for c in ('diesel', 'personnel') if c in filas.governing):
            m.icon('drop' if icono == 'diesel' else 'person', x + w - 0.2 - 0.26 * i,
                   y + h - 0.19, 0.2, suave)
        lineas = []
        if filas.q_governing > 0 and data['leakage'] > 0:
            lineas.append(t("comparison.plus_leakage", lang,
                            percent=_share(data['leakage'], filas.q_governing)))
        if unit == "m³/min" and data['total'] > 0:
            lineas.append(f"{thousands(data['total'] * 35.3147)} CFM")
        m.stat(x, y, w, h - alto - 0.1, t("comparison.total_block", lang),
               [(_figure_text(data['total'], whole=True), unit)], lineas, tone='tint')

    rotulo = [t("comparison.eyebrow", lang)] + ([_short_standard(norma)] if norma else [])
    m = Frame(style, figsize, pintar, eyebrow="  ·  ".join(rotulo), title=title,
              subtitle=t("comparison.subtitle", lang, unit=unit),
              cite=t("dashboard.standard", lang, name=norma) if norma else "",
              side=1.62 if reporte else 0.0)
    return m.fig, m.ax


def _short_standard(name: str) -> str:
    """'DS 024-2016-EM' from 'DS 024-2016-EM / DS 023-2017-EM (Peru)'."""
    return name.split(" / ")[0].split(" (")[0]


def _factor(result, lang: str) -> str:
    """Governing factor of the result in ``lang``; empty when the result has none."""
    factor = getattr(result, 'governing_factor', None)
    return TEXTS[lang].get(f"factor.{factor}", factor) if factor else ""


def _bars_report(m, rect, filas: _Rows, lang: str, name: str = 'main'):
    """Card with a rounded bar on a track per term (report theme). Returns the axes.

    The axes spans the tracks: airflow across, design inches of the page upwards.
    """
    st = m.style
    x, y, w, h = rect
    m.box(x, y, w, h)
    n, extras = filas.criteria, len(filas.components) - filas.criteria
    arriba = 1.3 if filas.governing else 0.8        # sitio para la marca del gobernante
    u = min(0.31, h / (arriba + (n - 1) + ((0.2 + extras) if extras else 0) + 0.85))
    tam = min(7.6, max(6.0, 33 * u))
    grosor = min(0.15, 0.52 * u)
    ys = [y + h - arriba * u - u * i for i in range(n)]
    y_sep = ys[-1] - 0.6 * u
    ys += [y_sep - 0.6 * u - u * i for i in range(extras)]

    nombres = [_name(e) for e in filas.labels]
    simbolos = [_symbol(e) if "(" in e else "" for e in filas.labels]
    valores = [f"{v:.1f}" if v > 0 else "–" for v in filas.values]
    w_nom = min(max(m.measure(s, tam, weight='semibold') for s in nombres), 0.36 * w)
    w_sim = max(m.measure(s, tam - 1.4) for s in simbolos)
    w_val = max(m.measure(s, tam + 0.2, weight='semibold') for s in valores)
    x_sim = x + 0.16 + w_nom + 0.12
    x0, x1 = x_sim + w_sim + 0.14, x + w - 0.14 - w_val - 0.12
    ax = m.axes(x0, y, x1 - x0, h, name)
    ax.set_axis_off()
    ax.set_xlim(0, filas.top)
    ax.set_ylim(y, y + h)

    for yy, c, v, nombre, simbolo, valor, etiqueta in zip(ys, filas.components, filas.values,
                                                         nombres, simbolos, valores,
                                                         filas.labels):
        fuerte = filas.strong(c)
        peso = 'semibold' if fuerte else 'normal'
        m.text(x + 0.16, yy, nombre, tam, st.primary if fuerte else st.text, weight=peso,
               va='center', on=ax, max_w=w_nom)
        m.text(x_sim, yy, simbolo, tam - 1.4, st.muted, va='center', on=ax)
        m.bar(ax, 0, filas.top, yy, grosor, st.track, z=2)
        if v > 0:
            m.bar(ax, 0, v, yy, grosor, filas.color(st, c), label=etiqueta)
        m.text(x + w - 0.14, yy, valor, tam + 0.2,
               st.primary if fuerte else st.text if v > 0 else st.muted, weight=peso,
               ha='right', va='center', on=ax)
    if extras:
        m.rule(x + 0.16, x + w - 0.14, y_sep)
    if filas.governing:
        # el caudal que gobierna: una línea sobre los términos, con su valor
        q = filas.q_governing
        yt = ys[0] + 0.62 * u
        ax.plot([q, q], [y_sep if extras else ys[n - 1] - 0.5 * u, yt], color=st.accent,
                linewidth=m.pt(0.9), linestyle=(0, (2.5, 2)), zorder=4, clip_on=False)
        m.tag(ax, t("comparison.governs", lang, value=f"{q:.1f}"), (q, yt), st.accent,
              size=min(5.8, tam - 1))
    return ax


def _bars_editorial(m, rect, filas: _Rows, unit: str, lang: str, notes: bool = True,
                    name: str = 'main'):
    """Square bars on a ruled sheet, values at the tips (editorial theme). Returns the axes.

    With ``notes`` the governing airflow is spelled out above its line and leakage
    carries its share; without them (a panel of the dashboard) only the marks remain.
    """
    st, k = m.style, m.k
    x, y, w, h = rect
    n, extras = filas.criteria, len(filas.components) - filas.criteria
    cabeza = 0.42 if (filas.governing and notes) else 0.06   # la nota del gobernante
    pie = 0.2                                                # números del eje
    u = min(0.30, (h - cabeza - pie) / (0.55 + (n - 1) + ((0.24 + extras) if extras else 0)
                                        + 0.6))
    tam = min(7.8, max(6.2, 35 * u))
    grosor = 0.57 * u
    y_tope = y + h - cabeza
    ys = [y_tope - 0.55 * u - u * i for i in range(n)]
    y_sep = ys[-1] - 0.62 * u
    ys += [y_sep - 0.62 * u - u * i for i in range(extras)]
    y_base = ys[-1] - 0.6 * u

    nombres = [_name(e) for e in filas.labels]
    simbolos = [_symbol(e) if "(" in e else "" for e in filas.labels]
    w_nom = min(max(m.measure(s, tam, weight='semibold') for s in nombres), 0.3 * w)
    w_sim = max(m.measure(s, tam - 0.6, serif=True, italic=True) for s in simbolos)
    x_nom = x + w_nom
    x0 = x_nom + 0.07 + w_sim + 0.1
    pct = _share(filas.values[filas.components.index('leakage')], filas.q_governing) if (
        notes and 'leakage' in filas.components) else 0.0
    nota_fugas = t("comparison.leakage_share", lang, percent=pct) if pct > 0 else ""
    # la barra más larga deja sitio a su valor
    w_val = m.measure(f"{filas.top:.1f}", tam, weight='semibold') + 0.12
    ax = m.axes(x0, y_base, x + w - x0, y_tope - y_base, name)
    ax.set_xlim(0, filas.top / max(0.3, 1 - w_val / (x + w - x0)))
    ax.set_ylim(y_base, y_tope)
    m.style_axes(ax, size=7.0)
    ax.spines['bottom'].set_visible(False)
    ax.spines['left'].set_visible(True)
    ax.spines['left'].set_linewidth(0.9 * k)
    ax.yaxis.grid(False)
    ax.xaxis.grid(True, color=st.grid_color, linewidth=0.7 * k)
    ax.tick_params(axis='x', length=0)
    ax.set_yticks([])
    from matplotlib.ticker import MaxNLocator
    ax.xaxis.set_major_locator(MaxNLocator(5))

    def junto(texto, v, yy, **kw):
        return ax.annotate(texto, (v, yy), xytext=(4.5 * k, 0), textcoords='offset points',
                           va='center', fontsize=tam * k, annotation_clip=False, **kw)

    for yy, c, v, nombre, simbolo, etiqueta in zip(ys, filas.components, filas.values, nombres,
                                                  simbolos, filas.labels):
        peso = 'semibold' if filas.strong(c) else 'normal'
        m.text(x_nom, yy, nombre, tam, st.text, weight=peso, ha='right', va='center', on=ax,
               max_w=w_nom)
        m.text(x_nom + 0.07, yy, simbolo, tam - 0.6, st.muted, serif=True, italic=True,
               va='center', on=ax)
        if v <= 0:
            junto("–", 0, yy, color=st.muted, **m.font())
            continue
        m.bar(ax, 0, v, yy, grosor, filas.color(st, c), label=etiqueta, z=2, rounded=False)
        valor = junto(f"{v:.1f}", v, yy, color=st.text, **m.font(peso))
        if c == 'leakage' and nota_fugas:
            ax.annotate(nota_fugas, (1, 0.5), xycoords=valor, xytext=(5 * k, 0),
                        textcoords='offset points', va='center', fontsize=(tam - 1.2) * k,
                        color=st.muted, annotation_clip=False, **m.font(italic=True))
    if extras:
        m.rule(x, x + w, y_sep, st.text, 0.5, z=3)
    if filas.governing:
        q = filas.q_governing
        alto = y_tope + (0.36 if notes else 0.0)
        ax.plot([q, q], [y_sep if extras else y_base, alto], color=st.accent,
                linewidth=1.0 * k, linestyle=(0, (4, 3)), zorder=3, clip_on=False)
        if notes:
            xq = x0 + (x + w - x0) * q / ax.get_xlim()[1]
            suma = f"{filas.sum} = {q:.1f} {unit}"
            izquierda = xq - x > max(m.measure(suma, 8.2), 1.0) + 0.2
            lado = dict(ha='right' if izquierda else 'left')
            xt = xq - 0.08 if izquierda else xq + 0.08
            m.text(xt, y_tope + 0.24, filas.governing_label, 9.2, m.legible(st.accent),
                   weight='bold', serif=True, on=ax, **lado)
            m.text(xt, y_tope + 0.07, suma, 8.2, st.text, on=ax, **lado)
    return ax


def _comparison_on_axes(ax, filas: _Rows, title: str, unit: str, style: VentPyStyle,
                        lang: str) -> Tuple[Any, Any]:
    """The comparison on an axes of the caller: plain bars, no frame."""
    components, values, labels = filas.components, filas.values, filas.labels
    gobiernan, criterios = filas.governing, filas.criteria
    colors = [filas.color(style, c) for c in components]
    letra = style.tick_fontsize - 1   # en un panel, filas más juntas
    fig = ax.figure
    ax.set_facecolor(style.axes_facecolor)

    # Create bars
    y_pos = range(len(components))
    bars = ax.barh(y_pos, values, height=style.bar_width, color=colors,
                   edgecolor=style.bar_edgecolor, linewidth=style.bar_linewidth)

    # Value at the tip of each bar; a term that does not apply shows a dash
    for bar, val, c in zip(bars, values, components):
        ax.annotate(
            f'{val:.1f}' if val > 0 else '–',
            xy=(val, bar.get_y() + bar.get_height() / 2),
            xytext=(4, 0), textcoords="offset points", ha='left', va='center',
            fontsize=letra, fontweight='bold' if filas.strong(c) else 'normal',
            color=style.text_color if val > 0 else style.muted_text_color,
        )

    _style_axes(ax, style, title, t("axis.airflow_unit", lang, unit=unit), '', grid="v")
    ax.set_yticks(list(y_pos))
    ax.set_yticklabels(labels, fontsize=letra)
    for etiqueta, c in zip(ax.get_yticklabels(), components):
        etiqueta.set_color(style.text_color)
        if filas.strong(c):
            etiqueta.set_fontweight('bold')
    # desde 0, con aire a la derecha para el valor de la barra más larga
    ax.set_xlim(0, filas.top * 1.14)
    ax.set_ylim(len(components) - 0.45, -1.35 if gobiernan else -0.55)

    if gobiernan:
        # el caudal que gobierna: una línea sobre los términos, con su suma
        q_gob = filas.q_governing
        ax.plot([q_gob, q_gob], [-0.9, criterios - 0.5], color=style.colors['governing'],
                linewidth=1.2, linestyle=(0, (5, 3)), zorder=1.5)
        nota = f"{filas.governing_label}: {filas.sum} = {q_gob:.1f}"
        # desde el borde izquierdo, sin salirse del eje
        _halo(ax.annotate(nota, xy=(0, -0.9), xycoords=ax.get_yaxis_transform(),
                          xytext=(3, 0), textcoords='offset points', ha='left',
                          va='center', fontsize=style.tick_fontsize - 1,
                          color=style.text_color), style)
    if criterios < len(components):
        ax.axhline(criterios - 0.5, color=style.axis_color, linewidth=0.8)
    return fig, ax


@_styled
def plot_flow_breakdown(
    result,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (8, 8),
    ax: Optional[Any] = None,
    *,
    lang: str = "en",
    compact: bool = False,
) -> Tuple[Any, Any]:
    """
    Create a ring chart showing the distribution of ventilation demand.

    The slices are the terms that add up to the governing airflow (personnel plus
    diesel, the mine total, or the single criterion that governs), so the ring is a
    true part-to-whole and its centre shows that airflow. When those terms cannot be
    told from the result, every positive criterion but the minimum velocity is drawn.
    Each slice is named outside the ring and carries its share inside. With ``compact`` (a small panel, as in the dashboard)
    names and shares go in a legend under the ring.

    Args:
        result: VentilationDemandResult or dict
        title: Chart title (default: the standard title in ``lang``)
        style: VentPyStyle configuration
        figsize: Figure size
        ax: Existing axes (optional)
        lang: Language of the chart texts: English (default) or Spanish, as a two-letter ISO code
        compact: Names and shares in a legend under the ring, for small panels

    Returns:
        Tuple of (figure, axes)
    """
    data = extract_flow_data(result)
    labels_map = get_flow_labels(lang=lang)
    if title is None:
        title = t("breakdown.title", lang)

    # Only include main demand components (not leakage/total)
    components = _governing_terms(data)
    if not components:
        components = ['personnel', 'diesel', 'blasting', 'dust', 'thermal']
        components += [c for c in ('timber', 'temperature') if data.get(c, 0.0) > 0]
    values = [data.get(c, 0.0) for c in components]

    # Filter out zero values
    non_zero = [(c, v) for c, v in zip(components, values) if v > 0]
    if not non_zero:
        warnings.warn("No positive flow values to display")
        fig, ax = _axes(ax, figsize, style)
        ax.text(0.5, 0.5, t("no_data", lang), ha='center', va='center', fontsize=14)
        return fig, ax

    components, values = zip(*non_zero)
    labels = [labels_map.get(c, c) for c in components]
    colors = [style.colors.get(c, '#888888') for c in components]

    fig, ax = _axes(ax, figsize, style)
    total = sum(values)
    wedges, texts, autotexts = ax.pie(
        values,
        labels=None if compact else labels,
        colors=colors,
        # una porción muy fina no tiene sitio para su porcentaje
        autopct=lambda pct: f'{pct:.1f}%' if pct >= 4 and not compact else '',
        pctdistance=0.8,
        labeldistance=1.08,
        startangle=90,
        counterclock=False,
        radius=1.0,
        wedgeprops={'width': 0.4, 'edgecolor': style.axes_facecolor, 'linewidth': 2},
        textprops={'fontsize': style.tick_fontsize, 'color': style.text_color},
    )
    for autotext, color in zip(autotexts, colors):
        autotext.set_fontweight('bold')
        autotext.set_color(_ink_on(color))
    cifra = ax.text(0, 0.02, f'{total:.1f}', ha='center', va='bottom', fontweight='bold',
                    fontsize=style.title_fontsize + 8, color=style.colors['total'])
    unidad = ax.text(0, -0.04, 'm³/min', ha='center', va='top',
                     fontsize=style.label_fontsize, color=style.muted_text_color)

    def ajustar():
        # la cifra del centro se acomoda al hueco del anillo, sea cual sea el tamaño del panel
        fig.draw_without_rendering()
        a_px = ax.transData.transform([(0.0, 0.0), (1.2, 0.0)])
        hueco_pt = (a_px[1][0] - a_px[0][0]) * 72 / fig.dpi
        size = min(style.title_fontsize + 8,
                   max(6.0, 0.72 * hueco_pt / (0.6 * len(cifra.get_text()))))
        cifra.set_fontsize(size)
        unidad.set_fontsize(min(style.label_fontsize, max(5.5, 0.55 * size)))

    _on_resize(fig, ajustar)
    if compact:
        ax.legend(wedges, [f'{nombre}  {100 * v / total:.1f}%'
                           for nombre, v in zip(labels, values)],
                  loc='upper center', bbox_to_anchor=(0.5, 0.02), frameon=False,
                  fontsize=style.legend_fontsize, handlelength=1.0, borderaxespad=0.0)
    _title(ax, style, title)
    return fig, ax


# =============================================================================
# Altitude Correction Charts
# =============================================================================

@_styled
def plot_altitude_corrections(
    altitude_range: Tuple[float, float] = (0, 5000),
    num_points: int = 50,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (12, 8),
    *,
    lang: str = "en",
) -> Tuple[Any, Any]:
    """
    Plot altitude correction factors for ventilation calculations.

    Shows:
    - Atmospheric pressure ratio
    - Air density ratio
    - Volume correction factor
    - Diesel derating factor

    Args:
        altitude_range: (min, max) altitude in masl
        num_points: Number of data points
        title: Chart title (default: the standard title in ``lang``)
        style: VentPyStyle configuration
        figsize: Figure size
        lang: Language of the chart texts: English (default) or Spanish, as a two-letter ISO code

    Returns:
        Tuple of (figure, axes)
    """
    _check_numpy()
    if title is None:
        title = t("altitude.title", lang)

    # Generate altitude points
    altitudes = np.linspace(altitude_range[0], altitude_range[1], num_points)

    # Cada punto sale de las funciones de atmósfera de VentPy
    p0 = calculate_pressure_kpa(0.0)
    pressure_ratio = np.array([calculate_pressure_kpa(a) / p0 for a in altitudes])
    density_ratio = np.array([calculate_density_ratio(a) for a in altitudes])
    volume_factor = np.array([calculate_volume_correction_factor(a) for a in altitudes])
    derate_turbo = np.array([calculate_diesel_derate_factor(a, True) for a in altitudes])
    derate_natural = np.array([calculate_diesel_derate_factor(a, False) for a in altitudes])
    o2_kpa = np.array([calculate_o2_partial_pressure_kpa(a) for a in altitudes])

    fig, axes = _figure(style, figsize, 2, 2)
    _suptitle(fig, style, title, extra=1)
    principal, segundo = style.colors['total'], style.colors['governing']
    rayas = (0, (4, 2))

    def panel(ax, clave_titulo, clave_eje):
        _style_axes(ax, style, t(clave_titulo, lang), t("axis.altitude", lang),
                    t(clave_eje, lang), title_size=style.label_fontsize + 1)
        ax.set_xlim(altitude_range)

    # Plot 1: Pressure and Density Ratios
    ax1 = axes[0, 0]
    ax1.plot(altitudes, pressure_ratio, color=principal, label=t("altitude.pressure", lang))
    ax1.plot(altitudes, density_ratio, color=segundo, linestyle=rayas,
             label=t("altitude.density", lang))
    panel(ax1, "altitude.relative_title", "altitude.ratio")
    ax1.legend(fontsize=style.legend_fontsize, loc='lower left')

    # Plot 2: Volume Correction Factor
    ax2 = axes[0, 1]
    ax2.plot(altitudes, volume_factor, color=principal)
    ax2.fill_between(altitudes, 1.0, volume_factor, alpha=0.12, color=principal, linewidth=0)
    panel(ax2, "altitude.volume_title", "altitude.factor")
    if altitude_range[0] <= 4000 <= altitude_range[1]:
        f4000 = calculate_volume_correction_factor(4000.0)
        ax2.plot([4000], [f4000], marker=CIRCLE, color=segundo, linestyle='none', markersize=7)
        _halo(ax2.annotate(t("altitude.at_4000", lang, factor=f4000), xy=(4000, f4000),
                           xytext=(-8, 6), textcoords='offset points', ha='right',
                           va='bottom', fontsize=style.tick_fontsize, fontweight='bold'),
              style)

    # Plot 3: Diesel De-rating
    ax3 = axes[1, 0]
    ax3.plot(altitudes, derate_turbo * 100, color=principal, label=t("altitude.turbo", lang))
    ax3.plot(altitudes, derate_natural * 100, color=segundo, linestyle=rayas,
             label=t("altitude.natural", lang))
    panel(ax3, "altitude.derate_title", "altitude.power")
    ax3.legend(fontsize=style.legend_fontsize, loc='lower left')

    # Plot 4: O2 partial pressure
    ax4 = axes[1, 1]
    ax4.plot(altitudes, o2_kpa, color=principal)
    panel(ax4, "altitude.o2_title", "altitude.o2")

    return fig, axes


# =============================================================================
# Dashboard / Summary View
# =============================================================================

@_styled
def create_dashboard(
    result,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (14, 10),
    *,
    lang: str = "en",
) -> Tuple[Any, List[Any]]:
    """
    Create a one-page summary of a ventilation demand.

    Report theme: how the total is built (terms, governing airflow, leakage, total),
    the comparison of criteria and the notes of the calculation (standard, governing
    factor, velocity at the face, equivalents). Editorial theme: the total as a large
    figure, the comparison and a band with the composition of the total. Warnings and
    notes of the result are listed at the bottom; the figure grows to hold them.

    Args:
        result: VentilationDemandResult
        title: Dashboard title (default: a headline with the total, in ``lang``)
        style: VentPyStyle configuration
        figsize: Figure size
        lang: Language of the chart texts: English (default) or Spanish, as a two-letter ISO code

    Returns:
        Tuple of (figure, list of axes): the axes of the comparison and the canvas
        that holds the rest
    """
    data = extract_flow_data(result)
    reporte = style.theme == 'report'
    descriptivo = t("dashboard.title", lang)
    factor = _factor(result, lang)
    if title is None:
        title = descriptivo
        if reporte and factor and data['total'] > 0:   # en serif las cifras no se leen bien
            mina = "mine total" in result.governing_factor
            title = t("dashboard.headline_mine" if mina else "dashboard.headline_face", lang,
                      q=_figure_text(data['total'], whole=True))
    filas = _Rows(data, lang)
    norma = _standard_name(result)
    total, gobernante, fugas = data['total'], data['governing'], data['leakage']
    velocidad = getattr(result, 'velocity_at_face_mps', 0.0) or 0.0
    cumple = bool(getattr(result, 'velocity_ok', True))
    q_vel = t("dashboard.velocity_ok" if cumple else "dashboard.velocity_low", lang,
              q=data['velocity'])
    equivalencias = [f"{thousands(total * 35.3147)} CFM", f"{total / 60:.2f} m³/s"]

    # Avisos y notas del resultado, ya partidos en líneas; la figura crece para darles sitio
    avisos = list(getattr(result, 'warnings', None) or [])[:5]
    notas = getattr(result, 'notes', '') or ''
    lineas = [l for w in avisos for l in textwrap.wrap(f"! {w}", 104, subsequent_indent="  ")]
    lineas_notas = textwrap.wrap(t("dashboard.notes", lang, notes=notas), 104) if notas else []
    if reporte:
        extra = (0.42 + 0.135 * (len(lineas) + len(lineas_notas))) if lineas or lineas_notas else 0
    else:
        extra = 0.16 * (len(lineas) + len(lineas_notas))
    figsize = (figsize[0], figsize[1] + extra * figsize[0] / WIDTH)
    # los términos se muestran uno a uno si son dos o tres; si no, solo su suma
    partes = filas.governing if 2 <= len(filas.governing) <= 3 else []
    etiquetas = get_flow_labels(lang=lang)

    def pintar_reporte(m):
        st = m.style
        x, y, w, h = m.body
        estado = (t("dashboard.warning_count", lang, n=len(avisos)), st.alert) if avisos else (
            t("dashboard.no_warnings", lang), st.ok)
        m.pill(WIDTH - m.margin - 0.07, m.H - 0.29, *estado, ha='right')
        if lineas or lineas_notas:
            alto = extra - 0.1
            m.box(x, y, w, alto)
            m.box(x, y + 0.08, 0.03, alto - 0.16, st.alert if lineas else st.accent, r=0.015, z=2)
            yy = y + alto - 0.16
            if lineas:
                m.text(x + 0.14, yy, t("dashboard.warnings_card", lang).upper(), 5.6, st.muted,
                       weight='semibold', va='center')
            for linea in lineas + lineas_notas:
                yy -= 0.135
                m.text(x + 0.14, yy - (0.0 if lineas else -0.135), linea, 6.4, st.text,
                       va='center', max_w=w - 0.28)
            y, h = y + extra, h - extra

        # Fila 1: cómo se arma el total
        h1 = min(0.98, 0.31 * h)
        y1 = y + h - h1
        piezas = list(partes) + ['governing', 'leakage', 'total']
        signos = ["+"] * (len(partes) - 1) + (["="] if partes else []) + ["+", "="]
        op = 0.22
        modulo = (w - op * (len(piezas) - 1)) / (len(piezas) - 1 + 1.3)   # el total, más ancho
        cx = x
        for i, pieza in enumerate(piezas):
            ancho = modulo * (1.3 if pieza == 'total' else 1.0)
            tono = dict(governing='accent', total='primary').get(pieza, 'surface')
            fondo, tinta, suave = m.tone(tono)
            m.box(cx, y1, ancho, h1, fondo)
            icono = dict(personnel='person', diesel='drop', leakage='leak').get(pieza)
            m.text(cx + 0.13, y1 + h1 - 0.21, _name(etiquetas[pieza]).upper(), 5.8, suave,
                   weight='semibold', max_w=ancho - (0.5 if icono else 0.26))
            if icono:
                m.icon(icono, cx + ancho - 0.2, y1 + h1 - 0.19, 0.2, st.neutral_strong)
            if pieza == 'total':
                bajo = "m³/min"
            elif pieza == 'governing':
                bajo = filas.sum if len(filas.sum) < 24 else ""
            else:
                parte = _share(data[pieza], gobernante)
                bajo = "  ·  ".join([_symbol(etiquetas[pieza]),
                                     f"{parte:.0f} %" if pieza == 'leakage' else f"{parte:.1f} %"])
            m.text(cx + 0.12, y1 + 0.35 * h1, _figure_text(data[pieza], pieza == 'total'),
                   (25 if pieza == 'total' else 17) * min(1.0, h1 / 0.98), tinta, weight='light',
                   max_w=ancho - 0.24)
            m.text(cx + 0.13, y1 + 0.14 * h1 / 0.98, bajo, 5.8, suave, max_w=ancho - 0.26)
            cx += ancho
            if i < len(piezas) - 1:
                m.text(cx + op / 2, y1 + h1 / 2, signos[i], 11, st.neutral_strong,
                       weight='semibold', ha='center', va='center')
                cx += op

        # Fila 2: comparación de criterios y notas del cálculo
        h2 = y1 - 0.1 - y
        wn = 1.95
        _bars_report(m, (x, y, w - wn - 0.1, h2), filas, lang)
        tarjetas = []
        if norma:
            tarjetas.append(("dashboard.standard_card", m.wrap(norma, wn - 0.3, 6.6).split("\n"),
                             None))
        if factor:
            nombre = _name(factor)
            tarjetas.append(("dashboard.factor_card",
                             [nombre] + ([factor[len(nombre):].strip()] if nombre != factor
                                         else []), None))
        if velocidad > 0:
            tarjetas.append(("dashboard.velocity_card",
                             [t("dashboard.velocity_value", lang, v=velocidad,
                                area=getattr(result, 'face_area_m2', 0.0))]
                             + ([q_vel] if data['velocity'] > 0 else []), cumple))
        tarjetas.append(("dashboard.equivalents", equivalencias, None))
        xn = x + w - wn
        hn = min(0.7, (h2 - 0.1 * (len(tarjetas) - 1)) / len(tarjetas))
        g = min(1.0, hn / 0.54)                          # tarjeta baja: todo más junto
        for i, (clave, renglones, ok) in enumerate(tarjetas):
            yn = y + h2 - hn - (hn + 0.1) * i
            color = st.accent if ok is None else st.ok if ok else st.alert
            m.box(xn, yn, wn, hn, st.surface if ok is None else _mix(color, st.background, 0.12),
                  r=0.08)
            m.box(xn, yn + 0.08, 0.03, hn - 0.16, color, r=0.015, z=2)
            m.text(xn + 0.14, yn + hn - 0.15 * g, t(clave, lang).upper(), 5.6, st.muted,
                   weight='semibold', va='center')
            for j, renglon in enumerate(renglones[:2]):
                m.text(xn + 0.14, yn + hn - (0.31 + 0.135 * j) * g, renglon, 6.6 * max(g, 0.92),
                       st.text, va='center', max_w=wn - (0.5 if ok else 0.26))
            if ok:
                m.icon('check', xn + wn - 0.2, yn + hn / 2, 0.2, st.ok)

    def pintar_editorial(m):
        st = m.style
        x, y, w, h = m.body
        # Notas al pie del cuerpo
        pie = []
        if factor:
            pie.append((t("dashboard.factor_line", lang, factor=factor), st.muted))
        if velocidad > 0:
            pie.append((t("dashboard.velocity_line", lang, v=velocidad, state=q_vel), st.muted))
        if lineas:
            pie += [(l, m.legible(st.alert)) for l in [t("dashboard.warnings", lang)] + lineas]
        else:
            pie.append((t("dashboard.no_warnings", lang), st.muted))
        pie += [(l, st.muted) for l in lineas_notas]
        for i, (linea, color) in enumerate(reversed(pie)):
            m.text(x, y + 0.03 + 0.16 * i, linea, 6.8, color, max_w=w)
        yb = y + 0.16 * len(pie) + 0.1

        # Banda: cómo se arma el total
        m.text(x, yb + 0.5, t("dashboard.build", lang).upper(), 6.4, st.muted, weight='semibold')
        escala = w / max(total, gobernante + fugas, 1e-9)
        tramos = [(c, data[c], _mix(st.accent, st.background,
                                    0.55 + 0.45 * i / max(len(partes) - 1, 1)))
                  for i, c in enumerate(partes)] or [('governing', gobernante, st.accent)]
        tramos.append(('leakage', fugas, st.neutral_strong))
        cx = x
        for c, v, color in tramos:
            ancho = v * escala
            if ancho <= 0:
                continue
            m.canvas.add_patch(mpatches.Rectangle((cx, yb), max(ancho - 0.02, 0.01), 0.27,
                                                  fc=color, ec='none'))
            tinta, simbolo, valor = m.ink(color), _symbol(etiquetas[c]), f"{v:.1f}"
            w_valor = m.measure(valor, 7.6, weight='semibold')
            if c != 'governing' and ancho > w_valor + m.measure(simbolo, 7.2, serif=True,
                                                                italic=True) + 0.3:
                m.text(cx + 0.08, yb + 0.135, simbolo, 7.2, tinta, serif=True, italic=True,
                       va='center')
            if ancho > w_valor + 0.16:
                m.text(cx + ancho - 0.09, yb + 0.135, valor, 7.6, tinta, weight='semibold',
                       va='center', ha='right')
            cx += ancho
        xg = x + gobernante * escala - 0.02
        m.canvas.plot([x, x, xg, xg], [yb + 0.31, yb + 0.37, yb + 0.37, yb + 0.31],
                      color=st.text, linewidth=0.6 * m.k)
        suma = f"{filas.governing_label} {gobernante:.1f}"
        desglose = "  +  ".join(f"{_name(etiquetas[c]).lower()} {_share(data[c], gobernante):.1f} %"
                                for c in partes)
        largo = f"{suma}  =  {desglose}"
        libre = xg - x - m.measure(t("dashboard.build", lang).upper(), 6.4,
                                   weight='semibold') - 0.25
        m.text(xg, yb + 0.5, largo if partes and m.measure(largo, 7.2) <= libre else suma, 7.2,
               st.text, ha='right', max_w=max(libre, 0.5))

        # Arriba: la cifra y, a su derecha, la comparación
        y0, tope = yb + 0.78, y + h
        wi = 1.85
        m.text(x, tope - 0.03, t("dashboard.total", lang), 6.4, st.muted, weight='semibold',
               va='top')
        unidad = m.measure("m³/min", 10, italic=True) + 0.1
        cifra = m.text(x - 0.02, tope - 0.76, _figure_text(total, whole=True), 38, st.text,
                       weight='bold', max_w=wi - unidad)
        m.text(x + m.width(cifra) + 0.06, tope - 0.76, "m³/min", 10, st.text, italic=True)
        m.text(x, tope - 0.97, "  ·  ".join(equivalencias), 7.4, st.muted, max_w=wi)
        tabla = [(t("dashboard.governing_row", lang), _figure_text(gobernante)),
                 (t("dashboard.leakage_row", lang, percent=_share(fugas, gobernante)),
                  _figure_text(fugas))]
        if velocidad > 0:
            tabla += [(t("dashboard.velocity_card", lang), f"{velocidad:.2f} m/s"),
                      (t("dashboard.area_row", lang),
                       f"{getattr(result, 'face_area_m2', 0.0):g} m²")]
        alto_t = min(0.215 * len(tabla), tope - 1.07 - y0)
        m.table(x, tope - 1.07 - alto_t, wi, alto_t, tabla, tone=None, step=0.215, size=7.2)
        xc = x + wi + 0.38
        m.text(xc, tope - 0.03, t("dashboard.by_criterion", lang).upper() + ", m³/min", 6.4,
               st.muted,
               weight='semibold', va='top')
        _bars_editorial(m, (xc, y0, x + w - xc, tope - 0.2 - y0), filas, "m³/min", lang,
                        notes=False)

    rotulo = [descriptivo] + ([_short_standard(norma)] if norma else [])
    bajada = t("dashboard.subtitle", lang, governing=_figure_text(gobernante),
               leakage=_figure_text(fugas)) if gobernante > 0 and fugas > 0 else ""
    m = Frame(style, figsize, pintar_reporte if reporte else pintar_editorial,
              eyebrow="  ·  ".join(rotulo), title=title, subtitle=bajada,
              cite=t("dashboard.standard", lang, name=norma) if norma else "",
              corner=1.1 if reporte else 0.0)
    return m.fig, [m.ax, m.canvas]


# =============================================================================
# Report Generation
# =============================================================================

def generate_html_report(
    result,
    title: Optional[str] = None,
    include_charts: bool = True,
    style: VentPyStyle = DEFAULT_STYLE,
    *,
    lang: str = "en",
) -> str:
    """
    Generate an HTML report from ventilation calculation results.
    
    Args:
        result: VentilationDemandResult
        title: Report title (default: the standard title in ``lang``)
        include_charts: Whether to embed charts as base64 images
        style: VentPyStyle configuration
        lang: Language of the report texts: English (default) or Spanish, as a two-letter ISO code
        
    Returns:
        HTML string
    """
    data = extract_flow_data(result)
    labels = get_flow_labels(lang=lang)
    if title is None:
        title = t("report.title", lang)
    
    # Start HTML
    html_parts = [
        "<!DOCTYPE html>",
        f"<html lang='{lang}'>",
        "<head>",
        "  <meta charset='UTF-8'>",
        f"  <title>{title}</title>",
        "  <style>",
        "    body { font-family: Segoe UI, Helvetica Neue, Arial, sans-serif; color: #1C2B33; margin: 40px; background: #F4F6F7; }",
        "    .container { max-width: 1000px; margin: auto; background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }",
        "    h1 { color: #0B3C5D; border-bottom: 3px solid #155C80; padding-bottom: 10px; }",
        "    h2 { color: #155C80; margin-top: 30px; }",
        "    table { width: 100%; border-collapse: collapse; margin: 20px 0; }",
        "    th, td { padding: 12px; text-align: left; border-bottom: 1px solid #ddd; }",
        "    th { background-color: #155C80; color: white; }",
        "    tr:hover { background-color: #f5f5f5; }",
        "    .highlight { font-size: 1.5em; color: #0B3C5D; font-weight: bold; }",
        "    .warning { background: #FFF3CD; border-left: 4px solid #FFC107; padding: 10px; margin: 10px 0; }",
        "    .metric-box { display: inline-block; background: #EAF2F6; padding: 15px 25px; margin: 10px; border-radius: 8px; text-align: center; }",
        "    .metric-value { font-size: 2em; color: #0B3C5D; font-weight: bold; }",
        "    .metric-label { color: #666; font-size: 0.9em; }",
        "    .chart-container { text-align: center; margin: 20px 0; }",
        "    .chart-container img { max-width: 100%; border: 1px solid #ddd; border-radius: 4px; }",
        "    .footer { margin-top: 40px; padding-top: 20px; border-top: 1px solid #ddd; color: #666; font-size: 0.9em; }",
        "  </style>",
        "</head>",
        "<body>",
        "<div class='container'>",
        f"  <h1>{title}</h1>",
    ]
    
    # Key metrics section
    html_parts.extend([
        f"  <h2>{t('report.results', lang)}</h2>",
        "  <div style='text-align: center;'>",
        f"    <div class='metric-box'><div class='metric-value'>{data['total']:.1f}</div><div class='metric-label'>{t('report.total_m3min', lang)}</div></div>",
        f"    <div class='metric-box'><div class='metric-value'>{data['total'] * 35.3147:.0f}</div><div class='metric-label'>{t('report.total_cfm', lang)}</div></div>",
        f"    <div class='metric-box'><div class='metric-value'>{data['governing']:.1f}</div><div class='metric-label'>{t('report.governing_m3min', lang)}</div></div>",
        "  </div>",
    ])
    
    # Detailed breakdown table
    html_parts.extend([
        f"  <h2>{t('report.breakdown', lang)}</h2>",
        "  <table>",
        f"    <tr><th>{t('report.component', lang)}</th><th>{t('report.airflow_m3min', lang)}</th>"
        f"<th>{t('report.airflow_cfm', lang)}</th><th>{t('report.pct_governing', lang)}</th></tr>",
    ])
    
    governing = data['governing'] if data['governing'] > 0 else 1.0
    for key in ['personnel', 'diesel', 'blasting', 'dust', 'thermal', 'timber', 'temperature', 'velocity']:
        val = data.get(key, 0.0)
        if val > 0:
            pct = (val / governing) * 100
            html_parts.append(
                f"    <tr><td>{labels[key]}</td><td>{val:.2f}</td><td>{val * 35.3147:.0f}</td><td>{pct:.1f}%</td></tr>"
            )
    
    html_parts.extend([
        f"    <tr style='font-weight: bold; background: #EAF2F6;'><td>{labels['governing']}</td><td>{data['governing']:.2f}</td><td>{data['governing'] * 35.3147:.0f}</td><td>100%</td></tr>",
        f"    <tr><td>{t('leakage', lang)}</td><td>{data['leakage']:.2f}</td><td>{data['leakage'] * 35.3147:.0f}</td><td>-</td></tr>",
        f"    <tr style='font-weight: bold; background: #0B3C5D; color: white;'><td>{t('report.total_row', lang)}</td><td>{data['total']:.2f}</td><td>{data['total'] * 35.3147:.0f}</td><td>-</td></tr>",
        "  </table>",
    ])
    
    # Warnings
    warnings_list = getattr(result, 'warnings', []) if hasattr(result, 'warnings') else []
    if warnings_list:
        html_parts.append(f"  <h2>{t('report.warnings', lang)}</h2>")
        for w in warnings_list:
            html_parts.append(f"  <div class='warning'>{w}</div>")
    
    # Charts (if matplotlib available and requested)
    if include_charts and HAS_MATPLOTLIB:
        html_parts.append(f"  <h2>{t('report.charts', lang)}</h2>")
        
        # Generate bar chart
        try:
            fig_bar, _ = plot_flow_comparison(result, style=style, lang=lang)
            buf = io.BytesIO()
            fig_bar.savefig(buf, format='png', dpi=100, bbox_inches='tight')
            buf.seek(0)
            import base64
            img_data = base64.b64encode(buf.read()).decode('utf-8')
            plt.close(fig_bar)
            html_parts.append(f"  <div class='chart-container'><img src='data:image/png;base64,{img_data}' alt='{t('report.bar_alt', lang)}'></div>")
        except Exception as e:
            html_parts.append(f"  <p>{t('report.chart_error', lang, error=e)}</p>")
        
        # Generate pie chart
        try:
            fig_pie, _ = plot_flow_breakdown(result, style=style, figsize=(6, 6), lang=lang)
            buf = io.BytesIO()
            fig_pie.savefig(buf, format='png', dpi=100, bbox_inches='tight')
            buf.seek(0)
            img_data = base64.b64encode(buf.read()).decode('utf-8')
            plt.close(fig_pie)
            html_parts.append(f"  <div class='chart-container'><img src='data:image/png;base64,{img_data}' alt='{t('report.pie_alt', lang)}'></div>")
        except Exception as e:
            html_parts.append(f"  <p>{t('report.chart_error', lang, error=e)}</p>")
    
    # Footer
    html_parts.extend([
        "  <div class='footer'>",
        *([f"    <p><strong>{t('report.standard', lang)}</strong> {_standard_name(result)}</p>"]
          if _standard_name(result) else []),
        f"    <p>{t('report.footer', lang)}</p>",
        "  </div>",
        "</div>",
        "</body>",
        "</html>",
    ])
    
    return '\n'.join(html_parts)


def save_report(
    result,
    filepath: str,
    title: Optional[str] = None,
    include_charts: bool = True,
    *,
    lang: str = "en",
) -> None:
    """
    Save an HTML report to a file.
    
    Args:
        result: VentilationDemandResult
        filepath: Output file path (should end in .html)
        title: Report title (default: the standard title in ``lang``)
        include_charts: Whether to embed charts
        lang: Language of the report texts: English (default) or Spanish, as a two-letter ISO code
    """
    html = generate_html_report(result, title=title, include_charts=include_charts, lang=lang)
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(html)


# =============================================================================
# Quick Plot Functions
# =============================================================================

def quick_bar(result, **kwargs) -> Tuple[Any, Any]:
    """Quick bar chart with sensible defaults (``lang`` and the rest go through)."""
    return plot_flow_comparison(result, **kwargs)


def quick_pie(result, **kwargs) -> Tuple[Any, Any]:
    """Quick pie chart with sensible defaults."""
    return plot_flow_breakdown(result, **kwargs)


def quick_dashboard(result, **kwargs) -> Tuple[Any, List[Any]]:
    """Quick dashboard with sensible defaults."""
    return create_dashboard(result, **kwargs)



# =============================================================================
# Personal, diésel y sensibilidad
# =============================================================================

@_styled
def plot_personnel_flow_vs_altitude(
    standards: Sequence[Any] = ALL_STANDARDS,
    altitude_range: Tuple[float, float] = (0.0, 5000.0),
    num_points: int = 201,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (10, 6),
    ax: Optional[Any] = None,
    *,
    lang: str = "en",
) -> Tuple[Any, Any]:
    """Airflow per person (m³/min) against altitude, one stepped line per standard.

    Standards that ask for the same airflow would hide each other, so each line is
    drawn a couple of points apart from the next one (the data is not changed).
    """
    _check_numpy()
    if title is None:
        title = t("personnel.title", lang)
    fig, ax = _axes(ax, figsize, style)
    altitudes = np.linspace(altitude_range[0], altitude_range[1], num_points)
    citas = []
    from matplotlib.transforms import ScaledTranslation
    for i, s in enumerate(standards):
        cfg = RegulatoryConfig.for_standard(s)
        y = [calculate_personnel_flow(1, float(a), cfg).flow_per_person_base for a in altitudes]
        corrimiento = ((len(standards) - 1) / 2 - i) * 2.0 / 72   # un grosor de línea, en pulgadas
        linea, = ax.plot(altitudes, y, drawstyle='steps-post', linewidth=2,
                         color=style.standard_colors.get(s),
                         label=standard_label(s, lang=lang))
        # después de trazar: así los límites del eje salen de los datos, sin el corrimiento
        linea.set_transform(ax.transData + ScaledTranslation(0, corrimiento,
                                                             fig.dpi_scale_trans))
        citas.append(cfg.standard_name)
    _style_axes(ax, style, title, t("axis.altitude", lang), t("personnel.axis", lang))
    ax.set_xlim(altitude_range)
    ax.set_ylim(bottom=0)
    _name_lines(ax, style)
    _cite(fig, " · ".join(citas), style)
    return fig, ax


@_styled
def plot_diesel_flow(
    hp_range: Tuple[float, float] = (50.0, 1000.0),
    num_points: int = 40,
    standards: Sequence[Any] = ALL_STANDARDS,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (10, 6),
    ax: Optional[Any] = None,
    altitude_masl: Optional[float] = None,
    *,
    lang: str = "en",
) -> Tuple[Any, Any]:
    """Airflow to dilute the exhaust of a diesel unit (availability and utilization 1) against its power.

    With ``altitude_masl`` it adds, as a dashed line, the airflow from the regulatory factor
    corrected for altitude: the optional engineering criterion that ``VentilationGovernor``
    applies with ``altitude_correction=True`` (``diesel.hp_factor_corrected``); no standard
    asks for it. The legend title notes the engine derating factor at that altitude.
    """
    _check_numpy()
    if title is None:
        title = t("diesel.title", lang)
    fig, ax = _axes(ax, figsize, style)
    potencias = np.linspace(hp_range[0], hp_range[1], num_points)
    citas = []
    derrateo = None
    nombres = []
    for s in standards:
        cfg = RegulatoryConfig.for_standard(s)
        y, ref = [], ""
        for hp in potencias:
            flota = DieselFleet()
            flota.add_equipment("EQ", float(hp), 1.0, 1.0)
            r = calculate_diesel_flow(flota, cfg)
            y.append(r.q_diesel)
            ref = r.regulation_ref
        ax.plot(potencias, y, linewidth=2, color=style.standard_colors.get(s),
                label=standard_label(s, lang=lang))
        nombres.append(standard_label(s, lang=lang))
        if altitude_masl is not None:
            entrada = VentilationInput()
            entrada.zone_type = ZoneType.GeneralMine
            entrada.num_workers = 1
            entrada.altitude_masl = float(altitude_masl)
            entrada.altitude_correction = True  # optional; no standard asks for it
            flota = DieselFleet()
            flota.add_equipment("EQ", float(potencias[-1]), 1.0, 1.0)
            entrada.diesel_fleet = flota
            d = VentilationGovernor(cfg).calculate_total_demand(entrada).diesel
            # el factor no depende de la potencia: Q = HP × factor corregido
            ax.plot(potencias, potencias * d.hp_factor_corrected, linewidth=1.6,
                    linestyle=(0, (4, 2)), color=style.standard_colors.get(s),
                    label=t("diesel.at_altitude", lang, label=standard_label(s, lang=lang),
                            altitude=altitude_masl))
            nombres.append(standard_label(s, lang=lang))
            derrateo = d.altitude_derate_factor
        citas.append(f"{standard_label(s, lang=lang)}: {ref}")
    _style_axes(ax, style, title, t("diesel.power_axis", lang), t("axis.airflow", lang))
    ax.set_xlim(hp_range)
    ax.set_ylim(bottom=0)
    if derrateo is None:
        _name_lines(ax, style)
    else:
        citas.append(t("diesel.altitude_cite", lang, altitude=altitude_masl))
        factor = f"{derrateo:.2f}".replace(".", t("decimal_sep", lang))
        nota = t("diesel.derate", lang, altitude=altitude_masl, factor=factor)
        if _own(ax):
            # cada línea lleva el país en su extremo; la leyenda solo explica el trazo
            _name_lines(ax, style, texts=nombres)
            from matplotlib.lines import Line2D
            trazos = [Line2D([], [], color=style.muted_text_color, linewidth=2,
                             label=t("diesel.regulatory", lang)),
                      Line2D([], [], color=style.muted_text_color, linewidth=1.6,
                             linestyle=(0, (4, 2)),
                             label=t("diesel.corrected", lang, altitude=altitude_masl))]
            leyenda = ax.legend(handles=trazos, fontsize=style.legend_fontsize, title=nota,
                                title_fontsize=style.legend_fontsize, loc='upper left',
                                alignment='left')
        else:
            leyenda = ax.legend(fontsize=style.legend_fontsize, ncol=2, title=nota,
                                title_fontsize=style.legend_fontsize)
        leyenda.get_title().set_color(style.muted_text_color)
    _cite(fig, " · ".join(citas), style)
    return fig, ax


@_styled
def plot_demand_sensitivity(
    build_input: Callable[[Dict[str, float]], Any],
    base: Dict[str, float],
    config: Any,
    variation: float = 0.2,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (10, 6),
    ax: Optional[Any] = None,
    *,
    lang: str = "en",
) -> Tuple[Any, Any]:
    """Tornado: how much ``q_total_m3min`` changes when each parameter goes down and up.

    ``build_input`` takes a dict with the values (those of ``base`` with one changed)
    and returns the ``VentilationInput``; each bar is one Governor calculation.
    """
    if not 0 < variation < 1:
        raise ValueError("variation must be between 0 and 1 (for example 0.2 = ±20 %)")
    if not base:
        raise ValueError("base has no parameters to vary")
    if title is None:
        title = t("sensitivity.title", lang)
    governor = VentilationGovernor(config)

    def q_total(valores):
        return governor.calculate_total_demand(build_input(valores)).q_total_m3min

    q0 = q_total(dict(base))
    filas = []
    for clave, valor in base.items():
        q_bajo = q_total({**base, clave: valor * (1 - variation)})
        q_alto = q_total({**base, clave: valor * (1 + variation)})
        filas.append((abs(q_alto - q_bajo), clave, q_bajo, q_alto))
    filas.sort()   # la mayor amplitud queda arriba (última posición del eje y)

    fig, ax = _axes(ax, figsize, style)
    pct = round(variation * 100)
    baja, sube = style.colors['personnel'], style.colors['governing']
    for y, (_, clave, q_bajo, q_alto) in enumerate(filas):
        ax.barh(y, q_bajo - q0, left=q0, height=0.55, color=baja,
                edgecolor=style.bar_edgecolor, linewidth=0,
                label=f'−{pct} %' if y == 0 else None)
        ax.barh(y, q_alto - q0, left=q0, height=0.55, color=sube,
                edgecolor=style.bar_edgecolor, linewidth=0,
                label=f'+{pct} %' if y == 0 else None)
        # el caudal que resulta, en la punta de cada semibarra
        for q in (q_bajo, q_alto):
            if q != q0:
                ax.annotate(f'{q:.0f}', xy=(q, y), xytext=(4 if q > q0 else -4, 0),
                            textcoords='offset points', va='center',
                            ha='left' if q > q0 else 'right',
                            fontsize=style.tick_fontsize, color=style.text_color)
    ax.axvline(q0, color=style.text_color, linewidth=1)
    ax.set_yticks(range(len(filas)))
    ax.set_yticklabels([f[1] for f in filas])
    _style_axes(ax, style, title, t("sensitivity.axis", lang), '', grid="v")
    ax.spines['left'].set_visible(False)
    for etiqueta in ax.get_yticklabels():
        etiqueta.set_color(style.text_color)
    ax.margins(x=0.12)
    ax.set_ylim(-0.6, len(filas) - 0.4)
    ax.legend(fontsize=style.legend_fontsize, loc='lower right', ncols=2)
    _cite(fig, f"{t('sensitivity.base', lang, q=q0)} · {config.standard_name}", style)
    return fig, ax


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    'plot_flow_comparison',
    'plot_flow_breakdown',
    'plot_altitude_corrections',
    'create_dashboard',
    'generate_html_report',
    'save_report',
    'quick_bar',
    'quick_pie',
    'quick_dashboard',
    'extract_flow_data',
    'get_flow_labels',
    'plot_personnel_flow_vs_altitude',
    'plot_diesel_flow',
    'plot_demand_sensitivity',
]
