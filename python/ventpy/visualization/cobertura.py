"""Coverage charts (required versus measured), station velocities and balance by year."""

from __future__ import annotations

import math
from typing import Any, Optional, Sequence, Tuple

from .._ventpy_core import CoverageCalculator, CoverageParams
from ._base import (
    DEFAULT_STYLE,
    VentPyStyle,
    _axes,
    _check_matplotlib,
    _cite,
    _style_axes,
    plt,
)
from ._i18n import CIRCLE, t


def _estado(zona) -> str:
    if not zona.compliant:
        return 'deficit'
    if zona.near_deficit_warning:
        return 'near'
    if zona.overventilated:
        return 'over'
    return 'ok'


def plot_coverage(
    result: Any,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (10, 6),
    ax: Optional[Any] = None,
    *,
    lang: str = "en",
) -> Tuple[Any, Any]:
    """Required (grey) and measured (colored by status) airflow per zone, with the coverage %."""
    _check_matplotlib()
    if title is None:
        title = t("coverage.title", lang)
    zonas = list(result.zones)
    xs = list(range(len(zonas)))
    fig, ax = _axes(ax, figsize, style)
    ax.bar([x - 0.2 for x in xs], [z.q_required_m3min for z in zonas], width=0.4,
           color='#BDBDBD', edgecolor=style.bar_edgecolor, label=t("required", lang))
    estados = [_estado(z) for z in zonas]
    medido = ax.bar([x + 0.2 for x in xs], [z.q_measured_m3min for z in zonas], width=0.4,
                    color=[style.status_colors[e] for e in estados],
                    edgecolor=style.bar_edgecolor, label=t("coverage.measured", lang))
    for barra, z in zip(medido, zonas):
        ax.annotate(f"{100 * z.coverage_ratio:.0f} %",
                    xy=(barra.get_x() + barra.get_width() / 2, barra.get_height()),
                    xytext=(0, 3), textcoords='offset points', ha='center',
                    fontsize=style.tick_fontsize)
    ax.set_xticks(xs)
    ax.set_xticklabels([z.zone_name for z in zonas], rotation=20, ha='right')
    _style_axes(ax, style, title, '', t("axis.airflow", lang))
    ax.set_ylim(bottom=0)
    from matplotlib.patches import Patch
    manejadores = [Patch(color='#BDBDBD', label=t("required", lang))] + [
        Patch(color=style.status_colors[e],
              label=t("coverage.measured_status", lang, status=t(f"coverage.{e}", lang)))
        for e in dict.fromkeys(estados)]
    ax.legend(handles=manejadores, fontsize=style.legend_fontsize)
    if zonas:
        _cite(fig, zonas[0].regulation_ref, style)
    return fig, ax


def plot_station_velocities(
    result: Any,
    config: Any,
    params: Optional[Any] = None,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (10, 6),
    ax: Optional[Any] = None,
    *,
    lang: str = "en",
) -> Tuple[Any, Any]:
    """Velocity measured at each station against the band the standard allows."""
    _check_matplotlib()
    if title is None:
        title = t("stations.title", lang)
    v_min, v_max = CoverageCalculator.velocity_limits(params or CoverageParams(), config)
    puntos = [(f"{z.zone_name}/{s.station_id}", s) for z in result.zones for s in z.stations]
    fig, ax = _axes(ax, figsize, style)
    if math.isinf(v_max):
        ax.axhline(v_min, color=style.status_colors['ok'], linestyle='--',
                   label=t("stations.minimum", lang, v_min=v_min))
    else:
        from matplotlib.patches import Rectangle
        ax.add_patch(Rectangle((0, v_min), 1, v_max - v_min,
                               transform=ax.get_yaxis_transform(),
                               color=style.status_colors['ok'], alpha=0.12,
                               label=t("stations.range", lang, v_min=v_min, v_max=v_max)))
    ax.scatter(range(len(puntos)), [s.velocity_mpm for _, s in puntos], s=60, zorder=3,
               color=[style.status_colors['ok' if s.velocity_ok else 'deficit']
                      for _, s in puntos], edgecolors='black')
    ax.set_xticks(range(len(puntos)))
    ax.set_xticklabels([n for n, _ in puntos], rotation=20, ha='right')
    _style_axes(ax, style, title, '', t("axis.velocity_mpm", lang))
    techo = max([s.velocity_mpm for _, s in puntos] + [v_min] +
                ([] if math.isinf(v_max) else [v_max]))
    ax.set_ylim(0, 1.1 * techo)
    ax.legend(fontsize=style.legend_fontsize)
    _cite(fig, config.standard_name, style)
    return fig, ax


def plot_balance_by_year(
    years: Sequence[Any],
    required_m3min: Sequence[float],
    supplied_m3min: Sequence[float],
    target_range: Optional[Tuple[float, float]] = None,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (12, 6),
    *,
    lang: str = "en",
) -> Tuple[Any, Tuple[Any, Any]]:
    """Required and supplied airflow per year (top) and the coverage in % (bottom).

    ``target_range`` is the coverage band aimed for in %, for example ``(100, 105)``.
    """
    _check_matplotlib()
    if title is None:
        title = t("balance.title", lang)
    if not len(years) == len(required_m3min) == len(supplied_m3min):
        raise ValueError("years, required_m3min and supplied_m3min must have the same length")
    if len(years) == 0:
        raise ValueError("at least one year is required")
    if any(q <= 0 for q in required_m3min):
        raise ValueError("every required airflow must be positive")
    cobertura = [100 * s / r for r, s in zip(required_m3min, supplied_m3min)]
    xs = list(range(len(years)))
    # Dos paneles con el mismo eje de años: la línea de % no se cruza con las barras
    fig, (ax_q, ax_pct) = plt.subplots(2, 1, figsize=figsize, sharex=True,
                                       layout='constrained', height_ratios=(2, 1),
                                       facecolor=style.figure_facecolor)
    fig.suptitle(title, fontsize=style.title_fontsize, fontweight='bold')
    ax_q.bar([x - 0.2 for x in xs], required_m3min, width=0.4, color='#BDBDBD',
             edgecolor=style.bar_edgecolor, label=t("required", lang))
    ax_q.bar([x + 0.2 for x in xs], supplied_m3min, width=0.4, color=style.colors['personnel'],
             edgecolor=style.bar_edgecolor, label=t("balance.supplied", lang))
    _style_axes(ax_q, style, '', '', t("axis.airflow", lang))
    ax_q.set_ylim(0, 1.5 * max(list(required_m3min) + list(supplied_m3min)))

    if target_range is not None:
        ax_pct.axhspan(*target_range, color=style.status_colors['ok'], alpha=0.15,
                       label=t("balance.target", lang, low=target_range[0],
                               high=target_range[1]))
    ax_pct.axhline(100, color=style.status_colors['deficit'], linestyle=':', linewidth=1)
    ax_pct.plot(xs, cobertura, marker=CIRCLE, linestyle='-', color=style.colors['total'],
                linewidth=2, label=t("balance.coverage", lang))
    for x, c in zip(xs, cobertura):
        ax_pct.annotate(f"{c:.0f} %", xy=(x, c), xytext=(0, 6), textcoords='offset points',
                        ha='center', fontsize=style.tick_fontsize)
    _style_axes(ax_pct, style, '', t("balance.year_axis", lang),
                t("balance.coverage_axis", lang))
    extremos = cobertura + [100] + (list(target_range) if target_range else [])
    margen = max(5.0, 0.15 * (max(extremos) - min(extremos)))
    ax_pct.set_ylim(min(extremos) - margen, max(extremos) + 2 * margen)
    ax_pct.set_xticks(xs)
    ax_pct.set_xticklabels([str(y) for y in years])
    # Una sola leyenda arriba: abajo taparía la línea
    manejadores = ax_q.get_legend_handles_labels()[0] + ax_pct.get_legend_handles_labels()[0]
    ax_q.legend(handles=manejadores, fontsize=style.legend_fontsize, ncols=2,
                loc='upper left')
    return fig, (ax_q, ax_pct)


__all__ = [
    'plot_coverage',
    'plot_station_velocities',
    'plot_balance_by_year',
]
