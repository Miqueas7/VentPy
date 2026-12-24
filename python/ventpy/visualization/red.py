"""Resistance and network charts: system curves, losses, network diagram and pressure profile."""

from __future__ import annotations

import math
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from .._ventpy_core import FanCalculator
from ._base import (
    DEFAULT_STYLE,
    VentPyStyle,
    _axes,
    _check_numpy,
    _cite,
    _halo,
    _mix,
    _name_lines,
    _no_data,
    _spread,
    _style_axes,
    _styled,
    _ticks,
    _title,
    mpatches,
    np,
)
from ._frame import Frame, thousands
from ._i18n import CIRCLE, TEXTS, t

_SIDE = 1.62          # ancho del panel lateral del tema report [pulgadas de diseño]
_R_UNIT = "N·s²/m⁸"


def _figure_text(v: float) -> str:
    """A value for a label: thousands apart from 100 on, three significant figures below."""
    return thousands(round(v) + 0) if abs(v) >= 99.5 else f"{v:.3g}"


def _corner_stat(m, label: str, value: str, unit: str, note: str = "") -> None:
    """Key figure at the right of the header (editorial theme): a serif label over the figure.

    ``note`` is a small line under the figure.
    """
    st = m.style
    cx, cy, cw, ch = m.corner
    derecha = cx + cw
    m.text(derecha, cy + ch, label, 8.2, m.legible(st.accent), weight='bold', serif=True,
           ha='right', va='top', max_w=cw)
    base = cy + ch - 0.42
    unidad = m.text(derecha, base, unit, 7.4, st.muted, ha='right')
    m.text(derecha - m.width(unidad) - 0.05, base, value, 15.0, st.text, weight='light',
           ha='right', max_w=cw - m.width(unidad) - 0.05)
    if note:
        m.text(derecha, base - 0.17, note, 6.4, st.muted, ha='right', max_w=cw)


def _corner_block(m, label: str, value: str, unit: str) -> None:
    """Key figure at the right of the header (report theme, chart at full width)."""
    cx, cy, cw, ch = m.corner
    cx, cw = cx + 0.1, cw - 0.1
    fondo, tinta, suave = m.tone('primary')
    y = cy - 0.06
    m.box(cx, y, cw, ch + 0.06, fondo)
    m.text(cx + 0.13, y + ch + 0.06 - 0.18, label.upper(), 5.8, suave, weight='semibold',
           max_w=cw - 0.26)
    cifra = m.text(cx + 0.12, y + 0.11, value, 15.0, tinta, weight='light')
    m.text(cx + 0.12 + m.width(cifra) + 0.05, y + 0.11, unit, 6.8, suave)


def _captioned_table(m, x: float, y: float, w: float, h: float, caption: str,
                     rows: Sequence[Tuple[str, Any]]) -> None:
    """Tinted block of the side panel: a small caption over key and value rows."""
    fondo, _, suave = m.tone('tint')
    m.box(x, y, w, h, fondo)
    m.text(x + 0.15, y + h - 0.22, caption.upper(), 6.0, suave, weight='semibold',
           max_w=w - 0.3)
    # shortcut: las filas que no caben no se muestran; si hace falta, repartir en columnas
    caben = max(1, int((h - 0.42) / 0.15))
    m.table(x, y, w, h - 0.3, list(rows)[:caben])


# =============================================================================
# Curvas del sistema
# =============================================================================


def _crossing(curve, r: float, density: float, points: int = 400) -> Optional[float]:
    """Airflow [m³/min] where P = R·(Q/60)² meets the fan curve (the rightmost crossing).

    ``None`` when they do not meet within the catalog airflows.
    """
    qs = [p.q_m3min for p in curve.points]
    grilla = np.linspace(min(qs), max(qs), points)
    resta = [FanCalculator.pressure_at(curve, float(q), density) - r * (q / 60) ** 2
             for q in grilla]
    for i in range(points - 2, -1, -1):
        if resta[i] == 0:
            return float(grilla[i])
        if resta[i] * resta[i + 1] < 0:
            return float(grilla[i] + (grilla[i + 1] - grilla[i]) * resta[i]
                         / (resta[i] - resta[i + 1]))
    return None


def _end_names(m, ax, items: Sequence[Tuple[float, float, str, str, Sequence[str]]],
               size: float = 7.8, max_w: float = 1.3) -> None:
    """Name each line at the right of the axes: ``(px, py, name, colour, notes)``.

    Like ``Frame.end_labels`` for names given by the caller: a name with a figure goes
    in the sans, and the notes (lines under the name) are dropped when they do not fit.
    """
    if not items:
        return
    k, st = m.k, m.style
    px = m.fig.dpi / 72
    caja = ax.get_window_extent()
    notas = max(len(i[4]) for i in items)
    while notas and len(items) * (size * 1.3 + 6.4 * 1.4 * notas + 4) * k * px > caja.height:
        notas -= 1
    alto = (size * 1.3 + 6.4 * 1.4 * notas) * k * px
    centros = [ax.transData.transform((x, y))[1] for x, y, *_ in items]
    nuevos = _spread(centros, alto + 4 * k * px, caja.y0 + alto / 2, caja.y1 - alto / 2)
    a_datos = ax.transData.inverted()
    for (x, y, nombre, color, lineas), centro in zip(items, nuevos):
        yd = a_datos.transform((0, centro + alto / 2 - size * 0.65 * k * px))[1]
        serif = not any(c.isdecimal() for c in nombre)
        cabe = min(1.0, max(0.6, max_w / m.measure(nombre, size, weight='bold', serif=serif)))
        ax.annotate(
            nombre, xy=(x, y), xytext=(1.035, yd), textcoords=ax.get_yaxis_transform(),
            ha='left', va='center', fontsize=size * cabe * k, color=color,
            annotation_clip=False, **m.font('bold', serif=serif),
            arrowprops=dict(arrowstyle='-', color=color, linewidth=0.8 * k, shrinkA=3 * k,
                            shrinkB=2 * k, relpos=(0, 0.5)))
        if notas and lineas:
            ax.annotate("\n".join(lineas[:notas]), xy=(1.035, yd),
                        xycoords=ax.get_yaxis_transform(),
                        xytext=(0, -(size * 0.65 + 1.5) * k), textcoords='offset points',
                        ha='left', va='top', fontsize=6.4 * k, color=st.muted, linespacing=1.3,
                        annotation_clip=False, **m.font())


@_styled
def plot_system_curves(
    resistances: Dict[str, float],
    q_max_m3min: float,
    fan_curve: Optional[Any] = None,
    air_density_kg_m3: Optional[float] = None,
    num_points: int = 100,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (10, 6),
    ax: Optional[Any] = None,
    *,
    lang: str = "en",
) -> Tuple[Any, Any]:
    """Curves P = R·(Q/60)² for several resistances (Ns²/m⁸), with an optional fan curve.

    With a fan curve, a point marks where each resistance meets it: the airflow that
    system would run at with that fan. The chart comes in the frame of the style's
    theme (report: a card and a side panel with those airflows; editorial: a ruled
    sheet with the curves named at their ends). With ``ax`` there is no frame.
    """
    _check_numpy()
    if q_max_m3min <= 0:
        raise ValueError("q_max_m3min must be positive")
    malas = [k for k, r in resistances.items() if r <= 0]
    if malas:
        raise ValueError(f"non-positive resistances: {malas}")
    if title is None:
        title = t("system.title", lang)
    if ax is not None:
        return _system_on_axes(ax, resistances, q_max_m3min, fan_curve, air_density_kg_m3,
                               num_points, title, style, lang)

    reporte = style.theme == 'report'
    qs = np.linspace(0, q_max_m3min, num_points)
    p_fin = {nombre: r * (q_max_m3min / 60) ** 2 for nombre, r in resistances.items()}
    mayor = max(p_fin, key=p_fin.get, default=None)
    rho, qf, pf, q_cat, cruces = None, [], [], [], {}
    if fan_curve is not None:
        rho = air_density_kg_m3 or fan_curve.rated_density_kg_m3
        q_cat = [p.q_m3min for p in fan_curve.points]
        qf = np.linspace(min(q_cat), max(q_cat), num_points)
        pf = [FanCalculator.pressure_at(fan_curve, float(q), rho) for q in qf]
        cruces = {nombre: _crossing(fan_curve, r, rho) for nombre, r in resistances.items()}
    con_cruce = {nombre: q for nombre, q in cruces.items() if q is not None}
    x_max = max([q_max_m3min] + q_cat)
    # con ventilador, la vista llega hasta su presión: las curvas empinadas salen por arriba
    techo = 1.3 * max(pf) if len(pf) else 1.08 * max(p_fin.values(), default=1.0)
    id_ventilador = getattr(fan_curve, 'fan_id', "")

    def pintar(m):
        st, k = m.style, m.k
        x, y, w, h = m.body
        fondo = st.surface if reporte else st.background
        colores = [st.series[i % len(st.series)] for i in range(len(resistances))]
        rotulos = [f"{nombre} (R = {r:g})" for nombre, r in resistances.items()]
        if reporte:
            m.box(x, y, w, h)
            muestras = [(s, c, 'line') for s, c in zip(rotulos, colores)]
            if fan_curve is not None:
                muestras.append((t("system.fan", lang, fan_id=id_ventilador, density=rho),
                                 st.primary, 'line'))
            filas = m.key(x + 0.2, y + h - 0.2, muestras, w - 0.4)
            eje = m.axes(x + 0.52, y + 0.42, w - 0.52 - 0.2, h - 0.42 - 0.22 - 0.17 * filas)
        else:
            eje = m.axes(x + 0.4, y + 0.4, w - 0.4 - 1.45, h - 0.4 - 0.24)
        eje.set_xlim(0, x_max)
        eje.set_ylim(0, techo)
        m.style_axes(eje, t("axis.airflow", lang), t("axis.pressure", lang))

        for i, ((nombre, r), color, rotulo) in enumerate(zip(resistances.items(), colores,
                                                              rotulos)):
            # pasada la paleta, los colores se repiten con trazo cortado
            eje.plot(qs, r * (qs / 60) ** 2, color=color, linewidth=2.0 * k, label=rotulo,
                     linestyle='-' if i < len(st.series) else (0, (4, 2)), zorder=3)
        punto = dict(marker=CIRCLE, linestyle='none', markersize=7.5 * k, color=st.accent,
                     markerfacecolor=st.accent, markeredgecolor=fondo, markeredgewidth=1.4 * k,
                     zorder=6, clip_on=False)
        if fan_curve is not None:
            eje.plot(qf, pf, color=st.primary, linewidth=2.6 * k, zorder=3.4,
                     label=t("system.fan", lang, fan_id=id_ventilador, density=rho))
            eje.plot(q_cat, [FanCalculator.pressure_at(fan_curve, q, rho) for q in q_cat],
                     marker=CIRCLE, linestyle='none', markersize=4 * k, markerfacecolor=fondo,
                     markeredgecolor=st.primary, markeredgewidth=1.1 * k, zorder=3.5)
            puestos = []
            for nombre, q in sorted(con_cruce.items(), key=lambda par: -par[1]):
                p = resistances[nombre] * (q / 60) ** 2
                eje.plot([q], [p], gid="crossing", **punto)
                px, py = eje.transData.transform((q, p))
                cerca = 0.75 * m.scale * m.fig.dpi      # ancho de la lectura, en pixeles
                if reporte or any(abs(px - ox) < cerca and abs(py - oy) < 0.2 * cerca
                                  for ox, oy in puestos):
                    continue          # en el tema report la lectura va en el panel
                puestos.append((px, py))
                # a la derecha del punto, entre las dos curvas; junto al borde, debajo
                al_borde = q > 0.8 * x_max
                _halo(eje.annotate(f"{thousands(q)} m³/min", (q, p),
                                   xytext=(-2 * k, -9 * k) if al_borde else (9 * k, 0),
                                   textcoords='offset points',
                                   ha='right' if al_borde else 'left',
                                   va='top' if al_borde else 'center',
                                   fontsize=6.6 * k, color=st.text, zorder=7, **m.font()),
                      st, 2.4 * k)
        elif mayor is not None:
            eje.plot([q_max_m3min], [p_fin[mayor]], gid="highest", **punto)

        if not reporte:
            finales = []
            for (nombre, r), color in zip(resistances.items(), colores):
                q_fin = min(x_max, 60 * math.sqrt(techo / r))
                notas = [f"R = {r:g} {_R_UNIT}"]
                if fan_curve is None:
                    notas.append(t("system.at_end", lang, p=_figure_text(p_fin[nombre]),
                                   q=thousands(q_max_m3min)))
                finales.append((q_fin, r * (q_fin / 60) ** 2, nombre, m.legible(color), notas))
            if fan_curve is not None:
                finales.append((qf[-1], pf[-1], t("fan.fan_curve", lang), st.text,
                                [f"{id_ventilador} · {rho:.3f} kg/m³" if id_ventilador
                                 else f"{rho:.3f} kg/m³"]))
            _end_names(m, eje, finales)
            return
        if mayor is None:
            return

        # Panel lateral: la cifra que se busca y la de cada curva
        sx, sy, sw, sh = m.side
        alto = min(1.2, 0.46 * (sh - 0.1))
        grande = 22 * min(1.0, alto / 1.2)
        if con_cruce:
            mejor = max(con_cruce, key=con_cruce.get)
            lineas = [mejor] + ([t("system.with_fan", lang, fan_id=id_ventilador)]
                                if id_ventilador else [])
            m.stat(sx, sy + sh - alto, sw, alto, t("system.best", lang),
                   [(thousands(con_cruce[mejor]), "m³/min")], lineas, big=grande)
            rotulo = t("system.table_fan", lang)
            filas = [(nombre, f"{thousands(q)} m³/min" if q is not None else "–")
                     for nombre, q in cruces.items()]
        else:
            m.stat(sx, sy + sh - alto, sw, alto, t("system.highest", lang),
                   [(_figure_text(p_fin[mayor]), "Pa")],
                   [mayor, t("system.at_airflow", lang, q=thousands(q_max_m3min))], big=grande)
            rotulo = t("system.table_pressure", lang)
            filas = [(nombre, f"{_figure_text(p)} Pa") for nombre, p in p_fin.items()]
        _captioned_table(m, sx, sy, sw, sh - alto - 0.1, rotulo, filas)
        if fan_curve is not None:
            cx, cy, cw, ch = m.corner
            m.box(cx + cw - 0.46, cy + ch - 0.46, 0.46, 0.46, st.primary)
            m.icon('fan', cx + cw - 0.23, cy + ch - 0.23, 0.34, m.ink(st.primary))

    bajada = t("system.subtitle", lang)
    if fan_curve is not None:
        bajada += "  ·  " + t("system.fan_air", lang, density=rho)
    rotulo = [t("system.eyebrow", lang)]
    if id_ventilador:
        rotulo.append(t("fan.name", lang, fan_id=id_ventilador))
    m = Frame(style, figsize, pintar, eyebrow="  ·  ".join(rotulo), title=title, subtitle=bajada,
              side=_SIDE if reporte and mayor is not None else 0.0,
              corner=0.46 if reporte and fan_curve is not None else 0.0)
    return m.fig, m.ax


def _system_on_axes(ax, resistances, q_max_m3min: float, fan_curve, air_density_kg_m3,
                    num_points: int, title: str, style: VentPyStyle, lang: str):
    """The system curves on an axes of the caller: lines and their names, no frame."""
    fig = ax.figure
    qs = np.linspace(0, q_max_m3min, num_points)
    for etiqueta, r in resistances.items():
        ax.plot(qs, r * (qs / 60) ** 2, linewidth=1.8, label=f"{etiqueta} (R = {r:g})")
    if fan_curve is not None:
        rho = air_density_kg_m3 or fan_curve.rated_density_kg_m3
        cat = [p.q_m3min for p in fan_curve.points]
        qf = np.linspace(min(cat), max(cat), num_points)
        ax.plot(qf, [FanCalculator.pressure_at(fan_curve, float(q), rho) for q in qf],
                color=style.colors['total'], linewidth=3,
                label=t("system.fan", lang, fan_id=fan_curve.fan_id, density=rho))
    _style_axes(ax, style, title, t("axis.airflow", lang), t("axis.pressure", lang),
                grid="both")
    ax.set_xlim(left=0)
    ax.set_ylim(bottom=0)
    _name_lines(ax, style)
    return fig, ax


# =============================================================================
# Pérdidas de presión
# =============================================================================


_PARETO_ROWS = 12


@_styled
def plot_pressure_losses(
    results: Any,
    top: Optional[int] = None,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (10, 6),
    ax: Optional[Any] = None,
    *,
    lang: str = "en",
) -> Tuple[Any, Any]:
    """Where the pressure goes.

    With a ``NetworkSolveResult``: Pareto of |ΔP| per branch and cumulative %; without
    ``top`` it shows the 12 largest of a bigger network (``top=n`` shows n). With a sequence
    of ``AirwayResistanceResult``: stacked friction and shock bars per working (ΔP split
    by r_friction / r_total and r_shock / r_total).

    The chart comes in the frame of the style's theme, with one row per branch or
    working (the bars are horizontal; the cumulative % reads on the top axis, which is
    ``fig.axes[2]``). With ``ax`` there is no frame: plain vertical bars on that axes.
    """
    if title is None:
        title = t("losses.title", lang)
    if not getattr(results, "converged", True):
        title += t("network.not_converged", lang)
    de_red = hasattr(results, 'branches')
    if top is None and ax is None and de_red and len(results.branches) > _PARETO_ROWS:
        top = _PARETO_ROWS   # un Pareto lee los mayores: más filas no caben legibles
    filas = (sorted(((abs(b.pressure_drop_pa), b.branch_id) for b in results.branches),
                    reverse=True)[:top] if de_red else list(results))
    if ax is not None or not filas:
        return _losses_on_axes(ax, results, filas, de_red, title, style, figsize, lang)
    reporte = style.theme == 'report'
    if de_red:
        return _pareto(results, filas, top, title, style, figsize, lang)

    friccion = [r.pressure_drop_pa * r.r_friction / r.r_total for r in filas]
    choque = [r.pressure_drop_pa * r.r_shock / r.r_total for r in filas]
    caidas = [f + c for f, c in zip(friccion, choque)]
    mayor = max(range(len(filas)), key=lambda i: caidas[i])

    def pintar(m):
        st = m.style
        x, y, w, h = m.body
        segmentos = [[(f, st.primary, f"{r.airway_id}:friction"),
                      (c, st.accent, f"{r.airway_id}:shock")]
                     for r, f, c in zip(filas, friccion, choque)]
        eje, _ = _bar_rows(m, [r.airway_id for r in filas], segmentos,
                           [f"{_figure_text(v)} Pa" for v in caidas], [], 1.0 * max(caidas),
                           t("axis.pressure_drop", lang), strong={mayor})
        muestras = [(t("losses.friction", lang), st.primary, 'line'),
                    (t("losses.shock", lang), st.accent, 'line')]
        if reporte:
            m.key(x + 0.2, y + h - 0.2, muestras, w - 0.4)
        else:
            ancho = sum(0.28 + m.measure(s, 6.4) + 0.2 for s, _, _ in muestras) - 0.2
            m.key(x + w - ancho - 0.06, y + h - 0.08, muestras, ancho + 0.3)
            return
        sx, sy, sw, sh = m.side
        alto = min(1.2, 0.5 * (sh - 0.1))
        grande = 22 * min(1.0, alto / 1.2)
        m.stat(sx, sy + sh - alto, sw, alto, t("losses.largest_drop", lang),
               [(_figure_text(caidas[mayor]), "Pa")], [filas[mayor].airway_id], big=grande)
        total = sum(caidas)
        m.stat(sx, sy, sw, sh - alto - 0.1, t("losses.shock_block", lang),
               [(f"{100 * sum(choque) / total:.0f}" if total > 0 else "–", "%")],
               [t("losses.of", lang, part=_figure_text(sum(choque)), whole=_figure_text(total))],
               tone='tint', big=grande)

    m = Frame(style, figsize, pintar, eyebrow=t("losses.eyebrow_airways", lang), title=title,
              subtitle=t("losses.subtitle_airways", lang),
              lang=lang, cite=" · ".join(dict.fromkeys(r.biblio_ref for r in filas)),
              side=_SIDE if reporte else 0.0)
    return m.fig, m.ax


def _pareto(results, filas, top, title: str, style: VentPyStyle, figsize, lang: str):
    """Framed Pareto of the pressure drop per branch (rows) with the cumulative share."""
    reporte = style.theme == 'report'
    total = sum(abs(b.pressure_drop_pa) for b in results.branches) or 1.0
    valores = [f[0] for f in filas]
    acumulado = np.cumsum(valores) / total * 100
    recortado = len(filas) < len(results.branches)

    def pintar(m):
        st, k = m.style, m.k
        fondo = st.surface if reporte else st.background
        color = (lambda i: st.primary) if reporte else (
            lambda i: st.accent if i == 0 else st.neutral_strong)
        segmentos = [[(v, color(i), nombre)] for i, (v, nombre) in enumerate(filas)]
        # las dos escalas coinciden: la suma, abajo, es el 100 % de arriba, y el primer
        # punto del acumulado cae en la punta de la primera barra
        eje, rect = _bar_rows(m, [f[1] for f in filas], segmentos,
                              [f"{_figure_text(v)} Pa" for v in valores],
                              [f"{100 * v / total:.0f} %" for v in valores], total,
                              t("axis.pressure_drop", lang), strong={0})
        gemelo = m.axes(*rect, 'cumulative')
        gemelo.set_xlim(0, 100)
        gemelo.set_ylim(eje.get_ylim())
        m.style_axes(gemelo, t("losses.cumulative", lang))
        for espina in gemelo.spines.values():
            espina.set_visible(False)
        gemelo.grid(False)
        gemelo.set_yticks([])
        gemelo.xaxis.tick_top()
        gemelo.xaxis.set_label_position('top')
        gemelo.tick_params(axis='x', length=0)
        linea = st.accent if reporte else st.text
        gemelo.xaxis.label.set_color(m.legible(linea, fondo))
        gemelo.plot(acumulado, range(len(filas)), marker=CIRCLE, linestyle='-', color=linea,
                    linewidth=1.5 * k, markersize=4.6 * k, markerfacecolor=fondo,
                    markeredgecolor=linea, markeredgewidth=1.2 * k, clip_on=False, zorder=5,
                    label=t("losses.cumulative", lang))
        if not reporte:
            _corner_stat(m, t("losses.sum", lang), _figure_text(total), "Pa")
            return
        sx, sy, sw, sh = m.side
        alto = min(1.2, 0.48 * (sh - 0.1))
        grande = 22 * min(1.0, alto / 1.2)
        lineas = [t("losses.branches", lang, n=len(results.branches))]
        if recortado:
            lineas.append(t("losses.shown", lang, n=len(filas)))
        m.stat(sx, sy + sh - alto, sw, alto, t("losses.sum", lang),
               [(_figure_text(total), "Pa")], lineas, big=grande)
        m.stat(sx, sy, sw, sh - alto - 0.1, t("losses.largest", lang),
               [(_figure_text(valores[0]), "Pa")],
               [filas[0][1], t("losses.share", lang, percent=100 * valores[0] / total)],
               tone='tint', big=grande)

    m = Frame(style, figsize, pintar, eyebrow=t("network.eyebrow", lang), title=title,
              subtitle=t("losses.subtitle", lang), lang=lang, cite=results.biblio_ref,
              side=_SIDE if reporte else 0.0, corner=0.0 if reporte else 1.5)
    return m.fig, m.ax


def _bar_rows(m, names: Sequence[str], segments: Sequence[Sequence[Tuple[float, str, str]]],
              values: Sequence[str], extras: Sequence[str], top: float, xlabel: str,
              strong=()) -> Tuple[Any, Tuple[float, float, float, float]]:
    """One row per name on the body of the frame: name, bar and value.

    ``segments`` gives, per row, the stacked parts ``(value, colour, gid)``; ``extras``
    is a second column of texts (or empty). In the report theme the bars are rounded,
    on a track; in the editorial one, square on a ruled sheet. Returns the axes (rows
    are 0, 1, 2... downwards) and its rectangle in design inches.
    """
    from matplotlib.ticker import MaxNLocator
    st, k = m.style, m.k
    reporte = m.theme == 'report'
    x, y, w, h = m.body
    if reporte:
        m.box(x, y, w, h)
    n = len(names)
    cabeza, pie = 0.42, 0.44
    u = min(0.55, (h - cabeza - pie) / n)
    tam = min(7.4, max(4.4, 34 * u))
    y_base = y + pie + (h - cabeza - pie - u * n) / 2
    izquierda = x + (0.16 if reporte else 0.0)
    derecha = x + w - (0.14 if reporte else 0.0)
    w_nom = min(max(m.measure(s, tam, weight='semibold') for s in names), 0.3 * w)
    w_val = max(m.measure(s, tam + 0.2, weight='semibold') for s in values)
    w_ext = max((m.measure(s, tam - 0.4) for s in extras), default=0.0)
    x_val = derecha - (w_ext + 0.12 if w_ext else 0.0)
    x0, x1 = izquierda + w_nom + 0.12, x_val - w_val - 0.12
    ax = m.axes(x0, y_base, x1 - x0, u * n)
    ax.set_xlim(0, top or 1.0)
    ax.set_ylim(n - 0.5, -0.5)
    m.style_axes(ax, xlabel)
    ax.set_yticks([])
    ax.yaxis.grid(False)
    ax.xaxis.set_major_locator(MaxNLocator(5))
    ax.tick_params(axis='x', length=0)
    ax.spines['bottom'].set_visible(False)
    if reporte:
        ax.xaxis.grid(False)
        grosor = min(0.56, 0.17 / u)
    else:
        ax.spines['left'].set_visible(True)
        ax.spines['left'].set_linewidth(0.9 * k)
        ax.xaxis.grid(True, color=st.grid_color, linewidth=0.7 * k)
        grosor = min(0.6, 0.2 / u)

    for i, (nombre, partes, valor) in enumerate(zip(names, segments, values)):
        yy = y_base + u * (n - 0.5 - i)
        fuerte = i in strong
        peso = 'semibold' if fuerte else 'normal'
        tinta = st.primary if fuerte and reporte else st.text
        if reporte:
            m.text(izquierda, yy, nombre, tam, tinta, weight=peso, va='center', on=ax,
                   max_w=w_nom)
            m.bar(ax, 0, ax.get_xlim()[1], i, grosor, st.track, z=2)
        else:
            m.text(izquierda + w_nom, yy, nombre, tam, tinta, weight=peso, ha='right',
                   va='center', on=ax, max_w=w_nom)
        suma = sum(p[0] for p in partes)
        # varias partes: rectángulos recortados por la barra redonda del total
        molde = m.bar(ax, 0, suma, i, grosor, 'none', z=3) if (
            reporte and len(partes) > 1 and suma > 0) else None
        desde = 0.0
        for v, color, gid in partes:
            if v <= 0:
                continue
            if reporte and len(partes) == 1:
                barra = m.bar(ax, 0, v, i, grosor, color)
            else:
                barra = mpatches.Rectangle((desde, i - grosor / 2), v, grosor, fc=color,
                                           ec='none', zorder=3)
                ax.add_patch(barra)
                if molde is not None:
                    barra.set_clip_path(molde)
            barra.set_gid(gid)
            desde += v
        m.text(x_val, yy, valor, tam + 0.2, tinta, weight=peso, ha='right', va='center', on=ax)
        if w_ext:
            m.text(derecha, yy, extras[i], tam - 0.4, st.muted, ha='right', va='center', on=ax)
    return ax, (x0, y_base, x1 - x0, u * n)


def _losses_on_axes(ax, results, filas, de_red: bool, title: str, style: VentPyStyle,
                    figsize, lang: str):
    """The losses on an axes of the caller (or an empty chart): vertical bars, no frame."""
    fig, ax = _axes(ax, figsize, style)
    if not filas:
        _no_data(ax, lang)
        return fig, ax
    if de_red:
        xs = list(range(len(filas)))
        barras = ax.bar(xs, [f[0] for f in filas], width=0.62, color=style.colors['total'],
                        edgecolor=style.bar_edgecolor, linewidth=style.bar_linewidth,
                        label=t("pressure_drop", lang))
        total = sum(abs(b.pressure_drop_pa) for b in results.branches)
        if len(filas) <= 10:
            for barra in barras:
                if barra.get_height() >= 0.08 * total:   # dentro solo si cabe
                    ax.annotate(f"{barra.get_height():.0f}",
                                xy=(barra.get_x() + barra.get_width() / 2, 0), xytext=(0, 4),
                                textcoords='offset points', ha='center', va='bottom',
                                fontsize=style.tick_fontsize, fontweight='bold',
                                color=style.figure_facecolor)
        ax.set_xticks(xs)
        _categorias(ax, style, [f[1] for f in filas])
        acumulado = np.cumsum([f[0] for f in filas]) / total * 100
        ax2 = ax.twinx()
        ax2.plot(xs, acumulado, marker=CIRCLE, linestyle='-', color=style.colors['governing'],
                 label=t("losses.cumulative", lang))
        # Pareto: las dos escalas coinciden (el total de la izquierda es el 100 % de la
        # derecha), así el primer punto cae sobre la punta de la primera barra
        ax.set_ylim(0, 1.06 * total)
        ax2.set_ylim(0, 106)
        ax2.set_ylabel(t("losses.cumulative", lang), fontsize=style.label_fontsize)
        ax2.spines['bottom'].set_visible(False)
        _ticks(ax2, style)
        _cite(fig, results.biblio_ref, style, lang)
    else:
        xs = list(range(len(filas)))
        friccion = [r.pressure_drop_pa * r.r_friction / r.r_total for r in filas]
        choque = [r.pressure_drop_pa * r.r_shock / r.r_total for r in filas]
        ancho = min(0.62, 0.25 + 0.1 * len(filas))   # una sola labor no llena el eje
        ax.bar(xs, friccion, width=ancho, color=style.colors['total'],
               edgecolor=style.bar_edgecolor, linewidth=style.bar_linewidth,
               label=t("losses.friction", lang))
        ax.bar(xs, choque, width=ancho, bottom=friccion, color=style.colors['governing'],
               edgecolor=style.bar_edgecolor, linewidth=style.bar_linewidth,
               label=t("losses.shock", lang))
        ax.set_xticks(xs)
        ax.set_xlim(-0.8, len(filas) - 0.2)
        _categorias(ax, style, [r.airway_id for r in filas])
        ax.legend(fontsize=style.legend_fontsize, handlelength=1.2)
    _style_axes(ax, style, title, '', t("axis.pressure_drop", lang))
    return fig, ax


def _categorias(ax, style: VentPyStyle, nombres: Sequence[str]) -> None:
    """Category names upright while they fit; tilted when there are many or they are long."""
    largo = max((len(n) for n in nombres), default=0)
    if len(nombres) * (largo + 2) <= 70:
        ax.set_xticklabels(nombres)
    else:
        ax.set_xticklabels(nombres, rotation=30, ha='right', rotation_mode='anchor')
    for etiqueta in ax.get_xticklabels():
        etiqueta.set_color(style.text_color)


# =============================================================================
# Esquema de la red
# =============================================================================

_SALIDA = "\0exit"   # copia del nodo raíz donde llega el aire de retorno


def _sentido(b) -> Tuple[str, str]:
    """(from, to) in the actual flow direction."""
    return (b.from_node, b.to_node) if b.q_m3min >= 0 else (b.to_node, b.from_node)


def _ubicar(result, root: str) -> Tuple[Dict[str, Tuple[float, float]], str]:
    """Columns by the longest path from the root following the flow.

    Air returning to the root arrives at a copy of it on the right. Within each
    column, nodes are sorted by the mean height of their predecessors.
    Returns the positions and the root used.
    """
    flechas = [_sentido(b) for b in result.branches]
    nodos = list(dict.fromkeys(n for f in flechas for n in f))
    if root not in nodos:
        root = result.branches[0].from_node
    # Un cruce casi sin flujo no debe encadenar columnas (su sentido es casi azar)
    q_max = max(abs(b.q_m3min) for b in result.branches) or 1.0
    internas = [_sentido(b) for b in result.branches
                if _sentido(b)[1] != root and abs(b.q_m3min) >= 0.01 * q_max]
    capa = {root: 0}
    for _ in range(len(nodos)):   # camino más largo; con ciclos queda acotado
        for a, z in internas:
            if a in capa and capa[a] + 1 > capa.get(z, -1) and capa[a] + 1 < len(nodos):
                capa[z] = capa[a] + 1
    extra = max(capa.values()) + 1
    for n in nodos:
        capa.setdefault(n, extra)   # sin camino desde la raíz siguiendo el flujo
    if any(z == root for _, z in flechas):
        capa[_SALIDA] = max(capa.values()) + 1
    predecesores: Dict[Any, List[Any]] = {}
    for a, z in dict.fromkeys(flechas):
        z = _SALIDA if z == root else z
        # un ramal que salta columnas deja un lugar de paso en cada una: así los nodos
        # de esas columnas se apartan de su trazo
        for c in range(capa[a] + 1, capa[z]):
            paso = (a, z, c)
            capa[paso] = c
            predecesores[paso] = [a]
            a = paso
        predecesores.setdefault(z, []).append(a)
    pos: Dict[Any, Tuple[float, float]] = {}
    for c in sorted(set(capa.values())):
        columna = [n for n in capa if capa[n] == c]
        def altura(n):
            ys = [pos[p][1] for p in predecesores.get(n, []) if p in pos]
            return sum(ys) / len(ys) if ys else 0.0
        columna.sort(key=altura)
        for i, n in enumerate(columna):
            pos[n] = (float(c), i - (len(columna) - 1) / 2)
    return {n: p for n, p in pos.items() if isinstance(n, str)}, root


def _tapa_un_nodo(pos, a: str, z: str, holgura: float = 0.2) -> bool:
    """Does the straight segment a→z pass over another node?"""
    (x1, y1), (x2, y2) = pos[a], pos[z]
    largo2 = (x2 - x1) ** 2 + (y2 - y1) ** 2
    if largo2 == 0:
        return False
    for n, (x, y) in pos.items():
        if n in (a, z):
            continue
        t = ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / largo2
        if 0 < t < 1:
            px, py = x1 + t * (x2 - x1), y1 + t * (y2 - y1)
            if (x - px) ** 2 + (y - py) ** 2 < holgura ** 2:
                return True
    return False


def _formato(v: float) -> str:
    """Branch value next to its name: no decimals from 100 on."""
    return f"{v:.0f}" if abs(v) >= 100 else f"{v:.3g}"


def _tone(colores: Sequence[str], u: float) -> str:
    """Colour at ``u`` (0 to 1) of a ramp through ``colores``; exact at each of them."""
    lugar = min(max(u, 0.0), 1.0) * (len(colores) - 1)
    i = min(int(lugar), len(colores) - 2)
    return _mix(colores[i + 1], colores[i], lugar - i)


def _curve_point(a, c, z, s: float):
    """Point and tangent at ``s`` (0 to 1) of the quadratic curve a → z with control c."""
    punto = tuple((1 - s) ** 2 * a[i] + 2 * s * (1 - s) * c[i] + s ** 2 * z[i] for i in (0, 1))
    tangente = tuple(2 * (1 - s) * (c[i] - a[i]) + 2 * s * (z[i] - c[i]) for i in (0, 1))
    return punto, tangente


def _ramp(m, x: float, y: float, length: float, h0: float, h1: float,
          color: Callable[[float], str], slices: int = 32) -> None:
    """Legend sample on the canvas: a band from ``h0`` to ``h1`` thick, coloured by ``color(u)``."""
    paso = length / (slices + 1)
    for i in range(slices + 1):
        u = i / slices
        xa, xb = x + paso * i, x + paso * (i + 1.15 if i < slices else i + 1)
        ga = (h0 + (h1 - h0) * i / (slices + 1)) / 2
        gb = (h0 + (h1 - h0) * (i + 1) / (slices + 1)) / 2
        m.canvas.add_patch(mpatches.Polygon(
            [(xa, y - ga), (xb, y - gb), (xb, y + gb), (xa, y + ga)], closed=True,
            fc=color(u), ec='none', zorder=4))


def _network_key(m, x: float, y: float, w: float, pieces: Sequence[tuple]) -> float:
    """Legend strip of the network diagram, drawn upwards from its base. Returns its height.

    Each piece is ``('scale', label, low, high, h0, h1, colour function)`` or
    ``('mark', kind, label, colour)`` with kind 'dash', 'line' or 'fan'. Pieces that
    do not fit in ``w`` go to another row.
    """
    st, k = m.style, m.k
    largo, alto_fila = 0.62, 0.36
    anchos = []
    for pieza in pieces:
        if pieza[0] == 'scale':
            _, rotulo, bajo, alto = pieza[:4]
            muestra = m.measure(bajo, 6.2) + 0.07 + largo + (
                0.07 + m.measure(alto, 6.2) if alto else 0.0)
            anchos.append(max(m.measure(rotulo, 5.8), muestra))
        else:
            anchos.append(0.27 + m.measure(pieza[2], 6.2))
    lugares, cx, fila = [], x, 0
    for ancho in anchos:
        if cx > x and cx + ancho > x + w:
            cx, fila = x, fila + 1
        lugares.append((cx, fila))
        cx += ancho + 0.24
    filas = fila + 1
    for pieza, (px, fila) in zip(pieces, lugares):
        base = y + alto_fila * (filas - 1 - fila)
        if pieza[0] == 'scale':
            _, rotulo, bajo, alto, h0, h1, color = pieza
            m.text(px, base + 0.24, rotulo, 5.8, st.muted, va='center')
            izq = m.text(px, base + 0.08, bajo, 6.2, st.text, va='center')
            desde = px + m.width(izq) + 0.07
            _ramp(m, desde, base + 0.08, largo, h0, h1, color)
            if alto:
                m.text(desde + largo + 0.07, base + 0.08, alto, 6.2, st.text, va='center')
            continue
        _, tipo, rotulo, color = pieza
        yc = base + 0.08
        if tipo == 'fan':
            m.icon('fan', px + 0.09, yc, 0.17, color)
        else:
            m.canvas.plot([px, px + 0.22], [yc, yc], color=color, linewidth=2.2 * k,
                          linestyle=(0, (2.2, 1.4)) if tipo == 'dash' else '-', zorder=4)
        m.text(px + 0.27, yc, rotulo, 6.2, st.text, va='center')
    return alto_fila * filas


_COLOR_BY = {
    'velocity': ('axis.velocity_mpm', lambda b: b.velocity_mps * 60 if b.velocity_mps > 0 else None),
    'q': ('axis.airflow', lambda b: abs(b.q_m3min)),
    'pressure': ('axis.pressure_drop', lambda b: abs(b.pressure_drop_pa)),
}


@_styled
def plot_network(
    result: Any,
    coordinates: Optional[Dict[str, Tuple[float, float]]] = None,
    color_by: str = "velocity",
    root: Optional[str] = None,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (12, 8),
    ax: Optional[Any] = None,
    *,
    lang: str = "en",
) -> Tuple[Any, Any]:
    """Diagram of the solved network.

    The width of each branch follows its airflow and the arrow points in the flow direction.
    The color follows ``color_by`` (``velocity``, ``q`` or ``pressure``); a branch without an
    area (unknown velocity) is grey. A branch with warnings is dashed, with its name in red.
    Without ``coordinates``, nodes go in columns following the flow from ``root``, and air
    returning to ``root`` arrives at a copy of it on the right. Without ``root``, the node
    named "surface" or "superficie" is used, or else the start of the first branch.

    The diagram comes in the frame of the style's theme, with the scales under it and
    the total airflow, the size of the network and whether it converged beside it
    (report) or in the header (editorial). With ``ax`` there is no frame: the diagram
    and a colour bar, on that axes.
    """
    if color_by not in _COLOR_BY:
        raise ValueError(f"color_by must be one of {sorted(_COLOR_BY)}")
    if title is None:
        title = t("network.title", lang)
    ramales = list(result.branches)
    if not ramales:
        fig, ax = _axes(ax, figsize, style)
        _no_data(ax, lang)
        return fig, ax
    nodos = {n for b in ramales for n in (b.from_node, b.to_node)}
    if root is not None and root not in nodos:
        raise ValueError(f"root '{root}' is not a node of the network")
    con_raiz = root is not None
    if root is None:
        # el nodo de superficie se reconoce con su nombre en cualquiera de los dos idiomas
        nombres = [textos["network.root"] for textos in TEXTS.values()]
        root = next((n for n in nombres if n in nodos), nombres[0])
        con_raiz = root in nodos
    raiz = None
    if coordinates is not None:
        faltan = sorted(n for n in nodos if n not in coordinates)
        if faltan:
            raise ValueError("missing coordinates for nodes " +
                             ", ".join(f"'{n}'" for n in faltan))
        pos = {n: tuple(coordinates[n]) for n in nodos}
    else:
        pos, raiz = _ubicar(result, root)

    def extremos(b):
        a, z = _sentido(b)
        return a, (_SALIDA if z == raiz and _SALIDA in pos else z)

    etiqueta, valor = _COLOR_BY[color_by]
    etiqueta = t(etiqueta, lang)
    valores = {b.branch_id: valor(b) for b in ramales}
    # Ramales paralelos entre el mismo par de puntos dibujados: cada uno con su curvatura
    grupos: Dict[frozenset, List[Any]] = {}
    for b in ramales:
        grupos.setdefault(frozenset(extremos(b)), []).append(b)
    if not result.converged:
        title += t("network.not_converged", lang)
    if ax is not None:
        return _network_on_axes(ax, result, pos, raiz, extremos, grupos, valores, etiqueta,
                                title, style, lang)

    reporte = style.theme == 'report'
    conocidos = [v for v in valores.values() if v is not None]
    v_min, v_max = (min(conocidos), max(conocidos)) if conocidos else (0.0, 0.0)
    caudales = [abs(b.q_m3min) for b in ramales]
    q_min, q_max = min(caudales), max(caudales) or 1.0
    entrada = raiz if raiz is not None else (root if root in nodos else ramales[0].from_node)
    salidas: Dict[str, float] = {}
    for b in ramales:
        salidas[_sentido(b)[0]] = salidas.get(_sentido(b)[0], 0.0) + abs(b.q_m3min)
    # sin raíz dada, el total es el del nodo por el que pasa más aire: no depende del orden
    q_total = salidas.get(entrada, 0.0) if con_raiz else max(salidas.values())
    nodo_total = entrada if con_raiz else max(salidas, key=salidas.get)
    con_ventilador = {b.branch_id for b in ramales if b.fan_pressure_pa > 0}
    con_aviso = {b.branch_id for b in ramales if len(b.warnings) > 0}

    def grosor(q: float) -> float:
        """Line width of a branch, in design points."""
        return (1.4 + 5.0 * abs(q) / q_max) * (1.0 if len(ramales) <= 8 else 0.8)

    def pintar(m):
        st, k = m.style, m.k
        f = k / m.scale                       # pulgadas de diseño por punto de letra, × 72
        x, y, w, h = m.body
        fondo = st.surface if reporte else st.background
        rojo = st.status_colors['deficit']
        rampa = st.altitude_colors

        def tono(v):
            if v is None:
                return st.neutral
            return _tone(rampa, (v - v_min) / (v_max - v_min) if v_max > v_min else 1.0)

        if reporte:
            m.box(x, y, w, h)
        dentro = 0.16 if reporte else 0.0

        # Leyenda de escalas, bajo el esquema
        piezas = []
        en_pulgadas = f / 72
        if conocidos:
            por_caudal = color_by == 'q'
            desde, hasta = (grosor(q_min), grosor(q_max)) if por_caudal else (5.0, 5.0)
            igual = v_max <= v_min
            piezas.append(('scale', etiqueta, _figure_text(v_min),
                           "" if igual else _figure_text(v_max), desde * en_pulgadas,
                           hasta * en_pulgadas,
                           (lambda u: tono(v_max)) if igual else (lambda u: _tone(rampa, u))))
        if color_by != 'q' or not conocidos:
            piezas.append(('scale', t("axis.airflow", lang), _figure_text(q_min),
                           "" if q_max <= q_min else _figure_text(q_max),
                           grosor(q_min) * en_pulgadas, grosor(q_max) * en_pulgadas,
                           lambda u: st.neutral_strong))
        if con_ventilador:
            piezas.append(('mark', 'fan', t("network.fan", lang), st.accent))
        if con_aviso:
            piezas.append(('mark', 'dash', t("network.warned", lang), rojo))
        if any(v is None for v in valores.values()):
            piezas.append(('mark', 'line', t("network.no_area", lang), st.neutral))
        franja = _network_key(m, x + dentro + 0.04, y + (0.12 if reporte else 0.02),
                              w - 2 * dentro - 0.08, piezas) + (0.16 if reporte else 0.1)
        m.rule(x + dentro, x + w - dentro, y + franja,
               st.background if reporte else st.grid_color, 0.9)

        # Zona del esquema y lugar de cada nodo, en pulgadas de diseño
        ex, ey, ew, eh = x + dentro, y + franja + 0.06, w - 2 * dentro, h - franja - 0.12
        eje = m.axes(ex, ey, ew, eh)
        eje.set_axis_off()
        xs, ys = [p[0] for p in pos.values()], [p[1] for p in pos.values()]
        columnas = len({round(px, 6) for px in xs})

        def nodos_a(letra):
            alto_n = 0.5 * letra * 1.25 * en_pulgadas + 0.008 * letra
            return alto_n, {n: max(m.measure(raiz if n == _SALIDA else n, letra,
                                             weight='bold') / 2 + 0.0115 * letra, alto_n)
                            for n in pos}

        # con muchas columnas, nodos y nombres se achican (hasta 5.6 pt)
        letra = 7.0
        alto_n, medio = nodos_a(letra)
        paso_x = (ew - 2 * max(medio.values())) / max(columnas - 1, 1)
        letra *= min(1.0, max(0.8, paso_x / 0.62))
        chica = letra / 7.0
        alto_n, medio = nodos_a(letra)
        mx, my = max(medio.values()) + 0.06, alto_n + 0.28

        def limites(valores_eje, margen, largo):
            bajo, alto = min(valores_eje), max(valores_eje)
            if alto <= bajo:
                return bajo - 1.0, alto + 1.0
            extra = margen * (alto - bajo) / max(largo - 2 * margen, 0.2 * largo)
            return bajo - extra, alto + extra

        sitio = pos
        x0, x1 = limites(xs, mx, ew)
        cols = sorted(set(xs))
        if coordinates is None and len(cols) > 1:
            # columnas a igual distancia entre bordes de nodos, no entre centros: un
            # nombre largo no se come la flecha que le llega
            semi = [max(medio[n] for n in pos if pos[n][0] == c) for c in cols]
            tramo = ew - 0.12 - semi[0] - semi[-1]
            hueco = (tramo - sum(a + b for a, b in zip(semi, semi[1:]))) / (len(cols) - 1)
            if hueco > 0.1:
                nuevo = {cols[0]: 0.0}
                for c, antes, a, b in zip(cols[1:], cols, semi, semi[1:]):
                    nuevo[c] = nuevo[antes] + a + b + hueco
                sitio = {n: (nuevo[px], py) for n, (px, py) in pos.items()}
                x0, x1 = -(0.06 + semi[0]), tramo + 0.06 + semi[-1]
        y0, y1 = limites(ys, my, eh)
        eje.set_xlim(x0, x1)
        eje.set_ylim(y0, y1)
        lugar = {n: (ex + (px - x0) / (x1 - x0) * ew, ey + (py - y0) / (y1 - y0) * eh)
                 for n, (px, py) in sitio.items()}
        niveles = len({round(py, 6) for py in ys})
        flecha_max = 0.36 * eh if niveles == 1 else 0.3 * (eh - 2 * my) / (niveles - 1)

        # Ramales: flecha en el sentido del flujo, grosor por caudal y color por valor
        trazos = {}
        for grupo in grupos.values():
            canonico = extremos(grupo[0])
            a0, z0 = lugar[canonico[0]], lugar[canonico[1]]
            cuerda = math.hypot(z0[0] - a0[0], z0[1] - a0[1]) or 1.0
            tope = min(0.55, 2 * flecha_max / cuerda)
            for i, b in enumerate(grupo):
                rad = (2 * i / (len(grupo) - 1) - 1) * tope if len(grupo) > 1 else 0.0
                a, z = extremos(b)
                if (a, z) != canonico:
                    rad = -rad   # misma curvatura vista desde el par canónico
                if rad == 0 and _tapa_un_nodo(lugar, a, z, 0.2):
                    rad = max(min(0.3, tope), 0.12)
                pa, pz = lugar[a], lugar[z]
                dx, dy = pz[0] - pa[0], pz[1] - pa[1]
                control = ((pa[0] + pz[0]) / 2 + rad * dy, (pa[1] + pz[1]) / 2 - rad * dx)
                ancho = grosor(b.q_m3min)

                def borde(nodo, hacia):
                    """Distance from the centre of a node to its edge, towards a point."""
                    ux, uy = hacia[0] - lugar[nodo][0], hacia[1] - lugar[nodo][1]
                    largo = math.hypot(ux, uy) or 1.0
                    sa, sb = medio[nodo], alto_n
                    return sa * sb / math.hypot(sb * ux / largo, sa * uy / largo)

                flecha = mpatches.FancyArrowPatch(
                    sitio[a], sitio[z], connectionstyle=f"arc3,rad={rad}",
                    arrowstyle='-|>,head_length=0.5,head_width=0.26',
                    mutation_scale=(8 + 1.5 * ancho) * k,
                    shrinkA=(borde(a, control) * 72 * m.scale + 1.5 * k),
                    shrinkB=(borde(z, control) * 72 * m.scale + 2.5 * k),
                    linewidth=ancho * k, color=tono(valores[b.branch_id]),
                    linestyle='--' if b.branch_id in con_aviso else '-', zorder=2)
                flecha.set_gid(b.branch_id)
                eje.add_patch(flecha)
                trazos[b.branch_id] = (pa, control, pz, rad, ancho)

        # Nodos: una píldora con su nombre; la entrada y su copia de salida, llenas
        ocupados = []
        for n, (px, py) in lugar.items():
            nombre = raiz if n == _SALIDA else n
            es_raiz = nombre == entrada
            sa = medio[n]
            caja = m.box(px - sa, py - alto_n, 2 * sa, 2 * alto_n,
                         st.primary if es_raiz else st.background, r=alto_n, z=3, on=eje)
            caja.set_edgecolor(st.primary)
            caja.set_linewidth(1.3 * chica * k)
            eje.text(sitio[n][0], sitio[n][1], nombre, ha='center', va='center',
                     fontsize=letra * k, zorder=5,
                     color=m.ink(st.primary) if es_raiz else st.primary,
                     **m.font('bold', s=nombre))
            ocupados.append((px - sa - 0.03, py - alto_n - 0.03, px + sa + 0.03,
                             py + alto_n + 0.03))

        # Nombre y valor de cada ramal: junto a su trazo, donde no pisen nada
        from matplotlib import patheffects
        halo = [patheffects.withStroke(linewidth=2.4 * k, foreground=fondo)]
        en_linea = len(ramales) > 8
        muestras = {}
        for i, (pa, c, pz, _, _) in trazos.items():     # un punto cada 0.05 pulgadas
            cuantos = max(8, int(math.dist(pa, pz) / 0.05))
            muestras[i] = [_curve_point(pa, c, pz, j / cuantos)[0] for j in range(1, cuantos)]
        # primero los ramales cortos, que tienen menos sitio donde elegir
        for b in sorted(ramales, key=lambda r: math.dist(trazos[r.branch_id][0],
                                                         trazos[r.branch_id][2])):
            pa, control, pz, rad, ancho = trazos[b.branch_id]
            v = valores[b.branch_id]
            fan = b.branch_id in con_ventilador
            # si no hay dónde ponerlo sin pisar otro texto, el rótulo se achica
            for menor in (1.0, 0.85, 0.72):
                t_nombre, t_valor = 6.8 * chica * menor, 6.2 * chica * menor
                w_nombre = m.measure(b.branch_id, t_nombre, weight='bold') + (0.17 if fan else 0.0)
                w_valor = m.measure(_figure_text(v), t_valor) if v is not None else 0.0
                if en_linea:
                    w_bloque = w_nombre + (0.06 + w_valor if w_valor else 0.0)
                    h_bloque = 0.13 * chica * menor
                else:
                    w_bloque = max(w_nombre, w_valor)
                    h_bloque = (0.27 if w_valor else 0.13) * chica * menor
                medio_b = 0.07 * chica * menor            # del centro del bloque a cada renglón
                mejor = None
                for s in (0.5, 0.38, 0.62, 0.28, 0.72, 0.2, 0.8):
                    (cx, cy), (tx, ty) = _curve_point(pa, control, pz, s)
                    largo = math.hypot(tx, ty) or 1.0
                    nx, ny = -ty / largo, tx / largo
                    # primero hacia afuera de la curva; en un tramo recto, hacia arriba
                    afuera = (rad * (pz[1] - pa[1]), -rad * (pz[0] - pa[0])) if rad else (0.0, 1.0)
                    if nx * afuera[0] + ny * afuera[1] < 0 or (not rad and ny == 0 and nx < 0):
                        nx, ny = -nx, -ny
                    for lado, lejos in ((1, 0.0), (-1, 0.0), (1, 0.13), (-1, 0.13), (1, 0.26),
                                        (-1, 0.26), (1, 0.39), (-1, 0.39)):
                        d = ancho * en_pulgadas / 2 + 0.035 + lejos + abs(nx) * w_bloque / 2 + (
                            abs(ny) * h_bloque / 2)
                        # cuanto más lejos de su trazo, peor se lee de quién es
                        lejania = 15 * (d - ancho * en_pulgadas / 2 - 0.035 - h_bloque / 2)
                        bx, by = cx + lado * nx * d, cy + lado * ny * d
                        caja = (bx - w_bloque / 2 - 0.02, by - h_bloque / 2 - 0.01,
                                bx + w_bloque / 2 + 0.02, by + h_bloque / 2 + 0.01)
                        # pisar otro texto pesa mucho más que cruzar un trazo
                        choques = 1000 * sum(caja[0] < o[2] and o[0] < caja[2] and caja[1] < o[3]
                                           and o[1] < caja[3] for o in ocupados)
                        choques += sum(caja[0] < qx < caja[2] and caja[1] < qy < caja[3]
                                       for otro, puntos in muestras.items()
                                       if otro != b.branch_id for qx, qy in puntos)
                        if not (ex <= caja[0] and caja[2] <= ex + ew and ey <= caja[1]
                                and caja[3] <= ey + eh):
                            choques += 1000
                        if mejor is None or choques + lejania < mejor[0]:
                            mejor = (choques + lejania, bx, by, caja)
                if mejor[0] < 1000:
                    break
            _, bx, by, caja = mejor
            ocupados.append(caja)
            aviso = b.branch_id in con_aviso
            # nombre sobre valor; en una red grande, uno al lado del otro
            y_nombre = by + (medio_b if w_valor and not en_linea else 0.0)
            x_nombre = bx - (w_bloque - w_nombre) / 2 if en_linea else bx
            m.text(x_nombre + (0.085 if fan else 0.0), y_nombre, b.branch_id, t_nombre,
                   rojo if aviso else st.text, weight='bold' if aviso else 'semibold',
                   ha='center', va='center', on=eje, zorder=6, path_effects=halo)
            if fan:
                m.icon('fan', x_nombre - w_nombre / 2 + 0.06, y_nombre, 0.13, st.accent)
            if v is not None and en_linea:
                m.text(bx + w_bloque / 2, by, _figure_text(v), t_valor, st.muted, ha='right',
                       va='center', on=eje, zorder=6, path_effects=halo)
            elif v is not None:
                m.text(bx, by - medio_b, _figure_text(v), t_valor, st.muted, ha='center',
                       va='center', on=eje, zorder=6, path_effects=halo)

        if not reporte:
            _corner_stat(m, t("network.total", lang), thousands(q_total), "m³/min", hechos)
            return
        estado = ((t("network.converged", lang), st.ok) if result.converged
                  else (t("network.failed", lang), st.alert))
        if ancha:
            _corner_block(m, t("network.total", lang), thousands(q_total), "m³/min")
            m.pill(x + w - dentro - 0.06, y + 0.2, estado[0], estado[1], ha='right')
            return
        # Panel lateral: el caudal total y la ficha de la solución
        sx, sy, sw, sh = m.side
        alto = min(1.05, 0.42 * (sh - 0.1))
        m.stat(sx, sy + sh - alto, sw, alto, t("network.total", lang),
               [(thousands(q_total), "m³/min")], [t("network.leaves", lang, node=nodo_total)],
               big=22 * min(1.0, alto / 1.05))
        ficha = [(t("network.branches", lang), str(len(ramales))),
                 (t("network.nodes", lang), str(len(nodos))),
                 (t("network.meshes", lang), str(result.mesh_count)),
                 (t("network.iterations", lang), str(result.iterations)),
                 (t("network.residual", lang), f"{result.max_residual_m3min:.2g} m³/min")]
        if con_aviso:
            ficha.append((t("network.warnings", lang), str(len(con_aviso))))
        ficha.append((t("network.status", lang), estado))
        m.table(sx, sy, sw, sh - alto - 0.1, ficha)

    bajada = (t("network.subtitle_q", lang) if color_by == 'q' else
              t("network.subtitle", lang, what=t(f"network.by.{color_by}", lang)))
    # con muchas columnas el esquema necesita todo el ancho: sin panel lateral
    ancha = reporte and len({p[0] for p in pos.values()}) > 6
    hechos = t("network.facts", lang, branches=len(ramales), nodes=len(nodos),
               iterations=result.iterations)
    if ancha:
        bajada += "  ·  " + hechos
    m = Frame(style, figsize, pintar, eyebrow=t("network.eyebrow", lang), title=title,
              subtitle=bajada, lang=lang, cite=result.biblio_ref,
              side=_SIDE if reporte and not ancha else 0.0,
              corner=1.5 if ancha or not reporte else 0.0)
    return m.fig, m.ax


def _network_on_axes(ax, result, pos, raiz, extremos, grupos, valores, etiqueta: str,
                     title: str, style: VentPyStyle, lang: str = "en"):
    """The network on an axes of the caller: the diagram and a colour bar, no frame."""
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import LinearSegmentedColormap, Normalize

    fig = ax.figure
    fondo = style.axes_facecolor
    conocidos = [v for v in valores.values() if v is not None]
    norma = Normalize(min(conocidos), max(conocidos)) if conocidos else Normalize(0, 1)
    if conocidos and norma.vmin == norma.vmax:
        norma = Normalize(norma.vmin - 1, norma.vmax + 1)
    # un solo tono, de claro a oscuro: se lee igual impreso en grises
    mapa = LinearSegmentedColormap.from_list('ventpy', style.altitude_colors)
    q_max = max(abs(b.q_m3min) for b in result.branches) or 1.0
    rojo = style.status_colors['deficit']

    for grupo in grupos.values():
        canonico = extremos(grupo[0])
        for k, b in enumerate(grupo):
            rad = (k - (len(grupo) - 1) / 2) * 0.35
            a, z = extremos(b)
            if (a, z) != canonico:
                rad = -rad   # misma curvatura vista desde el par canónico
            if rad == 0 and _tapa_un_nodo(pos, a, z):
                rad = 0.3
            v = valores[b.branch_id]
            color = style.neutral if v is None else mapa(norma(v))
            con_aviso = len(b.warnings) > 0
            flecha = mpatches.FancyArrowPatch(
                pos[a], pos[z], connectionstyle=f"arc3,rad={rad}", arrowstyle='-|>',
                mutation_scale=18, shrinkA=14, shrinkB=14,
                linewidth=1.5 + 5 * abs(b.q_m3min) / q_max, color=color,
                linestyle='--' if con_aviso else '-', zorder=2)
            flecha.set_gid(b.branch_id)
            ax.add_patch(flecha)
            (x1, y1), (x2, y2) = pos[a], pos[z]
            # Recto: la etiqueta va 9 pt a un costado (en puntos: no depende de la escala)
            horizontal = abs(x2 - x1) >= abs(y2 - y1)
            desvio = (0, 0) if rad else ((0, 9) if horizontal else (9, 0))
            centro = ((x1 + x2) / 2 + 0.5 * rad * (y2 - y1), (y1 + y2) / 2 - 0.5 * rad * (x2 - x1))
            ax.annotate(b.branch_id, xy=centro, xytext=desvio, textcoords='offset points',
                        fontsize=8, ha='center', va='center', zorder=4,
                        color=rojo if con_aviso else style.text_color,
                        fontweight='bold' if con_aviso else 'normal',
                        bbox=dict(boxstyle='round,pad=0.15', facecolor=fondo, alpha=0.85,
                                  edgecolor=rojo if con_aviso else 'none'))
            if v is not None:
                # el valor que da el color, bajo el nombre: el esquema se lee sin la escala
                ax.annotate(_formato(v), xy=centro,
                            # recto: al otro lado de la línea; curvo: más afuera que el nombre
                            xytext=(desvio[0], 10 if rad * (x2 - x1) < 0 else -10),
                            textcoords='offset points', fontsize=7.5, ha='center',
                            va='center', zorder=4, color=style.muted_text_color,
                            bbox=dict(boxstyle='round,pad=0.1', facecolor=fondo, alpha=0.85,
                                      edgecolor='none'))

    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    ax.scatter(xs, ys, s=340, color=fondo, edgecolors=style.colors['total'], linewidths=1.4,
               zorder=3)
    for n, (x, y) in pos.items():
        ax.text(x, y, raiz if n == _SALIDA else n, ha='center', va='center', fontsize=8,
                fontweight='bold', zorder=5, color=style.colors['total'])
    margen_x = max(0.5, 0.1 * (max(xs) - min(xs)))
    margen_y = max(0.6, 0.15 * (max(ys) - min(ys)))
    ax.set_xlim(min(xs) - margen_x, max(xs) + margen_x)
    ax.set_ylim(min(ys) - margen_y, max(ys) + margen_y)
    ax.set_xticks([])
    ax.set_yticks([])
    for borde in ax.spines.values():   # es un esquema, no un gráfico con ejes
        borde.set_visible(False)
    if conocidos:
        barra = fig.colorbar(ScalarMappable(norm=norma, cmap=mapa), ax=ax, shrink=0.6,
                             aspect=18, pad=0.02)
        barra.set_label(etiqueta, fontsize=style.label_fontsize)
        barra.outline.set_visible(False)
        _ticks(barra.ax, style)
    _title(ax, style, title)
    _cite(fig, result.biblio_ref, style, lang)
    return fig, ax


# =============================================================================
# Perfil de presión
# =============================================================================


@_styled
def plot_pressure_profile(
    result: Any,
    path: Sequence[str],
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (10, 6),
    ax: Optional[Any] = None,
    *,
    lang: str = "en",
) -> Tuple[Any, Any]:
    """Cumulative pressure along a path of nodes (0 at the first one).

    Each segment subtracts its drop in the path direction and adds its fan pressure.
    Between two nodes with several branches, the one with the largest airflow is taken.

    The chart comes in the frame of the style's theme; the legs with a fan are drawn in
    the accent colour and the largest pressure of the path (the lowest one when the
    path only loses pressure) is called out. With ``ax`` there is no frame.
    """
    if len(path) < 2:
        raise ValueError("the path needs at least two nodes")
    if title is None:
        title = t("profile.title", lang)
    if not getattr(result, "converged", True):
        title += t("network.not_converged", lang)
    acumulado, con_fan = [0.0], []
    for a, z in zip(path[:-1], path[1:]):
        candidatos = [b for b in result.branches if {b.from_node, b.to_node} == {a, z}]
        if not candidatos:
            raise ValueError(f"no branch between '{a}' and '{z}'")
        b = max(candidatos, key=lambda c: abs(c.q_m3min))
        signo = 1.0 if (b.from_node, b.to_node) == (a, z) else -1.0
        acumulado.append(acumulado[-1] + signo * (b.fan_pressure_pa - b.pressure_drop_pa))
        con_fan.append(b.fan_pressure_pa > 0)
    if ax is not None:
        return _profile_on_axes(ax, result, path, acumulado, title, style, lang)

    reporte = style.theme == 'report'
    nodos = list(path)
    n = len(nodos)
    xs = list(range(n))
    i_max = max(xs, key=lambda i: acumulado[i])
    i_min = min(xs, key=lambda i: acumulado[i])
    sube = acumulado[i_max] >= -acumulado[i_min]     # la cifra clave: el mayor apartamiento
    clave, otra = (i_max, i_min) if sube else (i_min, i_max)
    bajo, alto = acumulado[i_min], acumulado[i_max]
    rango = (alto - bajo) or 1.0
    caidas = [acumulado[i] - acumulado[i + 1] for i in range(n - 1)]
    i_caida = max(range(n - 1), key=lambda i: caidas[i])
    inclinar = n * (max(len(s) for s in nodos) + 2) > 48

    def cifra(i):
        return thousands(round(acumulado[i]) + 0)

    def pintar(m):
        st, k = m.style, m.k
        x, y, w, h = m.body
        fondo = st.surface if reporte else st.background
        pie = 0.42 + (0.2 if inclinar else 0.0)
        muestras = [(t("profile.line", lang), st.primary, 'line')]
        if any(con_fan):
            muestras.append((t("profile.fan_leg", lang), st.accent, 'line'))
        if reporte:
            m.box(x, y, w, h)
            filas = m.key(x + 0.2, y + h - 0.2, muestras, w - 0.4)
            eje = m.axes(x + 0.55, y + pie, w - 0.55 - 0.22, h - pie - 0.22 - 0.17 * filas)
            holgura = 0.24
        else:
            ancho = sum(0.28 + m.measure(s, 6.4) + 0.2 for s, _, _ in muestras) - 0.2
            m.key(x + w - ancho - 0.06, y + h - 0.1, muestras, ancho + 0.3)
            eje = m.axes(x + 0.42, y + pie, w - 0.42 - 0.12, h - pie - 0.3)
            holgura = 0.46
        eje.set_xlim(-0.4, n - 0.6)
        eje.set_ylim(bajo - rango * (holgura if not sube else 0.16 if bajo < 0 else 0.05),
                     alto + rango * (holgura if sube else 0.16))
        m.style_axes(eje, t("profile.node_axis", lang), t("profile.pressure_axis", lang))
        eje.spines['bottom'].set_visible(False)
        eje.tick_params(axis='x', length=0)
        eje.set_xticks(xs)
        eje.set_xticklabels(nodos, **(dict(rotation=30, ha='right', rotation_mode='anchor')
                                      if inclinar else {}))
        for marca in eje.get_xticklabels():
            marca.set_color(st.text)

        eje.plot(xs, acumulado, linestyle='-', color=st.primary, linewidth=2.4 * k, zorder=3,
                 solid_joinstyle='round', label=t("profile.line", lang))
        eje.fill_between(xs, 0, acumulado, color=st.primary, alpha=0.08, linewidth=0, zorder=1)
        eje.axhline(0, color=st.text if not reporte else st.muted, linewidth=0.8 * k, zorder=2)
        for i, fan in enumerate(con_fan):
            if fan:
                eje.plot(xs[i:i + 2], acumulado[i:i + 2], color=st.accent, linewidth=2.8 * k,
                         solid_capstyle='round', zorder=3.2)
        eje.plot(xs, acumulado, marker=CIRCLE, linestyle='none', markersize=5 * k,
                 markerfacecolor=fondo, markeredgecolor=st.primary, markeredgewidth=1.3 * k,
                 zorder=4, clip_on=False)
        color_clave = st.accent
        eje.plot([clave], [acumulado[clave]], marker=CIRCLE, linestyle='none',
                 markersize=8.5 * k, color=color_clave, markeredgecolor=fondo,
                 markeredgewidth=1.5 * k, zorder=6, clip_on=False)

        # Lectura de cada nodo (con muchos, solo los extremos y el último)
        from matplotlib import patheffects
        halo = [patheffects.withStroke(linewidth=2.4 * k, foreground=fondo)]
        for i in (xs if n <= 9 else sorted({otra, n - 1})):
            if i == clave:
                continue
            arriba = acumulado[i] > -0.5
            eje.annotate(cifra(i), xy=(i, acumulado[i]), xytext=(0, (7 if arriba else -7) * k),
                         textcoords='offset points', ha='center',
                         va='bottom' if arriba else 'top', fontsize=6.2 * k, color=st.text,
                         zorder=5, path_effects=halo, **m.font())
        rotulo = t("profile.max" if sube else "profile.min", lang)
        if reporte:
            m.tag(eje, f"{cifra(clave)} Pa", (clave, acumulado[clave]), color_clave,
                  offset=(0, 13 if sube else -13), size=6.6)
        else:
            cx = min(max(clave, -0.4 + 0.16 * n), n - 0.6 - 0.16 * n)
            y_lim = eje.get_ylim()[1 if sube else 0]
            lectura = t("profile.reading", lang, p=cifra(clave), node=nodos[clave])
            eje.annotate(rotulo, (clave, acumulado[clave]), xytext=(cx, y_lim),
                         ha='center', va='top' if sube else 'bottom', fontsize=9.2 * k,
                         color=m.legible(color_clave), **m.font('bold', serif=True),
                         arrowprops=dict(arrowstyle='-', color=st.text, linewidth=0.6 * k,
                                         shrinkA=(14 if sube else 2) * k, shrinkB=6 * k,
                                         relpos=(0.5, 0 if sube else 1)))
            eje.annotate(lectura, (cx, y_lim), xytext=(0, (-13 if sube else -11) * k),
                         textcoords='offset points', ha='center', va='top',
                         fontsize=8.0 * k, color=st.text, **m.font())
            return

        # Panel lateral: la presión que se busca y la ficha del recorrido
        sx, sy, sw, sh = m.side
        alto_b = min(1.05, 0.42 * (sh - 0.1))
        m.stat(sx, sy + sh - alto_b, sw, alto_b, rotulo, [(cifra(clave), "Pa")],
               [t("profile.at", lang, node=nodos[clave])], big=22 * min(1.0, alto_b / 1.05))
        ficha = [(t("profile.min" if sube else "profile.max", lang), f"{cifra(otra)} Pa")]
        if caidas[i_caida] > 0:
            ficha += [(t("losses.largest_drop", lang),
                       f"{thousands(round(caidas[i_caida]))} Pa"),
                      (t("profile.leg", lang), f"{nodos[i_caida]} → {nodos[i_caida + 1]}")]
        ficha += [(t("profile.end", lang), f"{cifra(n - 1)} Pa"),
                  (t("profile.legs", lang), str(n - 1))]
        m.table(sx, sy, sw, sh - alto_b - 0.1, ficha)

    m = Frame(style, figsize, pintar, eyebrow=t("network.eyebrow", lang), title=title,
              subtitle=t("profile.subtitle", lang), lang=lang, cite=result.biblio_ref,
              side=_SIDE if reporte else 0.0)
    return m.fig, m.ax


def _profile_on_axes(ax, result, path, acumulado, title: str, style: VentPyStyle, lang: str):
    """The pressure profile on an axes of the caller: the line and its values, no frame."""
    fig = ax.figure
    xs = list(range(len(path)))
    ax.plot(xs, acumulado, marker=CIRCLE, linestyle='-', color=style.colors['total'],
            linewidth=2, markersize=7)
    ax.fill_between(xs, 0, acumulado, color=style.colors['total'], alpha=0.08, linewidth=0)
    ax.axhline(0, color=style.axis_color, linewidth=0.8)
    if len(path) <= 12:
        for x, p in zip(xs, acumulado):
            arriba = p > -0.5
            _halo(ax.annotate(f"{round(p) + 0:d}", xy=(x, p), xytext=(0, 8 if arriba else -8),
                              textcoords='offset points', ha='center',
                              va='bottom' if arriba else 'top', fontsize=style.tick_fontsize,
                              color=style.text_color), style)
    ax.set_xticks(xs)
    ax.set_xticklabels(list(path))
    for etiqueta in ax.get_xticklabels():
        etiqueta.set_color(style.text_color)
    _style_axes(ax, style, title, t("profile.node_axis", lang), t("profile.pressure_axis", lang))
    ax.spines['bottom'].set_visible(False)
    ax.margins(y=0.15)
    _cite(fig, result.biblio_ref, style, lang)
    return fig, ax


__all__ = [
    'plot_system_curves',
    'plot_pressure_losses',
    'plot_network',
    'plot_pressure_profile',
]
