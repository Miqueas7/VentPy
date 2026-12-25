"""Fan charts (operating point, altitude) and duct selection chart."""

from __future__ import annotations

import math
import textwrap
import warnings
from typing import Any, List, Optional, Sequence, Tuple

from .._ventpy_core import FanCalculator, calculate_density_kg_m3
from ._base import (
    DEFAULT_STYLE,
    VentPyStyle,
    _check_numpy,
    _cite,
    _mix,
    _reference,
    _spread,
    _style_axes,
    _styled,
    _title,
    mpatches,
    np,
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
    stall_margin: Optional[float] = None,
    *,
    lang: str = "en",
) -> Tuple[Any, Any]:
    """Fan curve (catalog and site density), system curve and operating point.

    Without ``r_system_ns2m8`` the resistance comes from the point itself: R = P / (Q/60)².
    ``stall_margin`` is the margin required above the peak airflow; by default it is the one
    the calculation used (``result.stall_margin_required``). The
    actual margin of the point (``result.stall_margin_actual``) is shown next to it.

    The chart comes in the frame of the style's theme (report: a card and a side panel
    with the reading of the point; editorial: a ruled sheet with the curves named at
    their ends). With ``ax`` there is no frame: only the curves, on that axes.
    """
    _check_numpy()
    if stall_margin is None:   # the margin of the calculation, so the limit matches stall_ok
        stall_margin = getattr(result, "stall_margin_required", 0.10)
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
              lang=lang, cite=result.biblio_ref, side=1.62 if reporte else 0.0,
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
    _cite(fig, result.biblio_ref, style, lang)
    return fig, ax


_FAN_LAWS = "McPherson (2009), Ch. 10 'Fans': eq. 10.28 (fan laws, density)"


def _ramp(colors: Sequence[str], n: int) -> List[str]:
    """``n`` tones spread along ``colors`` (light to dark); a single one is the darkest."""
    from matplotlib.colors import to_hex
    tonos = [to_hex(c) for c in colors]
    if n <= 1 or len(tonos) == 1:
        return [tonos[-1]] * n
    salida = []
    for i in range(n):
        lugar = i * (len(tonos) - 1) / (n - 1)
        j = min(int(lugar), len(tonos) - 2)
        salida.append(_mix(tonos[j + 1], tonos[j], lugar - j))
    return salida


def _altitudes(curve, altitudes_masl: Sequence[float], temperature_c: float, style: VentPyStyle,
               qs: Sequence[float], lang: str) -> List[Tuple[float, float, List[float], str, str]]:
    """(altitude, density, pressures, colour, legend name) of each curve, in the given order."""
    orden = sorted(range(len(altitudes_masl)), key=lambda i: altitudes_masl[i])
    tonos = _ramp(style.altitude_colors, len(orden))
    filas = []
    for i, a in enumerate(altitudes_masl):
        rho = calculate_density_kg_m3(float(a), temperature_c)
        # el tono sigue el orden de las altitudes: la más baja, el más claro
        filas.append((float(a), rho, _curva(curve, rho, qs), tonos[orden.index(i)],
                      t("fan_altitude.line", lang, altitude=a)))
    return filas


def _end_names(m, ax, items: Sequence[Tuple[float, float, str, str, str]],
               note_dx: float = 0.0) -> None:
    """Name each curve at its right end, on one line: ``(px, py, name, colour, note)``.

    Like ``Frame.end_labels`` but for names with figures (sans) and many curves: one
    line per curve; ``note`` goes ``note_dx`` design inches to the right of the name.
    """
    k, px = m.k, m.fig.dpi / 72
    alto = 6.6 * 1.5 * k * px
    centros = [ax.transData.transform((x, y))[1] for x, y, *_ in items]
    caja = ax.get_window_extent()
    nuevos = _spread(centros, alto, caja.y0 + alto / 2, caja.y1 - alto / 2)
    a_datos = ax.transData.inverted()
    lado = ax.get_yaxis_transform()
    for (x, y, nombre, color, nota), centro in zip(items, nuevos):
        yd = a_datos.transform((0, centro))[1]
        ax.annotate(nombre, xy=(x, y), xytext=(1.04, yd), textcoords=lado, ha='left',
                    va='center', fontsize=6.6 * k, color=color, annotation_clip=False,
                    **m.font('semibold', s=nombre),
                    arrowprops=dict(arrowstyle='-', color=color, linewidth=0.8 * k,
                                    shrinkA=3 * k, shrinkB=2 * k, relpos=(0, 0.5)))
        if nota:
            ax.annotate(nota, xy=(1.04, yd), xycoords=lado,
                        xytext=(note_dx * 72 * m.scale, 0), textcoords='offset points',
                        ha='left', va='center', fontsize=6.2 * k, color=m.style.muted,
                        annotation_clip=False, **m.font())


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

    Curves go from light (the lowest altitude) to dark (the highest), each one named at
    its right end. With two or more altitudes the chart marks the pressure lost at the
    highest one against the lowest (the same share at every airflow).

    The chart comes in the frame of the style's theme (report: a card and a side panel
    with the loss and the air density at each altitude; editorial: a ruled sheet). With
    ``ax`` there is no frame: only the curves and a legend, on that axes.
    """
    _check_numpy()
    if title is None:
        title = t("fan_altitude.title", lang)
    qs = _caudales(curve, num_points)
    filas = _altitudes(curve, altitudes_masl, temperature_c, style, qs, lang)
    if ax is not None:
        return _altitude_on_axes(ax, qs, filas, temperature_c, title, style, lang)

    def nombre(altitud):
        return t("fan_altitude.name", lang, altitude=thousands(altitud))

    reporte = style.theme == 'report'
    por_altitud = sorted(filas, key=lambda f: f[0])
    baja, alta = por_altitud[0], por_altitud[-1]
    perdida = 100 * (1 - alta[1] / baja[1]) if alta[0] > baja[0] else None
    i_pico = max(range(len(qs)), key=lambda i: baja[2][i])
    p_max = max(max(f[2]) for f in filas)
    q0, q1 = min(qs), max(qs)

    def pintar(m):
        st, k = m.style, m.k
        x, y, w, h = m.body
        fondo = st.surface if reporte else st.background
        nombres = [nombre(f[0]) for f in filas]
        ancho_nombre = max(m.measure(n, 6.6, weight='semibold') for n in nombres)
        notas = [] if reporte else [f"{f[1]:.3f} kg/m³" for f in filas]
        derecha = 0.3 + ancho_nombre + (0.12 + max(m.measure(n, 6.2) for n in notas)
                                        if notas else 0.0) + (0.12 if reporte else 0.0)
        if reporte:
            m.box(x, y, w, h)
            ex, ey, ew, eh = x + 0.52, y + 0.42, w - 0.52 - derecha, h - 0.42 - 0.2
        else:
            ex, ey, ew, eh = x + 0.4, y + 0.4, w - 0.4 - derecha, h - 0.4 - 0.24
        eje = m.axes(ex, ey, ew, eh)
        # aire libre arriba para la lectura de la pérdida
        aire = (0.36 if reporte else 0.46) if perdida is not None else 0.1
        techo = p_max / max(0.5, 1 - aire / eh)
        x0, x1 = q0 - 0.04 * (q1 - q0), q1 + 0.01 * (q1 - q0)
        eje.set_xlim(x0, x1)
        eje.set_ylim(0, techo)
        m.style_axes(eje, t("axis.airflow", lang), t("axis.pressure", lang))

        finales = []
        for (altitud, rho, ps, color, etiqueta), rotulo, nota in zip(
                filas, nombres, notas or [""] * len(filas)):
            eje.plot(qs, ps, color=color, linewidth=2.2 * k, label=etiqueta, zorder=3)
            finales.append((qs[-1], ps[-1], rotulo, m.legible(color, fondo), nota))
        _end_names(m, eje, finales, ancho_nombre + 0.12)

        if perdida is not None:
            q, alto, bajo = qs[i_pico], baja[2][i_pico], alta[2][i_pico]
            eje.add_patch(mpatches.FancyArrowPatch(
                (q, bajo), (q, alto), arrowstyle='<|-|>', mutation_scale=6 * k,
                color=st.text, linewidth=0.8 * k, shrinkA=2.5 * k, shrinkB=2.5 * k, zorder=4))
            cx = ex + (q - x0) / (x1 - x0) * ew
            cy = ey + alto / techo * eh
            if reporte:
                texto = f"\u2212{perdida:.0f} %"
                medio = m.measure(texto, 6.6, weight='semibold') / 2 + 0.06
                # en el eje de datos: sobre el lienzo la cruzaría la rejilla
                m.pill(min(max(cx, ex + medio), ex + ew - medio), cy + 0.17, texto, st.accent,
                       size=6.6, on=eje)
            else:
                a_la_derecha = cx < ex + 0.5 * ew
                lado = dict(ha='left' if a_la_derecha else 'right', va='top')
                cx += 0.06 if a_la_derecha else -0.06
                # sobre el color de la hoja: las líneas de la rejilla no tachan el texto
                lado['bbox'] = dict(facecolor=fondo, edgecolor='none', pad=1.5 * k)
                m.text(cx, ey + eh - 0.02, t("fan_altitude.loss", lang), 9.2,
                       m.legible(st.accent), weight='bold', serif=True, zorder=5, on=eje,
                       **lado)
                m.text(cx, ey + eh - 0.2, t("fan_altitude.reading", lang, percent=perdida,
                                            high=nombre(alta[0]), low=nombre(baja[0])),
                       7.6, st.text, zorder=5, on=eje, **lado)
        if not reporte:
            return

        # Panel lateral: la pérdida y la densidad del aire a cada altitud
        sx, sy, sw, sh = m.side
        alto = min(1.14, 0.5 * (sh - 0.1))
        if perdida is not None:
            m.stat(sx, sy + sh - alto, sw, alto, t("fan_altitude.loss", lang),
                   [(f"\u2212{perdida:.0f}", "%")],
                   [t("fan_altitude.at", lang, name=nombre(alta[0])),
                    t("fan_altitude.versus", lang, name=nombre(baja[0]))],
                   big=26 * min(1.0, alto / 1.14))
        else:
            m.stat(sx, sy + sh - alto, sw, alto, t("fan_altitude.density", lang),
                   [(f"{alta[1]:.3f}", "kg/m³")], [t("fan_altitude.at", lang,
                                                    name=nombre(alta[0]))],
                   big=26 * min(1.0, alto / 1.14))
        alto_t = min(sh - alto - 0.1, 0.27 * len(por_altitud) + 0.12)
        m.table(sx, sy + sh - alto - 0.1 - alto_t, sw, alto_t,
                [(nombre(f[0]), f"{f[1]:.3f} kg/m³") for f in por_altitud])
        cx, cy, cw, ch = m.corner
        m.box(cx + cw - 0.46, cy + ch - 0.46, 0.46, 0.46, st.primary)
        m.icon('fan', cx + cw - 0.23, cy + ch - 0.23, 0.34, m.ink(st.primary))

    ventilador = t("fan.name", lang, fan_id=curve.fan_id) if getattr(curve, 'fan_id', "") else ""
    bajada = t("fan_altitude.subtitle", lang, temperature=temperature_c)
    m = Frame(style, figsize, pintar,
              eyebrow="  ·  ".join([t("fan_altitude.eyebrow", lang)]
                                   + ([ventilador] if ventilador else [])),
              title=title,
              subtitle=bajada if reporte or not ventilador else f"{ventilador}  ·  {bajada}",
              lang=lang, cite=_FAN_LAWS, side=1.62 if reporte else 0.0, corner=0.46 if reporte else 0.0)
    return m.fig, m.ax


def _altitude_on_axes(ax, qs, filas, temperature_c: float, title: str, style: VentPyStyle,
                      lang: str) -> Tuple[Any, Any]:
    """The curves by altitude on an axes of the caller: lines and a legend, no frame."""
    for _altitud, _rho, ps, color, etiqueta in filas:
        ax.plot(qs, ps, linewidth=2, color=color, label=etiqueta)
    _style_axes(ax, style, title, t("axis.airflow", lang), t("axis.pressure", lang),
                grid="both")
    ax.set_xlim(min(qs), max(qs))
    ax.set_ylim(bottom=0)
    ax.legend(fontsize=style.legend_fontsize,
              title=t("fan_altitude.air", lang, temperature=temperature_c))
    return ax.figure, ax


def _design_curves(result, num_points: int):
    """(curve, airflows, pressures) of each scaled curve, at the air density of the duty point."""
    filas = []
    for c in result.curves:
        qs = _caudales(c, num_points)
        filas.append((c, qs, _curva(c, result.air_density_kg_m3, qs)))
    return filas


def _system_points(r: float, q_end: float, num_points: int):
    q_sis = np.linspace(0, q_end, num_points)
    return q_sis, r * (q_sis / 60) ** 2


@_styled
def plot_fan_design(
    result: Any,
    num_points: int = 100,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (10, 6),
    ax: Optional[Any] = None,
    *,
    lang: str = "en",
) -> Tuple[Any, Any]:
    """Curves of the designed fan (``FanCalculator.design``) and its duty point.

    Every curve of the scaled family is drawn at the air density of the duty point and
    named at its right end; the design curve is the strong one. The system curve goes
    through the duty point, R = P / (Q/60)². The curves are referential (similarity),
    not the manufacturer's: the subtitle says so.

    The chart comes in the frame of the style's theme (report: a card and a side panel
    with the size, speed, efficiency, power and motor; editorial: a ruled sheet with that
    reading in the subtitle). With ``ax`` there is no frame: only the curves and a legend.
    """
    _check_numpy()
    if title is None:
        title = t("fan_design.title", lang)
    filas = _design_curves(result, num_points)
    q_d, p_d = result.q_m3min, result.pressure_pa
    r = p_d / (q_d / 60) ** 2
    en_stall = any(w.startswith("STALL ZONE") for w in result.warnings)
    if ax is not None:
        return _design_on_axes(ax, result, filas, r, en_stall, num_points, title, style, lang)

    reporte = style.theme == 'report'
    tamano = t("fan_design.size", lang, d=result.diameter_m, n=thousands(result.speed_rpm))
    eficiencia = t("fan_design.efficiency_value", lang, eta=100 * result.efficiency,
                   bep=100 * result.efficiency_bep)
    potencia = f"{result.shaft_power_kw:.0f} kW"
    con_motor = result.motor_kw > 0
    sin_lista = not con_motor and not any("No motor" in w for w in result.warnings)
    motor = (t("fan_design.motor_value", lang, kw=result.motor_kw) if con_motor else
             "" if sin_lista else t("fan_design.no_motor", lang))
    lectura = t("fan_design.reading", lang, q=thousands(q_d), p=thousands(p_d),
                eta=100 * result.efficiency)
    ficha_corta = "  ·  ".join([tamano, potencia] + ([motor] if motor else []))

    def pintar(m):
        st, k = m.style, m.k
        x, y, w, h = m.body
        fondo = st.surface if reporte else st.background
        color_sistema = st.accent if reporte else st.series[0]
        color_punto = st.alert if en_stall else (st.ok if reporte else st.accent)
        nombres = [c.fan_id for c, _, _ in filas] + [t("fan.system_curve", lang)]
        derecha = 0.3 + max(m.measure(n, 6.6, weight='semibold') for n in nombres) + (
            0.12 if reporte else 0.0)
        if reporte:
            m.box(x, y, w, h)
            ex, ey, ew, eh = x + 0.52, y + 0.42, w - 0.52 - derecha, h - 0.42 - 0.2
        else:
            ex, ey, ew, eh = x + 0.4, y + 0.4, w - 0.4 - derecha, h - 0.4 - 0.24
        eje = m.axes(ex, ey, ew, eh)
        x_max = max(max(qs) for _, qs, _ in filas) * 1.03
        # editorial: aire libre arriba para la lectura del punto, sin tapar las curvas
        techo = max(max(max(ps) for _, _, ps in filas), p_d) * (1.14 if reporte else 1.5)
        eje.set_xlim(0, x_max)
        eje.set_ylim(0, techo)
        m.style_axes(eje, t("axis.airflow", lang), t("axis.pressure", lang))

        q_fin = min(x_max, 60 * math.sqrt(techo / r))
        cx = None
        if not reporte:
            # la lectura del punto, a un lado de donde la cruza la curva del sistema
            ancho = max(m.measure(lectura, 8.0),
                        m.measure(t("fan_design.duty_point", lang), 9.2, weight='bold')
                        ) / ew * x_max
            # la lectura ocupa de 0.985 a ~0.8 del techo: a la derecha la curva del sistema
            # está más a la izquierda abajo, a la izquierda lo está arriba
            holgura = 0.04 * x_max + ancho / 2
            cx = 60 * math.sqrt(techo / r) + holgura
            if cx + ancho / 2 > x_max:
                cx = max(ancho / 2, 60 * math.sqrt(0.78 * techo / r) - holgura)
        q_sis, p_sis = _system_points(r, q_fin, num_points)
        eje.plot(q_sis, p_sis, color=color_sistema, linewidth=1.6 * k, linestyle=(0, (4, 2)),
                 label=t("fan.system", lang, r=r), zorder=3.2)
        finales = []
        if q_fin < x_max:   # sale por arriba: su nombre va junto a esa salida, dentro del eje
            # del lado contrario a la lectura del punto
            derecha_libre = q_fin < 0.8 * x_max if cx is None else cx < q_fin
            eje.annotate(t("fan.system_curve", lang), (q_fin, techo),
                         xytext=((6 if derecha_libre else -6) * k, -3 * k),
                         textcoords='offset points', ha='left' if derecha_libre else 'right',
                         va='top', fontsize=6.6 * k,
                         color=m.legible(color_sistema, fondo), **m.font('semibold'))
        else:
            finales.append((q_fin, r * (q_fin / 60) ** 2, t("fan.system_curve", lang),
                            m.legible(color_sistema, fondo), ""))
        for i, (c, qs, ps) in enumerate(filas):
            diseno = i == result.design_index
            color = st.primary if diseno else _mix(st.primary, fondo, 0.42)
            eje.plot(qs, ps, color=color, linewidth=(2.6 if diseno else 1.5) * k,
                     label=c.fan_id, zorder=3.4 if diseno else 3.0)
            finales.append((qs[-1], ps[-1], c.fan_id, m.legible(color, fondo), ""))
        _end_names(m, eje, finales)

        guia = dict(color=st.muted, linewidth=0.7 * k, linestyle=(0, (1, 2.2)), zorder=2.8)
        eje.plot([q_d, q_d], [0, p_d], **guia)
        eje.plot([0, q_d], [p_d, p_d], **guia)
        if reporte:
            eje.plot([q_d], [p_d], marker=CIRCLE, markersize=17 * k, color=color_punto,
                     alpha=0.2, markeredgewidth=0, linestyle='none', zorder=5)
        eje.plot([q_d], [p_d], marker=CIRCLE, linestyle='none', markersize=9 * k,
                 markerfacecolor=color_punto, markeredgecolor=fondo, markeredgewidth=1.6 * k,
                 zorder=6, label=t("fan_design.duty_point", lang))
        if reporte:   # solo el nombre: las cifras van en el panel lateral
            # a la derecha del punto, a su altura, no pasa ninguna curva: la del ventilador
            # baja y la del sistema sube; a la izquierda cruzan las otras curvas de la familia
            a_la_izquierda = q_d > 0.72 * x_max
            m.tag(eje, t("fan_design.duty_point", lang), (q_d, p_d), color_punto,
                  offset=(-13 if a_la_izquierda else 13, 0),
                  ha='right' if a_la_izquierda else 'left', size=6.6)
        else:
            eje.annotate(t("fan_design.duty_point", lang), (cx, 0.985 * techo), ha='center',
                         va='top', fontsize=9.2 * k, color=m.legible(color_punto),
                         **m.font('bold', serif=True))
            # la guía sale de la lectura, bajo el título: así no cruza ningún texto
            y_lectura = 0.985 * techo - 13 * k * techo / (eh * 72 * m.scale)
            eje.annotate(lectura, (q_d, p_d), xytext=(cx, y_lectura), ha='center', va='top',
                         fontsize=8.0 * k, color=st.text, zorder=5, **m.font(),
                         arrowprops=dict(arrowstyle='-', color=st.text, linewidth=0.6 * k,
                                         shrinkA=2 * k, shrinkB=6 * k, relpos=(0.5, 0)))
            return

        # Panel lateral: el tamaño del ventilador y su ficha
        sx, sy, sw, sh = m.side
        alto = min(1.28, 0.48 * (sh - 0.1))
        m.stat(sx, sy + sh - alto, sw, alto, t("fan_design.fan", lang),
               [(f"{result.diameter_m:.2f}", "m"), (thousands(result.speed_rpm), "rpm")],
               big=22 * min(1.0, alto / 1.28))
        ficha = [(t("fan_design.curve", lang), result.fan_id),
                 (t("fan_design.airflow", lang), f"{thousands(q_d)} m³/min"),
                 (t("fan_design.pressure", lang), f"{thousands(p_d)} Pa"),
                 (t("fan_design.efficiency", lang), eficiencia),
                 (t("fan_design.power", lang), potencia)]
        if motor:
            ficha.append((t("fan_design.motor", lang),
                          (motor, st.ok if con_motor else st.alert)))
        m.table(sx, sy, sw, sh - alto - 0.1, ficha)
        cx, cy, cw, ch = m.corner
        m.box(cx + cw - 0.46, cy + ch - 0.46, 0.46, 0.46, st.primary)
        m.icon('fan', cx + cw - 0.23, cy + ch - 0.23, 0.34, m.ink(st.primary))

    bajada = t("fan_design.subtitle", lang, density=result.air_density_kg_m3)
    if not reporte:   # sin panel lateral: el tamaño, la potencia y el motor van aquí
        bajada = f"{ficha_corta}  ·  {bajada}"
    m = Frame(style, figsize, pintar,
              eyebrow="  ·  ".join([t("fan_design.eyebrow", lang),
                                    t("fan.name", lang, fan_id=result.fan_id)]),
              title=title, subtitle=bajada, lang=lang, cite=result.biblio_ref,
              side=1.62 if reporte else 0.0, corner=0.46 if reporte else 0.0)
    return m.fig, m.ax


def _design_on_axes(ax, result, filas, r, en_stall, num_points: int, title: str,
                    style: VentPyStyle, lang: str) -> Tuple[Any, Any]:
    """The designed fan on an axes of the caller: curves and a legend, no frame."""
    for i, (c, qs, ps) in enumerate(filas):
        diseno = i == result.design_index
        ax.plot(qs, ps, color=style.colors['total'] if diseno else style.muted_text_color,
                linewidth=3 if diseno else 1.4, label=c.fan_id)
    q_max = max(max(qs) for _, qs, _ in filas)
    techo = max(max(max(ps) for _, _, ps in filas), result.pressure_pa) * 1.1
    q_sis, p_sis = _system_points(r, min(q_max, 60 * math.sqrt(techo / r)), num_points)
    ax.plot(q_sis, p_sis, color=style.colors['governing'], linewidth=1.8,
            linestyle=(0, (4, 2)), label=t("fan.system", lang, r=r))
    ax.plot([result.q_m3min], [result.pressure_pa], marker=CIRCLE, linestyle='none',
            markersize=12, color=style.status_colors['deficit' if en_stall else 'ok'],
            markeredgecolor=style.axes_facecolor, markeredgewidth=2, zorder=4,
            label=t("fan_design.duty_point", lang))
    _style_axes(ax, style, title, t("axis.airflow", lang), t("axis.pressure", lang),
                grid="both")
    ax.set_xlim(0, q_max)
    ax.set_ylim(0, techo)
    ax.legend(fontsize=style.legend_fontsize)
    _cite(ax.figure, result.biblio_ref, style, lang)
    return ax.figure, ax


def _compact(value: float, top: float) -> str:
    """Tick number of an axis that reaches ``top``: 8 000, or 8 k and 1 M on a wide one."""
    for desde, divisor, sufijo in ((1e6, 1e6, "M"), (1e3, 1e3, "k")):
        if abs(value) >= desde and top >= 1e4:
            return f"{value / divisor:g}\u2009{sufijo}"
    return thousands(value, 0) if float(value).is_integer() else f"{value:g}"


def _scale(ax, values: Sequence[float], low: float = 1.8) -> None:
    """Explicit limits for ``values``; logarithmic when they span close to a decade."""
    from matplotlib.ticker import FuncFormatter, LogLocator, MaxNLocator, NullFormatter, NullLocator
    positivos = [v for v in values if v > 0] or [1.0]
    bajo, alto = min(positivos), max(positivos)
    if alto / bajo > 8:
        ax.set_yscale('log')
        ax.set_ylim(bajo / low, alto * 1.5)
        decadas = math.log10(alto * 1.5 * low / bajo)
        ax.yaxis.set_major_locator(LogLocator(base=10, subs=(1,) if decadas >= 2 else (1, 2, 5),
                                              numticks=5))
        ax.yaxis.set_minor_locator(NullLocator())
        ax.yaxis.set_minor_formatter(NullFormatter())
    else:
        ax.set_yscale('linear')
        ax.set_ylim(0, alto * 1.22)
        ax.yaxis.set_major_locator(MaxNLocator(nbins=3))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _pos=None: _compact(v, alto)))


def _reason(option: Any) -> str:
    """Why an option was rejected: 'velocity', 'pressure', 'other' or '' (feasible)."""
    if not option.rejection_reason:
        return ""
    if not getattr(option, 'velocity_ok', True):
        return "velocity"
    return "pressure" if not getattr(option, 'pressure_ok', True) else "other"


@_styled
def plot_duct_options(
    result: Any,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (10, 8),
    max_velocity_mps: Optional[float] = None,
    *,
    lang: str = "en",
    currency: str = "",
) -> Tuple[Any, Tuple[Any, Any]]:
    """Selection sheet of a duct: costs, pressure drop and velocity per diameter.

    Three panels share the diameters: costs (energy, capital and total), pressure drop
    and velocity. The returned axes are the first and the last; the pressure drop is
    ``fig.axes[2]``. The selected diameter is highlighted in the three panels and the
    rejected options are faded, under a note with the reason. A side panel reads the
    selected option: diameter, costs, pressure drop and velocity. With
    ``max_velocity_mps`` (the one in ``DuctSizingParams``) it draws that velocity limit.
    ``currency`` names the unit of the costs (``"USD"``, ``"S/"``): they come in the
    currency of the prices given in ``EconomicParams``, which the result does not keep.

    A technical selection has no costs: the cost axes is then a strip that says so.
    Without a feasible option the chart says it and a ``UserWarning`` is raised.
    """
    if title is None:
        title = t("duct.title", lang)
    ops = list(result.options)
    n = len(ops)
    xs = list(range(n))
    etiquetas = [f"{op.diameter_m:.2f}" for op in ops]
    motivos = [_reason(op) for op in ops]
    viable = [not motivo for motivo in motivos]
    elegido = next((i for i, op in enumerate(ops) if result.feasible
                    and abs(op.diameter_m - result.selected_diameter_m) < 1e-9), None)
    economico = any(op.total_cost > 0 for op in ops)
    con_costos = economico and result.feasible     # sin opción viable no hay costo que leer
    limite = max_velocity_mps if max_velocity_mps and max_velocity_mps > 0 else None
    reporte = style.theme == 'report'
    if not result.feasible:
        warnings.warn(t("duct.no_option", "en"), UserWarning, stacklevel=3)
    # tramos seguidos de opciones rechazadas por el mismo motivo
    tramos: List[List[Any]] = []
    for i, motivo in enumerate(motivos):
        if motivo and tramos and tramos[-1][2] == motivo and tramos[-1][1] == i - 1:
            tramos[-1][1] = i
        elif motivo:
            tramos.append([i, i, motivo])

    # La ficha de la opción elegida
    ficha: List[Tuple[str, str]] = []
    if elegido is not None:
        op = ops[elegido]
        if con_costos:
            moneda = f" {currency}" if currency else ""
            ficha += [(t("duct.total_cost", lang), thousands(op.total_cost) + moneda),
                      (t("duct.energy", lang), thousands(op.energy_cost) + moneda),
                      (t("duct.capital", lang), thousands(op.capital_cost) + moneda)]
        ficha += [(t("pressure_drop", lang), f"{thousands(op.pressure_drop_pa)} Pa"),
                  (t("duct.velocity", lang), f"{op.velocity_mps:.1f} m/s")]
    if limite is not None:
        ficha.append((t("duct.max_velocity_row", lang), f"{limite:g} m/s"))
    for motivo, clave in (("velocity", "duct.over_velocity"), ("pressure", "duct.over_pressure")):
        if motivo in motivos:
            ficha.append((t(clave, lang), str(motivos.count(motivo))))
    cifra = etiquetas[elegido] if elegido is not None else "–"
    cuenta = t("duct.feasible_count", lang, n=sum(viable), total=n)

    devueltos: dict = {}

    def pintar(m):
        st, k = m.style, m.k
        x, y, w, h = m.body
        fondo = st.surface if reporte else st.background
        destacado = st.ok if reporte else st.accent
        tinta_rechazo = m.legible(_mix(st.alert, st.text, 0.75), fondo)
        hidraulica = st.accent if reporte else st.primary
        if reporte:
            m.box(x, y, w, h)
        izq, der = (0.6, 0.18) if reporte else (0.46, 0.06)
        ex, ew = x + izq, w - izq - der
        paso = ew / (n + 0.2)

        def columna(i):
            return ex + (i + 0.6) * paso

        y_nota = y + h - (0.24 if reporte else 0.1)       # renglón de elegido y rechazados
        base = y + 0.46
        # Paneles, de arriba abajo; sin costos, el primero es un renglón con el aviso
        nombres = (['cost'] if con_costos else []) + ['drop', 'vel']
        pesos = dict(cost=1.25, drop=1.0, vel=1.0)
        tope = y_nota - 0.2 - (0.0 if con_costos else 0.24)
        libre = tope - base - 0.24 * len(nombres) - 0.1 * (len(nombres) - 1)
        ejes, arriba = {}, tope
        eje_c = m.axes(ex, tope, ew, 0.2, 'cost')
        for nombre in nombres:
            alto = libre * pesos[nombre] / sum(pesos[p] for p in nombres)
            arriba -= 0.24
            ejes[nombre] = m.axes(ex, arriba - alto, ew, alto, nombre)
            arriba -= alto + 0.1
        eje_p, eje_v = ejes['drop'], ejes['vel']
        devueltos.update(cost=eje_c, vel=eje_v)

        # Columna de la opción elegida, detrás de los tres paneles
        if elegido is not None:
            ancho = min(paso - 0.06, 0.5)
            m.box(columna(elegido) - ancho / 2, base - 0.21, ancho,
                  y_nota - 0.13 - (base - 0.21), _mix(destacado, fondo, 0.16), r=0.06, z=1.5)

        def serie(eje, ys, color, nombre, grueso=1.7, destacar=True, z=3.0):
            # la línea entera, tenue, y encima el tramo de las opciones viables
            eje.plot(xs, ys, color=_mix(color, fondo, 0.35), linewidth=0.75 * grueso * k,
                     label=nombre, zorder=z)
            eje.plot(xs, [v if ok else float('nan') for v, ok in zip(ys, viable)], color=color,
                     linewidth=grueso * k, zorder=z + 0.2)
            talla = 3.6 + 0.9 * grueso
            for i, v in enumerate(ys):
                punto = dict(marker=CIRCLE, linestyle='none', label="_options", clip_on=False,
                             markeredgewidth=1.1 * k, markeredgecolor=fondo,
                             markersize=talla * k, markerfacecolor=color, zorder=z + 1)
                if i == elegido and destacar:
                    if reporte:
                        eje.plot([i], [v], marker=CIRCLE, markersize=13 * k, color=destacado,
                                 alpha=0.22, markeredgewidth=0, linestyle='none', zorder=5,
                                 clip_on=False)
                    punto.update(markersize=7.6 * k, markerfacecolor=destacado,
                                 markeredgewidth=1.5 * k, zorder=6)
                elif not viable[i]:
                    punto.update(markersize=0.85 * talla * k, markerfacecolor=fondo,
                                 markeredgecolor=_mix(color, fondo, 0.45))
                eje.plot([i], [v], **punto)

        def panel(eje, valores, rotulo, ultimo=False, bajo=1.8):
            eje.set_axis_on()
            eje.set_xlim(-0.6, n - 0.4)
            _scale(eje, valores, bajo)
            formato = eje.yaxis.get_major_formatter()
            m.style_axes(eje, t("duct.diameter_axis", lang) if ultimo else "", rotulo)
            eje.yaxis.set_major_formatter(formato)
            eje.xaxis.grid(False)
            eje.set_xticks(xs, etiquetas)
            if not ultimo:
                eje.tick_params(axis='x', labelbottom=False, length=0)
                eje.spines['bottom'].set_visible(False)
            # el nombre del panel, horizontal sobre su esquina
            alto = eje.get_position().height * m.H
            eje.set_ylabel(rotulo, rotation=0, ha='left', va='bottom')
            eje.yaxis.set_label_coords(-(izq - 0.2) / ew if reporte else 0.0, 1 + 0.07 / alto)

        if con_costos:
            panel(eje_c, [v for op in ops for v in (op.energy_cost, op.capital_cost,
                                                    op.total_cost)],
                  t("duct.cost_axis", lang, unit=currency or t("duct.currency", lang)))
            energia, capital = st.series[0], st.series[1 % len(st.series)]
            # el total va debajo y más ancho: donde la energía pesa casi todo, se ven los dos
            serie(eje_c, [op.total_cost for op in ops], st.primary, t("duct.total", lang), 3.4,
                  z=2.6)
            serie(eje_c, [op.energy_cost for op in ops], energia, t("duct.energy", lang), 1.3,
                  destacar=False, z=3.4)
            serie(eje_c, [op.capital_cost for op in ops], capital, t("duct.capital", lang), 1.3,
                  destacar=False, z=3.4)
            muestras = [(t("duct.energy", lang), energia, 'line'),
                        (t("duct.capital", lang), capital, 'line'),
                        (t("duct.total", lang), st.primary, 'line')]
            largo = sum(0.48 + m.measure(s[0], 6.4) for s in muestras) - 0.2
            m.key(ex + ew - largo, tope - 0.12, muestras, largo + 0.5)
        else:
            eje_c.set_axis_off()
            eje_c.set_xlim(-0.6, n - 0.4)
            eje_c.set_ylim(0, 1)
            if result.feasible:
                m.text(ex - (izq - 0.2 if reporte else 0.0), tope + 0.1, t("duct.no_costs", lang),
                       6.6, st.muted, italic=True, va='center', on=eje_c)
            else:
                m.text(ex - (izq - 0.2 if reporte else 0.0), tope + 0.1, t("duct.no_option", lang),
                       7.2, tinta_rechazo, weight='semibold', va='center', on=eje_c)

        panel(eje_p, [op.pressure_drop_pa for op in ops], t("axis.pressure_drop", lang))
        serie(eje_p, [op.pressure_drop_pa for op in ops], hidraulica, t("pressure_drop", lang))

        velocidades = [op.velocity_mps for op in ops]
        # el nombre del límite va a la izquierda, del lado que las opciones dejan libre
        debajo = limite is not None and bool(ops) and velocidades[0] > limite
        justo = debajo and limite <= 1.3 * min(velocidades)
        panel(eje_v, velocidades + ([limite] if limite else []), t("duct.velocity_axis", lang),
              ultimo=True, bajo=3.0 if justo else 1.8)
        serie(eje_v, velocidades, hidraulica, t("duct.velocity", lang))
        if limite is not None:
            rotulo = t("duct.max_velocity", lang, velocity=limite)
            eje_v.axhspan(limite, eje_v.get_ylim()[1], facecolor=st.alert, alpha=0.08,
                          linewidth=0, zorder=0.6)
            eje_v.plot([-0.6, n - 0.4], [limite, limite], color=st.alert, linewidth=0.9 * k,
                       linestyle=(0, (3, 2.5)), label=rotulo, zorder=2.5)
            eje_v.annotate(rotulo, (0.0, limite), xycoords=eje_v.get_yaxis_transform(),
                           xytext=(3 * k, -3 * k if debajo else 3 * k),
                           textcoords='offset points', ha='left',
                           va='top' if debajo else 'bottom', fontsize=5.8 * k,
                           color=tinta_rechazo, **m.font())

        # Renglón de arriba: la opción elegida y el motivo de las rechazadas
        tope_nota = x + w - (0.1 if reporte else 0.0)
        hasta = tope_nota
        if elegido is not None:
            texto = t("duct.selected", lang, diameter=ops[elegido].diameter_m)
            medio = m.measure(texto, 6.4, weight='bold') / 2 + 0.07
            cx = min(max(columna(elegido), ex + medio), tope_nota - medio)
            hasta = cx - medio - 0.08
            if reporte:
                m.pill(cx, y_nota, texto, destacado, size=6.2, on=eje_c)
            else:
                m.text(cx, y_nota, texto, 6.4, m.legible(destacado), weight='bold', ha='center',
                       va='center', on=eje_c)
        for i0, i1, motivo in tramos:
            x0, x1 = columna(i0) - paso / 2 + 0.05, columna(i1) + paso / 2 - 0.05
            x1 = min(x1, hasta)
            if x1 <= x0:
                continue
            claves = ([f"duct.rejected_{motivo}"] if motivo != "other" else []) + ["duct.rejected"]
            rotulo = next((s for s in (t(c, lang) for c in claves)
                           if m.measure(s, 6.2) <= x1 - x0), "")
            if rotulo:
                m.text(x0, y_nota, rotulo, 6.2, tinta_rechazo, va='center')
            m.rule(x0, x1, y_nota - 0.11, _mix(st.alert, fondo, 0.55), 0.9)

        # Panel lateral: la lectura de la opción elegida
        sx, sy, sw, sh = m.side
        if reporte:
            alto = min(1.0, 0.5 * (sh - 0.1))
            m.stat(sx, sy + sh - alto, sw, alto, t("duct.selected_label", lang),
                   [(cifra, "m" if elegido is not None else "")], [cuenta],
                   big=28 * min(1.0, alto / 1.0))
            if ficha:
                alto_t = min(sh - alto - 0.1, 0.27 * len(ficha) + 0.12)
                m.table(sx, sy + sh - alto - 0.1 - alto_t, sw, alto_t, ficha)
        else:
            tope_s = sy + sh
            m.text(sx, tope_s - 0.03, t("duct.selected_label", lang).upper(), 6.4, st.muted,
                   weight='semibold', va='top', max_w=sw)
            unidad = m.measure("m", 10, italic=True) + 0.1 if elegido is not None else 0.0
            numero = m.text(sx - 0.02, tope_s - 0.66, cifra, 32, st.text,
                            weight='bold' if elegido is not None else 'light',
                            max_w=sw - unidad)
            if elegido is not None:
                m.text(sx + m.width(numero) + 0.05, tope_s - 0.66, "m", 10, st.text, italic=True)
            m.text(sx, tope_s - 0.86, cuenta, 7.0, st.muted, max_w=sw)
            if ficha:
                alto_t = min(0.23 * len(ficha), tope_s - 0.98 - sy)
                m.table(sx, tope_s - 0.98 - alto_t, sw, alto_t, ficha, tone=None, step=0.23,
                        size=6.8)

    criterio = t("duct.economic" if economico else "duct.technical", lang)
    bajada = t("duct.subtitle_costs" if con_costos else "duct.subtitle", lang)
    m = Frame(style, figsize, pintar, eyebrow=f"{t('duct.eyebrow', lang)}  ·  {criterio}",
              title=title, subtitle=bajada if reporte else f"{criterio}  ·  {bajada}",
              lang=lang, cite=f"{result.selection_criterion} · {result.biblio_ref}",
              side=1.62 if reporte else 1.7)
    return m.fig, (devueltos['cost'], devueltos['vel'])


__all__ = [
    'plot_fan_operating_point',
    'plot_fan_altitude',
    'plot_fan_design',
    'plot_duct_options',
]
