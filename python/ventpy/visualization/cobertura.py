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
    _figure,
    _halo,
    _own,
    _reference,
    _style_axes,
    _styled,
    _suptitle,
    plt,
)
from ._i18n import CIRCLE, t

# El estado no depende solo del color: también lleva un símbolo junto al porcentaje
_SIMBOLO = {'ok': '', 'near': '! ', 'deficit': '▼ ', 'over': '▲ '}


def _estado(zona) -> str:
    if not zona.compliant:
        return 'deficit'
    if zona.near_deficit_warning:
        return 'near'
    if zona.overventilated:
        return 'over'
    return 'ok'


def _nombres(ax, style: VentPyStyle, nombres: Sequence[str]) -> None:
    """Category names upright while they fit; tilted when there are many or they are long."""
    largo = max((len(n) for n in nombres), default=0)
    if len(nombres) * (largo + 2) <= 70:
        ax.set_xticklabels(nombres)
    else:
        ax.set_xticklabels(nombres, rotation=30, ha='right', rotation_mode='anchor')
    for etiqueta in ax.get_xticklabels():
        etiqueta.set_color(style.text_color)


@_styled
def plot_coverage(
    result: Any,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (10, 6),
    ax: Optional[Any] = None,
    *,
    lang: str = "en",
) -> Tuple[Any, Any]:
    """Required (grey) and measured (colored by status) airflow per zone, with the coverage %.

    A symbol next to the percentage repeats the status: ▼ deficit, ! near deficit,
    ▲ overventilated.
    """
    if title is None:
        title = t("coverage.title", lang)
    zonas = list(result.zones)
    xs = list(range(len(zonas)))
    fig, ax = _axes(ax, figsize, style)
    ax.bar([x - 0.2 for x in xs], [z.q_required_m3min for z in zonas], width=0.4,
           color=style.muted_color, edgecolor=style.bar_edgecolor,
           linewidth=style.bar_linewidth, label=t("required", lang))
    estados = [_estado(z) for z in zonas]
    medido = ax.bar([x + 0.2 for x in xs], [z.q_measured_m3min for z in zonas], width=0.4,
                    color=[style.status_colors[e] for e in estados],
                    edgecolor=style.bar_edgecolor, linewidth=style.bar_linewidth,
                    label=t("coverage.measured", lang))
    for barra, z, e in zip(medido, zonas, estados):
        ax.annotate(f"{_SIMBOLO[e]}{100 * z.coverage_ratio:.0f} %",
                    xy=(barra.get_x() + barra.get_width() / 2, barra.get_height()),
                    xytext=(0, 3), textcoords='offset points', ha='center',
                    fontsize=style.tick_fontsize, fontweight='bold',
                    color=style.text_color)
    ax.set_xticks(xs)
    _style_axes(ax, style, title, '', t("axis.airflow", lang))
    _nombres(ax, style, [z.zone_name for z in zonas])
    # aire arriba: ahí va la leyenda, sin tapar la barra más alta
    tope = max([z.q_required_m3min for z in zonas] + [z.q_measured_m3min for z in zonas],
               default=1.0)
    ax.set_ylim(0, 1.34 * tope)
    from matplotlib.patches import Patch
    manejadores = [Patch(color=style.muted_color, label=t("required", lang))] + [
        Patch(color=style.status_colors[e],
              label=t("coverage.measured_status", lang, status=t(f"coverage.{e}", lang)))
        for e in dict.fromkeys(estados)]
    ax.legend(handles=manejadores, fontsize=style.legend_fontsize, loc='upper left', ncols=2,
              handlelength=1.2)
    if zonas:
        _cite(fig, zonas[0].regulation_ref, style)
    return fig, ax


@_styled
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
    """Velocity measured at each station against the band the standard allows.

    Each point carries its value; a station outside the band is also ringed.
    """
    if title is None:
        title = t("stations.title", lang)
    v_min, v_max = CoverageCalculator.velocity_limits(params or CoverageParams(), config)
    puntos = [(f"{z.zone_name}/{s.station_id}", s) for z in result.zones for s in z.stations]
    fig, ax = _axes(ax, figsize, style)
    if math.isinf(v_max):
        _reference(ax, style, v_min, t("stations.minimum", lang, v_min=v_min),
                   color=style.status_colors['ok'])
    else:
        from matplotlib.patches import Rectangle
        rango = t("stations.range", lang, v_min=v_min, v_max=v_max)
        ax.add_patch(Rectangle((0, v_min), 1, v_max - v_min,
                               transform=ax.get_yaxis_transform(),
                               color=style.status_colors['ok'], alpha=0.10, linewidth=0,
                               label=rango))
        for limite in (v_min, v_max):
            ax.axhline(limite, color=style.status_colors['ok'], linewidth=1,
                       linestyle=(0, (5, 3)))
        _halo(ax.annotate(rango, xy=(0.5, v_max), xycoords=ax.get_yaxis_transform(),
                          xytext=(0, -5), textcoords='offset points', ha='center', va='top',
                          fontsize=style.tick_fontsize, color=style.status_colors['ok']),
              style)
    velocidades = [s.velocity_mpm for _, s in puntos]
    ax.scatter(range(len(puntos)), velocidades, s=70, zorder=3,
               color=[style.status_colors['ok' if s.velocity_ok else 'deficit']
                      for _, s in puntos], edgecolors=style.axes_facecolor, linewidths=1.5)
    fuera = [i for i, (_, s) in enumerate(puntos) if not s.velocity_ok]
    ax.scatter(fuera, [velocidades[i] for i in fuera], s=230, zorder=2.9, facecolors='none',
               edgecolors=style.status_colors['deficit'], linewidths=1.5)
    # el valor junto a cada punto (con muchas estaciones, solo las que no cumplen)
    for i, (_, s) in enumerate(puntos):
        if len(puntos) <= 12 or not s.velocity_ok:
            _halo(ax.annotate(f"{s.velocity_mpm:.0f}", xy=(i, s.velocity_mpm), xytext=(0, 10),
                              textcoords='offset points', ha='center', va='bottom',
                              fontsize=style.tick_fontsize, color=style.text_color,
                              fontweight='normal' if s.velocity_ok else 'bold'), style)
    ax.set_xticks(range(len(puntos)))
    _style_axes(ax, style, title, '', t("axis.velocity_mpm", lang))
    _nombres(ax, style, [n for n, _ in puntos])
    techo = max(velocidades + [v_min] + ([] if math.isinf(v_max) else [v_max]))
    ax.set_ylim(0, 1.12 * techo)
    ax.set_xlim(-0.6, max(len(puntos) - 0.4, 0.6))
    if not _own(ax):
        ax.legend(fontsize=style.legend_fontsize)
    _cite(fig, config.standard_name, style)
    return fig, ax


@_styled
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
    A year below 100 % is marked in the deficit colour, with a ▼ next to its value.
    """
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
    fig, (ax_q, ax_pct) = _figure(style, figsize, 2, 1, sharex=True, height_ratios=(1.7, 1))
    _suptitle(fig, style, title)
    ax_q.bar([x - 0.2 for x in xs], required_m3min, width=0.4, color=style.muted_color,
             edgecolor=style.bar_edgecolor, linewidth=style.bar_linewidth,
             label=t("required", lang))
    ax_q.bar([x + 0.2 for x in xs], supplied_m3min, width=0.4, color=style.colors['personnel'],
             edgecolor=style.bar_edgecolor, linewidth=style.bar_linewidth,
             label=t("balance.supplied", lang))
    _style_axes(ax_q, style, '', '', t("axis.airflow", lang))
    ax_q.set_ylim(0, 1.3 * max(list(required_m3min) + list(supplied_m3min)))

    if target_range is not None:
        ax_pct.axhspan(*target_range, color=style.status_colors['ok'], alpha=0.14, linewidth=0,
                       label=t("balance.target", lang, low=target_range[0],
                               high=target_range[1]))
    ax_pct.axhline(100, color=style.muted_text_color, linewidth=1, linestyle=(0, (5, 3)))
    ax_pct.plot(xs, cobertura, marker=CIRCLE, linestyle='-', color=style.colors['total'],
                linewidth=2, markersize=7, label=t("balance.coverage", lang))
    bajo = [i for i, c in enumerate(cobertura) if c < 100]
    ax_pct.plot([xs[i] for i in bajo], [cobertura[i] for i in bajo], marker=CIRCLE,
                linestyle='none', color=style.status_colors['deficit'], markersize=7)
    for x, c in zip(xs, cobertura):
        _halo(ax_pct.annotate(f"{'▼ ' if c < 100 else ''}{c:.0f} %", xy=(x, c),
                              xytext=(0, 7), textcoords='offset points', ha='center',
                              fontsize=style.tick_fontsize, color=style.text_color,
                              fontweight='bold' if c < 100 else 'normal'), style)
    _style_axes(ax_pct, style, '', t("balance.year_axis", lang),
                t("balance.coverage_axis", lang))
    extremos = cobertura + [100] + (list(target_range) if target_range else [])
    margen = max(5.0, 0.15 * (max(extremos) - min(extremos)))
    ax_pct.set_ylim(min(extremos) - margen, max(extremos) + 2.4 * margen)
    ax_pct.set_xticks(xs)
    ax_pct.set_xticklabels([str(y) for y in years])
    # Una sola leyenda arriba: abajo taparía la línea
    manejadores = ax_q.get_legend_handles_labels()[0] + ax_pct.get_legend_handles_labels()[0]
    ax_q.legend(handles=manejadores, fontsize=style.legend_fontsize, ncols=len(manejadores),
                loc='upper left', handlelength=1.4, columnspacing=1.4)
    return fig, (ax_q, ax_pct)


__all__ = [
    'plot_coverage',
    'plot_station_velocities',
    'plot_balance_by_year',
]
