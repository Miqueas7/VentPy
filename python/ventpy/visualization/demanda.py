"""
VentPy Visualization Module.

Provides plotting and reporting capabilities for mine ventilation calculations.

Features:
- Bar charts comparing Q_Per, Q_Eq, Q_Exp, Q_Dust, Q_Thermal, Q_Ma, Q_Te
- Pie charts showing distribution of ventilation demand
- Altitude correction curves
- Summary dashboards
- Report generation (HTML/PDF-ready)

Requires: matplotlib, numpy (optional: plotly for interactive charts)

Each result carries its own regulatory citation; charts print it from the result.

Copyright 2026 VentPy Project
"""

from __future__ import annotations

import io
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
    standard_label,
    _axes,
    _cite,
    _style_axes,
    mpatches,
    np,
    plt,
)
from ._i18n import t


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
    _check_matplotlib()
    
    data = extract_flow_data(result)
    labels_map = get_flow_labels(lang=lang)
    if title is None:
        title = t("comparison.title", lang)
    
    # Select which components to show
    components = ['personnel', 'diesel', 'blasting', 'dust', 'thermal']
    components += [c for c in ('timber', 'temperature', 'velocity') if data.get(c, 0.0) > 0]
    if show_leakage:
        components.append('leakage')
    if show_total:
        components.append('total')
    
    # Filter non-zero values
    values = [data.get(c, 0.0) for c in components]
    labels = [labels_map.get(c, c) for c in components]
    colors = [style.colors.get(c, '#888888') for c in components]
    
    # Create figure if needed
    if ax is None:
        fig, ax = plt.subplots(figsize=figsize, facecolor=style.figure_facecolor)
    else:
        fig = ax.get_figure()
    
    ax.set_facecolor(style.axes_facecolor)
    
    # Create bars
    x_pos = range(len(components))
    bars = ax.bar(
        x_pos, values,
        width=style.bar_width,
        color=colors,
        edgecolor=style.bar_edgecolor,
        linewidth=style.bar_linewidth,
    )
    
    # Add value labels on bars
    for bar, val in zip(bars, values):
        if val > 0:
            height = bar.get_height()
            ax.annotate(
                f'{val:.1f}',
                xy=(bar.get_x() + bar.get_width() / 2, height),
                xytext=(0, 3),
                textcoords="offset points",
                ha='center', va='bottom',
                fontsize=style.tick_fontsize,
                color=style.text_color,
            )
    
    # Formatting
    ax.set_xticks(x_pos)
    ax.set_xticklabels(labels, rotation=30, ha='right', fontsize=style.tick_fontsize)
    ax.set_ylabel(t("axis.airflow_unit", lang, unit=unit), fontsize=style.label_fontsize)
    ax.set_title(title, fontsize=style.title_fontsize, fontweight='bold')
    ax.yaxis.grid(True, linestyle='--', alpha=0.7, color=style.grid_color)
    ax.set_axisbelow(True)
    
    # desde 0, con aire arriba para la etiqueta de la barra más alta
    ax.set_ylim(0, max(max(values), 1e-9) * 1.12)

    plt.tight_layout()
    return fig, ax


def plot_flow_breakdown(
    result,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (8, 8),
    ax: Optional[Any] = None,
    *,
    lang: str = "en",
) -> Tuple[Any, Any]:
    """
    Create a pie chart showing the distribution of ventilation demand.
    
    Args:
        result: VentilationDemandResult or dict
        title: Chart title (default: the standard title in ``lang``)
        style: VentPyStyle configuration
        figsize: Figure size
        ax: Existing axes (optional)
        lang: Language of the chart texts: English (default) or Spanish, as a two-letter ISO code
        
    Returns:
        Tuple of (figure, axes)
    """
    _check_matplotlib()
    
    data = extract_flow_data(result)
    labels_map = get_flow_labels(lang=lang)
    if title is None:
        title = t("breakdown.title", lang)
    
    # Only include main demand components (not leakage/total)
    components = ['personnel', 'diesel', 'blasting', 'dust', 'thermal']
    components += [c for c in ('timber', 'temperature') if data.get(c, 0.0) > 0]
    values = [data.get(c, 0.0) for c in components]
    
    # Filter out zero values
    non_zero = [(c, v) for c, v in zip(components, values) if v > 0]
    if not non_zero:
        warnings.warn("No positive flow values to display")
        fig, ax = plt.subplots(figsize=figsize)
        ax.text(0.5, 0.5, t("no_data", lang), ha='center', va='center', fontsize=14)
        return fig, ax
    
    components, values = zip(*non_zero)
    labels = [labels_map.get(c, c) for c in components]
    colors = [style.colors.get(c, '#888888') for c in components]
    
    # Create figure if needed
    if ax is None:
        fig, ax = plt.subplots(figsize=figsize, facecolor=style.figure_facecolor)
    else:
        fig = ax.get_figure()
    
    # Create pie chart
    wedges, texts, autotexts = ax.pie(
        values,
        labels=labels,
        colors=colors,
        autopct='%1.1f%%',
        startangle=90,
        explode=[0.02] * len(values),
        shadow=False,
        wedgeprops={'edgecolor': style.bar_edgecolor, 'linewidth': 1},
    )
    
    # Style the percentage labels
    for autotext in autotexts:
        autotext.set_fontsize(style.tick_fontsize)
        autotext.set_fontweight('bold')
    
    ax.set_title(title, fontsize=style.title_fontsize, fontweight='bold')
    
    plt.tight_layout()
    return fig, ax


# =============================================================================
# Altitude Correction Charts
# =============================================================================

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
    _check_matplotlib()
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

    # Create figure with subplots
    fig, axes = plt.subplots(2, 2, figsize=figsize, facecolor=style.figure_facecolor,
                             layout='constrained')
    fig.suptitle(title, fontsize=style.title_fontsize + 2, fontweight='bold')
    
    # Define altitude zones for background
    zone_limits = [0, 2000, 3000, 4000, 4500, altitude_range[1]]
    
    def add_altitude_zones(ax, y_range):
        """Add colored altitude zone backgrounds."""
        for i, (start, end) in enumerate(zip(zone_limits[:-1], zone_limits[1:])):
            if end <= altitude_range[0] or start >= altitude_range[1]:
                continue
            start = max(start, altitude_range[0])
            end = min(end, altitude_range[1])
            ax.axvspan(start, end, alpha=0.15, color=style.altitude_colors[i])
    
    # Plot 1: Pressure and Density Ratios
    ax1 = axes[0, 0]
    add_altitude_zones(ax1, (0.4, 1.0))
    ax1.plot(altitudes, pressure_ratio, 'b-', linewidth=2, label=t("altitude.pressure", lang))
    ax1.plot(altitudes, density_ratio, 'g--', linewidth=2, label=t("altitude.density", lang))
    ax1.set_xlabel(t("axis.altitude", lang), fontsize=style.label_fontsize)
    ax1.set_ylabel(t("altitude.ratio", lang), fontsize=style.label_fontsize)
    ax1.set_title(t("altitude.relative_title", lang), fontsize=style.label_fontsize)
    ax1.legend(fontsize=style.legend_fontsize)
    ax1.grid(True, linestyle='--', alpha=0.5)
    ax1.set_xlim(altitude_range)

    # Plot 2: Volume Correction Factor
    ax2 = axes[0, 1]
    add_altitude_zones(ax2, (1.0, 2.0))
    ax2.plot(altitudes, volume_factor, 'r-', linewidth=2)
    ax2.fill_between(altitudes, 1.0, volume_factor, alpha=0.3, color='red')
    ax2.set_xlabel(t("axis.altitude", lang), fontsize=style.label_fontsize)
    ax2.set_ylabel(t("altitude.factor", lang), fontsize=style.label_fontsize)
    ax2.set_title(t("altitude.volume_title", lang), fontsize=style.label_fontsize)
    ax2.grid(True, linestyle='--', alpha=0.5)
    ax2.set_xlim(altitude_range)
    ax2.axhline(y=1.0, color='k', linestyle=':', alpha=0.5)
    if altitude_range[0] <= 4000 <= altitude_range[1]:
        f4000 = calculate_volume_correction_factor(4000.0)
        ax2.annotate(t("altitude.at_4000", lang, factor=f4000), xy=(4000, f4000),
                     xytext=(altitude_range[0] + 0.3 * (4000 - altitude_range[0]),
                             1.0 + 0.8 * (f4000 - 1.0)),
                     fontsize=10, arrowprops=dict(arrowstyle='->', color='black'))

    # Plot 3: Diesel De-rating
    ax3 = axes[1, 0]
    add_altitude_zones(ax3, (0.5, 1.0))
    ax3.plot(altitudes, derate_turbo * 100, color='purple', linewidth=2,
             label=t("altitude.turbo", lang))
    ax3.plot(altitudes, derate_natural * 100, color='purple', linestyle='--', linewidth=2,
             label=t("altitude.natural", lang))
    ax3.set_xlabel(t("axis.altitude", lang), fontsize=style.label_fontsize)
    ax3.set_ylabel(t("altitude.power", lang), fontsize=style.label_fontsize)
    ax3.set_title(t("altitude.derate_title", lang), fontsize=style.label_fontsize)
    ax3.legend(fontsize=style.legend_fontsize)
    ax3.grid(True, linestyle='--', alpha=0.5)
    ax3.set_xlim(altitude_range)
    ax3.axhline(y=100, color='k', linestyle=':', alpha=0.5)

    # Plot 4: O2 partial pressure
    ax4 = axes[1, 1]
    add_altitude_zones(ax4, (10, 22))
    ax4.plot(altitudes, o2_kpa, 'teal', linewidth=2)
    ax4.set_xlabel(t("axis.altitude", lang), fontsize=style.label_fontsize)
    ax4.set_ylabel(t("altitude.o2", lang), fontsize=style.label_fontsize)
    ax4.set_title(t("altitude.o2_title", lang), fontsize=style.label_fontsize)
    ax4.grid(True, linestyle='--', alpha=0.5)
    ax4.set_xlim(altitude_range)

    return fig, axes


# =============================================================================
# Dashboard / Summary View
# =============================================================================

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
    - Pie chart of distribution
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
    _check_matplotlib()
    if title is None:
        title = t("dashboard.title", lang)
    
    data = extract_flow_data(result)
    
    # Create figure with grid layout
    fig = plt.figure(figsize=figsize, facecolor=style.figure_facecolor)
    fig.suptitle(title, fontsize=style.title_fontsize + 4, fontweight='bold', y=0.98)
    
    # Create grid: 2 rows, 3 columns
    # Row 1: Bar chart (2 cols), Metrics (1 col)
    # Row 2: Pie chart (1 col), Info panel (2 cols)
    
    ax_bar = fig.add_subplot(2, 3, (1, 2))
    ax_metrics = fig.add_subplot(2, 3, 3)
    ax_pie = fig.add_subplot(2, 3, 4)
    ax_info = fig.add_subplot(2, 3, (5, 6))
    
    # 1. Bar chart
    plot_flow_comparison(result, title="", style=style, ax=ax_bar, lang=lang)
    ax_bar.set_title(t("dashboard.bar_title", lang), fontsize=style.label_fontsize, fontweight='bold')
    
    # 2. Pie chart
    plot_flow_breakdown(result, title="", style=style, ax=ax_pie, lang=lang)
    ax_pie.set_title(t("dashboard.pie_title", lang), fontsize=style.label_fontsize, fontweight='bold')
    
    # 3. Key Metrics Panel
    ax_metrics.set_facecolor(style.axes_facecolor)
    ax_metrics.axis('off')
    
    metrics_text = [
        (t("dashboard.total", lang), f"{data['total']:.1f} m³/min"),
        ("", f"{data['total'] * 35.3147:.0f} CFM"),
        ("", ""),
        (t("flow.governing", lang), f"{data['governing']:.1f} m³/min"),
        (t("leakage", lang), f"{data['leakage']:.1f} m³/min"),
    ]
    
    # Add governing factor if available
    if hasattr(result, 'governing_factor'):
        gf = getattr(result, 'governing_factor', 'N/A')
        metrics_text.append((t("dashboard.factor", lang), str(gf)))
    
    y_pos = 0.95
    for i, (label, value) in enumerate(metrics_text):
        if label:
            ax_metrics.text(0.1, y_pos, label + ":", fontsize=11, fontweight='bold',
                          transform=ax_metrics.transAxes, va='top')
        if value:
            ax_metrics.text(0.9, y_pos, value, fontsize=11,
                          transform=ax_metrics.transAxes, va='top', ha='right',
                          color=style.colors['total'] if i == 0 else style.text_color)
        y_pos -= 0.12
    
    ax_metrics.set_title(t("dashboard.metrics_title", lang), fontsize=style.label_fontsize, 
                        fontweight='bold', pad=10)
    
    # 4. Info Panel (warnings, notes)
    ax_info.set_facecolor('#FFF9C4')  # Light yellow for attention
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
    ax_info.text(0.02, 0.95, info_text, fontsize=10, transform=ax_info.transAxes,
                va='top', family='monospace',
                bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))
    ax_info.set_title(t("dashboard.info_title", lang), fontsize=style.label_fontsize,
                     fontweight='bold', pad=10)
    
    plt.tight_layout()
    plt.subplots_adjust(top=0.93)
    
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
        "    body { font-family: Arial, sans-serif; margin: 40px; background: #f5f5f5; }",
        "    .container { max-width: 1000px; margin: auto; background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }",
        "    h1 { color: #1B4332; border-bottom: 3px solid #2D6A4F; padding-bottom: 10px; }",
        "    h2 { color: #2D6A4F; margin-top: 30px; }",
        "    table { width: 100%; border-collapse: collapse; margin: 20px 0; }",
        "    th, td { padding: 12px; text-align: left; border-bottom: 1px solid #ddd; }",
        "    th { background-color: #2D6A4F; color: white; }",
        "    tr:hover { background-color: #f5f5f5; }",
        "    .highlight { font-size: 1.5em; color: #1B4332; font-weight: bold; }",
        "    .warning { background: #FFF3CD; border-left: 4px solid #FFC107; padding: 10px; margin: 10px 0; }",
        "    .metric-box { display: inline-block; background: #E8F5E9; padding: 15px 25px; margin: 10px; border-radius: 8px; text-align: center; }",
        "    .metric-value { font-size: 2em; color: #1B4332; font-weight: bold; }",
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
        f"    <tr style='font-weight: bold; background: #E8F5E9;'><td>{labels['governing']}</td><td>{data['governing']:.2f}</td><td>{data['governing'] * 35.3147:.0f}</td><td>100%</td></tr>",
        f"    <tr><td>{t('leakage', lang)}</td><td>{data['leakage']:.2f}</td><td>{data['leakage'] * 35.3147:.0f}</td><td>-</td></tr>",
        f"    <tr style='font-weight: bold; background: #1B4332; color: white;'><td>{t('report.total_row', lang)}</td><td>{data['total']:.2f}</td><td>{data['total'] * 35.3147:.0f}</td><td>-</td></tr>",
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
    """Airflow per person (m³/min) against altitude, one stepped line per standard."""
    _check_matplotlib()
    _check_numpy()
    if title is None:
        title = t("personnel.title", lang)
    fig, ax = _axes(ax, figsize, style)
    altitudes = np.linspace(altitude_range[0], altitude_range[1], num_points)
    citas = []
    for s in standards:
        cfg = RegulatoryConfig.for_standard(s)
        y = [calculate_personnel_flow(1, float(a), cfg).flow_per_person_base for a in altitudes]
        ax.plot(altitudes, y, drawstyle='steps-post', linewidth=2,
                color=style.standard_colors.get(s), label=standard_label(s, lang=lang))
        citas.append(cfg.standard_name)
    _style_axes(ax, style, title, t("axis.altitude", lang), t("personnel.axis", lang))
    ax.set_ylim(bottom=0)
    ax.legend(fontsize=style.legend_fontsize)
    _cite(fig, " · ".join(citas), style)
    return fig, ax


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
    _check_matplotlib()
    _check_numpy()
    if title is None:
        title = t("diesel.title", lang)
    fig, ax = _axes(ax, figsize, style)
    potencias = np.linspace(hp_range[0], hp_range[1], num_points)
    citas = []
    derrateo = None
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
            ax.plot(potencias, potencias * d.hp_factor_corrected, linewidth=2, linestyle='--',
                    color=style.standard_colors.get(s),
                    label=t("diesel.at_altitude", lang, label=standard_label(s, lang=lang),
                            altitude=altitude_masl))
            derrateo = d.altitude_derate_factor
        citas.append(f"{standard_label(s, lang=lang)}: {ref}")
    _style_axes(ax, style, title, t("diesel.power_axis", lang), t("axis.airflow", lang))
    ax.set_ylim(bottom=0)
    if derrateo is None:
        ax.legend(fontsize=style.legend_fontsize)
    else:
        citas.append(t("diesel.altitude_cite", lang, altitude=altitude_masl))
        factor = f"{derrateo:.2f}".replace(".", t("decimal_sep", lang))
        ax.legend(fontsize=style.legend_fontsize, ncol=2, title_fontsize=style.legend_fontsize,
                  title=t("diesel.derate", lang, altitude=altitude_masl, factor=factor))
    _cite(fig, " · ".join(citas), style)
    return fig, ax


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
    _check_matplotlib()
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
    for y, (_, clave, q_bajo, q_alto) in enumerate(filas):
        ax.barh(y, q_bajo - q0, left=q0, color='#2E86AB', edgecolor=style.bar_edgecolor,
                label=f'−{pct} %' if y == 0 else None)
        ax.barh(y, q_alto - q0, left=q0, color='#C73E1D', edgecolor=style.bar_edgecolor,
                label=f'+{pct} %' if y == 0 else None)
    ax.axvline(q0, color=style.text_color, linewidth=1)
    ax.set_yticks(range(len(filas)))
    ax.set_yticklabels([f[1] for f in filas])
    _style_axes(ax, style, title, t("sensitivity.axis", lang), '')
    ax.legend(fontsize=style.legend_fontsize)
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
