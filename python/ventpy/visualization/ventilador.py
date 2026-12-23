"""Fan charts (operating point, altitude) and duct selection chart."""

from __future__ import annotations

import textwrap
from typing import Any, List, Optional, Sequence, Tuple

from .._ventpy_core import FanCalculator, calculate_density_kg_m3
from ._base import (
    DEFAULT_STYLE,
    VentPyStyle,
    _axes,
    _check_matplotlib,
    _check_numpy,
    _cite,
    _halo,
    _log_scale,
    _name_lines,
    _no_data,
    _own,
    _reference,
    _style_axes,
    _styled,
    _suptitle,
    _title,
    np,
    plt,
)
from ._i18n import CIRCLE, t


def _caudales(curve, num_points: int) -> List[float]:
    """Catalog airflows plus a grid between their minimum and maximum (no extrapolation)."""
    qs = [p.q_m3min for p in curve.points]
    grilla = np.linspace(min(qs), max(qs), num_points)
    return sorted(set(float(q) for q in grilla) | set(qs))


def _curva(curve, density: float, qs: Sequence[float]) -> List[float]:
    return [FanCalculator.pressure_at(curve, q, density) for q in qs]


@_styled
def plot_fan_operating_point(
    curve: Any,
    result: Any,
    r_system_ns2m8: Optional[float] = None,
    num_points: int = 100,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (10, 6),
    ax: Optional[Any] = None,
    stall_margin: float = 0.10,
    *,
    lang: str = "en",
) -> Tuple[Any, Any]:
    """Fan curve (catalog and site density), system curve and operating point.

    Without ``r_system_ns2m8`` the resistance comes from the point itself: R = P / (Q/60)².
    ``stall_margin`` is the margin required above the peak airflow; it must be the same
    ``FanOperatingParams.stall_margin`` used in the calculation (10 % by default). The
    actual margin of the point (``result.stall_margin_actual``) is shown next to it.
    """
    _check_numpy()
    if title is None:
        title = t("fan.title", lang)
    qs = _caudales(curve, num_points)
    fig, ax = _axes(ax, figsize, style)
    ax.plot(qs, _curva(curve, curve.rated_density_kg_m3, qs), linestyle=(0, (4, 2)),
            linewidth=1.4, color=style.muted_text_color,
            label=t("fan.catalog", lang, density=curve.rated_density_kg_m3))
    ax.plot(qs, _curva(curve, result.air_density_kg_m3, qs), color=style.colors['total'],
            linewidth=3, label=t("fan.site_curve", lang, density=result.air_density_kg_m3))
    r = r_system_ns2m8
    if r is None and result.q_m3min > 0:
        r = result.pressure_pa / (result.q_m3min / 60) ** 2
    if r is not None:  # sin punto válido ni R dada no hay curva del sistema que dibujar
        q_sis = np.linspace(0, max(qs), num_points)
        ax.plot(q_sis, r * (q_sis / 60) ** 2, color=style.colors['personnel'], linewidth=1.8,
                label=t("fan.system", lang, r=r))
    curvas = list(ax.get_lines())
    propia = _own(ax)
    rojo = style.status_colors['deficit']
    ax.axvspan(0, result.q_peak_m3min, color=rojo, alpha=0.07, linewidth=0,
               label=t("fan.stall_zone", lang))
    if propia and result.q_peak_m3min > 0:
        _halo(ax.annotate(textwrap.fill(t("fan.stall_zone", lang), 16),
                          xy=(result.q_peak_m3min / 2, 1.0),
                          xycoords=ax.get_xaxis_transform(), xytext=(0, -5),
                          textcoords='offset points', ha='center', va='top',
                          fontsize=style.tick_fontsize - 1, color=rojo), style)
    if result.q_peak_m3min > 0:
        _reference(ax, style, result.q_peak_m3min * (1 + stall_margin),
                   t("fan.stall_limit", lang, percent=100 * stall_margin), vertical=True,
                   color=rojo, note=propia, xy=(result.q_peak_m3min * (1 + stall_margin), 0.0),
                   xytext=(5, 5), va='bottom')
    ax.plot([result.q_m3min], [result.pressure_pa], marker=CIRCLE, linestyle='none',
            markersize=12, color=style.status_colors['ok' if result.stall_ok else 'deficit'],
            markeredgecolor=style.axes_facecolor, markeredgewidth=2, zorder=4,
            label=t("fan.operating_point", lang))
    if not result.in_curve_range:
        title += t("fan.off_curve", lang)
    _style_axes(ax, style, title, t("axis.airflow", lang), t("axis.pressure", lang),
                grid="both")
    # la lectura del punto va bajo el título: junto al punto la cruzarían las curvas
    _title(ax, style, title, pad=24)
    ax.annotate(f"{result.q_m3min:.0f} m³/min · {result.pressure_pa:.0f} Pa · " +
                t("fan.stall_margin", lang, percent=100 * result.stall_margin_actual),
                xy=(0, 1), xycoords='axes fraction', xytext=(0, 8),
                textcoords='offset points', ha='left', va='bottom',
                fontsize=style.tick_fontsize, color=style.muted_text_color)
    ax.set_xlim(0, max(qs))
    ax.set_ylim(bottom=0)
    if propia:
        _name_lines(ax, style, lines=curvas)
    else:
        ax.legend(fontsize=style.legend_fontsize)
    _cite(fig, result.biblio_ref, style)
    return fig, ax


@_styled
def plot_fan_altitude(
    curve: Any,
    altitudes_masl: Sequence[float] = (0, 2000, 3000, 4000, 4500),
    temperature_c: float = 15.0,
    num_points: int = 100,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (10, 6),
    ax: Optional[Any] = None,
    *,
    lang: str = "en",
) -> Tuple[Any, Any]:
    """The same curve at the air density of each altitude (fan laws).

    Curves go from light (the lowest altitude) to dark (the highest).
    """
    _check_numpy()
    if title is None:
        title = t("fan_altitude.title", lang)
    qs = _caudales(curve, num_points)
    fig, ax = _axes(ax, figsize, style)
    colores = style.altitude_colors
    orden = sorted(range(len(altitudes_masl)), key=lambda i: altitudes_masl[i])
    for i, a in enumerate(altitudes_masl):
        rho = calculate_density_kg_m3(float(a), temperature_c)
        # el tono sigue el orden de las altitudes, repartido en toda la rampa
        paso = orden.index(i) * (len(colores) - 1) // max(len(altitudes_masl) - 1, 1)
        ax.plot(qs, _curva(curve, rho, qs), linewidth=2, color=colores[min(paso, len(colores) - 1)],
                label=t("fan_altitude.line", lang, altitude=a))
    _style_axes(ax, style, title, t("axis.airflow", lang), t("axis.pressure", lang),
                grid="both")
    ax.set_xlim(min(qs), max(qs))
    ax.set_ylim(bottom=0)
    aire = t("fan_altitude.air", lang, temperature=temperature_c)
    if _own(ax):
        _name_lines(ax, style)
        # sin entradas: la leyenda queda como una nota con la condición del aire
        leyenda = ax.legend(handles=[], title=aire, loc='lower left', frameon=False)
        leyenda.get_title().set_color(style.muted_text_color)
    else:
        ax.legend(fontsize=style.legend_fontsize, title=aire)
    return fig, ax


@_styled
def plot_duct_options(
    result: Any,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (10, 8),
    max_velocity_mps: Optional[float] = None,
    *,
    lang: str = "en",
) -> Tuple[Any, Tuple[Any, Any]]:
    """Costs (energy + capital) and hydraulics (velocity, pressure drop) per diameter.

    Three panels share the diameters: costs, pressure drop and velocity (the returned
    axes are the first and the last; the pressure drop is ``fig.axes[2]``). Rejected
    options are hatched and the column of the selected diameter is shaded. With
    ``max_velocity_mps`` (the one in ``DuctSizingParams``) it draws that velocity limit.
    """
    if title is None:
        title = t("duct.title", lang)
    fig = plt.figure(figsize=figsize, layout='constrained', facecolor=style.figure_facecolor)
    fig._ventpy_own = True
    rejilla = fig.add_gridspec(3, 1, height_ratios=(1.5, 1, 1))
    # el orden de creación se conserva (costos, velocidad, caída); el de lectura es
    # costos arriba, caída de presión al medio y velocidad abajo, con el eje de diámetros
    ax_cost = fig.add_subplot(rejilla[0])
    ax_hyd = fig.add_subplot(rejilla[2], sharex=ax_cost)
    ax_p = fig.add_subplot(rejilla[1], sharex=ax_cost)
    for arriba in (ax_cost, ax_p):
        arriba.tick_params(labelbottom=False)
    _suptitle(fig, style, title)
    ops = list(result.options)
    xs = list(range(len(ops)))
    etiquetas = [f"{op.diameter_m:.2f}" for op in ops]
    rayado = ['///' if op.rejection_reason else '' for op in ops]
    elegido = next((i for i, op in enumerate(ops)
                    if abs(op.diameter_m - result.selected_diameter_m) < 1e-9), None)
    energia_color, capital_color = style.colors['governing'], style.colors['personnel']

    if not result.feasible:
        _no_data(ax_cost, lang, "duct.no_option")
        ax_cost.set_yticks([])
    elif any(op.total_cost > 0 for op in ops):
        # Agrupadas, no apiladas: en escala log una barra apilada esconde el capital
        energia = ax_cost.bar([x - 0.2 for x in xs], [op.energy_cost for op in ops], width=0.4,
                              color=energia_color, edgecolor=style.bar_edgecolor,
                              linewidth=style.bar_linewidth, label=t("duct.energy", lang))
        capital = ax_cost.bar([x + 0.2 for x in xs], [op.capital_cost for op in ops], width=0.4,
                              color=capital_color, edgecolor=style.bar_edgecolor,
                              linewidth=style.bar_linewidth, label=t("duct.capital", lang))
        ax_cost.plot(xs, [op.total_cost for op in ops], '_', color=style.text_color,
                     markersize=24, markeredgewidth=2, markeredgecolor=style.text_color,
                     label=t("duct.total", lang))
        for barras in (energia, capital):
            for b, h in zip(barras, rayado):
                b.set_hatch(h)
                if h:
                    b.set_alpha(0.4)
        ax_cost.set_yscale('log')
        ax_cost.legend(fontsize=style.legend_fontsize, loc='upper right', ncols=3,
                       handlelength=1.2, columnspacing=1.2)
        ax_cost.margins(y=0.25)
        if elegido is not None:
            tope = ops[elegido].total_cost
            ax_cost.annotate(t("duct.selected", lang, diameter=result.selected_diameter_m),
                             xy=(elegido, tope),
                             xytext=(0, 14), textcoords='offset points', ha='center',
                             fontsize=style.tick_fontsize, fontweight='bold',
                             arrowprops=dict(arrowstyle='-', color=style.text_color,
                                             linewidth=0.8, shrinkB=4))
    else:
        ax_cost.text(0.5, 0.5, t("duct.no_costs", lang), transform=ax_cost.transAxes,
                     ha='center', va='center', fontsize=12, color='#757575')
        ax_cost.set_yticks([])
        if elegido is not None:
            ax_cost.text(elegido, 0.2, t("duct.selected", lang, diameter=result.selected_diameter_m),
                         transform=ax_cost.get_xaxis_transform(), ha='center',
                         fontsize=style.tick_fontsize, fontweight='bold')
    _style_axes(ax_cost, style, '', '', t("duct.cost_axis", lang))

    ax_hyd.plot(xs, [op.velocity_mps for op in ops], marker=CIRCLE, linestyle='-',
                color=style.colors['total'], linewidth=2, label=t("duct.velocity", lang))
    if max_velocity_mps is not None:
        _reference(ax_hyd, style, max_velocity_mps,
                   t("duct.max_velocity", lang, velocity=max_velocity_mps),
                   color=style.status_colors['deficit'])
    ax_p.plot(xs, [op.pressure_drop_pa for op in ops], marker=CIRCLE, linestyle='-',
              color=style.colors['total'], linewidth=2, label=t("pressure_drop", lang))
    ax_p.set_yscale('log')
    velocidades = [op.velocity_mps for op in ops if op.velocity_mps > 0]
    escala_log = bool(velocidades) and max(velocidades) / min(velocidades) > 8
    for eje in (ax_cost, ax_p, ax_hyd):
        for i, op in enumerate(ops):
            if op.rejection_reason and eje is not ax_cost:
                eje.axvspan(i - 0.5, i + 0.5, facecolor='none', edgecolor=style.muted_color,
                            hatch='///', linewidth=0)
        if elegido is not None:
            eje.axvspan(elegido - 0.5, elegido + 0.5, color=style.status_colors['ok'],
                        alpha=0.10, linewidth=0)
    _style_axes(ax_p, style, '', '', t("axis.pressure_drop", lang))
    _style_axes(ax_hyd, style, '', t("duct.diameter_axis", lang), t("duct.velocity_axis", lang))
    if escala_log:   # el límite queda entre valores muy dispares
        _log_scale(ax_hyd.yaxis)
    ax_hyd.set_xticks(xs)
    ax_hyd.set_xticklabels(etiquetas)
    ax_hyd.set_xlim(-0.6, len(ops) - 0.4)
    _cite(fig, f"{result.selection_criterion} · {result.biblio_ref}", style)
    return fig, (ax_cost, ax_hyd)


__all__ = [
    'plot_fan_operating_point',
    'plot_fan_altitude',
    'plot_duct_options',
]
