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

import html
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
from ._i18n import CIRCLE, TEXTS, cite_text, t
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
        en_ventilador = getattr(result, 'q_at_fan_m3min', 0.0) or 0.0
        if en_ventilador > 0:
            data['base'] = en_ventilador - data['leakage']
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
    # 'base' is the governing airflow times the safety factor: what leakage adds to
    data.setdefault('base', data['governing'])
    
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
        self.q_base = data.get('base', self.q_governing)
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


def _plus_leakage(data: Dict[str, float], lang: str) -> str:
    """'governing + 15 % leakage', with the safety factor when there is one."""
    if not (data['governing'] > 0 and data['leakage'] > 0):
        return ""
    texto = t("comparison.plus_leakage", lang, percent=_share(data['leakage'], data['base']))
    if data['base'] > data['governing'] * (1 + 1e-6):
        texto = texto.replace(" +", f" × {data['base'] / data['governing']:.2f} +", 1)
    return texto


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
    if unit.upper() == "CFM":
        data = {c: v * 35.3147 for c, v in data.items()}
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
        lineas = [_plus_leakage(data, lang)] if _plus_leakage(data, lang) else []
        if unit == "m³/min" and data['total'] > 0:
            lineas.append(f"{thousands(data['total'] * 35.3147)} CFM")
        m.stat(x, y, w, h - alto - 0.1, t("comparison.total_block", lang),
               [(_figure_text(data['total'], whole=True), unit)], lineas, tone='tint')

    rotulo = [t("comparison.eyebrow", lang)] + ([_short_standard(norma)] if norma else [])
    m = Frame(style, figsize, pintar, eyebrow="  ·  ".join(rotulo), title=title,
              subtitle=t("comparison.subtitle", lang, unit=unit),
              lang=lang, cite=t("dashboard.standard", lang, name=norma) if norma else "",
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
    pct = _share(filas.values[filas.components.index('leakage')], filas.q_base) if (
        notes and 'leakage' in filas.components) else 0.0
    nota_fugas = t("comparison.leakage_share", lang, percent=pct) if pct > 0 else ""
    if nota_fugas and filas.q_base > filas.q_governing * (1 + 1e-6):   # con factor de seguridad
        nota_fugas += f" × {filas.q_base / filas.q_governing:.2f}"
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


def _block(m, x: float, y: float, w: float, h: float, label: str,
           rows: Sequence[Tuple[str, str, Optional[str]]], tone: str = 'tint',
           unit: str = "", foot: str = "") -> None:
    """Card with a small label and rows ``(name, value, colour)``.

    A dot in ``colour``, when given, ties the row to its line in the chart. A name
    that does not fit is shrunk and then cut. ``unit`` goes under the label and
    ``foot``, wrapped, at the bottom.
    """
    fondo, tinta, suave = m.tone(tone)
    m.box(x, y, w, h, fondo)
    m.text(x + 0.15, y + h - 0.22, label.upper(), 6.0, suave, weight='semibold', max_w=w - 0.3)
    tope, pie = y + h - 0.34, 0.06
    if unit:
        m.text(x + 0.15, y + h - 0.38, unit, 6.0, suave, max_w=w - 0.3)
        tope -= 0.14
    if foot:
        nota = m.wrap(foot, w - 0.3, 6.0)
        m.text(x + 0.15, y + 0.14, nota, 6.0, suave, va='bottom', linespacing=1.25)
        pie = 0.24 + 0.115 * (nota.count("\n") + 1)
    paso = min(0.3, (tope - y - pie) / max(len(rows), 1))
    for i, (nombre, valor, color) in enumerate(rows):
        yy = tope - paso * (i + 0.5)
        dx = 0.15
        if color:
            m.canvas.plot([x + 0.2], [yy], marker=CIRCLE, markersize=m.pt(4.6), color=color,
                          markeredgewidth=0, linestyle='none')
            dx = 0.32
        cifra = m.text(x + w - 0.15, yy, valor, 6.8, tinta, weight='semibold', ha='right',
                       va='center', max_w=0.62 * w)
        sitio = w - dx - 0.15 - m.width(cifra) - 0.08
        rotulo = m.text(x + dx, yy, nombre, 6.4, _mix(tinta, fondo, 0.78), va='center',
                        max_w=sitio)
        while m.width(rotulo) > sitio and len(nombre) > 4:
            nombre = nombre[:-2]
            rotulo.set_text(nombre.rstrip() + "…")
        if i:
            m.rule(x + 0.15, x + w - 0.15, yy + paso / 2, m.style.background, 0.9)


def _side_panel(m, label: str, values: Sequence[Tuple[str, str]], lines: Sequence[str],
                block_label: str, rows: Sequence[Tuple[str, str, Optional[str]]]) -> None:
    """Side panel: the key figure in the dark block over a block of rows."""
    x, y, w, h = m.side
    alto = min(1.5, max(1.15, h - 0.1 - (0.4 + 0.25 * len(rows))))
    m.stat(x, y + h - alto, w, alto, label, values, lines, big=24 * min(1.0, alto / 1.3))
    _block(m, x, y, w, h - alto - 0.1, block_label, rows)


def _ring_colors(style: VentPyStyle, components: Sequence[str],
                 values: Sequence[float]) -> List[str]:
    """Tones of the accent, the largest term the strongest; from four terms on, the series."""
    if len(components) > 3:
        return [style.colors.get(c, style.neutral) for c in components]
    orden = sorted(range(len(values)), key=lambda i: -values[i])
    tonos = [style.accent, _mix(style.accent, style.background, 0.5),
             _mix(style.accent, style.background, 0.26)]
    colores = [""] * len(values)
    for puesto, i in enumerate(orden):
        colores[i] = tonos[puesto]
    return colores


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

    The chart comes in the frame of the style's theme: the ring, a row per term with
    its airflow and its share, and (report theme) the largest term and the total
    airflow as key figures, at the side in a wide figure and below in a tall one.
    With ``ax``, or with ``compact`` (a small panel: names and shares in a legend
    under the ring), there is no frame: only the ring is drawn.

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
    conocido = bool(components)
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
    if ax is not None or compact:
        return _breakdown_on_axes(ax, components, values, labels, title, style, figsize, compact)

    total = sum(values)
    mayor = max(range(len(values)), key=lambda i: values[i])
    partes = [100 * v / total for v in values]
    norma = _standard_name(result)
    reporte = style.theme == 'report'
    ancha = figsize[1] <= 0.75 * figsize[0]
    de_que = t("breakdown.of_governing" if conocido else "breakdown.of_sum", lang,
               percent=partes[mayor])
    con_total = data['total'] > 0
    fugas = _plus_leakage(data, lang)

    def pintar(m):
        st = m.style
        x, y, w, h = m.body
        colores = _ring_colors(st, components, values)
        if reporte:
            # las cifras clave: al costado en una figura ancha, debajo en una alta
            if m.side:
                sx, sy, sw, sh = m.side
                alto = min(1.5, 0.52 * (sh - 0.1)) if con_total else min(1.5, sh)
                cajas = [(sx, sy + sh - alto, sw, alto), (sx, sy, sw, sh - alto - 0.1)]
            else:
                alto, mitad = min(1.3, 0.3 * h), (w - 0.1) / 2
                cajas = [(x, y, mitad if con_total else w, alto),
                         (x + mitad + 0.1, y, mitad, alto)]
                y, h = y + alto + 0.1, h - alto - 0.1
            m.stat(*cajas[0], t("breakdown.largest", lang), [(f"{partes[mayor]:.1f}", "%")],
                   [labels[mayor], f"{values[mayor]:.1f} m³/min"])
            if con_total:
                m.stat(*cajas[1], t("comparison.total_block", lang),
                       [(_figure_text(data['total'], whole=True), "m³/min")],
                       [fugas] if fugas else [], tone='tint')
            m.box(x, y, w, h)
        borde = 0.25 if reporte else 0.0
        fondo = st.surface if reporte else st.background

        # Anillo, con el caudal que reparte en el centro
        d = min(h - 2 * max(borde, 0.12), (0.46 if len(values) <= 4 else 0.38) * w, 2.9)
        cx, cy = x + borde + d / 2, y + h / 2
        eje = m.axes(cx - d / 2, cy - d / 2, d, d)
        eje.set_axis_off()
        eje.set_xlim(-1, 1)
        eje.set_ylim(-1, 1)
        angulo = 90.0
        for etiqueta, v, color in zip(labels, values, colores):
            giro = 360 * v / total
            eje.add_patch(mpatches.Wedge((0, 0), 1.0, angulo - giro, angulo, width=0.3,
                                         fc=color, ec=fondo, label=etiqueta,
                                         lw=m.pt(1.6) if len(values) > 1 else 0))
            angulo -= giro
        g = d / 1.8
        m.text(cx, cy + 0.25 * g, (labels_map['governing'] if conocido
                                   else t("breakdown.sum", lang)).upper(),
               max(4.8, min(6.2, 5.6 * g)), st.muted, weight='semibold', ha='center', on=eje,
               max_w=0.5 * d)
        m.text(cx, cy - 0.07 * g, f"{total:.1f}", min(26, 19 * g),
               st.primary if reporte else st.text, weight='light' if reporte else 'bold',
               ha='center', on=eje, max_w=0.52 * d)
        m.text(cx, cy - 0.27 * g, "m³/min", max(5.4, min(7.6, 6.6 * g)), st.muted, ha='center',
               on=eje)

        # A la derecha: una fila por término (y, en el tema editorial, el titular)
        x0 = x + borde + d + (0.32 if reporte else 0.5)
        x1 = x + w - (0.22 if reporte else 0.0)
        n = len(values)
        cabeza = 0.0 if reporte else 0.58
        pie = 0.28 if (not reporte and con_total) else 0.0
        sitio = h - 2 * max(borde, 0.12) - cabeza - pie
        doble = n <= 4 and sitio / n >= 0.36
        paso = min(0.46 if doble else 0.28, sitio / n)
        tam = min(7.2 if doble else 6.8, 30 * paso)
        tope = cy + (cabeza + pie + n * paso) / 2
        if not reporte:
            m.text(x0, tope - 0.15, _name(labels[mayor]), 9.2, m.legible(st.accent),
                   weight='bold', serif=True, on=eje)
            m.text(x0, tope - 0.34, de_que, 8.0, st.text, on=eje, max_w=x1 - x0)
        tope -= cabeza
        # una sola letra para todos los nombres: la que deja entrar al más largo
        w_pct = max(m.measure(f"{p:.1f} %", tam + 0.4, weight='semibold') for p in partes)
        x_val = x1 - w_pct - 0.14               # columna del caudal en las filas de una línea
        libre = (x1 - w_pct - 0.1 if doble else x_val - 0.1 - max(
            m.measure(f"{v:.1f}", tam - 0.4) for v in values)) - x0 - 0.17
        ancho_nombre = max(m.measure(_name(e), tam, weight='semibold') for e in labels)
        tam_n = tam * min(1.0, max(0.7, libre / ancho_nombre))
        for i, (etiqueta, v, parte, color) in enumerate(zip(labels, values, partes, colores)):
            yc = tope - paso * (i + 0.5)
            fuerte = i == mayor
            y1, y2 = (yc + 0.075, yc - 0.085) if doble else (yc, yc)
            m.canvas.plot([x0 + 0.05], [y1], marker=CIRCLE, markersize=m.pt(5.0), color=color,
                          markeredgewidth=0, linestyle='none')
            m.text(x1, y1, f"{parte:.1f} %", tam + 0.4, st.text, weight='semibold', ha='right',
                   va='center', on=eje)
            simbolo = _symbol(etiqueta) if "(" in etiqueta else ""
            letra = dict(serif=True, italic=True) if not reporte else {}
            if doble:
                m.text(x1, y2, f"{v:.1f} m³/min", tam - 1.0, st.muted, ha='right', va='center',
                       on=eje)
                if simbolo:
                    m.text(x0 + 0.17, y2, simbolo, tam - 1.0, st.muted, va='center', on=eje,
                           **letra)
            else:
                m.text(x_val, y2, f"{v:.1f}", tam - 0.4, st.muted, ha='right', va='center',
                       on=eje)
            m.text(x0 + 0.17, y1, _name(etiqueta), tam_n,
                   st.primary if reporte and fuerte else st.text,
                   weight='semibold' if fuerte else 'normal', va='center', on=eje, max_w=libre)
            if i:
                m.rule(x0, x1, yc + paso / 2, st.background if reporte else st.grid_color,
                       0.9 if reporte else 0.7)
        if pie:
            m.rule(x0, x1, tope - n * paso, st.text, 0.5)
            nota = f"{t('comparison.total_block', lang)}: {_figure_text(data['total'], True)} m³/min"
            m.text(x0, tope - n * paso - 0.19, "  ·  ".join([nota] + ([fugas] if fugas else [])),
                   6.8, st.muted, on=eje, max_w=x1 - x0)

    rotulo = [t("comparison.eyebrow", lang)] + ([_short_standard(norma)] if norma else [])
    m = Frame(style, figsize, pintar, eyebrow="  ·  ".join(rotulo), title=title,
              subtitle=t("breakdown.subtitle" if conocido else "breakdown.subtitle_all", lang),
              lang=lang, cite=t("dashboard.standard", lang, name=norma) if norma else "",
              side=1.62 if reporte and ancha else 0.0)
    return m.fig, m.ax


def _breakdown_on_axes(ax, components, values, labels, title: str, style: VentPyStyle,
                       figsize, compact: bool) -> Tuple[Any, Any]:
    """The ring on an axes of the caller (or alone, when compact): no frame."""
    colors = [style.colors.get(c, style.neutral) for c in components]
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

    Four panels in the frame of the style's theme:
    - Atmospheric pressure ratio and air density ratio
    - Volume correction factor
    - Diesel derating factor (turbocharged and naturally aspirated)
    - Oxygen partial pressure

    Each panel marks its reading at 4000 m a.s.l. (at the upper end of the range
    when 4000 m is outside it).

    Args:
        altitude_range: (min, max) altitude in masl
        num_points: Number of data points
        title: Chart title (default: the standard title in ``lang``)
        style: VentPyStyle configuration
        figsize: Figure size
        lang: Language of the chart texts: English (default) or Spanish, as a two-letter ISO code

    Returns:
        Tuple of (figure, 2 x 2 array of axes)
    """
    _check_numpy()
    if title is None:
        title = t("altitude.title", lang)

    # Generate altitude points
    altitudes = np.linspace(altitude_range[0], altitude_range[1], num_points)

    # Cada punto sale de las funciones de atmósfera de VentPy
    p0 = calculate_pressure_kpa(0.0)

    def presion(a):
        return calculate_pressure_kpa(a) / p0

    def turbo(a):
        return 100 * calculate_diesel_derate_factor(a, True)

    def natural(a):
        return 100 * calculate_diesel_derate_factor(a, False)

    bajo, alto = sorted(float(a) for a in altitude_range)
    ref = 4000.0 if bajo <= 4000.0 <= alto else alto
    reporte = style.theme == 'report'
    ejes: Dict[int, Any] = {}

    def cota(a):
        return thousands(a) if float(a).is_integer() else f"{a:g}"

    en_ref = cota(ref)

    # (título, [(función, etiqueta de la línea, nombre corto, formato de la lectura)])
    paneles = [
        ("altitude.relative_title", [(presion, "altitude.pressure", "altitude.pressure", "{:.2f}"),
                                     (calculate_density_ratio, "altitude.density",
                                      "altitude.density", "{:.2f}")]),
        ("altitude.volume_title", [(calculate_volume_correction_factor, None, None, "{:.2f}×")]),
        ("altitude.derate_title", [(turbo, "altitude.turbo", "altitude.turbo_short", "{:.0f} %"),
                                   (natural, "altitude.natural", "altitude.natural_short",
                                    "{:.0f} %")]),
        ("altitude.o2_title", [(calculate_o2_partial_pressure_kpa, None, None, "{:.1f} kPa")]),
    ]
    curvas = [[np.array([f(float(a)) for a in altitudes]) for f, *_ in series]
              for _, series in paneles]

    def pintar(m):
        st = m.style
        x, y, w, h = m.body
        hueco = 0.1 if reporte else 0.16
        cw, ch = (w - hueco) / 2, (h - hueco) / 2
        borde = 0.16 if reporte else 0.0
        fondo = st.surface if reporte else st.background
        trazos = [(st.primary, '-'), (st.accent, (0, (4, 2)))]
        from matplotlib.ticker import MaxNLocator
        for i, ((clave, series), ys) in enumerate(zip(paneles, curvas)):
            fila, columna = divmod(i, 2)
            px, py = x + columna * (cw + hueco), y + (1 - fila) * (ch + hueco)
            if reporte:
                m.box(px, py, cw, ch)
                m.text(px + borde, py + ch - 0.21, t(clave, lang), 6.8, st.primary,
                       weight='semibold', max_w=cw - 2 * borde)
            else:
                m.text(px, py + ch - 0.17, t(clave, lang), 7.8, st.text, weight='bold',
                       serif=True, max_w=cw)
            # bajo el título, la lectura a la altitud de referencia (y el trazo de cada línea)
            muestras = []
            for (f, _, corto, formato), (color, trazo) in zip(series, trazos):
                lectura = formato.format(f(ref))
                if corto:
                    muestras.append((f"{t(corto, lang)} {lectura}", color,
                                     'line' if trazo == '-' else 'dash'))
                else:
                    muestras.append((t("altitude.reading", lang, value=lectura, at=en_ref),
                                     st.accent, 'point'))
            m.key(px + borde, py + ch - 0.39, muestras, cw - 2 * borde, size=6.0)
            eje = m.axes(px + borde + 0.3, py + (0.27 if reporte else 0.2),
                         cw - 2 * borde - 0.36, ch - (0.27 if reporte else 0.2) - 0.54,
                         f"panel{i}")
            ejes[i] = eje
            piso, techo = min(v.min() for v in ys), max(v.max() for v in ys)
            aire = 0.1 * (techo - piso) or 1.0
            eje.set_xlim(bajo, alto if alto > bajo else bajo + 1.0)
            eje.set_ylim(piso - aire, techo + aire)
            m.style_axes(eje, size=6.0)
            eje.xaxis.set_major_locator(MaxNLocator(5))
            eje.yaxis.set_major_locator(MaxNLocator(3))
            for (f, etiqueta, _, _), v, (color, trazo) in zip(series, ys, trazos):
                eje.plot(altitudes, v, color=color, linestyle=trazo, linewidth=m.pt(2.0),
                         **(dict(label=t(etiqueta, lang)) if etiqueta else {}))
            if i == 1:
                eje.fill_between(altitudes, piso - aire, ys[0], alpha=0.1, color=st.primary,
                                 linewidth=0)
            eje.axvline(ref, color=st.muted, linewidth=m.pt(0.7), linestyle=(0, (1, 2.2)),
                        zorder=2)
            for (f, *_), (color, _) in zip(series, trazos):
                eje.plot([ref], [f(ref)], marker=CIRCLE, linestyle='none', markersize=m.pt(5.2),
                         markerfacecolor=color if len(series) > 1 else st.accent,
                         markeredgecolor=fondo, markeredgewidth=m.pt(1.2), zorder=5)

    m = Frame(style, figsize, pintar, eyebrow=t("altitude.eyebrow", lang), title=title,
              subtitle=t("altitude.subtitle", lang, low=cota(bajo), high=cota(alto), at=en_ref))
    return m.fig, np.array([ejes[i] for i in range(4)], dtype=object).reshape(2, 2)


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
            mina = result.zone_type == ZoneType.GeneralMine
            title = t("dashboard.headline_mine" if mina else "dashboard.headline_face", lang,
                      q=_figure_text(data['total'], whole=True))
    filas = _Rows(data, lang)
    norma = cite_text(_standard_name(result), lang)   # «(Perú)» también en la tarjeta
    total, crudo, fugas = data['total'], data['governing'], data['leakage']
    # con factor de seguridad, lo que suma con las fugas es el gobernante ya multiplicado
    gobernante = data['base']
    con_fs = gobernante > crudo * (1 + 1e-6) > 0
    producto = f"{crudo:.1f} × {gobernante / crudo:.2f}" if con_fs else ""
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
    partes = filas.governing if 2 <= len(filas.governing) <= 3 and not con_fs else []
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
                bajo = producto or (filas.sum if len(filas.sum) < 24 else "")
            else:
                parte = _share(data[pieza], gobernante)
                bajo = "  ·  ".join([_symbol(etiquetas[pieza]),
                                     f"{parte:.0f} %" if pieza == 'leakage' else f"{parte:.1f} %"])
            m.text(cx + 0.12, y1 + 0.35 * h1,
                   _figure_text(gobernante if pieza == 'governing' else data[pieza],
                                pieza == 'total'),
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
        suma = f"{filas.governing_label} {producto + ' = ' if con_fs else ''}{gobernante:.1f}"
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
        tabla = [(t("dashboard.governing_row", lang)
                  + (f" × {gobernante / crudo:.2f}" if con_fs else ""),
                  _figure_text(gobernante)),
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
    bajada = t("dashboard.subtitle", lang,
               governing=(producto + " = " if con_fs else "") + _figure_text(gobernante),
               leakage=_figure_text(fugas)) if gobernante > 0 and fugas > 0 else ""
    m = Frame(style, figsize, pintar_reporte if reporte else pintar_editorial,
              eyebrow="  ·  ".join(rotulo), title=title, subtitle=bajada,
              lang=lang, cite=t("dashboard.standard", lang, name=norma) if norma else "",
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
        style: VentPyStyle configuration; the page takes its colours and fonts from it
        lang: Language of the report texts: English (default) or Spanish, as a two-letter ISO code
        
    Returns:
        HTML string
    """
    data = extract_flow_data(result)
    labels = get_flow_labels(lang=lang)
    if title is None:
        title = t("report.title", lang)

    # Colores y fuentes del estilo: el reporte sigue la misma paleta que los gráficos
    st = style
    fuente = ", ".join(list(st.font_family) + ["sans-serif"])
    titular = ", ".join(list(st.serif_family) + ["serif"]) if st.theme == 'editorial' else fuente
    tinta = _ink_on(st.primary)

    # Start HTML
    html_parts = [
        "<!DOCTYPE html>",
        f"<html lang='{lang}'>",
        "<head>",
        "  <meta charset='UTF-8'>",
        f"  <title>{html.escape(title)}</title>",
        "  <style>",
        f"    body {{ font-family: {fuente}; color: {st.text}; margin: 40px; background: {st.surface}; }}",
        f"    .container {{ max-width: 1000px; margin: auto; background: {st.background}; padding: 30px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}",
        f"    h1, h2 {{ font-family: {titular}; }}",
        f"    h1 {{ color: {st.primary}; border-bottom: 3px solid {st.accent}; padding-bottom: 10px; }}",
        f"    h2 {{ color: {st.primary}; margin-top: 30px; }}",
        "    table { width: 100%; border-collapse: collapse; margin: 20px 0; }",
        f"    th, td {{ padding: 12px; text-align: left; border-bottom: 1px solid {st.rule}; }}",
        f"    th {{ background-color: {st.primary}; color: {tinta}; }}",
        f"    tr:hover {{ background-color: {st.surface}; }}",
        f"    .highlight {{ font-size: 1.5em; color: {st.primary}; font-weight: bold; }}",
        f"    .warning {{ background: {_mix(st.warning, st.background, 0.18)}; border-left: 4px solid {st.warning}; padding: 10px; margin: 10px 0; }}",
        f"    .metric-box {{ display: inline-block; background: {st.tint}; padding: 15px 25px; margin: 10px; border-radius: 8px; text-align: center; }}",
        f"    .metric-value {{ font-size: 2em; color: {st.primary}; font-weight: bold; }}",
        f"    .metric-label {{ color: {st.muted}; font-size: 0.9em; }}",
        "    .chart-container { text-align: center; margin: 20px 0; }",
        f"    .chart-container img {{ max-width: 100%; border: 1px solid {st.rule}; border-radius: 4px; }}",
        f"    .footer {{ margin-top: 40px; padding-top: 20px; border-top: 1px solid {st.rule}; color: {st.muted}; font-size: 0.9em; }}",
        "  </style>",
        "</head>",
        "<body>",
        "<div class='container'>",
        f"  <h1>{html.escape(title)}</h1>",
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
            share = f"{pct:.1f}%" if data['governing'] > 0 else "-"
            html_parts.append(
                f"    <tr><td>{labels[key]}</td><td>{val:.2f}</td><td>{val * 35.3147:.0f}</td><td>{share}</td></tr>"
            )
    
    html_parts.extend([
        f"    <tr style='font-weight: bold; background: {st.tint};'><td>{labels['governing']}</td><td>{data['governing']:.2f}</td><td>{data['governing'] * 35.3147:.0f}</td><td>100%</td></tr>",
        *([f"    <tr><td>{labels['governing']} × {data['base'] / data['governing']:.2f}</td>"
           f"<td>{data['base']:.2f}</td><td>{data['base'] * 35.3147:.0f}</td><td>-</td></tr>"]
          if data['base'] > data['governing'] * (1 + 1e-6) > 0 else []),
        f"    <tr><td>{t('leakage', lang)}</td><td>{data['leakage']:.2f}</td><td>{data['leakage'] * 35.3147:.0f}</td><td>-</td></tr>",
        f"    <tr style='font-weight: bold; background: {st.primary}; color: {tinta};'><td>{t('report.total_row', lang)}</td><td>{data['total']:.2f}</td><td>{data['total'] * 35.3147:.0f}</td><td>-</td></tr>",
        "  </table>",
    ])
    
    # Warnings
    warnings_list = getattr(result, 'warnings', []) if hasattr(result, 'warnings') else []
    if warnings_list:
        html_parts.append(f"  <h2>{t('report.warnings', lang)}</h2>")
        for w in warnings_list:
            html_parts.append(f"  <div class='warning'>{html.escape(str(w))}</div>")
    
    # Charts (if matplotlib available and requested)
    if include_charts and HAS_MATPLOTLIB:
        html_parts.append(f"  <h2>{t('report.charts', lang)}</h2>")
        
        # Generate bar chart
        try:
            fig_bar, _ = plot_flow_comparison(result, style=style, lang=lang)
            buf = io.BytesIO()
            fig_bar.savefig(buf, format='png', dpi=100)
            buf.seek(0)
            import base64
            img_data = base64.b64encode(buf.read()).decode('utf-8')
            plt.close(fig_bar)
            html_parts.append(f"  <div class='chart-container'><img src='data:image/png;base64,{img_data}' alt='{t('report.bar_alt', lang)}'></div>")
        except Exception as e:
            html_parts.append(f"  <p>{t('report.chart_error', lang, error=e)}</p>")
        
        # Generate pie chart
        try:
            fig_pie, _ = plot_flow_breakdown(result, style=style, figsize=(10, 6), lang=lang)
            buf = io.BytesIO()
            fig_pie.savefig(buf, format='png', dpi=100)
            buf.seek(0)
            img_data = base64.b64encode(buf.read()).decode('utf-8')
            plt.close(fig_pie)
            html_parts.append(f"  <div class='chart-container'><img src='data:image/png;base64,{img_data}' alt='{t('report.pie_alt', lang)}'></div>")
        except Exception as e:
            html_parts.append(f"  <p>{t('report.chart_error', lang, error=e)}</p>")
    
    # Footer
    html_parts.extend([
        "  <div class='footer'>",
        *([f"    <p><strong>{t('report.standard', lang)}</strong> {cite_text(_standard_name(result), lang)}</p>"]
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
    style: VentPyStyle = DEFAULT_STYLE,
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
        style: Style of the embedded charts
        lang: Language of the report texts: English (default) or Spanish, as a two-letter ISO code
    """
    html = generate_html_report(
        result, title=title, include_charts=include_charts, style=style, lang=lang)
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

def _line_color(style: VentPyStyle, standard) -> Optional[str]:
    return style.standard_colors.get(standard)


def _apart(lines: Sequence[Sequence[float]]) -> List[float]:
    """Shift of each line, in line widths, so that lines that coincide do not hide each other.

    A line that never meets another one stays in its place.
    """
    juntas = [i for i, a in enumerate(lines)
              if any(j != i and any(math.isclose(p, q) for p, q in zip(a, b))
                     for j, b in enumerate(lines))]
    return [(len(juntas) - 1) / 2 - juntas.index(i) if i in juntas else 0.0
            for i in range(len(lines))]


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

    Standards that ask for the same airflow would hide each other, so the lines that
    coincide somewhere are drawn a couple of points apart (the data is not changed).

    The chart comes in the frame of the style's theme. Report theme: a side panel
    with the highest requirement and the range of each standard, which also names
    the lines. Editorial theme: each line is named at its right end. With ``ax``
    there is no frame: only the lines are drawn on that axes.
    """
    _check_numpy()
    if title is None:
        title = t("personnel.title", lang)
    altitudes = np.linspace(altitude_range[0], altitude_range[1], num_points)
    # (norma, país, caudal por persona en cada altitud, nombre de la norma)
    series = []
    for s in standards:
        cfg = RegulatoryConfig.for_standard(s)
        series.append((s, standard_label(s, lang=lang),
                       [calculate_personnel_flow(1, float(a), cfg).flow_per_person_base
                        for a in altitudes], cfg.standard_name))
    if ax is not None:
        return _personnel_on_axes(ax, series, altitudes, altitude_range, title, style, lang)
    reporte = style.theme == 'report'
    maximo = max((max(ys) for _, _, ys, _ in series), default=0.0)
    pasos = _apart([ys for _, _, ys, _ in series])
    from matplotlib.transforms import ScaledTranslation

    def pintar(m):
        st = m.style
        x, y, w, h = m.body
        if reporte:
            m.box(x, y, w, h)
            eje = m.axes(x + 0.5, y + 0.42, w - 0.5 - 0.22, h - 0.42 - 0.22)
        else:
            eje = m.axes(x + 0.4, y + 0.4, w - 0.4 - 1.25, h - 0.4 - 0.26)
        eje.set_xlim(*altitude_range)
        eje.set_ylim(0, (maximo or 1.0) * 1.12)
        m.style_axes(eje, t("axis.altitude", lang), t("personnel.axis", lang))
        lineas = []
        for i, (s, nombre, ys, _) in enumerate(series):
            linea, = eje.plot(altitudes, ys, drawstyle='steps-post', linewidth=m.pt(2.0),
                              color=_line_color(st, s), label=nombre)
            # un grosor de línea entre las normas que coinciden: así no se tapan
            corrimiento = pasos[i] * m.pt(2.0) / 72
            linea.set_transform(eje.transData + ScaledTranslation(0, corrimiento,
                                                                  m.fig.dpi_scale_trans))
            lineas.append(linea)
        if not reporte:
            # el corrimiento decide el orden de los nombres de las líneas que terminan juntas
            m.end_labels(eje, [(altitudes[-1], ys[-1] + 1e-6 * paso, nombre,
                                m.legible(l.get_color()), f"{ys[-1]:g} m³/min")
                               for (_, nombre, ys, _), l, paso in zip(series, lineas, pasos)])
            return
        # el panel nombra las líneas en el orden en que terminan, de arriba abajo
        orden = sorted(range(len(series)), key=lambda i: (-series[i][2][-1], -pasos[i]))
        filas = []
        for i in orden:
            _, nombre, ys, _ = series[i]
            rango = f"{min(ys):g} – {max(ys):g}" if min(ys) != max(ys) else f"{ys[0]:g}"
            filas.append((nombre, rango, lineas[i].get_color()))
        quienes = [nombre for _, nombre, ys, _ in series if max(ys) == maximo]
        _side_panel(m, t("personnel.max_block", lang), [(f"{maximo:g}", "m³/min")],
                    ["  ·  ".join(quienes)] if len(series) > 1 else [],
                    t("personnel.range_block", lang), filas)

    m = Frame(style, figsize, pintar,
              eyebrow="  ·  ".join([t("demand.standards_eyebrow", lang),
                                    _name(t("flow.personnel", lang))]),
              title=title, subtitle=t("personnel.subtitle", lang),
              lang=lang, cite=" · ".join(nombre for *_, nombre in series),
              side=1.62 if reporte else 0.0)
    return m.fig, m.ax


def _personnel_on_axes(ax, series, altitudes, altitude_range, title: str, style: VentPyStyle,
                       lang: str) -> Tuple[Any, Any]:
    """The stepped lines on an axes of the caller: no frame."""
    fig = ax.figure
    from matplotlib.transforms import ScaledTranslation
    pasos = _apart([y for _, _, y, _ in series])
    for i, (s, nombre, y, _) in enumerate(series):
        corrimiento = pasos[i] * 2.0 / 72   # un grosor de línea, en pulgadas
        linea, = ax.plot(altitudes, y, drawstyle='steps-post', linewidth=2,
                         color=_line_color(style, s), label=nombre)
        # después de trazar: así los límites del eje salen de los datos, sin el corrimiento
        linea.set_transform(ax.transData + ScaledTranslation(0, corrimiento,
                                                             fig.dpi_scale_trans))
    _style_axes(ax, style, title, t("axis.altitude", lang), t("personnel.axis", lang))
    ax.set_xlim(altitude_range)
    ax.set_ylim(bottom=0)
    _name_lines(ax, style)
    _cite(fig, " · ".join(nombre for *_, nombre in series), style, lang)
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
    asks for it. A note gives the engine derating factor at that altitude.

    The chart comes in the frame of the style's theme, and each standard is named once
    with its factor in m³/min per HP: in the side panel (report theme) or at the right
    end of its line (editorial theme). With ``ax`` there is no frame: only the lines are
    drawn on that axes, with a legend. The figure grows a little to hold the citations
    of several standards.
    """
    _check_numpy()
    if title is None:
        title = t("diesel.title", lang)
    potencias = np.linspace(hp_range[0], hp_range[1], num_points)
    # (norma, país, caudal en cada potencia, cita, factor de la norma, factor corregido)
    series = []
    derrateo = None
    for s in standards:
        cfg = RegulatoryConfig.for_standard(s)
        y, ref, factor, corregido = [], "", 0.0, None
        for hp in potencias:
            flota = DieselFleet()
            flota.add_equipment("EQ", float(hp), 1.0, 1.0)
            r = calculate_diesel_flow(flota, cfg)
            y.append(r.q_diesel)
            ref, factor = r.regulation_ref, r.hp_factor_base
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
            corregido, derrateo = d.hp_factor_corrected, d.altitude_derate_factor
        series.append((s, standard_label(s, lang=lang), y, ref, factor, corregido))
    citas = [f"{nombre}: {ref}" for _, nombre, _, ref, _, _ in series]
    nota = ""
    if derrateo is not None:
        citas.append(t("diesel.altitude_cite", lang, altitude=altitude_masl))
        nota = t("diesel.derate", lang, altitude=altitude_masl,
                 factor=f"{derrateo:.2f}".replace(".", t("decimal_sep", lang)))
    if ax is not None:
        return _diesel_on_axes(ax, series, potencias, hp_range, altitude_masl, nota,
                               " · ".join(citas), title, style, lang)
    reporte = style.theme == 'report'
    por_hp = t("diesel.per_hp", lang)
    # las citas de varias normas ocupan varias líneas: la figura crece para darles sitio
    de_mas = 0.115 * max(0, len(textwrap.wrap(" · ".join(citas), 100)) - 2)
    if nota and not reporte:
        de_mas += 0.14                       # la nota de altitud alarga la bajada
    figsize = (figsize[0], figsize[1] + de_mas * figsize[0] / WIDTH)

    def pintar(m):
        st = m.style
        x, y, w, h = m.body
        # con altitud, una clave explica los dos trazos; los países se nombran una sola vez
        trazos = [(t("diesel.regulatory", lang), st.muted, 'line'),
                  (t("diesel.corrected", lang, altitude=altitude_masl), st.muted, 'dash')] if (
                      derrateo is not None) else []
        if reporte:
            m.box(x, y, w, h)
            filas = m.key(x + 0.2, y + h - 0.2, trazos, w - 0.4) if trazos else 0
            eje = m.axes(x + 0.58, y + 0.42, w - 0.58 - 0.22, h - 0.42 - 0.2 - 0.19 * filas)
        else:
            if trazos:
                m.key(x, y + h - 0.07, trazos, w)
            eje = m.axes(x + 0.45, y + 0.4, w - 0.45 - 1.3,
                         h - 0.4 - 0.26 - (0.22 if trazos else 0.0))
        techo = max([1.0] + [float(v) for _, _, ys, *_ in series for v in ys]
                    + [float(potencias[-1]) * c for *_, c in series if c is not None])
        eje.set_xlim(*hp_range)
        eje.set_ylim(0, techo * 1.06)
        m.style_axes(eje, t("diesel.power_axis", lang), t("axis.airflow", lang))
        lineas = []
        for s, nombre, ys, _, _, corregido in series:
            linea, = eje.plot(potencias, ys, linewidth=m.pt(2.0), color=_line_color(st, s),
                              label=nombre)
            lineas.append(linea)
            if corregido is not None:
                # el factor no depende de la potencia: Q = HP × factor corregido
                eje.plot(potencias, potencias * corregido, linewidth=m.pt(1.5),
                         linestyle=(0, (4, 2)), color=linea.get_color(),
                         label=t("diesel.at_altitude", lang, label=nombre,
                                 altitude=altitude_masl))

        def factores(factor, corregido):
            return f"{factor:.2f}" + (f" → {corregido:.2f}" if corregido is not None else "")

        if not reporte:
            m.end_labels(eje, [
                (potencias[-1], ys[-1], nombre, m.legible(l.get_color()),
                 factores(factor, corregido) + ("" if corregido is not None else f" {por_hp}"))
                for (_, nombre, ys, _, factor, corregido), l in zip(series, lineas)])
            return
        # el panel: el factor de cada norma, de mayor a menor (como terminan las líneas)
        orden = sorted(range(len(series)), key=lambda i: -series[i][4])
        _block(m, *m.side, t("diesel.factor_block", lang),
               [(series[i][1], factores(*series[i][4:]), lineas[i].get_color()) for i in orden],
               tone='primary', unit=por_hp, foot=nota)

    bajada = t("diesel.subtitle", lang)
    m = Frame(style, figsize, pintar,
              eyebrow="  ·  ".join([t("demand.standards_eyebrow", lang),
                                    _name(t("flow.diesel", lang))]),
              title=title, subtitle=f"{bajada} · {nota}" if nota and not reporte else bajada,
              lang=lang, cite=" · ".join(citas), side=1.62 if reporte else 0.0)
    return m.fig, m.ax


def _diesel_on_axes(ax, series, potencias, hp_range, altitude_masl, nota: str, cita: str,
                    title: str, style: VentPyStyle, lang: str) -> Tuple[Any, Any]:
    """The lines on an axes of the caller, with a legend: no frame."""
    fig = ax.figure
    for s, nombre, y, _, _, corregido in series:
        ax.plot(potencias, y, linewidth=2, color=_line_color(style, s), label=nombre)
        if corregido is not None:
            ax.plot(potencias, potencias * corregido, linewidth=1.6, linestyle=(0, (4, 2)),
                    color=_line_color(style, s),
                    label=t("diesel.at_altitude", lang, label=nombre, altitude=altitude_masl))
    _style_axes(ax, style, title, t("diesel.power_axis", lang), t("axis.airflow", lang))
    ax.set_xlim(hp_range)
    ax.set_ylim(bottom=0)
    if not nota:
        _name_lines(ax, style)
    else:
        leyenda = ax.legend(fontsize=style.legend_fontsize, ncol=2, title=nota,
                            title_fontsize=style.legend_fontsize)
        leyenda.get_title().set_color(style.muted_text_color)
    _cite(fig, cita, style, lang)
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

    The chart comes in the frame of the style's theme; in the report theme a side panel
    gives the base airflow and the change of the total per parameter, in percent. With
    ``ax`` there is no frame: only the bars are drawn on that axes.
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
    pct = round(variation * 100)
    cita = f"{t('sensitivity.base', lang, q=q0)} · {config.standard_name}"
    if ax is not None:
        return _sensitivity_on_axes(ax, filas, q0, pct, title, cita, style, lang)
    reporte = style.theme == 'report'
    n = len(filas)

    def cambio(q):
        return f"{100 * (q - q0) / q0:+.0f}".replace("-", "−") if q0 else "–"

    def pintar(m):
        st, k = m.style, m.k
        x, y, w, h = m.body
        baja, sube = st.primary, st.accent
        muestras = [(f"−{pct} %", baja, 'line'), (f"+{pct} %", sube, 'line')]
        tam = 6.8
        tope = (0.3 if reporte else 0.36) * w
        nombres = [m.wrap(str(f[1]), tope, tam) for f in filas]
        w_nom = min(max(m.measure(l, tam) for s in nombres for l in s.split("\n")), tope)
        if reporte:
            m.box(x, y, w, h)
            m.key(x + 0.2, y + h - 0.2, muestras, w - 0.4)
            ex, ey = x + 0.2 + w_nom + 0.1, y + 0.45
            ew, eh = x + w - 0.2 - ex, h - 0.45 - 0.36
        else:
            m.key(x, y + 0.06, muestras, w)
            ex, ey = x + w_nom + 0.1, y + 0.44
            ew, eh = x + w - 0.05 - ex, h - 0.44 - 0.5
        eje = m.axes(ex, ey, ew, eh)
        qs = [q0] + [q for f in filas for q in f[2:]]
        bajo, alto = min(qs), max(qs)
        tramo = (alto - bajo) or max(1.0, 0.01 * abs(q0))
        # sitio para el valor en la punta de la barra más larga de cada lado
        parte = min(0.3, (max(m.measure(thousands(q), tam) for q in qs) + 0.12) / ew)
        aire = tramo * parte / (1 - 2 * parte)
        arriba = n - 0.4 + (0.6 if reporte else 0.0)
        eje.set_xlim(bajo - aire, alto + aire)
        eje.set_ylim(-0.6, arriba)
        m.style_axes(eje, t("sensitivity.axis", lang))
        eje.yaxis.grid(False)
        if not reporte:
            eje.xaxis.grid(True, color=st.grid_color, linewidth=0.7 * k)
            eje.spines['bottom'].set_visible(False)
            eje.tick_params(axis='x', length=0)
        from matplotlib.ticker import MaxNLocator
        eje.xaxis.set_major_locator(MaxNLocator(5))
        eje.set_yticks(range(n))
        eje.set_yticklabels(nombres, fontsize=tam * k, color=st.text, linespacing=1.1)

        grosor = 0.5
        caja = eje.get_position()
        ancho_fig, alto_fig = m.fig.get_size_inches()
        ux = (alto - bajo + 2 * aire) / (caja.width * ancho_fig)
        uy = (arriba + 0.6) / (caja.height * alto_fig)
        radio = grosor / 2 / uy * ux
        for i, (_, _, q_bajo, q_alto) in enumerate(filas):
            barras = [m.bar(eje, q0, q, i, grosor, color, label=etiqueta if i == 0 else None,
                            rounded=False)
                      for q, color, etiqueta in ((q_bajo, baja, muestras[0][0]),
                                                 (q_alto, sube, muestras[1][0]))]
            izquierda, derecha = min(q0, q_bajo, q_alto), max(q0, q_bajo, q_alto)
            if reporte and derecha - izquierda > 2 * radio:
                # extremos redondos: las dos semibarras se recortan con el contorno del par
                contorno = mpatches.FancyBboxPatch(
                    (izquierda, i - grosor / 2), derecha - izquierda, grosor,
                    boxstyle=f"round,pad=0,rounding_size={radio}", mutation_aspect=uy / ux,
                    transform=eje.transData)
                for barra in barras:
                    barra.set_clip_path(contorno)
            # el caudal que resulta, en la punta de cada semibarra
            for q in (q_bajo, q_alto):
                if q != q0:
                    eje.annotate(thousands(q), xy=(q, i), xytext=((4 if q > q0 else -4) * k, 0),
                                 textcoords='offset points', va='center',
                                 ha='left' if q > q0 else 'right', fontsize=(tam - 0.2) * k,
                                 color=st.text, **m.font())
        # el caudal base: una línea con su valor
        if reporte:
            eje.plot([q0, q0], [-0.6, n - 0.1], color=st.text, linewidth=0.9 * k, zorder=4)
            m.tag(eje, t("sensitivity.base_tag", lang, value=_figure_text(q0)), (q0, n - 0.1),
                  st.text, size=5.8)
        else:
            eje.plot([q0, q0], [-0.6, arriba + 0.36 * m.scale * uy], color=st.text,
                     linewidth=0.9 * k, zorder=4, clip_on=False)
            xq = ex + ew * (q0 - bajo + aire) / (alto - bajo + 2 * aire)
            a_la_derecha = xq - x < 1.5
            lado = dict(ha='left' if a_la_derecha else 'right')
            xt = xq + (0.08 if a_la_derecha else -0.08)
            m.text(xt, ey + eh + 0.24, t("sensitivity.base_block", lang), 9.0,
                   m.legible(st.accent), weight='bold', serif=True, on=eje, **lado)
            m.text(xt, ey + eh + 0.07, f"{_figure_text(q0)} m³/min", 8.0, st.text, on=eje, **lado)
        if not reporte:
            return
        _side_panel(m, t("sensitivity.base_block", lang), [(_figure_text(q0), "m³/min")],
                    [t("sensitivity.each", lang, percent=pct)],
                    t("sensitivity.swing_block", lang),
                    [(str(clave), f"{cambio(q_bajo)} / {cambio(q_alto)} %", None)
                     for _, clave, q_bajo, q_alto in reversed(filas)])

    m = Frame(style, figsize, pintar,
              eyebrow="  ·  ".join([t("sensitivity.eyebrow", lang),
                                    _short_standard(config.standard_name)]),
              title=title, subtitle=t("sensitivity.subtitle", lang, percent=pct), lang=lang, cite=cita,
              side=1.62 if reporte else 0.0)
    return m.fig, m.ax


def _sensitivity_on_axes(ax, filas, q0: float, pct: int, title: str, cita: str,
                         style: VentPyStyle, lang: str) -> Tuple[Any, Any]:
    """The tornado on an axes of the caller: no frame."""
    fig = ax.figure
    baja, sube = style.primary, style.accent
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
    _cite(fig, cita, style, lang)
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
