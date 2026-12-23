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
    _own,
    _readjust,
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
    leakage and the total go below a rule.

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
    labels_map = get_flow_labels(lang=lang)
    if title is None:
        title = t("comparison.title", lang)

    # Select which components to show
    components = ['personnel', 'diesel', 'blasting', 'dust', 'thermal']
    components += [c for c in ('timber', 'temperature', 'velocity') if data.get(c, 0.0) > 0]
    criterios = len(components)
    if show_leakage:
        components.append('leakage')
    if show_total:
        components.append('total')

    values = [data.get(c, 0.0) for c in components]
    labels = [labels_map.get(c, c) for c in components]
    gobiernan = _governing_terms(data)
    colors = [style.colors.get(c, style.muted_color) if c in ('leakage', 'total')
              else style.colors['governing'] if c in gobiernan else style.muted_color
              for c in components]

    letra = style.tick_fontsize - (0 if ax is None else 1)   # en un panel, filas más juntas
    fig, ax = _axes(ax, figsize, style)
    ax.set_facecolor(style.axes_facecolor)

    # Create bars
    y_pos = range(len(components))
    bars = ax.barh(y_pos, values, height=style.bar_width, color=colors,
                   edgecolor=style.bar_edgecolor, linewidth=style.bar_linewidth)

    # Value at the tip of each bar; a term that does not apply shows a dash
    for bar, val, c in zip(bars, values, components):
        destacado = c in gobiernan or c == 'total'
        ax.annotate(
            f'{val:.1f}' if val > 0 else '–',
            xy=(val, bar.get_y() + bar.get_height() / 2),
            xytext=(4, 0), textcoords="offset points", ha='left', va='center',
            fontsize=letra, fontweight='bold' if destacado else 'normal',
            color=style.text_color if val > 0 else style.muted_text_color,
        )

    techo = max(max(values), 1e-9)
    _style_axes(ax, style, title, t("axis.airflow_unit", lang, unit=unit), '', grid="v")
    ax.set_yticks(list(y_pos))
    ax.set_yticklabels(labels, fontsize=letra)
    for etiqueta, c in zip(ax.get_yticklabels(), components):
        etiqueta.set_color(style.text_color)
        if c in gobiernan or c == 'total':
            etiqueta.set_fontweight('bold')
    # desde 0, con aire a la derecha para el valor de la barra más larga
    ax.set_xlim(0, techo * 1.14)
    ax.set_ylim(len(components) - 0.45, -1.35 if gobiernan else -0.55)

    if gobiernan:
        # el caudal que gobierna: una línea sobre los términos, con su suma
        q_gob = data['governing']
        ax.plot([q_gob, q_gob], [-0.9, criterios - 0.5], color=style.colors['governing'],
                linewidth=1.2, linestyle=(0, (5, 3)), zorder=1.5)
        suma = " + ".join(_symbol(labels_map[c]) for c in gobiernan)
        nota = f"{labels_map['governing']}: {suma} = {q_gob:.1f}"
        if _own(ax):   # junto a la línea
            ax.annotate(nota, xy=(q_gob, -0.9), xytext=(-5, 0), textcoords='offset points',
                        ha='right', va='center', fontsize=style.tick_fontsize - 0.5,
                        color=style.text_color)
        else:          # en un panel angosto: desde el borde izquierdo, sin salirse del eje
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
    Create a comprehensive dashboard with multiple charts.

    Includes:
    - Bar chart of flow components
    - Ring chart of distribution
    - Key metrics summary
    - Warnings display

    Args:
        result: VentilationDemandResult
        title: Dashboard title (default: the standard title in ``lang``)
        style: VentPyStyle configuration
        figsize: Figure size
        lang: Language of the chart texts: English (default) or Spanish, as a two-letter ISO code

    Returns:
        Tuple of (figure, list of axes)
    """
    if title is None:
        title = t("dashboard.title", lang)

    data = extract_flow_data(result)

    # Row 1: bar chart (wide) and key metrics. Row 2: ring chart and information panel.
    fig = plt.figure(figsize=figsize, facecolor=style.figure_facecolor, layout='constrained')
    fig.get_layout_engine().set(w_pad=0.1, h_pad=0.1)
    _suptitle(fig, style, title, extra=3)
    rejilla = fig.add_gridspec(2, 2, width_ratios=(1.6, 1), height_ratios=(1.5, 1))
    ax_bar = fig.add_subplot(rejilla[0, 0])
    ax_metrics = fig.add_subplot(rejilla[0, 1])
    ax_pie = fig.add_subplot(rejilla[1, 1])
    ax_info = fig.add_subplot(rejilla[1, 0])
    subtitulo = style.label_fontsize + 1

    # 1. Bar chart
    plot_flow_comparison(result, title="", style=style, ax=ax_bar, lang=lang)
    _title(ax_bar, style, t("dashboard.bar_title", lang), subtitulo)

    # 2. Ring chart
    plot_flow_breakdown(result, title="", style=style, ax=ax_pie, lang=lang, compact=True)
    _title(ax_pie, style, t("dashboard.pie_title", lang), subtitulo)

    # 3. Key Metrics Panel: each line hangs from the previous one, in points,
    #    so they keep apart whatever the size of the figure
    ax_metrics.axis('off')
    _title(ax_metrics, style, t("dashboard.metrics_title", lang), subtitulo)
    cursor = [0.0]

    def linea(texto, size, salto=None, **formato):
        ax_metrics.annotate(texto, xy=(0, 1), xycoords='axes fraction',
                            xytext=(0, -cursor[0]), textcoords='offset points',
                            ha='left', va='top', fontsize=size, **formato)
        cursor[0] += (salto if salto is not None else size * 1.6)

    tenue = dict(color=style.muted_text_color)
    linea(t("dashboard.total", lang) + ":", style.tick_fontsize, **tenue)
    linea(f"{data['total']:.1f} m³/min", style.title_fontsize + 4, fontweight='bold',
          color=style.colors['total'])
    linea(f"{data['total'] * 35.3147:.0f} CFM", style.tick_fontsize, salto=22, **tenue)
    linea(f"{t('flow.governing', lang)}: {data['governing']:.1f} m³/min", style.tick_fontsize,
          color=style.text_color)
    linea(f"{t('leakage', lang)}: {data['leakage']:.1f} m³/min", style.tick_fontsize,
          color=style.text_color)
    # Add governing factor if available
    if hasattr(result, 'governing_factor'):
        gf = getattr(result, 'governing_factor', 'N/A')
        gf = TEXTS[lang].get(f"factor.{gf}", gf)
        linea(textwrap.fill(f"{t('dashboard.factor', lang)}: {gf}", 30), style.tick_fontsize,
              color=style.text_color)

    # 4. Info Panel (warnings, notes)
    ax_info.axis('off')

    info_lines = []

    # Get warnings if available
    warnings_list = getattr(result, 'warnings', []) if hasattr(result, 'warnings') else []
    if warnings_list:
        info_lines.append(t("dashboard.warnings", lang))
        for w in warnings_list[:5]:  # Limit to 5
            info_lines.append(f"  ! {w}")
        info_lines.append("")

    # Get notes if available
    notes = getattr(result, 'notes', '') if hasattr(result, 'notes') else ''
    if notes:
        info_lines.append(t("dashboard.notes", lang, notes=notes))

    # Regulatory reference
    norma = _standard_name(result)
    if norma:
        info_lines.append("")
        info_lines.append(t("dashboard.standard", lang, name=norma))

    info_text = '\n'.join(info_lines) if info_lines else t("dashboard.no_warnings", lang)
    aviso = ax_info.text(0.0, 0.97, info_text, fontsize=style.tick_fontsize,
                         transform=ax_info.transAxes, va='top', linespacing=1.4,
                         color=style.text_color, wrap=True)
    # el ajuste de línea automático llega al borde de la figura: se limita al panel
    aviso._get_wrap_line_width = lambda: ax_info.get_window_extent().width
    _title(ax_info, style, t("dashboard.info_title", lang), subtitulo)
    _readjust(fig)   # con todos los paneles en su sitio

    return fig, [ax_bar, ax_metrics, ax_pie, ax_info]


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
