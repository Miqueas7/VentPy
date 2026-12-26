"""Coverage charts (required versus measured), station velocities and balance by year."""

from __future__ import annotations

import math
from typing import Any, Optional, Sequence, Tuple

from .._ventpy_core import CoverageCalculator, CoverageParams
from ._base import (
    DEFAULT_STYLE,
    VentPyStyle,
    _cite,
    _halo,
    _mix,
    _own,
    _reference,
    _spread,
    _style_axes,
    _styled,
    mpatches,
)
from ._frame import Frame, thousands
from ._i18n import CIRCLE, t

# El estado no depende solo del color: también lleva un símbolo junto al porcentaje
_SIMBOLO = {'ok': '', 'near': '! ', 'deficit': '▼ ', 'velocity': '◆ ', 'over': '▲ '}


def _estado(zona) -> str:
    if not zona.compliant:
        # caudal suficiente y una estación fuera de los límites: no es déficit
        return 'deficit' if zona.deficit_m3min > 0 else 'velocity'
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


def _state_colours(style: VentPyStyle) -> dict:
    """Colours of the four states; 'overventilated' is told apart from the others and the ink.

    A colour given in ``status_colors['over']`` is kept. The derived one is the dark ink
    of the theme, so the accent takes its place, or the first colour of the series
    that does not read like another state.
    """
    colores = dict(style.status_colors)
    if colores['over'] == style.primary:
        otros = [colores['ok'], colores['near'], colores['deficit'], style.text]

        def lejos(c):
            return all(math.dist([int(c[i:i + 2], 16) for i in (1, 3, 5)],
                                 [int(o[i:i + 2], 16) for i in (1, 3, 5)]) >= 80 for o in otros)

        colores['over'] = next((c for c in (style.accent, *style.series) if lejos(c)),
                               style.primary)
    colores.setdefault('velocity', colores['deficit'])   # no cumple: el símbolo la distingue
    return colores


def _stroke(artista, color: str, width: float):
    """Outline ``artista`` with ``color`` so it stays apart from what lies under it."""
    from matplotlib import patheffects
    artista.set_path_effects([patheffects.withStroke(linewidth=width, foreground=color)])
    return artista


def _legend(m, x: float, y: float, items: Sequence[Tuple[str, str, str]], max_w: float,
            size: float = 6.4) -> int:
    """Row of samples with their names: ``(name, colour, kind)``. Returns the rows used.

    ``kind``: 'bar' (a filled mark), 'tick' (the required value), 'point', 'ring' (a point
    out of range), 'line' (a line with its point) or 'band' (a shaded range).
    """
    lienzo, k = m.canvas, m.k
    cx = x
    filas = 1
    for nombre, color, tipo in items:
        ancho = 0.22 + 0.06 + m.measure(nombre, size) + 0.2
        if cx > x and cx + ancho - 0.2 > x + max_w:
            cx, y, filas = x, y - 0.17, filas + 1
        medio = cx + 0.11
        if tipo == 'tick':
            lienzo.plot([medio, medio], [y - 0.06, y + 0.06], color=color, linewidth=1.7 * k,
                        solid_capstyle='butt')
        elif tipo == 'band':
            m.box(cx, y - 0.055, 0.22, 0.11, color, r=0.02, z=2)
        elif tipo == 'bar':
            lienzo.plot([cx + 0.03, cx + 0.19], [y, y], color=color, linewidth=4.2 * k,
                        solid_capstyle='round')
        else:
            if tipo == 'line':
                lienzo.plot([cx, cx + 0.22], [y, y], color=color, linewidth=1.8 * k,
                            solid_capstyle='round')
            lienzo.plot([medio], [y], marker=CIRCLE, markersize=4.6 * k, color=color,
                        markeredgewidth=0, linestyle='none')
            if tipo == 'ring':
                lienzo.plot([medio], [y], marker=CIRCLE, markersize=8.6 * k,
                            markerfacecolor='none', markeredgecolor=color,
                            markeredgewidth=0.9 * k, linestyle='none')
        m.text(cx + 0.28, y, nombre, size, m.style.text, va='center')
        cx += ancho
    return filas


def _headline(m, x: float, y: float, label: str, figures: str, max_w: float) -> None:
    """Lead of the editorial sheet: a serif label in the accent, the figures under it."""
    m.text(x, y, label, 9.2, m.legible(m.style.accent), weight='bold', serif=True, max_w=max_w)
    m.text(x, y - 0.18, figures, 8.2, m.style.text, max_w=max_w)


def _top(m, rect, items, reporte: bool, label: str, figures: str) -> float:
    """Card and key (report) or lead and key (editorial); returns the top left for the chart."""
    x, y, w, h = rect
    if reporte:
        m.box(x, y, w, h)
        filas = _legend(m, x + 0.16, y + h - 0.2, items, w - 0.32)
        return y + h - 0.2 - 0.17 * (filas - 1) - 0.18
    _headline(m, x, y + h - 0.14, label, figures, 0.46 * w)
    filas = _legend(m, x + 0.5 * w, y + h - 0.1, items, 0.5 * w)
    return y + h - max(0.38, 0.17 * filas) - 0.12


def _side(m, label: str, values, lines, rows) -> None:
    """Side panel of the report theme: the key figure over a table of the rest."""
    x, y, w, h = m.side
    alto = min(1.25, 0.46 * (h - 0.1))
    m.stat(x, y + h - alto, w, alto, label, values, lines, big=24 * min(1.0, alto / 1.25))
    m.table(x, y, w, h - alto - 0.1, rows)


def _short(reference: str) -> str:
    """'DS 024-2016-EM' from the citation of a standard."""
    return reference.split(" (")[0].split(",")[0].split(":")[0].strip()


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
    """Measured airflow per zone (a bar colored by status) against the required one (a mark).

    One row per zone, with the coverage in %. A symbol next to the percentage repeats
    the status: ▼ deficit, ! near deficit, ▲ overventilated.

    The chart comes in the frame of the style's theme: in the report theme, a card and
    a side panel with the global coverage and the zones in deficit; in the editorial
    theme, a ruled sheet. With ``ax`` there is no frame: grouped bars on that axes.
    """
    if title is None:
        title = t("coverage.title", lang)
    zonas = list(result.zones)
    if ax is not None:
        return _coverage_on_axes(ax, zonas, title, style, lang)
    estados = [_estado(z) for z in zonas]
    n = len(zonas)
    medido = sum(z.q_measured_m3min for z in zonas)
    requerido = sum(z.q_required_m3min for z in zonas)
    cobertura = 100 * medido / requerido if requerido > 0 else 0.0
    faltante = sum(z.q_required_m3min - z.q_measured_m3min
                   for z, e in zip(zonas, estados) if e == 'deficit')
    en_deficit = t("coverage.count_of", lang, k=estados.count('deficit'), n=n)
    tope = max([z.q_required_m3min for z in zonas] + [z.q_measured_m3min for z in zonas],
               default=1.0) or 1.0
    marcas = [f"{_SIMBOLO[e]}{100 * z.coverage_ratio:.0f} %" for z, e in zip(zonas, estados)]
    reporte = style.theme == 'report'

    def pintar(m):
        st, k = m.style, m.k
        x, y, w, h = m.body
        colores = _state_colours(st)
        fondo = st.surface if reporte else st.background
        muestras = [(t("required", lang), st.primary, 'tick')] + [
            (f"{t(f'coverage.{e}', lang)} {_SIMBOLO[e]}".strip(), colores[e], 'bar')
            for e in ('ok', 'near', 'deficit', 'velocity', 'over') if e in estados]
        arriba = _top(m, m.body, muestras, reporte, t("coverage.global", lang),
                      t("coverage.summary", lang, percent=cobertura, count=en_deficit))

        def marca(eje, z, yy, grosor):
            linea = eje.plot([z.q_required_m3min] * 2, [yy - 0.95 * grosor, yy + 0.95 * grosor],
                             color=st.primary, linewidth=1.7 * k, solid_capstyle='butt',
                             zorder=4, label=t("required", lang))[0]
            _stroke(linea, fondo, 3.3 * k)

        if not reporte:
            pie = 0.2                                        # números del eje
            u = min(0.44, (arriba - y - pie) / (n + 0.1))
            tam = min(7.8, max(5.4, 30 * u))
            grosor = min(0.17, 0.55 * u)
            ys = [arriba - u * (i + 0.5) for i in range(n)]
            y_base = arriba - u * n - 0.1 * u
            detalles = [t("coverage.count_of", lang, k=thousands(z.q_measured_m3min),
                          n=thousands(z.q_required_m3min)) for z in zonas]
            w_nom = min(max((m.measure(z.zone_name, tam) for z in zonas), default=0.0), 0.3 * w)
            x0 = x + w_nom + 0.1
            w_val = max((m.measure(a, tam, weight='semibold') + m.measure(b, tam - 1.0, italic=True)
                         for a, b in zip(marcas, detalles)), default=0.0) + 0.22
            eje = m.axes(x0, y_base, x + w - x0, arriba - y_base)
            eje.set_xlim(0, tope / max(0.3, 1 - w_val / (x + w - x0)))
            eje.set_ylim(y_base, arriba)
            m.style_axes(eje, size=7.0)
            eje.spines['bottom'].set_visible(False)
            eje.spines['left'].set_visible(True)
            eje.spines['left'].set_linewidth(0.9 * k)
            eje.yaxis.grid(False)
            eje.xaxis.grid(True, color=st.grid_color, linewidth=0.7 * k)
            eje.tick_params(axis='x', length=0)
            eje.set_yticks([])
            from matplotlib.ticker import MaxNLocator
            eje.xaxis.set_major_locator(MaxNLocator(5))
            for z, e, yy, texto, detalle in zip(zonas, estados, ys, marcas, detalles):
                m.text(x + w_nom, yy, z.zone_name, tam, st.text, ha='right', va='center', on=eje,
                       max_w=w_nom)
                if z.q_measured_m3min > 0:
                    m.bar(eje, 0, z.q_measured_m3min, yy, grosor, colores[e], label=z.zone_name,
                          z=2, rounded=False)
                marca(eje, z, yy, grosor)
                valor = eje.annotate(
                    texto, (max(z.q_measured_m3min, z.q_required_m3min), yy),
                    xytext=(5 * k, 0), textcoords='offset points', va='center',
                    fontsize=tam * k, color=m.legible(_mix(colores[e], st.text, 0.8)),
                    annotation_clip=False, **m.font('semibold', s=texto))
                eje.annotate(detalle, (1, 0.5), xycoords=valor, xytext=(5 * k, 0),
                             textcoords='offset points', va='center',
                             fontsize=(tam - 1.0) * k, color=st.muted, annotation_clip=False,
                             **m.font(italic=True))
            return

        abajo = y + 0.12
        u = min(0.46, (arriba - abajo) / max(n, 1))
        arriba -= (arriba - abajo - u * n) / 2               # pocas zonas: al centro de la tarjeta
        tam = min(7.4, max(5.2, 28 * u))
        grosor = min(0.15, 0.5 * u)
        ys = [arriba - u * (i + 0.5) for i in range(n)]
        medidos = [thousands(z.q_measured_m3min) for z in zonas]
        requeridos = [f" / {thousands(z.q_required_m3min)}" for z in zonas]
        w_nom = min(max((m.measure(z.zone_name, tam) for z in zonas), default=0.0), 0.34 * w)
        w_pil = max((m.measure(s, tam - 0.8, weight='semibold') for s in marcas), default=0.0)
        w_req = max((m.measure(s, tam - 0.6) for s in requeridos), default=0.0)
        w_med = max((m.measure(s, tam - 0.2, weight='semibold') for s in medidos), default=0.0)
        x0 = x + 0.16 + w_nom + 0.12
        x_pil = x + w - 0.16 - 0.05
        x_val = x_pil - w_pil - 0.16
        x1 = x_val - w_req - w_med - 0.12
        eje = m.axes(x0, y, x1 - x0, h)
        eje.set_axis_off()
        eje.set_xlim(0, tope)
        eje.set_ylim(y, y + h)
        for z, e, yy, texto, med, req in zip(zonas, estados, ys, marcas, medidos, requeridos):
            m.text(x + 0.16, yy, z.zone_name, tam, st.text, va='center', on=eje, max_w=w_nom)
            m.bar(eje, 0, tope, yy, grosor, st.track, z=2)
            if z.q_measured_m3min > 0:
                m.bar(eje, 0, z.q_measured_m3min, yy, grosor, colores[e], label=z.zone_name)
            marca(eje, z, yy, grosor)
            m.text(x_val - w_req, yy, med, tam - 0.2, st.text, weight='semibold', ha='right',
                   va='center', on=eje)
            m.text(x_val, yy, req, tam - 0.6, st.muted, ha='right', va='center', on=eje)
            m.pill(x_pil, yy, texto, colores[e], ha='right', size=tam - 0.8, on=eje)

        mal = 'deficit' in estados
        estado = 'deficit' if mal else 'velocity' if 'velocity' in estados else 'ok'
        _side(m, t("coverage.global", lang), [(f"{cobertura:.0f}", "%")],
              [t("coverage.of_required", lang, measured=thousands(medido),
                 required=thousands(requerido))],
              [(t("coverage.zones_row", lang), str(n)),
               (t("coverage.deficit_row", lang), en_deficit),
               (t("coverage.missing_row", lang),
                f"{thousands(faltante)} m³/min" if mal else "–"),
               (t("coverage.over_row", lang), str(estados.count('over'))),
               (t("coverage.status", lang),
                (t(f"coverage.{estado}", lang), colores[estado]))])

    cita = zonas[0].regulation_ref if zonas else ""
    rotulo = [t("coverage.eyebrow", lang)] + ([_short(cita)] if cita else [])
    m = Frame(style, figsize, pintar, eyebrow="  ·  ".join(rotulo), title=title,
              subtitle=t("coverage.subtitle", lang), lang=lang, cite=cita,
              side=1.62 if reporte else 0.0)
    return m.fig, m.ax


def _coverage_on_axes(ax, zonas, title: str, style: VentPyStyle, lang: str) -> Tuple[Any, Any]:
    """The coverage on an axes of the caller: grouped bars and a legend, no frame."""
    fig = ax.figure
    xs = list(range(len(zonas)))
    colores = _state_colours(style)
    ax.bar([x - 0.2 for x in xs], [z.q_required_m3min for z in zonas], width=0.4,
           color=style.muted_color, edgecolor=style.bar_edgecolor,
           linewidth=style.bar_linewidth, label=t("required", lang))
    estados = [_estado(z) for z in zonas]
    medido = ax.bar([x + 0.2 for x in xs], [z.q_measured_m3min for z in zonas], width=0.4,
                    color=[colores[e] for e in estados],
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
    manejadores = [mpatches.Patch(color=style.muted_color, label=t("required", lang))] + [
        mpatches.Patch(color=colores[e],
                       label=t("coverage.measured_status", lang, status=t(f"coverage.{e}", lang)))
        for e in dict.fromkeys(estados)]
    ax.legend(handles=manejadores, fontsize=style.legend_fontsize, loc='upper left', ncols=2,
              handlelength=1.2)
    if zonas:
        _cite(fig, zonas[0].regulation_ref, style, lang)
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

    One row per zone and one point per station. A station outside the band is ringed
    and named, with ▼ (below the minimum) or ▲ (above the maximum) before its value.

    The chart comes in the frame of the style's theme: in the report theme, a card and
    a side panel with the stations out of range; in the editorial theme, a ruled sheet.
    With ``ax`` there is no frame: one point per station on that axes.
    """
    if title is None:
        title = t("stations.title", lang)
    if params is None and getattr(result, "velocity_min_mpm", 0.0) > 0:
        # the limits the survey was judged against, so chart and result agree
        v_min, v_max = result.velocity_min_mpm, result.velocity_max_mpm
    else:
        v_min, v_max = CoverageCalculator.velocity_limits(params or CoverageParams(), config)
    if ax is not None:
        return _stations_on_axes(ax, result, config, v_min, v_max, title, style, lang)
    zonas = [(z.zone_name, list(z.stations)) for z in result.zones if len(z.stations)]
    estaciones = [s for _, grupo in zonas for s in grupo]
    velocidades = [s.velocity_mpm for s in estaciones]
    n = len(zonas)
    sin_maximo = math.isinf(v_max)
    malas = [s for s in estaciones if not s.velocity_ok]
    bajas = sum(1 for s in malas if s.velocity_mpm <= v_max)
    rango = (t("stations.minimum", lang, v_min=v_min) if sin_maximo
             else t("stations.range", lang, v_min=v_min, v_max=v_max))
    de_cuantas = t("stations.of_stations", lang, n=len(estaciones))
    mayor = max(velocidades + [v_min])
    # un máximo muy lejos de lo medido aplastaría los puntos: la franja sigue hasta el borde
    hasta = v_max if not sin_maximo and v_max <= 2.5 * mayor else None
    x_max = 1.08 * max(mayor, hasta) if hasta is not None else 1.25 * mayor
    reporte = style.theme == 'report'

    def etiqueta(s) -> str:
        if s.velocity_ok:
            return f"{s.station_id} {s.velocity_mpm:.0f}"
        return f"{s.station_id} {'▼' if s.velocity_mpm <= v_max else '▲'} {s.velocity_mpm:.0f}"

    def pintar(m):
        st, k = m.style, m.k
        x, y, w, h = m.body
        bien, mal = st.status_colors['ok'], st.status_colors['deficit']
        fondo = st.surface if reporte else st.background
        muestras = [(t("stations.in_range", lang), bien, 'point')]
        if malas:
            muestras.append((t("stations.out_block", lang), mal, 'ring'))
        muestras.append((rango, _mix(bien, fondo, 0.3), 'band'))
        arriba = _top(m, m.body, muestras, reporte, t("stations.out_block", lang),
                      f"{len(malas)} {de_cuantas}")
        pie = 0.42 if reporte else 0.4                       # números y nombre del eje
        izq, der = (x + 0.16, x + w - 0.22) if reporte else (x, x + w - 0.12)
        u = min(0.5, (arriba - y - pie) / max(n, 1))
        if reporte:
            arriba -= (arriba - y - pie - u * n) / 2
        base = arriba - u * n
        tam = min(7.4, max(5.2, 26 * u))
        ys = [arriba - u * (i + 0.64) for i in range(n)]     # arriba del punto va su valor
        w_nom = min(max((m.measure(nombre, tam) for nombre, _ in zonas), default=0.0), 0.32 * w)
        x0 = izq + w_nom + 0.16
        eje = m.axes(x0, base, der - x0, max(arriba - base, 0.05))
        eje.set_xlim(0, x_max)
        eje.set_ylim(base, max(arriba, base + 0.05))
        m.style_axes(eje, t("axis.velocity_mpm", lang))
        eje.set_yticks(ys)
        eje.set_yticklabels([])

        # Franja que permite la norma
        tope = x_max if hasta is None else hasta
        eje.add_patch(mpatches.Rectangle(
            (v_min, 0), tope - v_min, 1, transform=eje.get_xaxis_transform(), facecolor=bien,
            alpha=0.14, edgecolor='none', linewidth=0, zorder=0.5, label=rango))
        for limite in [v_min] + ([] if hasta is None else [hasta]):
            eje.plot([limite, limite], [0, 1], transform=eje.get_xaxis_transform(), color=bien,
                     linewidth=0.9 * k, linestyle=(0, (3, 2.5)), zorder=2.5)

        puntos = [(s, yy) for (_, grupo), yy in zip(zonas, ys) for s in grupo]
        eje.scatter([s.velocity_mpm for s, _ in puntos], [yy for _, yy in puntos],
                    s=(5.8 * k) ** 2, zorder=4, edgecolors=fondo, linewidths=1.1 * k,
                    color=[bien if s.velocity_ok else mal for s, _ in puntos] or 'none')
        eje.scatter([s.velocity_mpm for s, yy in puntos if not s.velocity_ok],
                    [yy for s, yy in puntos if not s.velocity_ok], s=(10.5 * k) ** 2,
                    zorder=3.9, facecolors='none', edgecolors=mal, linewidths=1.0 * k)

        # Nombres de zona y valores (con muchas estaciones, solo las que no cumplen)
        letra = max(5.0, tam - 1.4)
        px = m.scale * m.fig.dpi
        caja = eje.get_window_extent()
        a_px, a_datos = eje.transData, eje.transData.inverted()
        tinta_mal = m.legible(_mix(mal, st.text, 0.8), fondo)
        for (nombre, grupo), yy in zip(zonas, ys):
            m.text(izq + (0 if reporte else w_nom), yy, nombre, tam, st.text, va='center',
                   ha='left' if reporte else 'right', on=eje, max_w=w_nom)
            rotulos = [(s, etiqueta(s)) for s in grupo]
            paso = 0.0
            for solo_malas in (len(estaciones) > 12, True):
                rotulos = [(s, r) for s, r in rotulos if not (solo_malas and s.velocity_ok)]
                paso = max((m.measure(r, letra, weight='semibold') for _, r in rotulos),
                           default=0.0) * px + 4 * k
                if paso * (len(rotulos) - 1) <= caja.width:
                    break
            centros = _spread([a_px.transform((s.velocity_mpm, yy))[0] for s, _ in rotulos],
                              paso, caja.x0 + paso / 2 - 0.12 * px, caja.x1 - paso / 2 + 0.1 * px)
            for (s, rotulo), centro in zip(rotulos, centros):
                _stroke(eje.annotate(
                    rotulo, (a_datos.transform((centro, 0))[0], yy), xytext=(0, 4.6 * k),
                    textcoords='offset points', ha='center', va='bottom',
                    fontsize=letra * k, color=st.text if s.velocity_ok else tinta_mal,
                    annotation_clip=False, zorder=5,
                    **m.font('normal' if s.velocity_ok else 'semibold', s=rotulo)),
                    fondo, 2.0 * k)

        if reporte:
            lineas = [t("stations.below", lang, n=bajas)]
            if not sin_maximo:
                lineas.append(t("stations.above", lang, n=len(malas) - bajas))
            _side(m, t("stations.out_block", lang), [(str(len(malas)), de_cuantas)], lineas,
                  [(t("stations.range_row", lang),
                    f"≥ {v_min:g}" if sin_maximo else f"{v_min:g}–{v_max:g}"),
                   (t("stations.lowest", lang),
                    f"{min(velocidades):.0f} m/min" if velocidades else "–"),
                   (t("stations.highest", lang),
                    f"{max(velocidades):.0f} m/min" if velocidades else "–"),
                   (t("coverage.zones_row", lang), str(n)),
                   (t("coverage.status", lang),
                    (t("stations.out_block" if malas else "stations.in_range", lang),
                     mal if malas else bien))])

    norma = config.standard_name
    m = Frame(style, figsize, pintar,
              eyebrow=t("coverage.eyebrow", lang), title=title,
              subtitle=t("stations.subtitle", lang),
              lang=lang, cite=t("dashboard.standard", lang, name=norma), side=1.62 if reporte else 0.0)
    return m.fig, m.ax


def _stations_on_axes(ax, result, config, v_min: float, v_max: float, title: str,
                      style: VentPyStyle, lang: str) -> Tuple[Any, Any]:
    """The stations on an axes of the caller: one point per station, no frame."""
    fig = ax.figure
    puntos = [(f"{z.zone_name}/{s.station_id}", s) for z in result.zones for s in z.stations]
    if math.isinf(v_max):
        _reference(ax, style, v_min, t("stations.minimum", lang, v_min=v_min),
                   color=style.status_colors['ok'])
    else:
        rango = t("stations.range", lang, v_min=v_min, v_max=v_max)
        ax.add_patch(mpatches.Rectangle((0, v_min), 1, v_max - v_min,
                                        transform=ax.get_yaxis_transform(),
                                        color=style.status_colors['ok'], alpha=0.10,
                                        linewidth=0, label=rango))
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
    _cite(fig, config.standard_name, style, lang)
    return fig, ax


def _column(m, ax, x: float, width: float, top: float, color: str, label: str,
            z: float = 3) -> None:
    """Column with a rounded top, in data coordinates (set the limits of ``ax`` first)."""
    caja = ax.get_position()
    ancho, alto = m.fig.get_size_inches()
    ux = abs(ax.get_xlim()[1] - ax.get_xlim()[0]) / (caja.width * ancho)
    uy = abs(ax.get_ylim()[1] - ax.get_ylim()[0]) / (caja.height * alto)
    radio = min(0.05 * m.scale * ux, width / 2)
    hondo = 2 * radio / ux * uy            # la base redondeada queda bajo el eje, recortada
    ax.add_patch(mpatches.FancyBboxPatch(
        (x - width / 2, -hondo), width, top + hondo,
        boxstyle=f"round,pad=0,rounding_size={radio}", mutation_aspect=uy / ux, fc=color,
        ec='none', lw=0, zorder=z, label=label))


@_styled
def plot_balance_by_year(
    years: Sequence[Any],
    required_m3min: Sequence[float],
    supplied_m3min: Sequence[float],
    target_range: Optional[Tuple[float, float]] = None,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (12, 8),
    *,
    lang: str = "en",
    cite: Optional[str] = None,
) -> Tuple[Any, Tuple[Any, Any]]:
    """Required and supplied airflow per year (top) and the coverage in % (bottom).

    A narrow column is the supplied airflow, over a wide one for the required airflow.
    ``target_range`` is the coverage band aimed for in %, for example ``(100, 105)``.
    A year below 100 % is drawn in the deficit colour, with a ▼ next to its value.
    ``cite`` is the footer: the source of the airflows (a study, a table of the
    report); without it the footer gives the coverage formula.

    The chart comes in the frame of the style's theme: in the report theme, a card and
    a side panel with the first year in deficit (or the minimum margin when no year is
    in deficit); in the editorial theme, a ruled sheet.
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
    n = len(years)
    xs = list(range(n))
    bajo = [i for i, c in enumerate(cobertura) if c < 100]
    menor = min(xs, key=lambda i: cobertura[i])
    mayor = max(xs, key=lambda i: cobertura[i])
    clave = bajo[0] if bajo else menor                   # el año de la cifra clave
    diferencia = thousands(abs(supplied_m3min[clave] - required_m3min[clave]))
    if bajo:
        rotulo = t("balance.first_deficit", lang)
        lineas = [t("balance.coverage_line", lang, percent=cobertura[clave]),
                  t("balance.missing_line", lang, q=diferencia)]
        cifra = (str(years[clave]), "")
    else:
        rotulo = t("balance.min_margin", lang)
        lineas = [t("balance.year_line", lang, year=years[clave]),
                  t("balance.surplus_line", lang, q=diferencia)]
        cifra = (f"{cobertura[clave] - 100:+.0f}", "%")
    reporte = style.theme == 'report'
    extremos = cobertura + [100] + (list(target_range) if target_range else [])
    margen = 0.45 * max(max(extremos) - min(extremos), 6.0)   # aire para los valores
    piso, techo = min(extremos) - margen, max(extremos) + margen
    ejes: dict = {}

    def pintar(m):
        st, k = m.style, m.k
        x, y, w, h = m.body
        bien, mal = st.status_colors['ok'], st.status_colors['deficit']
        color = st.accent if reporte else st.series[0]
        fondo = st.surface if reporte else st.background
        muestras = [(t("balance.supplied", lang), color, 'bar')]
        if bajo:
            muestras.append((f"{t('coverage.deficit', lang)} ▼", mal, 'bar'))
        muestras += [(t("required", lang), st.neutral, 'bar'),
                     (t("balance.coverage", lang), st.primary, 'line')]
        if target_range is not None:
            muestras.append((t("balance.target", lang, low=target_range[0],
                               high=target_range[1]), _mix(bien, fondo, 0.3), 'band'))
        arriba = _top(m, m.body, muestras, reporte, rotulo,
                      "  ·  ".join([" ".join(c for c in cifra if c)] + lineas[:1]))
        if reporte:
            izq, der, pie, hueco = x + 0.6, x + w - 0.2, 0.42, 0.24
            arriba -= 0.04
        else:
            izq, der, pie, hueco = x + 0.42, x + w - 0.1, 0.4, 0.34
            arriba -= 0.16                                   # el nombre del eje va sobre él
        alto = arriba - y - pie - hueco
        eje_q = m.axes(izq, y + pie + 0.48 * alto + hueco, der - izq, 0.52 * alto, 'main')
        eje_p = m.axes(izq, y + pie, der - izq, 0.48 * alto, 'pct')
        ejes.update(main=eje_q, pct=eje_p)
        eje_q.set_ylim(0, 1.14 * max(list(required_m3min) + list(supplied_m3min)))
        eje_p.set_ylim(piso, techo)
        m.style_axes(eje_q, "", t("axis.airflow", lang))
        m.style_axes(eje_p, t("balance.year_axis", lang), t("balance.coverage_axis", lang))
        # con muchos años no entran todos los rótulos del eje
        paso_x = (der - izq) / n
        cada = math.ceil((max(m.measure(str(a), 6.2) for a in years) + 0.08) / paso_x)
        from matplotlib.ticker import MaxNLocator
        for eje in (eje_q, eje_p):
            eje.set_xlim(-0.5, n - 0.5)
            eje.set_xticks(xs[::cada])
            eje.xaxis.grid(False)
            eje.yaxis.set_major_locator(MaxNLocator(4, steps=[1, 2, 5, 10]))
        eje_p.set_xticklabels([str(years[i]) for i in xs[::cada]])
        eje_q.tick_params(axis='x', labelbottom=False, length=0)

        for i in xs:
            # lo requerido, ancho y neutro; encima y más angosto, lo suministrado
            tono = mal if i in bajo else color
            if reporte:
                _column(m, eje_q, i, 0.7, required_m3min[i], st.neutral, "", 2.5)
                _column(m, eje_q, i, 0.36, supplied_m3min[i], tono, str(years[i]))
            else:
                for ancho, q, relleno, nombre, z in (
                        (0.7, required_m3min[i], st.neutral, "", 2.5),
                        (0.36, supplied_m3min[i], tono, str(years[i]), 3)):
                    eje_q.add_patch(mpatches.Rectangle((i - ancho / 2, 0), ancho, q, fc=relleno,
                                                       ec='none', zorder=z, label=nombre))

        if target_range is not None:
            eje_p.axhspan(*target_range, facecolor=bien, alpha=0.16, linewidth=0, zorder=0.5)
        eje_p.plot([-0.5, n - 0.5], [100, 100], color=st.muted, linewidth=0.9 * k,
                   linestyle=(0, (4, 3)), zorder=2)
        punto = dict(marker=CIRCLE, markersize=5.4 * k, markeredgecolor=fondo,
                     markeredgewidth=1.1 * k)
        eje_p.plot(xs, cobertura, color=st.primary, linewidth=1.8 * k, zorder=3,
                   label=t("balance.coverage", lang), **punto)
        eje_p.plot(bajo, [cobertura[i] for i in bajo], color=mal, linestyle='none', zorder=3.1,
                   **punto)
        # el valor de cada año; si no entran todos, primero los que más importan
        tinta_mal = m.legible(_mix(mal, st.text, 0.8), fondo)
        textos = [f"{'▼ ' if c < 100 else ''}{c:.0f} %" for c in cobertura]
        anchos = [(m.measure(s, 6.2, weight='semibold') + 0.06) / paso_x for s in textos]
        # en los extremos el valor se corre hacia adentro para no salirse del eje
        lados = ['left' if a / 2 > i + 0.5 else 'right' if a / 2 > n - 0.5 - i else 'center'
                 for i, a in enumerate(anchos)]
        centros = [i + dict(left=a / 2, right=-a / 2, center=0.0)[lado]
                   for i, (a, lado) in enumerate(zip(anchos, lados))]
        # lo que baja un valor rotulado bajo su punto, en % del eje
        alto_pt = eje_p.get_position().height * eje_p.figure.get_figheight() * 72
        caida = (5 + 1.3 * 6.2) * k * (techo - piso) / alto_pt
        puestos: list = []
        for i in dict.fromkeys(bajo[:1] + [menor, mayor, n - 1, 0] + bajo + xs):
            if all(abs(centros[i] - centros[j]) >= (anchos[i] + anchos[j]) / 2 for j in puestos):
                puestos.append(i)
                en_deficit = i in bajo
                vecinos = [cobertura[j] for j in (i - 1, i + 1) if 0 <= j < n]
                # bajo el punto si la línea sube hacia los vecinos o el año está en déficit
                abajo = en_deficit or (vecinos and cobertura[i] < sum(vecinos) / len(vecinos) - 0.5
                                       and not 100 <= cobertura[i] < 100 + caida)  # ni sobre el 100 %
                _stroke(eje_p.annotate(
                    textos[i], (i, cobertura[i]), xytext=(0, (-5 if abajo else 5) * k),
                    textcoords='offset points', ha=lados[i], va='top' if abajo else 'bottom',
                    fontsize=6.2 * k, annotation_clip=False,
                    color=tinta_mal if en_deficit else st.text, zorder=5,
                    **m.font('semibold' if en_deficit else 'normal', s=textos[i])),
                    fondo, 2.0 * k)

        if reporte:
            filas = [(t("balance.years_row", lang),
                      f"{years[0]}–{years[-1]}" if n > 1 else str(years[0])),
                     (t("coverage.deficit_row", lang),
                      t("coverage.count_of", lang, k=len(bajo), n=n)),
                     (t("balance.lowest", lang), f"{cobertura[menor]:.0f} %"),
                     (t("balance.highest", lang), f"{cobertura[mayor]:.0f} %")]
            if target_range is not None:
                filas.append((t("balance.target_row", lang),
                              f"{target_range[0]:g}–{target_range[1]:g} %"))
            filas.append((t("coverage.status", lang),
                          (t("coverage.deficit" if bajo else "coverage.ok", lang),
                           mal if bajo else bien)))
            _side(m, rotulo, [cifra], lineas, filas)

    m = Frame(style, figsize, pintar, eyebrow=t("balance.eyebrow", lang), title=title,
              subtitle=t("balance.subtitle", lang), side=1.62 if reporte else 0.0,
              cite=t("balance.cite", lang) if cite is None else cite)
    return m.fig, (ejes['main'], ejes['pct'])


def _rows(table):
    """Trend table (list of dicts or DataFrame) -> list of dicts with None for empty cells."""
    filas = table.to_dict("records") if hasattr(table, "to_dict") else [dict(r) for r in table]
    for fila in filas:
        for clave, valor in fila.items():
            if isinstance(valor, float) and math.isnan(valor):
                fila[clave] = None
    return filas


def _cruce(xs, ajustes, nivel):
    """x where the fitted values cross ``nivel`` (they lie on a line), or None."""
    for x0, f0, x1, f1 in zip(xs, ajustes, xs[1:], ajustes[1:]):
        if f0 != f1 and (f0 - nivel) * (f1 - nivel) <= 0:
            return x0 + (nivel - f0) * (x1 - x0) / (f1 - f0)
    return None


def plot_gauging_trend(
    trend: Any,
    leakage_allowance_pct: Optional[float] = None,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (12, 8),
    *,
    confidence: float = 0.95,
    lang: str = "en",
    cite: Optional[str] = None,
) -> Tuple[Any, Tuple[Any, ...]]:
    """Trend of the coverage (and the leakage) of periodic gaugings, with its band.

    ``trend`` is the table of ``ventpy.tables.gauging_trend``; ``confidence`` is the
    level it was calculated with (it only names the band). Each panel has the gaugings
    as points, the fitted line (dashed where it is projected), the prediction band and
    the reference: 100 % of coverage and, for the leakage, ``leakage_allowance_pct``
    (the allowance of the demand, given by ``tables.trend_summary``). The leakage panel
    appears when the table has it.

    The report theme adds a side panel with the date the fitted coverage crosses 100 %
    and the slopes; the editorial theme puts that date in the lead. A projection
    (engineering criterion), not a compliance verdict.
    """
    import datetime as _dt
    import matplotlib.dates as mdates

    filas = _rows(trend)
    if len(filas) < 3 or "coverage_fit_pct" not in filas[0]:
        raise ValueError("trend must be the table of tables.gauging_trend")
    xs = [mdates.date2num(_dt.datetime.strptime(f["date"], "%m/%d/%Y")) for f in filas]
    medidas = [i for i, f in enumerate(filas) if f["kind"] == "measured"]
    ultimo = medidas[-1]
    paneles = ["coverage"] + (["leakage"] if "leakage_fit_pct" in filas[0] else [])
    referencia = {"coverage": 100.0, "leakage": leakage_allowance_pct}
    nivel = 100 * confidence
    if title is None:
        title = t("trend.title", lang)

    def us(x):
        d = mdates.num2date(round(x))       # al día más cercano, como trend_summary
        return f"{d.month:02d}/{d.day:02d}/{d.year}"

    def pendiente(nombre):
        a, b = filas[0][f"{nombre}_fit_pct"], filas[-1][f"{nombre}_fit_pct"]
        return (b - a) / ((xs[-1] - xs[0]) / 365.25)

    cruce = _cruce(xs, [f["coverage_fit_pct"] for f in filas], 100.0)
    cruce_f = None
    if "leakage" in paneles and leakage_allowance_pct is not None:
        cruce_f = _cruce(xs, [f["leakage_fit_pct"] for f in filas], leakage_allowance_pct)
    rotulo = t("trend.key", lang)
    lineas = [t("trend.slope_line", lang, value=pendiente("coverage"))]
    if cruce is not None:
        cifra = (us(cruce), "")
    else:
        cifra = (t("trend.none", lang), "")
        lineas.append(t("trend.not_before", lang, date=filas[-1]["date"]))
    reporte = style.theme == 'report'
    ejes: list = []

    def pintar(m):
        st, k = m.style, m.k
        x, y, w, h = m.body
        color = st.accent if reporte else st.series[0]
        fondo = st.surface if reporte else st.background
        banda = _mix(color, fondo, 0.2)
        mal = st.status_colors['deficit']
        muestras = [(t("trend.measured", lang), st.primary, 'point'),
                    (t("trend.fit", lang), color, 'line'),
                    (t("trend.band", lang), banda, 'band')]
        arriba = _top(m, m.body, muestras, reporte, rotulo,
                      "  ·  ".join([cifra[0]] + lineas[:1]))
        if reporte:
            izq, der, pie = x + 0.6, x + w - 0.2, 0.42
            arriba -= 0.04
        else:
            izq, der, pie = x + 0.42, x + w - 0.1, 0.4
            arriba -= 0.16
        hueco = 0.3
        alto = (arriba - y - pie - hueco * (len(paneles) - 1)) / len(paneles)
        margen_x = 0.04 * (xs[-1] - xs[0])
        for j, nombre in enumerate(paneles):
            base = y + pie + (len(paneles) - 1 - j) * (alto + hueco)
            eje = m.axes(izq, base, der - izq, alto, nombre)
            ejes.append(eje)
            ajuste = [f[f"{nombre}_fit_pct"] for f in filas]
            bajo_b = [f[f"{nombre}_low_pct"] for f in filas]
            alto_b = [f[f"{nombre}_high_pct"] for f in filas]
            medido = [filas[i][f"{nombre}_pct"] for i in medidas]
            ref = referencia[nombre]
            valores = ajuste + bajo_b + alto_b + medido + ([ref] if ref is not None else [])
            lo, hi = min(valores), max(valores)
            aire = 0.12 * max(hi - lo, 4.0)
            eje.set_ylim(lo - aire, hi + aire)
            eje.set_xlim(xs[0] - margen_x, xs[-1] + margen_x)
            abajo_del_todo = j == len(paneles) - 1
            m.style_axes(eje, t("trend.date_axis", lang) if abajo_del_todo else "",
                         t("balance.coverage_axis" if nombre == "coverage"
                           else "trend.leakage_axis", lang))
            eje.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=3, maxticks=7))
            eje.xaxis.set_major_formatter(mdates.DateFormatter("%m/%Y"))
            if not abajo_del_todo:
                eje.tick_params(axis='x', labelbottom=False)
            eje.xaxis.grid(False)
            # la banda: dónde caería el próximo aforo
            eje.fill_between(xs, bajo_b, alto_b, color=banda, linewidth=0, zorder=1)
            eje.plot(xs[:ultimo + 1], ajuste[:ultimo + 1], color=color, linewidth=1.8 * k,
                     zorder=3)
            eje.plot(xs[ultimo:], ajuste[ultimo:], color=color, linewidth=1.8 * k,
                     linestyle=(0, (5, 3)), zorder=3)
            if ref is not None:
                eje.axhline(ref, color=st.muted, linewidth=0.9 * k, linestyle=(0, (4, 3)),
                            zorder=2)
                etiqueta = ("100 %" if nombre == "coverage"
                            else t("trend.allowance", lang, value=ref))
                # al final del eje, donde la recta ya se alejó de la referencia
                _stroke(eje.annotate(etiqueta, (xs[-1] + margen_x, ref), xytext=(-2 * k, 3 * k),
                                     textcoords='offset points', ha='right', va='bottom',
                                     fontsize=5.8 * k, color=st.muted, zorder=4, **m.font()),
                        fondo, 2.0 * k)
            # dónde empieza la proyección
            eje.axvline(xs[ultimo], color=st.grid_color or st.muted, linewidth=0.9 * k,
                        zorder=1.5)
            if j == 0:
                eje.annotate(f"{t('trend.projection', lang)} →", (xs[ultimo], 1.0),
                             xycoords=('data', 'axes fraction'), xytext=(4 * k, -4 * k),
                             textcoords='offset points', ha='left', va='top',
                             fontsize=5.8 * k, color=st.muted, zorder=4, **m.font())
            eje.plot([xs[i] for i in medidas], medido, linestyle='none', marker=CIRCLE,
                     markersize=5.4 * k, color=st.primary, markeredgecolor=fondo,
                     markeredgewidth=1.1 * k, zorder=4)
            cruza = cruce if nombre == "coverage" else cruce_f
            if cruza is not None and ref is not None:
                eje.plot([cruza], [ref], marker=CIRCLE, markersize=6.2 * k, color=mal,
                         markeredgecolor=fondo, markeredgewidth=1.1 * k, zorder=5)
                # del lado libre de la recta: arriba a la izquierda si sube, abajo a la
                # derecha si baja
                sube = ajuste[-1] > ajuste[0]
                donde, dx, lado = cruza, (-6 if sube else 6) * k, 'right' if sube else 'left'
                x0, x1 = eje.get_xlim()
                # el ancho del texto, de unidades del marco a días del eje
                ancho = (m.measure(us(cruza), 6.2, weight='semibold') + 0.1) * (x1 - x0) / (
                    der - izq)
                if sube and cruza - ancho < x0:     # no entra a la izquierda: al borde del eje
                    donde, dx, lado = x0, 2 * k, 'left'
                _stroke(eje.annotate(
                    us(cruza), (donde, ref), xytext=(dx, (6 if sube else -6) * k),
                    textcoords='offset points', ha=lado, va='bottom' if sube else 'top',
                    fontsize=6.2 * k, color=m.legible(_mix(mal, st.text, 0.8), fondo),
                    zorder=5, **m.font('semibold')), fondo, 2.0 * k)

        if reporte:
            filas_p = [(t("trend.gaugings_row", lang), str(len(medidas))),
                       (t("trend.period_row", lang),
                        f"{filas[0]['date']} – {filas[ultimo]['date']}"),
                       (t("trend.coverage_row", lang),
                        t("trend.per_year", lang, value=pendiente("coverage")))]
            if "leakage" in paneles:
                filas_p.append((t("trend.leakage_row", lang),
                                t("trend.per_year", lang, value=pendiente("leakage"))))
                if leakage_allowance_pct is not None:
                    filas_p.append((t("trend.leakage_cross_row", lang),
                                    us(cruce_f) if cruce_f is not None else "—"))
            filas_p.append((t("trend.band_row", lang), f"{nivel:g} %"))
            _side(m, rotulo, [cifra], lineas, filas_p)

    subtitulo = t("trend.subtitle" if len(paneles) > 1 else "trend.subtitle_coverage", lang,
                  level=nivel)
    m = Frame(style, figsize, pintar, eyebrow=t("trend.eyebrow", lang), title=title,
              subtitle=subtitulo, side=1.62 if reporte else 0.0,
              cite=t("trend.cite", lang, level=nivel) if cite is None else cite)
    return m.fig, tuple(ejes)


def plot_temperature_by_year(
    temperatures: Any,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (12, 8),
    *,
    lang: str = "en",
    cite: Optional[str] = None,
) -> Tuple[Any, Any]:
    """Estimated air (solid) and virgin rock (dashed) temperatures by year, one colour per zone.

    ``temperatures`` is the table of ``ventpy.tables.temperature_table``. The bands mark
    24 to 29 C (the 30 m/min velocity floor) and above 29 C (a WBGT heat stress
    assessment). The air leaves out the heat from the rock: it is a lower bound.

    The report theme adds a side panel with the first year above 29 C (or the hottest
    air when no year passes it); the editorial theme puts it in the lead. A projection
    (engineering criterion), not a compliance verdict.
    """
    filas = _rows(temperatures)
    if not filas or "air_temp_c" not in filas[0]:
        raise ValueError("temperatures must be the table of tables.temperature_table")
    zonas = list(dict.fromkeys(f["zone"] for f in filas))
    anios = sorted({int(f["year"]) for f in filas})
    if title is None:
        title = t("temperature.title", lang)
    calientes = [f for f in filas if f["air_temp_c"] > 29.0]
    mayor = max(filas, key=lambda f: f["air_temp_c"])
    if calientes:
        clave = min(calientes, key=lambda f: (f["year"], -f["air_temp_c"]))
        rotulo = t("temperature.first_above", lang)
        cifra = (str(int(clave["year"])), "")
    else:
        clave = mayor
        rotulo = t("temperature.hottest", lang)
        cifra = (f"{clave['air_temp_c']:.1f}", " °C")
    lineas = [clave["zone"] or t("temperature.mine", lang),
              t("temperature.air_line", lang, value=clave["air_temp_c"], year=int(clave["year"]))]
    reporte = style.theme == 'report'
    ejes: list = []

    def pintar(m):
        st, k = m.style, m.k
        x, y, w, h = m.body
        fondo = st.surface if reporte else st.background
        tibio = _mix(st.status_colors['near'], fondo, 0.16)
        caliente = _mix(st.status_colors['deficit'], fondo, 0.14)
        colores = {z: st.series[i % len(st.series)] for i, z in enumerate(zonas)}
        muestras = [(z or t("temperature.mine", lang), colores[z], 'line') for z in zonas]
        muestras += [("24–29 °C", tibio, 'band'), ("> 29 °C", caliente, 'band')]
        # la línea del aire ya trae el año: la cifra solo cuando es una temperatura
        arriba = _top(m, m.body, muestras, reporte, rotulo,
                      "  ·  ".join(([] if calientes else [cifra[0] + cifra[1]]) + lineas))
        if reporte:
            izq, der, pie = x + 0.6, x + w - 0.2, 0.42
            arriba -= 0.04
        else:
            izq, der, pie = x + 0.42, x + w - 0.1, 0.4
            arriba -= 0.16
        eje = m.axes(izq, y + pie, der - izq, arriba - y - pie, 'main')
        ejes.append(eje)
        valores = [f["air_temp_c"] for f in filas] + [f["rock_temp_c"] for f in filas] + [24, 29]
        lo, hi = min(valores), max(valores)
        aire = 0.1 * max(hi - lo, 6.0)
        eje.set_ylim(lo - aire, hi + aire)
        margen = 0.35 if len(anios) > 1 else 0.6
        eje.set_xlim(anios[0] - margen, anios[-1] + margen)
        m.style_axes(eje, t("balance.year_axis", lang), t("temperature.axis", lang))
        eje.set_xticks(anios)
        eje.set_xticklabels([str(a) for a in anios])
        eje.xaxis.grid(False)
        eje.axhspan(24.0, 29.0, color=tibio, linewidth=0, zorder=0.5)
        eje.axhspan(29.0, hi + aire, color=caliente, linewidth=0, zorder=0.5)
        for nivel in (24.0, 29.0):
            eje.axhline(nivel, color=st.muted, linewidth=0.8 * k, linestyle=(0, (4, 3)),
                        zorder=1)
            _stroke(eje.annotate(f"{nivel:g} °C", (anios[-1] + margen, nivel),
                                 xytext=(-2 * k, 3 * k), textcoords='offset points',
                                 ha='right', va='bottom', fontsize=5.8 * k, color=st.muted,
                                 zorder=4, **m.font()), fondo, 2.0 * k)
        for zona in zonas:
            propias = sorted((f for f in filas if f["zone"] == zona), key=lambda f: f["year"])
            xs = [int(f["year"]) for f in propias]
            eje.plot(xs, [f["rock_temp_c"] for f in propias], color=colores[zona],
                     linewidth=1.1 * k, linestyle=(0, (5, 3)), alpha=0.75, zorder=2)
            eje.plot(xs, [f["air_temp_c"] for f in propias], color=colores[zona],
                     linewidth=1.8 * k, marker=CIRCLE, markersize=4.8 * k,
                     markeredgecolor=fondo, markeredgewidth=1.0 * k, zorder=3)
        if calientes:
            eje.plot([int(clave["year"])], [clave["air_temp_c"]], marker=CIRCLE,
                     markersize=8.4 * k, markerfacecolor='none',
                     markeredgecolor=st.status_colors['deficit'], markeredgewidth=1.2 * k,
                     linestyle='none', zorder=5)

        if reporte:
            primeros = [f for f in filas if f["air_temp_c"] >= 24.0]
            filas_p = [(t("temperature.zones_row", lang), str(len(zonas))),
                       (t("balance.years_row", lang), f"{anios[0]}–{anios[-1]}"),
                       (t("temperature.hottest_air_row", lang),
                        f"{mayor['air_temp_c']:.1f} °C ({int(mayor['year'])})"),
                       (t("temperature.hottest_rock_row", lang),
                        f"{max(f['rock_temp_c'] for f in filas):.1f} °C"),
                       (t("temperature.first_24_row", lang),
                        str(min(int(f["year"]) for f in primeros)) if primeros else "—")]
            _side(m, rotulo, [cifra], lineas, filas_p)

    m = Frame(style, figsize, pintar, eyebrow=t("balance.eyebrow", lang), title=title,
              subtitle=t("temperature.subtitle", lang), side=1.62 if reporte else 0.0,
              cite=t("temperature.cite", lang) if cite is None else cite)
    return m.fig, ejes[0]


def plot_methane_by_year(
    methane: Any,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (12, 8),
    *,
    lang: str = "en",
    cite: Optional[str] = None,
) -> Tuple[Any, Any]:
    """Airflow to dilute the methane (solid) and supplied airflow (dashed) by year and zone.

    ``methane`` is the table of ``ventpy.tables.methane_table``. A year whose supplied
    airflow does not reach the dilution airflow is ringed in the deficit colour.

    The report theme adds a side panel with the first year in deficit (or the highest
    dilution airflow when there is none); the editorial theme puts it in the lead. A
    projection (engineering criterion), not a compliance verdict.
    """
    filas = _rows(methane)
    if not filas or "q_dilution_m3min" not in filas[0]:
        raise ValueError("methane must be the table of tables.methane_table")
    zonas = list(dict.fromkeys(f["zone"] for f in filas))
    anios = sorted({int(f["year"]) for f in filas})
    if title is None:
        title = t("methane.title", lang)
    deficit = [f for f in filas if f.get("in_deficit") is True]
    mayor = max(filas, key=lambda f: f["q_dilution_m3min"])
    if deficit:
        clave = min(deficit, key=lambda f: (f["year"], f["coverage_pct"]))
        rotulo = t("balance.first_deficit", lang)
        cifra = (str(int(clave["year"])), "")
        lineas = [clave["zone"] or t("temperature.mine", lang),
                  t("balance.coverage_line", lang, percent=clave["coverage_pct"])]
    else:
        clave = mayor
        rotulo = t("methane.highest", lang)
        cifra = (thousands(clave["q_dilution_m3min"]), " m³/min")
        lineas = [clave["zone"] or t("temperature.mine", lang),
                  t("balance.year_line", lang, year=int(clave["year"]))]
    con_suministro = any(f.get("q_supplied_m3min") is not None for f in filas)
    limites = sorted({f["limit_pct"] for f in filas})
    reporte = style.theme == 'report'
    ejes: list = []

    def pintar(m):
        st, k = m.style, m.k
        x, y, w, h = m.body
        fondo = st.surface if reporte else st.background
        mal = st.status_colors['deficit']
        colores = {z: st.series[i % len(st.series)] for i, z in enumerate(zonas)}
        muestras = [(z or t("temperature.mine", lang), colores[z], 'line') for z in zonas]
        if deficit:
            muestras.append((t("methane.deficit", lang), mal, 'ring'))
        arriba = _top(m, m.body, muestras, reporte, rotulo,
                      "  ·  ".join(([] if deficit else [cifra[0] + cifra[1]]) + lineas))
        if reporte:
            izq, der, pie = x + 0.6, x + w - 0.2, 0.42
            arriba -= 0.04
        else:
            izq, der, pie = x + 0.42, x + w - 0.1, 0.4
            arriba -= 0.16
        eje = m.axes(izq, y + pie, der - izq, arriba - y - pie, 'main')
        ejes.append(eje)
        valores = [f["q_dilution_m3min"] for f in filas] + [
            f["q_supplied_m3min"] for f in filas if f.get("q_supplied_m3min") is not None]
        hi = max(valores)
        eje.set_ylim(0, hi * 1.15 if hi > 0 else 1.0)
        margen = 0.35 if len(anios) > 1 else 0.6
        eje.set_xlim(anios[0] - margen, anios[-1] + margen)
        m.style_axes(eje, t("balance.year_axis", lang), t("methane.axis", lang))
        eje.set_xticks(anios)
        eje.set_xticklabels([str(a) for a in anios])
        eje.xaxis.grid(False)
        for zona in zonas:
            propias = sorted((f for f in filas if f["zone"] == zona), key=lambda f: f["year"])
            xs = [int(f["year"]) for f in propias]
            con = [f for f in propias if f.get("q_supplied_m3min") is not None]
            if con:
                eje.plot([int(f["year"]) for f in con], [f["q_supplied_m3min"] for f in con],
                         color=colores[zona], linewidth=1.1 * k, linestyle=(0, (5, 3)),
                         alpha=0.8, zorder=2)
            eje.plot(xs, [f["q_dilution_m3min"] for f in propias], color=colores[zona],
                     linewidth=1.8 * k, marker=CIRCLE, markersize=4.8 * k,
                     markeredgecolor=fondo, markeredgewidth=1.0 * k, zorder=3)
            faltan = [f for f in propias if f.get("in_deficit") is True]
            if faltan:
                eje.plot([int(f["year"]) for f in faltan],
                         [f["q_dilution_m3min"] for f in faltan], marker=CIRCLE,
                         markersize=8.4 * k, markerfacecolor='none', markeredgecolor=mal,
                         markeredgewidth=1.2 * k, linestyle='none', zorder=5)

        if reporte:
            categorias = sorted({f["category"].split(" (")[0] for f in filas if f["category"]})
            filas_p = [(t("temperature.zones_row", lang), str(len(zonas))),
                       (t("balance.years_row", lang), f"{anios[0]}–{anios[-1]}"),
                       (t("methane.emission_row", lang),
                        f"{max(f['emission_m3min'] for f in filas):.1f} m³/min"),
                       (t("methane.limit_row", lang),
                        " / ".join(f"{v:.1f}" if v * 10 == int(v * 10) else f"{v:g}"
                                   for v in limites) + " %")]
            if categorias:
                filas_p.append((t("methane.category_row", lang), ", ".join(categorias)))
            _side(m, rotulo, [cifra], lineas, filas_p)

    subtitulo = t("methane.subtitle" if con_suministro else "methane.subtitle_required", lang)
    m = Frame(style, figsize, pintar, eyebrow=t("balance.eyebrow", lang), title=title,
              subtitle=subtitulo, side=1.62 if reporte else 0.0,
              cite=t("methane.cite", lang) if cite is None else cite)
    return m.fig, ejes[0]


def plot_energy_by_year(
    energy: Any,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (12, 8),
    *,
    lang: str = "en",
    cite: Optional[str] = None,
) -> Tuple[Any, Any]:
    """Ventilation energy by year, stacked by fan, with the total with VFDs (dashed).

    ``energy`` is the table of ``ventpy.tables.energy_table``. The dashed line, when there
    is a VFD scenario, is the total of the year with a VFD on the fans where it applies.

    The report theme adds a side panel with the year of highest cost (or energy when
    there is no tariff); the editorial theme puts it in the lead. A projection
    (engineering criterion): no standard requires it.
    """
    from ..tables import energy_totals

    filas = _rows(energy)
    if not filas or "energy_mwh" not in filas[0]:
        raise ValueError("energy must be the table of tables.energy_table")
    totales = _rows(energy_totals(filas))
    ventiladores = list(dict.fromkeys(f["fan"] for f in filas))
    anios = [int(r["year"]) for r in totales]
    if title is None:
        title = t("energy.title", lang)
    moneda = totales[0]["currency"]
    con_costo = [r for r in totales if r["cost"] is not None]
    con_vfd = [r for r in totales if r["vfd_energy_mwh"] is not None]
    if con_costo:
        clave = max(con_costo, key=lambda r: r["cost"])
        rotulo = t("energy.highest_cost", lang)
        cifra = (thousands(clave["cost"]), f" {moneda}")
    else:
        clave = max(totales, key=lambda r: r["energy_mwh"])
        rotulo = t("energy.highest_energy", lang)
        cifra = (thousands(clave["energy_mwh"]), " MWh")
    lineas = [t("balance.year_line", lang, year=int(clave["year"])),
              f"{thousands(clave['energy_mwh'])} MWh"]
    reporte = style.theme == 'report'
    ejes: list = []

    def pintar(m):
        st, k = m.style, m.k
        x, y, w, h = m.body
        colores = {v: st.series[i % len(st.series)] for i, v in enumerate(ventiladores)}
        muestras = [(v or t("energy.fan", lang), colores[v], 'bar') for v in ventiladores]
        if con_vfd:
            muestras.append((t("energy.vfd", lang), st.text, 'line'))
        arriba = _top(m, m.body, muestras, reporte, rotulo,
                      "  ·  ".join([cifra[0] + cifra[1]] + lineas))
        if reporte:
            izq, der, pie = x + 0.6, x + w - 0.2, 0.42
            arriba -= 0.04
        else:
            izq, der, pie = x + 0.42, x + w - 0.1, 0.4
            arriba -= 0.16
        eje = m.axes(izq, y + pie, der - izq, arriba - y - pie, 'main')
        ejes.append(eje)
        hi = max(r["energy_mwh"] for r in totales)
        eje.set_ylim(0, hi * 1.15 if hi > 0 else 1.0)
        margen = 0.6
        eje.set_xlim(anios[0] - margen, anios[-1] + margen)
        m.style_axes(eje, t("balance.year_axis", lang), t("energy.axis", lang))
        eje.set_xticks(anios)
        eje.set_xticklabels([str(a) for a in anios])
        eje.xaxis.grid(False)
        base = {a: 0.0 for a in anios}
        for v in ventiladores:
            propias = [f for f in filas if f["fan"] == v]
            xs = [int(f["year"]) for f in propias]
            ys = [f["energy_mwh"] for f in propias]
            eje.bar(xs, ys, width=0.56, bottom=[base[a] for a in xs], color=colores[v],
                    edgecolor=st.surface if reporte else st.background, linewidth=0.8 * k,
                    zorder=2)
            for a, e in zip(xs, ys):
                base[a] += e
        if con_vfd:
            eje.plot([int(r["year"]) for r in con_vfd], [r["vfd_energy_mwh"] for r in con_vfd],
                     color=st.text, linewidth=1.4 * k, linestyle=(0, (5, 3)), marker=CIRCLE,
                     markersize=4.2 * k, zorder=4)

        if reporte:
            filas_p = [(t("energy.fans_row", lang), str(len(ventiladores))),
                       (t("balance.years_row", lang), f"{anios[0]}–{anios[-1]}"),
                       (t("energy.power_row", lang),
                        f"{thousands(max(r['power_kw'] for r in totales))} kW"),
                       (t("energy.plan_row", lang),
                        f"{thousands(sum(r['energy_mwh'] for r in totales))} MWh")]
            if con_vfd:
                ahorro = sum(r["energy_mwh"] - r["vfd_energy_mwh"] for r in con_vfd)
                filas_p.append((t("energy.saving_row", lang), f"{thousands(ahorro)} MWh"))
            _side(m, rotulo, [cifra], lineas, filas_p)

    subtitulo = t("energy.subtitle_vfd" if con_vfd else "energy.subtitle", lang)
    m = Frame(style, figsize, pintar, eyebrow=t("balance.eyebrow", lang), title=title,
              subtitle=subtitulo, side=1.62 if reporte else 0.0,
              cite=t("energy.cite", lang) if cite is None else cite)
    return m.fig, ejes[0]


def plot_gas_forecast(
    readings: Any,
    forecast: Any,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (12, 8),
    *,
    lang: str = "en",
    cite: Optional[str] = None,
) -> Tuple[Any, Any]:
    """Readings (solid), forecast (dashed) and prediction band of each gas sensor.

    ``readings`` is the table given to ``ventpy.tables.gas_forecast`` and ``forecast``
    its result. The values are drawn in % of the limit of each gas, so that gases in
    different units share the axis: the limit is 100 %.

    The report theme adds a side panel with the first forecast at the limit (or the
    highest forecast); the editorial theme puts it in the lead. A projection of the trend
    (engineering criterion), NOT an alarm system.
    """
    import datetime as _dt
    import matplotlib.dates as mdates
    from ..tables import _gas_history, first_gas_crossings

    filas = _rows(forecast)
    if not filas or "upper" not in filas[0]:
        raise ValueError("forecast must be the table of tables.gas_forecast")
    historia = _gas_history(readings, filas)
    series = list(dict.fromkeys((f["sensor"], f["gas"]) for f in filas))
    if title is None:
        title = t("gasfc.title", lang)

    def nombre(clave):
        return f"{clave[0]} {clave[1]}" if clave[0] else clave[1]

    def hora(texto):
        fmt = "%m/%d/%Y %H:%M:%S" if texto.count(":") == 2 else "%m/%d/%Y %H:%M"
        return mdates.date2num(_dt.datetime.strptime(texto, fmt))

    cruces = first_gas_crossings(filas)
    primeros = [(cruces[s][g]["forecast"], (s, g)) for s, g in series
                if cruces[s][g]["forecast"] is not None]
    pct = {k: [100.0 * f["forecast"] / f["limit"] for f in filas if (f["sensor"], f["gas"]) == k]
           for k in series}
    if primeros:
        cuando, clave = min(primeros, key=lambda p: hora(p[0]))
        rotulo = t("gasfc.first", lang)
        cifra = (cuando.split(" ")[1], "")
        lineas = [nombre(clave), cuando.split(" ")[0]]
    else:
        clave = max(series, key=lambda k: max(pct[k]))
        rotulo = t("gasfc.highest", lang)
        cifra = (f"{max(pct[clave]):.0f}", " %")
        lineas = [nombre(clave), t("gasfc.of_limit", lang)]
    reporte = style.theme == 'report'
    ejes: list = []

    def pintar(m):
        st, k = m.style, m.k
        x, y, w, h = m.body
        fondo = st.surface if reporte else st.background
        colores = {c: st.series[i % len(st.series)] for i, c in enumerate(series)}
        muestras = [(nombre(c), colores[c], 'line') for c in series]
        arriba = _top(m, m.body, muestras, reporte, rotulo,
                      "  ·  ".join([cifra[0] + cifra[1]] + lineas))
        if reporte:
            izq, der, pie = x + 0.6, x + w - 0.2, 0.42
            arriba -= 0.04
        else:
            izq, der, pie = x + 0.42, x + w - 0.1, 0.4
            arriba -= 0.16
        eje = m.axes(izq, y + pie, der - izq, arriba - y - pie, 'main')
        ejes.append(eje)
        valores, inicio = [100.0], None
        for c in series:
            propias = [f for f in filas if (f["sensor"], f["gas"]) == c]
            limite = propias[0]["limit"]
            hx = [mdates.date2num(tm) for tm, _ in historia.get(c, [])]
            hy = [100.0 * v / limite for _, v in historia.get(c, [])]
            fx = [hora(f["time"]) for f in propias]
            fy = [100.0 * f["forecast"] / limite for f in propias]
            lo = [100.0 * f["lower"] / limite for f in propias]
            hi = [100.0 * f["upper"] / limite for f in propias]
            if hx:
                fx, fy, lo, hi = [hx[-1]] + fx, [hy[-1]] + fy, [hy[-1]] + lo, [hy[-1]] + hi
                inicio = hx[-1] if inicio is None else max(inicio, hx[-1])
            valores += hy + hi
            eje.fill_between(fx, lo, hi, color=colores[c], alpha=0.16, linewidth=0, zorder=1)
            eje.plot(hx, hy, color=colores[c], linewidth=1.6 * k, zorder=3)
            eje.plot(fx, fy, color=colores[c], linewidth=1.6 * k, linestyle=(0, (5, 3)),
                     zorder=3)
        eje.set_ylim(0, max(valores) * 1.12)
        m.style_axes(eje, t("gasfc.time_axis", lang), t("gasfc.axis", lang))
        eje.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=3, maxticks=7))
        eje.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
        eje.xaxis.grid(False)
        eje.axhline(100.0, color=st.status_colors['deficit'], linewidth=1.0 * k,
                    linestyle=(0, (4, 3)), zorder=2)
        _stroke(eje.annotate(t("gasfc.limit", lang), (1.0, 100.0), xycoords=('axes fraction',
                             'data'), xytext=(-2 * k, 3 * k), textcoords='offset points',
                             ha='right', va='bottom', fontsize=5.8 * k,
                             color=st.status_colors['deficit'], zorder=4, **m.font()),
                fondo, 2.0 * k)
        if inicio is not None:
            eje.axvline(inicio, color=st.grid_color or st.muted, linewidth=0.9 * k, zorder=1.5)

        if reporte:
            # del último dato usado al último paso pronosticado, en la primera serie
            propias = [f for f in filas if (f["sensor"], f["gas"]) == series[0]]
            ultimo = historia.get(series[0])
            minutos = (round((hora(propias[-1]["time"]) - mdates.date2num(ultimo[-1][0])) * 1440)
                       if ultimo else len(propias))
            filas_p = [(t("gasfc.series_row", lang), str(len(series))),
                       (t("gasfc.horizon_row", lang), f"{minutos} min"),
                       (t("gasfc.highest_row", lang),
                        f"{max(max(v) for v in pct.values()):.0f} %")]
            superior = [(cruces[s][g]["upper"], (s, g)) for s, g in series
                        if cruces[s][g]["upper"] is not None]
            if superior:
                filas_p.append((t("gasfc.upper_row", lang),
                                min(superior, key=lambda p: hora(p[0]))[0].split(" ")[1]))
            _side(m, rotulo, [cifra], lineas, filas_p)

    m = Frame(style, figsize, pintar, eyebrow=t("gasfc.eyebrow", lang), title=title,
              subtitle=t("gasfc.subtitle", lang), side=1.62 if reporte else 0.0,
              cite=t("gasfc.cite", lang) if cite is None else cite)
    return m.fig, ejes[0]


__all__ = [
    'plot_coverage',
    'plot_station_velocities',
    'plot_balance_by_year',
    'plot_gauging_trend',
    'plot_temperature_by_year',
    'plot_methane_by_year',
    'plot_energy_by_year',
    'plot_gas_forecast',
]
