"""Fan charts (operating point, altitude) and duct selection chart."""

from __future__ import annotations

import math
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
    _mix,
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
from ._frame import Frame, thousands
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

    The chart comes in the frame of the style's theme (report: a card and a side panel
    with the reading of the point; editorial: a ruled sheet with the curves named at
    their ends). With ``ax`` there is no frame: only the curves, on that axes.
    """
    _check_numpy()
    if title is None:
        title = t("fan.title", lang)
    if not result.in_curve_range:
        title += t("fan.off_curve", lang)
    r = r_system_ns2m8
    if r is None and result.q_m3min > 0:
        r = result.pressure_pa / (result.q_m3min / 60) ** 2
    if ax is not None:
        return _fan_on_axes(ax, curve, result, r, num_points, title, style, stall_margin, lang)

    qs = _caudales(curve, num_points)
    q_cat = [p.q_m3min for p in curve.points]
    sitio, nominal = result.air_density_kg_m3, curve.rated_density_kg_m3
    p_sitio = _curva(curve, sitio, qs)
    p_cat = _curva(curve, nominal, qs)
    con_catalogo = abs(nominal - sitio) > 0.005 * nominal   # si no, las dos curvas coinciden
    q_op, p_op, q_pico = result.q_m3min, result.pressure_pa, result.q_peak_m3min
    q_lim = q_pico * (1 + stall_margin)
    reporte = style.theme == 'report'
    fuera = not result.in_curve_range
    estado = (t("fan.off_curve_status", lang) if fuera else
              t("fan.stable" if result.stall_ok else "fan.in_stall", lang))
    lectura = t("fan.at", lang, q=thousands(q_op), p=p_op)
    margen = t("fan.stall_margin", lang, percent=100 * result.stall_margin_actual)
    resistencia = f"{r:.4g} N·s²/m⁸" if r is not None else ""

    def pintar(m):
        st, k = m.style, m.k
        x, y, w, h = m.body
        color_sistema = st.accent if reporte else st.series[0]
        color_punto = st.alert if not result.stall_ok or fuera else (st.ok if reporte
                                                                    else st.accent)
        fondo = st.surface if reporte else st.background
        tinta_alerta = m.legible(_mix(st.alert, st.text, 0.75), fondo)
        if reporte:
            m.box(x, y, w, h)
            muestras = [(t("fan.site_curve", lang, density=sitio), st.primary, 'line')]
            if con_catalogo:
                muestras.append((t("fan.catalog", lang, density=nominal), st.muted, 'dash'))
            if r is not None:
                muestras.append((t("fan.system", lang, r=r), color_sistema, 'line'))
            filas = m.key(x + 0.2, y + h - 0.2, muestras, w - 0.4)
            eje = m.axes(x + 0.52, y + 0.42, w - 0.52 - 0.2, h - 0.42 - 0.22 - 0.17 * filas)
        else:
            eje = m.axes(x + 0.4, y + 0.4, w - 0.4 - 1.3, h - 0.4 - 0.24)
        x_max = max(qs) * 1.03
        techo = max(max(p_sitio), max(p_cat) if con_catalogo else 0.0, p_op) * (
            1.14 if reporte else 1.3)
        eje.set_xlim(0, x_max)
        eje.set_ylim(0, techo)
        m.style_axes(eje, t("axis.airflow", lang), t("axis.pressure", lang))

        # Zona de inestabilidad y su límite
        if q_pico > 0:
            if reporte:
                eje.axvspan(0, q_pico, facecolor=st.alert, alpha=0.13, linewidth=0, zorder=0.5)
            else:
                eje.axvspan(0, q_pico, facecolor=_mix(st.alert, fondo, 0.10),
                            edgecolor=_mix(st.alert, fondo, 0.42), hatch='////', linewidth=0,
                            zorder=0.5)
            zona = textwrap.fill(t("fan.stall_zone", lang), 14)
            if reporte:
                eje.annotate(zona, (q_pico / 2, 1.0), xycoords=eje.get_xaxis_transform(),
                             xytext=(0, -6 * k), textcoords='offset points', ha='center',
                             va='top', fontsize=6.4 * k, color=tinta_alerta, linespacing=1.2,
                             **m.font('semibold'))
            else:
                eje.annotate(zona, (0, 1.0), xycoords=eje.get_xaxis_transform(),
                             xytext=(7 * k, -7 * k), textcoords='offset points', ha='left',
                             va='top', fontsize=7.4 * k, color=tinta_alerta, linespacing=1.25,
                             bbox=dict(facecolor=_mix(st.alert, fondo, 0.10), edgecolor='none',
                                       pad=3 * k), **m.font(serif=True, italic=True))
            limite = t("fan.stall_limit", lang, percent=100 * stall_margin)
            eje.plot([q_lim, q_lim], [0, techo], color=st.alert, linewidth=0.9 * k,
                     linestyle=(0, (3, 2.5)), label=limite, zorder=2.5)
            if reporte:
                eje.annotate(limite, (q_lim, 1.0), xycoords=eje.get_xaxis_transform(),
                             xytext=(4 * k, -6 * k), textcoords='offset points', ha='left',
                             va='top', fontsize=5.8 * k, color=tinta_alerta, **m.font())
            else:
                eje.annotate(limite, (q_lim, 0.17), xycoords=eje.get_xaxis_transform(),
                             xytext=(4 * k, 0), textcoords='offset points', ha='left',
                             va='bottom', rotation=90, fontsize=6.4 * k, color=tinta_alerta,
                             bbox=dict(facecolor=fondo, edgecolor='none', pad=1.0 * k),
                             **m.font())

        # Curvas
        if con_catalogo:
            eje.plot(qs, p_cat, linestyle=(0, (4, 2)), linewidth=1.2 * k, color=st.muted,
                     label=t("fan.catalog", lang, density=nominal), zorder=3)
        if r is not None:  # sin punto válido ni R dada no hay curva del sistema que dibujar
            q_sis = np.linspace(0, x_max, num_points)
            eje.plot(q_sis, r * (q_sis / 60) ** 2, color=color_sistema, linewidth=2.0 * k,
                     label=t("fan.system", lang, r=r), zorder=3.2)
        eje.plot(qs, p_sitio, color=st.primary, linewidth=2.6 * k,
                 label=t("fan.site_curve", lang, density=sitio), zorder=3.4)
        eje.plot(q_cat, _curva(curve, sitio, q_cat), marker=CIRCLE, linestyle='none',
                 markersize=4 * k, markerfacecolor=fondo, markeredgecolor=st.primary,
                 markeredgewidth=1.1 * k, zorder=3.5)

        # Punto de operación y su lectura
        if q_op > 0:
            guia = dict(color=st.muted, linewidth=0.7 * k, linestyle=(0, (1, 2.2)), zorder=2.8)
            eje.plot([q_op, q_op], [0, p_op], **guia)
            eje.plot([0, q_op], [p_op, p_op], **guia)
            if reporte:
                eje.plot([q_op], [p_op], marker=CIRCLE, markersize=17 * k, color=color_punto,
                         alpha=0.2, markeredgewidth=0, linestyle='none', zorder=5)
            eje.plot([q_op], [p_op], marker=CIRCLE, linestyle='none', markersize=9 * k,
                     markerfacecolor=color_punto, markeredgecolor=fondo,
                     markeredgewidth=1.6 * k, zorder=6, label=t("fan.operating_point", lang))
            if reporte:
                a_la_izquierda = q_op > 0.5 * x_max
                m.tag(eje, f"{thousands(q_op)} m³/min  ·  {p_op:.0f} Pa", (q_op, p_op),
                      color_punto, offset=(-13 if a_la_izquierda else 13, 0),
                      ha='right' if a_la_izquierda else 'left', size=6.6)
            else:
                # en el aire libre de arriba, sin entrar a la zona de stall
                cx = min(max(q_op, q_lim + 0.26 * x_max), 0.78 * x_max)
                eje.annotate(t("fan.operating_point", lang), (q_op, p_op),
                             xytext=(cx, 0.985 * techo), ha='center', va='top',
                             fontsize=9.2 * k, color=m.legible(color_punto),
                             **m.font('bold', serif=True),
                             arrowprops=dict(arrowstyle='-', color=st.text, linewidth=0.6 * k,
                                             shrinkA=14 * k, shrinkB=6 * k, relpos=(0.5, 0)))
                eje.annotate(lectura, (cx, 0.985 * techo), xytext=(0, -13 * k),
                             textcoords='offset points', ha='center', va='top',
                             fontsize=8.0 * k, color=st.text, **m.font())
            if q_pico > 0:
                y_m = 0.062 * techo
                eje.annotate("", (q_pico, y_m), xytext=(q_op, y_m),
                             arrowprops=dict(arrowstyle='<|-|>', color=st.text,
                                             linewidth=0.7 * k, mutation_scale=5.5 * k,
                                             shrinkA=0, shrinkB=0))
                eje.annotate(margen, ((q_pico + q_op) / 2, y_m), xytext=(0, 3.5 * k),
                             textcoords='offset points', ha='center', va='bottom',
                             fontsize=6.2 * k, color=st.text, zorder=4.5, **m.font(),
                             bbox=dict(facecolor=fondo, edgecolor='none', pad=1.2 * k))

        if not reporte:
            # las curvas se nombran a su derecha, donde terminan
            finales = []
            if r is not None:
                q_fin = min(x_max, 60 * math.sqrt(techo / r)) if r > 0 else x_max
                finales.append((q_fin, r * (q_fin / 60) ** 2, t("fan.system_curve", lang),
                                m.legible(color_sistema), f"R = {resistencia}"))
            finales.append((qs[-1], p_sitio[-1], t("fan.fan_curve", lang), st.text,
                            f"{sitio:.3f} kg/m³"))
            if con_catalogo:
                finales.append((qs[-1], p_cat[-1], "", st.muted,
                                t("fan.catalog", lang, density=nominal)))
            m.end_labels(eje, finales)
            return

        # Panel lateral: la lectura del punto y la ficha
        sx, sy, sw, sh = m.side
        alto = min(1.28, 0.48 * (sh - 0.1))
        m.stat(sx, sy + sh - alto, sw, alto, t("fan.operating_point", lang),
               [(thousands(q_op), "m³/min"), (f"{p_op:.0f}", "Pa")],
               big=22 * min(1.0, alto / 1.28))
        ficha = [(t("fan.resistance", lang), resistencia)] if resistencia else []
        ficha += [(t("fan.peak", lang), f"{thousands(q_pico)} m³/min"),
                  (t("fan.limit_row", lang), f"{thousands(q_lim)} m³/min"),
                  (t("fan.margin_row", lang), f"{100 * result.stall_margin_actual:+.0f} %"),
                  (t("fan.status", lang), (estado, color_punto))]
        m.table(sx, sy, sw, sh - alto - 0.1, ficha)
        cx, cy, cw, ch = m.corner
        m.box(cx + cw - 0.46, cy + ch - 0.46, 0.46, 0.46, st.primary)
        m.icon('fan', cx + cw - 0.23, cy + ch - 0.23, 0.34, m.ink(st.primary))

    nombre = t("fan.name", lang, fan_id=curve.fan_id) if getattr(curve, 'fan_id', "") else ""
    bajada = t("fan.subtitle", lang, density=sitio)
    m = Frame(style, figsize, pintar,
              eyebrow="  ·  ".join([t("fan.eyebrow", lang)] + ([nombre] if nombre else [])),
              title=title,
              subtitle=bajada if reporte or not nombre else f"{nombre}  ·  {bajada}",
              cite=result.biblio_ref, side=1.62 if reporte else 0.0,
              corner=0.46 if reporte else 0.0)
    return m.fig, m.ax


def _fan_on_axes(ax, curve, result, r, num_points: int, title: str, style: VentPyStyle,
                 stall_margin: float, lang: str) -> Tuple[Any, Any]:
    """The operating point on an axes of the caller: curves and a legend, no frame."""
    qs = _caudales(curve, num_points)
    fig = ax.figure
    ax.plot(qs, _curva(curve, curve.rated_density_kg_m3, qs), linestyle=(0, (4, 2)),
            linewidth=1.4, color=style.muted_text_color,
            label=t("fan.catalog", lang, density=curve.rated_density_kg_m3))
    ax.plot(qs, _curva(curve, result.air_density_kg_m3, qs), color=style.colors['total'],
            linewidth=3, label=t("fan.site_curve", lang, density=result.air_density_kg_m3))
    if r is not None:  # sin punto válido ni R dada no hay curva del sistema que dibujar
        q_sis = np.linspace(0, max(qs), num_points)
        ax.plot(q_sis, r * (q_sis / 60) ** 2, color=style.colors['governing'], linewidth=1.8,
                label=t("fan.system", lang, r=r))
    rojo = style.status_colors['deficit']
    ax.axvspan(0, result.q_peak_m3min, color=rojo, alpha=0.07, linewidth=0,
               label=t("fan.stall_zone", lang))
    if result.q_peak_m3min > 0:
        _reference(ax, style, result.q_peak_m3min * (1 + stall_margin),
                   t("fan.stall_limit", lang, percent=100 * stall_margin), vertical=True,
                   color=rojo, note=False)
    ax.plot([result.q_m3min], [result.pressure_pa], marker=CIRCLE, linestyle='none',
            markersize=12, color=style.status_colors['ok' if result.stall_ok else 'deficit'],
            markeredgecolor=style.axes_facecolor, markeredgewidth=2, zorder=4,
            label=t("fan.operating_point", lang))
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
