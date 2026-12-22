"""Fan charts (operating point, altitude) and duct selection chart."""

from __future__ import annotations

from typing import Any, List, Optional, Sequence, Tuple

from .._ventpy_core import FanCalculator, calculate_density_kg_m3
from ._base import (
    DEFAULT_STYLE,
    VentPyStyle,
    _axes,
    _check_matplotlib,
    _check_numpy,
    _cite,
    _no_data,
    _style_axes,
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
    _check_matplotlib()
    _check_numpy()
    if title is None:
        title = t("fan.title", lang)
    qs = _caudales(curve, num_points)
    fig, ax = _axes(ax, figsize, style)
    ax.plot(qs, _curva(curve, curve.rated_density_kg_m3, qs), linestyle='--', color='#6C757D',
            label=t("fan.catalog", lang, density=curve.rated_density_kg_m3))
    ax.plot(qs, _curva(curve, result.air_density_kg_m3, qs), color=style.colors['total'],
            linewidth=2.5, label=t("fan.site_curve", lang, density=result.air_density_kg_m3))
    r = r_system_ns2m8
    if r is None and result.q_m3min > 0:
        r = result.pressure_pa / (result.q_m3min / 60) ** 2
    if r is not None:  # sin punto válido ni R dada no hay curva del sistema que dibujar
        q_sis = np.linspace(0, max(qs), num_points)
        ax.plot(q_sis, r * (q_sis / 60) ** 2, color=style.colors['blasting'], linewidth=2,
                label=t("fan.system", lang, r=r))
    ax.axvspan(0, result.q_peak_m3min, color=style.status_colors['deficit'], alpha=0.08,
               label=t("fan.stall_zone", lang))
    if result.q_peak_m3min > 0:
        ax.axvline(result.q_peak_m3min * (1 + stall_margin), color=style.status_colors['deficit'],
                   linestyle=':', linewidth=1.5,
                   label=t("fan.stall_limit", lang, percent=100 * stall_margin))
    ax.plot([result.q_m3min], [result.pressure_pa], marker=CIRCLE, linestyle='none',
            markersize=10, color=style.status_colors['ok' if result.stall_ok else 'deficit'],
            markeredgecolor='black', label=t("fan.operating_point", lang))
    ax.annotate(f"{result.q_m3min:.0f} m³/min\n{result.pressure_pa:.0f} Pa\n" +
                t("fan.stall_margin", lang, percent=100 * result.stall_margin_actual),
                xy=(result.q_m3min, result.pressure_pa), xytext=(10, 10),
                textcoords='offset points', fontsize=style.tick_fontsize)
    if not result.in_curve_range:
        title += t("fan.off_curve", lang)
    _style_axes(ax, style, title, t("axis.airflow", lang), t("axis.pressure", lang))
    ax.set_xlim(left=0)
    ax.set_ylim(bottom=0)
    ax.legend(fontsize=style.legend_fontsize)
    _cite(fig, result.biblio_ref, style)
    return fig, ax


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
    """The same curve at the air density of each altitude (fan laws)."""
    _check_matplotlib()
    _check_numpy()
    if title is None:
        title = t("fan_altitude.title", lang)
    qs = _caudales(curve, num_points)
    fig, ax = _axes(ax, figsize, style)
    colores = style.altitude_colors
    for i, a in enumerate(altitudes_masl):
        rho = calculate_density_kg_m3(float(a), temperature_c)
        ax.plot(qs, _curva(curve, rho, qs), linewidth=2, color=colores[i % len(colores)],
                label=t("fan_altitude.line", lang, altitude=a))
    _style_axes(ax, style, title, t("axis.airflow", lang), t("axis.pressure", lang))
    ax.set_ylim(bottom=0)
    ax.legend(fontsize=style.legend_fontsize, title=t("fan_altitude.air", lang, temperature=temperature_c))
    return fig, ax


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

    Rejected options are hatched; the selected diameter is annotated. With
    ``max_velocity_mps`` (the one in ``DuctSizingParams``) it draws that velocity limit.
    """
    _check_matplotlib()
    if title is None:
        title = t("duct.title", lang)
    fig, (ax_cost, ax_hyd) = plt.subplots(2, 1, figsize=figsize, sharex=True,
                                          layout='constrained',
                                          facecolor=style.figure_facecolor)
    fig.suptitle(title, fontsize=style.title_fontsize, fontweight='bold')
    ops = list(result.options)
    xs = list(range(len(ops)))
    etiquetas = [f"{op.diameter_m:.2f}" for op in ops]
    rayado = ['//' if op.rejection_reason else '' for op in ops]
    elegido = next((i for i, op in enumerate(ops)
                    if abs(op.diameter_m - result.selected_diameter_m) < 1e-9), None)

    if not result.feasible:
        _no_data(ax_cost, lang, "duct.no_option")
        ax_cost.set_yticks([])
    elif any(op.total_cost > 0 for op in ops):
        # Agrupadas, no apiladas: en escala log una barra apilada esconde el capital
        energia = ax_cost.bar([x - 0.2 for x in xs], [op.energy_cost for op in ops], width=0.4,
                              color=style.colors['diesel'], edgecolor=style.bar_edgecolor,
                              label=t("duct.energy", lang))
        capital = ax_cost.bar([x + 0.2 for x in xs], [op.capital_cost for op in ops], width=0.4,
                              color=style.colors['personnel'], edgecolor=style.bar_edgecolor,
                              label=t("duct.capital", lang))
        ax_cost.plot(xs, [op.total_cost for op in ops], '_', color='black', markersize=22,
                     markeredgewidth=2, label=t("duct.total", lang))
        for barras in (energia, capital):
            for b, h in zip(barras, rayado):
                b.set_hatch(h)
                if h:
                    b.set_alpha(0.45)
        ax_cost.set_yscale('log')
        ax_cost.legend(fontsize=style.legend_fontsize)
        if elegido is not None:
            tope = ops[elegido].total_cost
            ax_cost.annotate(t("duct.selected", lang, diameter=result.selected_diameter_m),
                             xy=(elegido, tope),
                             xytext=(0, 12), textcoords='offset points', ha='center',
                             fontsize=style.tick_fontsize, fontweight='bold',
                             arrowprops=dict(arrowstyle='->'))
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
                color=style.colors['personnel'], linewidth=2, label=t("duct.velocity", lang))
    en_leyenda = ax_hyd.get_lines()[:1]
    if max_velocity_mps is not None:
        en_leyenda += [ax_hyd.axhline(max_velocity_mps, color=style.status_colors['deficit'],
                                      linestyle=':', linewidth=1.5,
                                      label=t("duct.max_velocity", lang,
                                              velocity=max_velocity_mps))]
    ax_p = ax_hyd.twinx()
    ax_p.plot(xs, [op.pressure_drop_pa for op in ops], 's--', color=style.colors['dust'],
              linewidth=2, label=t("pressure_drop", lang))
    ax_p.set_yscale('log')
    ax_p.set_ylabel(t("axis.pressure_drop", lang), fontsize=style.label_fontsize)
    for i, op in enumerate(ops):
        if op.rejection_reason:
            ax_hyd.axvspan(i - 0.5, i + 0.5, facecolor='none', edgecolor='#BDBDBD',
                           hatch='//', linewidth=0)
    if elegido is not None:
        ax_hyd.axvline(elegido, color=style.status_colors['ok'], linewidth=2)
    _style_axes(ax_hyd, style, '', t("duct.diameter_axis", lang), t("duct.velocity_axis", lang))
    ax_hyd.set_xticks(xs)
    ax_hyd.set_xticklabels(etiquetas)
    lineas = en_leyenda + ax_p.get_lines()
    ax_hyd.legend(lineas, [l.get_label() for l in lineas], fontsize=style.legend_fontsize)
    _cite(fig, f"{result.selection_criterion} · {result.biblio_ref}", style)
    return fig, (ax_cost, ax_hyd)


__all__ = [
    'plot_fan_operating_point',
    'plot_fan_altitude',
    'plot_duct_options',
]
