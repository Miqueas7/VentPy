"""Charts of each criterion on its own (blasting, dust, thermal, leakage) and of gases.

Functions that sweep a parameter change the given object point by point and restore
it when they finish (VentPy parameter objects cannot be copied).

Each chart comes in the frame of the style's theme (report: a card and a side panel
with the key figures; editorial: a ruled sheet with the lines named at their ends).
With ``ax`` there is no frame: only the chart, on that axes.
"""

from __future__ import annotations

import math
import re
import textwrap
import warnings
from contextlib import contextmanager
from typing import Any, Callable, List, Optional, Sequence, Tuple

from .._ventpy_core import (
    ConcentrationUnit,
    GasType,
    RegulatoryConfig,
    VentilationGovernor,
    calculate_blasting_flow,
    calculate_dust_flow,
    calculate_thermal_flow,
    gas_limits,
    lmp_for,
)
from ._base import (
    ALL_STANDARDS,
    DEFAULT_STYLE,
    VentPyStyle,
    _cite,
    _halo,
    _mix,
    _name_lines,
    _no_data,
    _own,
    _reference,
    _style_axes,
    _styled,
    standard_label,
)
from ._frame import Frame, thousands
from ._i18n import CIRCLE, t

_DASH = "–"
_FLOW = "m³/min"
_DOTTED = (0, (1, 2.2))


@contextmanager
def _restaurar(obj, campo: str):
    """Restore ``obj.campo`` whatever happens during the sweep."""
    original = getattr(obj, campo)
    try:
        yield
    finally:
        setattr(obj, campo, original)


def _barrer(obj, campo: str, valores: Sequence[float], calcular: Callable[[], Any]):
    """Compute at each value; skip (with a warning) those the library rejects."""
    xs, resultados = [], []
    with _restaurar(obj, campo):
        for v in valores:
            setattr(obj, campo, v)
            try:
                resultados.append(calcular())
            except ValueError as e:
                warnings.warn(f"{campo} = {v} skipped: {e}", UserWarning, stacklevel=3)
                continue
            xs.append(v)
    return xs, resultados


def _dato(calcular: Callable[[], Any]):
    """The result at the parameters as given, or None if the library rejects them."""
    try:
        return calcular()
    except ValueError:
        return None


# --- Piezas comunes de los gráficos enmarcados -----------------------------------


def _rango(xs: Sequence[float]) -> Tuple[float, float]:
    """Limits of an axis: the data plus a small margin at each side."""
    bajo, alto = min(xs), max(xs)
    margen = 0.03 * (alto - bajo) or 1.0
    return bajo - margen, alto + margen


def _lienzo(m, muestras=(), derecha: float = 0.25):
    """Data axes in the body: on a card under its key (report) or on the open sheet.

    ``derecha`` is the room kept at the right of the editorial axes for the line names.
    """
    x, y, w, h = m.body
    if m.theme == 'report':
        m.box(x, y, w, h)
        filas = m.key(x + 0.2, y + h - 0.2, muestras, w - 0.4) if muestras else 0
        return m.axes(x + 0.6, y + 0.42, w - 0.8, h - 0.42 - 0.22 - 0.17 * filas)
    return m.axes(x + 0.45, y + 0.4, w - 0.45 - derecha, h - 0.4 - 0.26)


def _vacio(m, eje, lang: str) -> None:
    """Empty chart: the frame stays and the axes says there is no data."""
    eje.set_xlim(0, 1)
    eje.set_ylim(0, 1)
    m.style_axes(eje)
    eje.set_xticks([])
    eje.set_yticks([])
    eje.text(0.5, 0.5, t("no_data", lang), ha='center', va='center', transform=eje.transAxes,
             fontsize=9 * m.k, color=m.style.muted, **m.font())


def _fondo(m) -> str:
    """Colour behind the data: the card (report) or the page (editorial)."""
    return m.style.surface if m.theme == 'report' else m.style.background


def _punto(m, eje, x: float, y: float, color: str, label: str, guides: bool = True):
    """Design point: a dot (with a halo in the report) and dotted guides to the axes."""
    st, k = m.style, m.k
    if guides:
        guia = dict(colors=st.muted, linewidth=0.7 * k, linestyles=[_DOTTED], zorder=2.8)
        eje.vlines(x, eje.get_ylim()[0], y, **guia)
        eje.hlines(y, eje.get_xlim()[0], x, **guia)
    if m.theme == 'report':
        eje.scatter([x], [y], s=(17 * k) ** 2, facecolors=color, alpha=0.2, linewidths=0,
                    zorder=5)
    return eje.scatter([x], [y], s=(9 * k) ** 2, facecolors=color, edgecolors=_fondo(m),
                       linewidths=1.6 * k, zorder=6, label=label)


def _lectura(m, eje, s: str, xy, color: str, offset, ha: str, va: str = 'center',
             size: float = 6.6):
    """Reading next to a point: a pill (report) or plain figures on the sheet (editorial)."""
    if m.theme == 'report':
        return m.tag(eje, s, xy, color, offset=offset, ha=ha, va=va, size=size)
    k = m.k
    return eje.annotate(
        s, xy, xytext=(offset[0] * k, offset[1] * k), textcoords='offset points', ha=ha, va=va,
        fontsize=(size + 0.4) * k, color=m.legible(color), zorder=7, annotation_clip=False,
        bbox=dict(facecolor=m.style.background, edgecolor='none', pad=1.2 * k),
        **m.font('bold'))


def _lectura_con_guia(m, eje, s: str, xy, donde: Tuple[float, float], color: str):
    """Pill at a free place of the axes (axes fractions), joined to its point by a thin line."""
    k = m.k
    encima = eje.transAxes.inverted().transform(eje.transData.transform(xy))[1] > donde[1]
    return eje.annotate(
        s, xy, xytext=donde, textcoords='axes fraction', ha='left', va='center',
        fontsize=6.6 * k, color=m.ink(color), zorder=7, annotation_clip=False,
        bbox=dict(boxstyle='round,pad=0.42,rounding_size=1.0', fc=color, ec='none'),
        arrowprops=dict(arrowstyle='-', color=color, linewidth=0.9 * k, shrinkA=0,
                        shrinkB=6 * k, relpos=(0.12, 1.0 if encima else 0.0)),
        **m.font('semibold', s=s))


def _nota(m, eje, xy, donde: Tuple[float, float], lectura: str, color: str, lang: str) -> None:
    """Editorial reading of the design point: its name in serif and the figures under it.

    ``donde`` is the top centre of the note, in axes fractions; a thin line joins it
    to the point.
    """
    k, st = m.k, m.style
    alto = eje.transAxes.inverted().transform(eje.transData.transform(xy))[1]
    encima = alto > donde[1]          # el punto queda sobre la nota: la línea sale por arriba
    renglones = lectura.count("\n") + 1
    eje.annotate(t("criteria.design_point", lang), xy, xytext=donde,
                 textcoords='axes fraction', ha='center', va='top', fontsize=9.2 * k,
                 color=m.legible(color), **m.font('bold', serif=True),
                 arrowprops=dict(arrowstyle='-', color=st.text, linewidth=0.6 * k,
                                 shrinkA=(2 if encima else 7 + 11 * renglones) * k,
                                 shrinkB=6 * k, relpos=(0.5, 1.0 if encima else 0.0)))
    eje.annotate(lectura, donde, xycoords='axes fraction', xytext=(0, -13 * k),
                 textcoords='offset points', ha='center', va='top', fontsize=7.6 * k,
                 color=st.text, linespacing=1.3, **m.font())


def _panel(m, label: str, value: Optional[float], lines: Sequence[str], rows) -> None:
    """Side panel: the key airflow in the dark block and a data sheet under it."""
    sx, sy, sw, sh = m.side
    lleno = 1.02 if lines else 0.84
    alto = min(lleno, 0.46 * (sh - 0.1))
    cifra = (thousands(value), _FLOW) if value is not None else (_DASH, "")
    m.stat(sx, sy + sh - alto, sw, alto, label, [cifra], lines=lines,
           big=22 * min(1.0, alto / lleno))
    m.table(sx, sy, sw, sh - alto - 0.1, rows, step=0.4)


def _zona_alerta(m, eje, desde: float, hasta: float, label: str):
    """Zone out of the limit: a tinted band (report) or a hatched one (editorial)."""
    st, fondo = m.style, _fondo(m)
    if m.theme == 'report':
        return eje.axvspan(desde, hasta, facecolor=st.alert, alpha=0.13, linewidth=0,
                           zorder=0.5, label=label)
    return eje.axvspan(desde, hasta, facecolor=_mix(st.alert, fondo, 0.10),
                       edgecolor=_mix(st.alert, fondo, 0.42), hatch='////', linewidth=0,
                       zorder=0.5, label=label)


def _tinta_alerta(m) -> str:
    """Alert ink that reads as small text over the background of the data."""
    return m.legible(_mix(m.style.alert, m.style.text, 0.75), _fondo(m))


# --- Voladura ---------------------------------------------------------------------


@_styled
def plot_blasting_flow_vs_time(
    params: Any,
    config: Any,
    times_min: Optional[Sequence[float]] = None,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (10, 6),
    ax: Optional[Any] = None,
    *,
    lang: str = "en",
) -> Tuple[Any, Any]:
    """Blasting airflow (total, for CO and for NOx) against the dilution time.

    The point at ``params.dilution_time_min`` is marked and read: its airflow, the
    criterion that governs and whether the time is within ``config.max_dilution_time``.
    """
    if title is None:
        title = t("blasting.title", lang)
    if times_min is None:
        tope = int(2 * config.max_dilution_time)
        times_min = [float(t) for t in range(5, tope + 1)]   # cada minuto: curva suave
    # 0 es «el tiempo de la configuración» para la librería: no es un punto de la curva
    for v in times_min:
        if v <= 0:
            warnings.warn(f"dilution_time_min = {v} skipped: the time must be positive",
                          UserWarning, stacklevel=2)
    times_min = [v for v in times_min if v > 0]
    dado = _dato(lambda: calculate_blasting_flow(params, config))
    xs, rs = _barrer(params, 'dilution_time_min', times_min,
                     lambda: calculate_blasting_flow(params, config))
    cita = rs[-1].regulation_ref if rs else config.standard_name
    if ax is not None:
        return _blasting_on_axes(ax, xs, rs, config, title, cita, style, lang)
    if not rs:
        warnings.warn(t("no_data", "en"), UserWarning, stacklevel=3)

    reporte = style.theme == 'report'
    t_max = config.max_dilution_time
    t0 = dado.dilution_time_min if dado is not None else params.dilution_time_min
    nombres = {"blasting.co": 'q_for_co_dilution', "blasting.nox": 'q_for_nox_dilution',
               "blasting.min_velocity": 'q_for_min_velocity',
               "blasting.exchange": 'q_for_volume_exchange'}
    guia = dado if dado is not None else (rs[-1] if rs else None)
    gobierna = max(nombres, key=lambda c: getattr(guia, nombres[c])) if guia else ""
    q_total = [r.q_blasting for r in rs]
    q_co = [r.q_for_co_dilution for r in rs]
    q_nox = [r.q_for_nox_dilution for r in rs]

    def pintar(m):
        st, k = m.style, m.k
        # el gas que gobierna va en el acento, dentro de la línea gruesa del total
        c_co = st.accent if gobierna == "blasting.co" else st.neutral_strong
        c_nox = st.accent if gobierna == "blasting.nox" else st.neutral_strong
        total = st.primary if reporte else st.text
        eje = _lienzo(m, [(t("blasting.q", lang), total, 'line'),
                          (t("blasting.co", lang), c_co, 'line'),
                          (t("blasting.nox", lang), c_nox, 'line')], derecha=1.3)
        if not rs:
            return _vacio(m, eje, lang)
        x0, x1 = _rango(xs)
        techo = max(q_total) * 1.12 or 1.0
        eje.set_xlim(x0, x1)
        eje.set_ylim(0, techo)
        m.style_axes(eje, t("blasting.time_axis", lang), t("axis.airflow", lang))

        if t_max < x1:      # más allá del tiempo máximo de la norma
            eje.axvspan(max(t_max, x0), x1, facecolor=st.alert, alpha=0.09, linewidth=0,
                        zorder=0.5)
        if x0 < t_max < x1:
            rotulo = t("blasting.max_time", lang, minutes=t_max)
            eje.plot([t_max, t_max], [0, techo], color=st.alert, linewidth=0.9 * k,
                     linestyle=(0, (3, 2.5)), label=rotulo, zorder=2.5)
            a_la_izquierda = t_max > x0 + 0.6 * (x1 - x0)
            eje.annotate(rotulo, (t_max, 1.0), xycoords=eje.get_xaxis_transform(),
                         xytext=((-4 if a_la_izquierda else 4) * k, -6 * k),
                         textcoords='offset points', ha='right' if a_la_izquierda else 'left',
                         va='top', fontsize=(5.8 if reporte else 6.4) * k,
                         color=_tinta_alerta(m), **m.font())

        eje.plot(xs, q_total, color=total, linewidth=3.8 * k, label=t("blasting.q", lang),
                 zorder=3)
        eje.plot(xs, q_co, color=c_co, linewidth=1.4 * k, label=t("blasting.co", lang),
                 zorder=3.3 if gobierna == "blasting.co" else 3.2)
        eje.plot(xs, q_nox, color=c_nox, linewidth=1.4 * k, label=t("blasting.nox", lang),
                 zorder=3.3 if gobierna == "blasting.nox" else 3.2)

        color = st.alert if t0 > t_max else (st.ok if reporte else st.accent)
        if dado is not None and x0 <= t0 <= x1:
            q = dado.q_blasting
            _punto(m, eje, t0, q, color, t("blasting.at", lang, minutes=t0))
            if reporte:
                bajo = q < 0.8 * techo      # la curva baja a la derecha: el rótulo va encima
                m.tag(eje, f"{thousands(q)} {_FLOW}  ·  {t0:g} min", (t0, q), color,
                      offset=(10, 9) if bajo else (13, 0), ha='left',
                      va='bottom' if bajo else 'center', size=6.6)
            else:
                _nota(m, eje, (t0, q), (0.72, 0.8),
                      t("blasting.at_value", lang, q=thousands(q), minutes=t0) + "\n" +
                      t("criteria.governs", lang, name=t(gobierna, lang)), color, lang)
        if not reporte:
            m.end_labels(eje, [
                (xs[-1], q_total[-1], t("blasting.q", lang), st.text, ""),
                (xs[-1], q_co[-1], t("blasting.co", lang), m.legible(c_co), ""),
                (xs[-1], q_nox[-1], t("blasting.nox", lang), m.legible(c_nox), "")])
            return
        ficha = []
        if dado is not None:
            # redondeo hacia arriba, como el total (safety_ceil): 13 333,3 -> 13 334
            ficha = [("CO", f"{thousands(math.ceil(dado.q_for_co_dilution - 1e-9))} {_FLOW}"),
                     ("NOx", f"{thousands(math.ceil(dado.q_for_nox_dilution - 1e-9))} {_FLOW}")]
        ficha += [(t("blasting.max_time_row", lang), f"{t_max:g} min"),
                  (t("criteria.status", lang),
                   (t("blasting.over" if t0 > t_max else "blasting.within", lang), color))]
        _panel(m, t("blasting.at", lang, minutes=t0), dado.q_blasting if dado else None,
               [t("criteria.governs", lang, name=t(gobierna, lang))] if dado else [], ficha)

    carga = t("blasting.charge", lang, kg=params.explosive_kg)
    bajada = t("blasting.subtitle", lang)
    m = Frame(style, figsize, pintar, eyebrow=f"{t('blasting.eyebrow', lang)}  ·  {carga}",
              title=title, subtitle=bajada if reporte else f"{carga}  ·  {bajada}", lang=lang, cite=cita,
              side=1.62 if reporte and rs else 0.0)
    return m.fig, m.ax


def _blasting_on_axes(ax, xs, rs, config, title: str, cita: str, style: VentPyStyle,
                      lang: str) -> Tuple[Any, Any]:
    """The blasting curves on an axes of the caller: lines and a legend, no frame."""
    fig = ax.figure
    if not rs:
        _no_data(ax, lang)
    # el caudal de voladura es el mayor de los dos: va grueso y debajo
    ax.plot(xs, [r.q_blasting for r in rs], color=style.colors['governing'], linewidth=4,
            alpha=0.55, label=t("blasting.q", lang))
    ax.plot(xs, [r.q_for_co_dilution for r in rs], linestyle=(0, (4, 2)), linewidth=1.6,
            color=style.colors['personnel'], label=t("blasting.co", lang))
    ax.plot(xs, [r.q_for_nox_dilution for r in rs], linestyle=(0, (1, 2)), linewidth=1.6,
            color=style.colors['total'], label=t("blasting.nox", lang))
    _style_axes(ax, style, title, t("blasting.time_axis", lang), t("axis.airflow", lang))
    _reference(ax, style, config.max_dilution_time,
               t("blasting.max_time", lang, minutes=config.max_dilution_time), vertical=True,
               note=_own(ax))
    ax.set_ylim(bottom=0)
    _name_lines(ax, style)
    _cite(fig, cita, style, lang)
    return fig, ax


# --- Polvo ------------------------------------------------------------------------


def _cita_corta(ref: str) -> str:
    """Citation up to its article: without the detail in parentheses or after a semicolon."""
    return re.split(r"\s*[(;]", ref)[0].strip()


@_styled
def plot_dust_flow(
    params: Any,
    config: Any,
    efficiencies: Optional[Sequence[float]] = None,
    silica_percents: Optional[Sequence[float]] = None,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (12, 7),
    *,
    lang: str = "en",
) -> Tuple[Any, Tuple[Any, Any]]:
    """Dust airflow against the suppression efficiency (standard of ``config``) and
    against the silica content (the four standards).

    The airflow at ``params`` as given is marked on both charts; the report theme lists
    it for the four standards. The footer cites each standard up to its article (the
    whole text is in ``regulation_ref`` of each result).
    """
    if title is None:
        title = t("dust.title", lang)
    efficiencies = efficiencies if efficiencies is not None else [i / 10 for i in range(10)]
    silica_percents = (silica_percents if silica_percents is not None
                       else [float(i) for i in range(21)])
    configs = {s: RegulatoryConfig.for_standard(s) for s in ALL_STANDARDS}
    dados = {s: _dato(lambda: calculate_dust_flow(params, configs[s])) for s in ALL_STANDARDS}
    dado = _dato(lambda: calculate_dust_flow(params, config))
    ef0 = 100 * params.suppression_efficiency if params.water_suppression else 0.0
    si0 = params.silica_content_percent

    xs_ef, ys = [], []
    with _restaurar(params, 'water_suppression'), _restaurar(params, 'suppression_efficiency'):
        for ef in efficiencies:
            params.water_suppression = ef > 0
            params.suppression_efficiency = ef
            try:
                ys.append(calculate_dust_flow(params, config).q_dust)
            except ValueError as e:
                warnings.warn(f"suppression_efficiency = {ef} skipped: {e}", UserWarning,
                              stacklevel=3)
                continue
            xs_ef.append(100 * ef)
    curvas, citas = [], []
    for s in ALL_STANDARDS:
        xs, rs = _barrer(params, 'silica_content_percent', silica_percents,
                         lambda: calculate_dust_flow(params, configs[s]))
        curvas.append((s, xs, [r.q_dust for r in rs]))
        if rs:
            citas.append(f"{standard_label(s, lang=lang)}: {_cita_corta(rs[-1].regulation_ref)}")

    reporte = style.theme == 'report'
    norma = standard_label(config.standard, lang=lang)
    titulos = (t("dust.by_suppression_of", lang, standard=norma), t("dust.by_silica", lang))
    ejes = {}

    def pintar(m):
        st, k = m.style, m.k
        x, y, w, h = m.body
        color_norma = st.standard_colors.get(config.standard, st.colors['dust'])
        if reporte:
            m.box(x, y, w, h)
            filas = m.key(x + 0.2, y + h - 0.2,
                          [(standard_label(s, lang=lang), st.standard_colors.get(s), 'line')
                           for s in ALL_STANDARDS], w - 0.4)
            y_titulo = y + h - 0.22 - 0.17 * filas - 0.1
            ancho = (w - 0.4 - 0.45 - 0.34 - 0.12) / 2
            izquierdas = (x + 0.2 + 0.45, x + 0.2 + 0.45 + ancho + 0.12 + 0.34)
            abajo, alto = y + 0.42, y_titulo - 0.16 - (y + 0.42)
            letra = dict(size=6.8, color=st.primary, weight='semibold')
        else:
            ancho = (w - 0.45 - 0.62 - 0.95) / 2
            izquierdas = (x + 0.45, x + 0.45 + ancho + 0.62)
            abajo, alto = y + 0.4, h - 0.4 - 0.56
            y_titulo = abajo + alto + 0.36
            letra = dict(size=8.2, color=st.text, weight='bold', serif=True)
        ax_ef = ejes['efficiency'] = m.axes(izquierdas[0], abajo, ancho, alto, 'efficiency')
        ax_si = ejes['silica'] = m.axes(izquierdas[1], abajo, ancho, alto, 'silica')
        for izquierda, titulo in zip(izquierdas, titulos):
            m.text(izquierda, y_titulo, titulo, va='center', max_w=ancho + 0.1, **letra)

        # Según la supresión: la norma de `config`
        ax_ef.set_xlim(*(_rango(xs_ef) if xs_ef else (0, 1)))
        ax_ef.set_ylim(0, max(ys, default=0) * 1.14 or 1.0)
        m.style_axes(ax_ef, t("dust.suppression_axis", lang), t("axis.airflow", lang))
        ax_ef.plot(xs_ef, ys, color=color_norma, linewidth=2.4 * k, marker=CIRCLE,
                   markersize=3.6 * k, markerfacecolor=_fondo(m), markeredgecolor=color_norma,
                   markeredgewidth=1.0 * k, label=norma, zorder=3)
        x0, x1 = ax_ef.get_xlim()
        if dado is not None and x0 <= ef0 <= x1 and dado.q_dust <= ax_ef.get_ylim()[1]:
            _punto(m, ax_ef, ef0, dado.q_dust, st.accent, t("criteria.design_point", lang))
            a_la_izquierda = ef0 > x0 + 0.45 * (x1 - x0)   # bajo la recta, que cae
            # sin supresión el punto es el más alto: encima pisaría el rótulo del eje
            arriba = dado.q_dust > 0.8 * ax_ef.get_ylim()[1]
            _lectura(m, ax_ef, f"{thousands(dado.q_dust)} {_FLOW}", (ef0, dado.q_dust),
                     st.accent, offset=(-8, -8) if a_la_izquierda else (10, 0) if arriba else (8, 8),
                     ha='right' if a_la_izquierda else 'left',
                     va='top' if a_la_izquierda else 'center' if arriba else 'bottom',
                     size=6.2)

        # Según la sílice: las cuatro normas
        todos = [q for _, _, qs in curvas for q in qs]
        todas_x = [v for _, xs, _ in curvas for v in xs]
        ax_si.set_xlim(*(_rango(todas_x) if todas_x else (0, 1)))
        techo = max(todos, default=0) * 1.14 or 1.0
        ax_si.set_ylim(0, techo)
        m.style_axes(ax_si, t("dust.silica_axis", lang), "")
        for s, xs, qs in curvas:
            ax_si.plot(xs, qs, color=st.standard_colors.get(s), linewidth=2.0 * k,
                       label=standard_label(s, lang=lang),
                       zorder=3.4 if s == config.standard else 3)
        x0, x1 = ax_si.get_xlim()
        if dado is not None and x0 <= si0 <= x1 and dado.q_dust <= techo:
            ax_si.vlines(si0, 0, techo, colors=st.muted, linewidth=0.7 * k,
                         linestyles=[_DOTTED], zorder=2.8)
            ax_si.annotate(f"{si0:g} %", (si0, 1.0), xycoords=ax_si.get_xaxis_transform(),
                           xytext=(3 * k, -3 * k), textcoords='offset points', ha='left',
                           va='top', fontsize=5.8 * k, color=st.muted, **m.font())
            _punto(m, ax_si, si0, dado.q_dust, st.accent, t("criteria.design_point", lang),
                   guides=False)
        if not reporte:
            m.end_labels(ax_si, [(xs[-1], qs[-1], standard_label(s, lang=lang),
                                  m.legible(st.standard_colors.get(s)), "")
                                 for s, xs, qs in curvas if xs])
            return
        con_agua = (t("dust.suppression_line", lang, percent=ef0) if ef0 > 0
                    else t("dust.no_suppression", lang))
        _panel(m, t("dust.at", lang, standard=norma, silica=si0),
               dado.q_dust if dado else None, [con_agua],
               [(standard_label(s, lang=lang),
                 f"{thousands(dados[s].q_dust)} {_FLOW}" if dados[s] else _DASH)
                for s in ALL_STANDARDS])

    polvo = t("dust.generation", lang, rate=params.dust_generation_rate_mg_s)
    bajada = t("dust.subtitle", lang)
    m = Frame(style, figsize, pintar, eyebrow=f"{t('dust.eyebrow', lang)}  ·  {polvo}",
              title=title, subtitle=bajada if reporte else f"{polvo}  ·  {bajada}",
              lang=lang, cite=" · ".join(citas), side=1.62 if reporte else 0.0)
    return m.fig, (ejes['efficiency'], ejes['silica'])


# --- Térmico ----------------------------------------------------------------------


def _no_alcanzable(r) -> bool:
    """Does the result say that ventilation alone cannot reach the target?"""
    # Infactible: la librería no da el caudal térmico (da 0 o el piso de velocidad);
    # no es «no hace falta aire», es que la ventilación no alcanza el objetivo.
    # shortcut: se reconoce por su advertencia «INFEASIBLE»; si el núcleo expone un
    # indicador booleano, usar ese.
    return any("INFEASIBLE" in w for w in r.warnings)


def _franja(rs, no) -> Tuple[float, float]:
    """Span of the unreachable temperatures, half a step wider at each side."""
    # medio paso a cada lado, para que un solo punto infactible también se vea
    ts = sorted(r.inlet_temp_c for r in rs)
    medio = (ts[-1] - ts[0]) / (len(ts) - 1) / 2 if len(ts) > 1 else 0.5
    return (min(r.inlet_temp_c for r in no) - medio, max(r.inlet_temp_c for r in no) + medio)


@_styled
def plot_thermal_flow_vs_temperature(
    params: Any,
    atm: Any,
    config: Any,
    temps_c: Optional[Sequence[float]] = None,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (10, 6),
    ax: Optional[Any] = None,
    *,
    lang: str = "en",
) -> Tuple[Any, Any]:
    """Thermal airflow against the intake air temperature (sweeps ``atm.dry_bulb_temp_c``).

    The case of ``atm`` as given is marked and read: its airflow, or that ventilation
    alone does not reach the target temperature there.
    """
    if title is None:
        title = t("thermal.title", lang)
    temps_c = temps_c if temps_c is not None else [float(t) for t in range(10, 33)]
    dado = _dato(lambda: calculate_thermal_flow(params, atm, config))
    _, rs = _barrer(atm, 'dry_bulb_temp_c', temps_c,
                    lambda: calculate_thermal_flow(params, atm, config))
    no = [r for r in rs if _no_alcanzable(r)]
    ok = [r for r in rs if r not in no]
    cita = ok[-1].regulation_ref if ok else config.standard_name
    if ax is not None:
        return _thermal_on_axes(ax, rs, ok, no, title, cita, style, lang)
    if not rs:
        warnings.warn(t("no_data", "en"), UserWarning, stacklevel=3)

    reporte = style.theme == 'report'
    objetivo = getattr(dado, 'target_temp_c', params.target_effective_temp_c)
    alcanza = dado is not None and not _no_alcanzable(dado)
    xs_ok, ys_ok = [r.inlet_temp_c for r in ok], [r.q_thermal for r in ok]

    def pintar(m):
        st, k = m.style, m.k
        fondo = _fondo(m)
        eje = _lienzo(m)
        if not rs:
            return _vacio(m, eje, lang)
        x0, x1 = _rango([r.inlet_temp_c for r in rs])
        techo = max(ys_ok, default=0) * 1.14 or 1.0
        eje.set_xlim(x0, x1)
        eje.set_ylim(0, techo)
        m.style_axes(eje, t("thermal.inlet_axis", lang), t("axis.airflow", lang))
        # la curva primero: es la primera línea del eje
        trazo = st.primary if reporte else st.text
        eje.plot(xs_ok, ys_ok, color=trazo, linewidth=2.6 * k, marker=CIRCLE,
                 markersize=3.6 * k, markerfacecolor=fondo, markeredgecolor=trazo,
                 markeredgewidth=1.0 * k, zorder=3.4)
        if x0 < 29 and x1 > 24:
            b0, b1 = max(24, x0), min(29, x1)
            eje.axvspan(b0, b1, facecolor=st.warning, alpha=0.14, linewidth=0, zorder=0.4,
                        label='24–29 °C')
            eje.annotate('24–29 °C', (b0, 0.0), xycoords=eje.get_xaxis_transform(),
                         xytext=(3 * k, 4 * k), textcoords='offset points', ha='left',
                         va='bottom', fontsize=5.8 * k,
                         color=m.legible(_mix(st.warning, st.text, 0.6), fondo), **m.font())
        tinta = _tinta_alerta(m)
        if no:
            desde, hasta = _franja(rs, no)
            _zona_alerta(m, eje, desde, hasta, t("thermal.unreachable", lang))
            # dentro del eje aunque la franja sea angosta
            cx = min(max((max(desde, x0) + min(hasta, x1)) / 2, x0 + 0.17 * (x1 - x0)),
                     x1 - 0.17 * (x1 - x0))
            zona = textwrap.fill(t("thermal.unreachable", lang), 16)
            if reporte:
                eje.annotate(zona, (cx, 1.0), xycoords=eje.get_xaxis_transform(),
                             xytext=(0, -6 * k), textcoords='offset points', ha='center',
                             va='top', fontsize=6.4 * k, color=tinta, linespacing=1.2,
                             **m.font('semibold'))
            else:
                eje.annotate(zona, (cx, 1.0), xycoords=eje.get_xaxis_transform(),
                             xytext=(0, -7 * k), textcoords='offset points', ha='center',
                             va='top', fontsize=7.4 * k, color=tinta, linespacing=1.25,
                             bbox=dict(facecolor=_mix(st.alert, fondo, 0.10), edgecolor='none',
                                       pad=3 * k), **m.font(serif=True, italic=True))

        if dado is not None and x0 <= dado.inlet_temp_c <= x1:
            ti = dado.inlet_temp_c
            if alcanza and dado.q_thermal <= techo:
                q = dado.q_thermal
                _punto(m, eje, ti, q, st.accent, t("criteria.design_point", lang))
                if reporte:      # la curva sube a la derecha: la esquina de su izquierda queda libre
                    arriba = ys_ok[0] < 0.5 * techo
                    _lectura_con_guia(m, eje, f"{thousands(q)} {_FLOW}  ·  {ti:.1f} °C", (ti, q),
                                      (0.04, 0.72 if arriba else 0.16), st.accent)
                else:
                    _nota(m, eje, (ti, q), (0.27, 0.9),
                          t("thermal.at_value", lang, q=thousands(q), temp=ti), st.accent, lang)
            elif not alcanza:
                eje.vlines(ti, 0, techo, colors=st.alert, linewidth=0.9 * k,
                           linestyles=[_DOTTED], zorder=2.8)
                a_la_izquierda = ti > x0 + 0.6 * (x1 - x0)
                _lectura(m, eje, t("thermal.at", lang, temp=ti), (ti, 0.42 * techo), st.alert,
                         offset=(-6 if a_la_izquierda else 6, 0),
                         ha='right' if a_la_izquierda else 'left', size=6.2)
        if not reporte:
            return
        ficha = [(t("thermal.target_row", lang), f"{objetivo:g} °C")]
        carga = getattr(dado, 'total_heat_load_kw', None)
        if carga is not None:
            ficha.append((t("thermal.heat", lang), f"{thousands(carga)} kW"))
        if ok and no:
            ficha.append((t("thermal.feasible_to", lang), f"{max(xs_ok):.1f} °C"))
        if dado is not None:
            ficha.append((t("criteria.status", lang),
                          (t("thermal.yes", lang), st.ok) if alcanza
                          else (t("thermal.no", lang), st.alert)))
        _panel(m, t("thermal.at", lang, temp=dado.inlet_temp_c) if dado
               else t("thermal.eyebrow", lang), dado.q_thermal if alcanza else None,
               [] if alcanza or dado is None else [t("thermal.unreachable", lang)], ficha)

    meta = t("thermal.target", lang, temp=objetivo)
    bajada = t("thermal.subtitle", lang)
    m = Frame(style, figsize, pintar, eyebrow=f"{t('thermal.eyebrow', lang)}  ·  {meta}",
              title=title, subtitle=bajada if reporte else f"{bajada}  ·  {meta}", lang=lang, cite=cita,
              side=1.62 if reporte and rs else 0.0)
    return m.fig, m.ax


def _thermal_on_axes(ax, rs, ok, no, title: str, cita: str, style: VentPyStyle,
                     lang: str) -> Tuple[Any, Any]:
    """The thermal curve on an axes of the caller: line, bands and a legend, no frame."""
    fig = ax.figure
    if not rs:
        _no_data(ax, lang)
    ax.plot([r.inlet_temp_c for r in ok], [r.q_thermal for r in ok],
            color=style.colors['total'], linewidth=2, marker=CIRCLE, markersize=5)
    ax.axvspan(24, 29, color=style.status_colors['near'], alpha=0.14, linewidth=0,
               label='24–29 °C')
    arriba = dict(xycoords=ax.get_xaxis_transform(), textcoords='offset points',
                  ha='center', va='top', fontsize=style.tick_fontsize - 1)
    _halo(ax.annotate('24–29 °C', xy=(26.5, 0.0), xytext=(0, 5),
                      color=style.muted_text_color, **{**arriba, 'va': 'bottom'}), style)
    if no:
        desde, hasta = _franja(rs, no)
        ax.axvspan(desde, hasta, facecolor='none', edgecolor=style.status_colors['deficit'],
                   hatch='///', linewidth=0, alpha=0.45,
                   label=t("thermal.unreachable", lang))
        nota = ax.annotate(textwrap.fill(t("thermal.unreachable", lang), 18),
                           xy=((desde + hasta) / 2, 0.55), xytext=(0, 0),
                           color=style.status_colors['deficit'], fontweight='bold',
                           **{**arriba, 'va': 'center', 'fontsize': style.tick_fontsize})
        nota.set_bbox(dict(facecolor=style.axes_facecolor, edgecolor='none', alpha=0.9,
                           pad=3))
    _style_axes(ax, style, title, t("thermal.inlet_axis", lang), t("axis.airflow", lang))
    ax.set_ylim(bottom=0)
    if not _own(ax):
        ax.legend(fontsize=style.legend_fontsize)
    _cite(fig, cita, style, lang)
    return fig, ax


# --- Fugas ------------------------------------------------------------------------


@_styled
def plot_leakage(
    ventilation_input: Any,
    config: Any,
    leakage_factors: Optional[Sequence[float]] = None,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (10, 6),
    ax: Optional[Any] = None,
    *,
    lang: str = "en",
) -> Tuple[Any, Any]:
    """Airflow required at the face and at the fan against the leakage factor.

    The case of ``ventilation_input.leakage_factor`` (the default of the standard when
    it is not set) is marked and read: airflow at the fan, required airflow and leakage.
    """
    if title is None:
        title = t("leakage.title", lang)
    if ventilation_input.duct_params is not None:
        raise ValueError("with duct_params, leakage comes from the duct, not from leakage_factor")
    leakage_factors = (leakage_factors if leakage_factors is not None
                       else [i / 20 for i in range(11)])
    governor = VentilationGovernor(config)
    dado = _dato(lambda: governor.calculate_total_demand(ventilation_input))
    xs, rs = _barrer(ventilation_input, 'leakage_factor', leakage_factors,
                     lambda: governor.calculate_total_demand(ventilation_input))
    pct = [100 * x for x in xs]
    q_fan = [r.q_at_fan_m3min for r in rs]
    # the airflow leakage adds to: the governing one, safety factor included
    q_req = [r.q_at_fan_m3min - r.q_leakage_m3min for r in rs]
    if ax is not None:
        return _leakage_on_axes(ax, pct, q_fan, q_req, title, config, style, lang)
    if not rs:
        warnings.warn(t("no_data", "en"), UserWarning, stacklevel=3)

    reporte = style.theme == 'report'
    factor = ventilation_input.leakage_factor
    f0 = 100 * (config.default_leakage_factor if factor is None else factor)

    def pintar(m):
        st, k = m.style, m.k
        fondo = _fondo(m)
        c_fan = st.primary if reporte else st.text
        c_req = st.accent if reporte else st.series[0]
        eje = _lienzo(m, [(t("leakage.q_fan", lang), c_fan, 'line'),
                          (t("leakage.q_required", lang), c_req, 'line')], derecha=1.35)
        if not rs:
            return _vacio(m, eje, lang)
        x0, x1 = _rango(pct)
        techo = max(q_fan) * 1.25 or 1.0
        eje.set_xlim(x0, x1)
        eje.set_ylim(0, techo)
        m.style_axes(eje, t("leakage.factor_axis", lang), t("axis.airflow", lang))
        eje.plot(pct, q_fan, color=c_fan, linewidth=2.6 * k, label=t("leakage.q_fan", lang),
                 zorder=3.4)
        eje.plot(pct, q_req, color=c_req, linewidth=2.0 * k,
                 label=t("leakage.q_required", lang), zorder=3.2)
        # las fugas son la cuña entre las dos líneas
        eje.fill_between(pct, q_req, q_fan, color=_mix(st.muted, fondo, 0.24), linewidth=0,
                         label=t("leakage", lang), zorder=2)

        lugar = (f0 - x0) / (x1 - x0)
        if dado is not None and x0 <= f0 <= x1:
            q, base = dado.q_at_fan_m3min, dado.q_at_fan_m3min - dado.q_leakage_m3min
            _punto(m, eje, f0, q, st.accent, t("criteria.design_point", lang))
            eje.vlines(f0, base, q, colors=st.text, linewidth=1.0 * k, zorder=3.6)
            fugas = t("leakage.amount", lang, q=thousands(q - base))
            if reporte:
                # las fugas, dentro de la cuña si es gruesa; si no, bajo la línea del requerido
                dentro = lugar >= 0.5 and (q - base) / techo >= 0.12
                a_la_derecha = not dentro and lugar < 0.32
                eje.annotate(fugas, (f0, (q + base) / 2 if dentro else base),
                             xytext=((5 if a_la_derecha else -5) * k, 0 if dentro else -5 * k),
                             textcoords='offset points', ha='left' if a_la_derecha else 'right',
                             va='center' if dentro else 'top', fontsize=6.2 * k, color=st.text,
                             **m.font())
                m.tag(eje, f"{thousands(q)} {_FLOW}  ·  {f0:.0f} %", (f0, q), st.accent,
                      offset=(-8, 10) if lugar > 0.42 else (-4, 12),
                      ha='right' if lugar > 0.42 else 'left', va='bottom', size=6.6)
            else:
                _nota(m, eje, (f0, q), (lugar - 0.3 if lugar >= 0.55 else lugar + 0.3, 0.38),
                      t("leakage.at_value", lang, q=thousands(q), percent=f0) + "\n" + fugas,
                      st.accent, lang)
        if not reporte:
            m.end_labels(eje, [
                (pct[-1], q_fan[-1], t("leakage.q_fan", lang), st.text, ""),
                (pct[-1], q_req[-1], t("leakage.q_required", lang), m.legible(c_req),
                 f"{thousands(q_req[-1])} {_FLOW}")])
            return
        ficha = []
        if dado is not None:
            ficha = [(t("leakage.q_required", lang),
                      f"{thousands(dado.q_at_fan_m3min - dado.q_leakage_m3min)} {_FLOW}"),
                     (t("leakage", lang),
                      f"{thousands(dado.q_leakage_m3min)} {_FLOW}")]
        ficha.append((t("leakage.factor_row", lang), f"{f0:.0f} %"))
        _panel(m, t("leakage.q_fan", lang), dado.q_at_fan_m3min if dado else None,
               [t("leakage.with", lang, percent=f0)], ficha)

    m = Frame(style, figsize, pintar, eyebrow=t("leakage.eyebrow", lang), title=title,
              subtitle=t("leakage.subtitle", lang), lang=lang, cite=config.standard_name,
              side=1.62 if reporte and rs else 0.0)
    return m.fig, m.ax


def _leakage_on_axes(ax, pct, q_fan, q_req, title: str, config, style: VentPyStyle,
                     lang: str) -> Tuple[Any, Any]:
    """The leakage chart on an axes of the caller: lines, wedge and a legend, no frame."""
    fig = ax.figure
    if not pct:
        _no_data(ax, lang)
    ax.plot(pct, q_fan, color=style.colors['total'], linewidth=2.4,
            label=t("leakage.q_fan", lang))
    ax.plot(pct, q_req, color=style.colors['governing'], linestyle=(0, (4, 2)), linewidth=1.8,
            label=t("leakage.q_required", lang))
    ax.fill_between(pct, q_req, q_fan, color=style.colors['leakage'], alpha=0.22, linewidth=0,
                    label=t("leakage", lang))
    _style_axes(ax, style, title, t("leakage.factor_axis", lang), t("axis.airflow", lang))
    ax.set_ylim(bottom=0)
    if pct and _own(ax):
        # las fugas son la cuña entre las dos líneas: se nombra dentro
        i = (3 * len(pct)) // 4
        ax.annotate(t("leakage", lang), xy=(pct[i], (q_req[i] + q_fan[i]) / 2), ha='center',
                    va='center', fontsize=style.tick_fontsize, color=style.muted_text_color)
        _name_lines(ax, style, lines=ax.get_lines()[:2])
    elif pct:
        ax.legend(fontsize=style.legend_fontsize)
    _cite(fig, config.standard_name, style, lang)
    return fig, ax


# --- Gases ------------------------------------------------------------------------

_LIMITES = ('twa_8h', 'stel', 'ceiling')
_UNIDADES = {ConcentrationUnit.PPM: 'gas.ppm', ConcentrationUnit.PercentVolume: 'gas.pct_volume'}
_A_PPM = {ConcentrationUnit.PPM: 1.0, ConcentrationUnit.PercentVolume: 1e4}
_SUBINDICES = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")


def _cifra(valor: float) -> str:
    """A limit as text: whole numbers with thousands split, the others as they are."""
    return thousands(valor) if float(valor).is_integer() else f"{valor:g}"


@_styled
def plot_gas_limits(
    standards: Sequence[Any] = ALL_STANDARDS,
    gases: Optional[Sequence[Any]] = None,
    limit: str = "twa_8h",
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (12, 6),
    *,
    lang: str = "en",
) -> Tuple[Any, List[Any]]:
    """Table of limits: a row per gas, a column per standard; one block (axes) per unit.

    Each cell gives the limit and a bar relative to the largest limit of that gas; the
    strictest limit of each gas is highlighted. ``limit`` picks the limit: ``twa_8h``,
    ``stel`` or ``ceiling``. Oxygen is drawn with its minimum (``floor_min``), the only
    limit it has. Without a value: "n/a" ("s/v" in Spanish). A limit that a standard
    gives in another unit (ppm or % by volume) is converted to the unit of its row,
    which is the one of the first standard.
    """
    if limit not in _LIMITES:
        raise ValueError(f"limit must be one of {sorted(_LIMITES)}")
    if title is None:
        title = t("gas.title", lang)
    if gases is None:
        gases = [g.gas for g in gas_limits(standards[0])]
    por_unidad = {}
    for g in gases:
        por_unidad.setdefault(lmp_for(standards[0], g).unit, []).append(g)

    def valor(s, g, unidad) -> Optional[float]:
        lim = lmp_for(s, g)
        v = lim.floor_min if g == GasType.O2 else getattr(lim, limit)
        if v is not None and lim.unit != unidad and {lim.unit, unidad} <= set(_A_PPM):
            v = v * _A_PPM[lim.unit] / _A_PPM[unidad]
        return v

    tabla = {(s, g): valor(s, g, unidad) for unidad, gs in por_unidad.items()
             for g in gs for s in standards}
    reporte = style.theme == 'report'
    n = len(standards)
    renglones = sum(len(gs) + 1 for gs in por_unidad.values()) + 0.4 * (len(por_unidad) - 1)
    ejes = {}

    def pintar(m):
        st = m.style
        x, y, w, h = m.body
        fondo = _fondo(m)
        borde = 0.16 if reporte else 0.0
        if reporte:
            m.box(x, y, w, h)
        nombres = 0.82                                     # columna de los gases
        ancho_col = min((w - 2 * borde - nombres) / n, 1.7)
        paso = min(0.27, (h - (0.16 if reporte else 0.04)) / renglones)
        izquierda = x + borde + nombres
        derecha = izquierda + ancho_col * n
        arriba = y + h - (0.08 if reporte else 0.0)
        normal = st.neutral_strong if reporte else st.text
        for i, (unidad, gs) in enumerate(por_unidad.items()):
            alto = paso * (len(gs) + 1)
            tope = arriba
            eje = ejes[i] = m.axes(izquierda, tope - alto, ancho_col * n, alto, f"unit{i}")
            eje.set_xlim(0, n)
            eje.set_ylim(len(gs) + 0.5, -0.5)              # la cabecera es el renglón 0
            eje.axis('off')

            def centro(renglon, tope=tope):
                return tope - paso * (renglon + 0.5)

            m.text(x + borde, centro(0), t(_UNIDADES[unidad], lang) if unidad in _UNIDADES
                   else str(unidad), 6.0, st.muted, va='center', on=eje)
            if i == 0:
                for j, s in enumerate(standards):
                    m.text(izquierda + ancho_col * (j + 0.04), centro(0),
                           standard_label(s, lang=lang), 6.6 if reporte else 7.4,
                           st.primary if reporte else st.text, va='center', on=eje,
                           max_w=0.9 * ancho_col,
                           **(dict(weight='semibold') if reporte
                              else dict(weight='bold', serif=True)))
            m.rule(x + borde, derecha, centro(0) - paso / 2,
                   st.background if reporte else st.text, 1.0 if reporte else 0.8)
            for r, g in enumerate(gs, start=1):
                nombre = m.text(x + borde, centro(r), g.name.translate(_SUBINDICES), 6.8,
                                st.text, weight='semibold', va='center', on=eje)
                if g == GasType.O2:
                    m.text(x + borde + m.width(nombre) + 0.05, centro(r),
                           t("gas.minimum", lang), 5.8, st.muted, va='center', on=eje)
                if r < len(gs):
                    m.rule(x + borde, derecha, centro(r) - paso / 2,
                           st.background if reporte else st.grid_color, 0.8)
                fila = [tabla[(s, g)] for s in standards]
                con_valor = [v for v in fila if v is not None]
                mayor = max(con_valor, default=0)
                # el más estricto: el menor límite; en el oxígeno, el mayor mínimo
                estricto = (None if len(set(con_valor)) < 2
                            else max(con_valor) if g == GasType.O2 else min(con_valor))
                for j, (s, v) in enumerate(zip(standards, fila)):
                    if reporte:
                        m.bar(eje, j + 0.04, j + 0.58, r, 0.34, st.track, z=2.5)
                    destacado = v is not None and v == estricto
                    if v is not None and mayor > 0:
                        m.bar(eje, j + 0.04, j + 0.04 + 0.54 * v / mayor, r,
                              0.34 if reporte else 0.3, st.accent if destacado else normal,
                              label=f"{standard_label(s, lang=lang)}:{g.name}",
                              rounded=reporte)
                    m.text(izquierda + ancho_col * (j + 0.93), centro(r),
                           t("gas.no_value", lang) if v is None else _cifra(v), 6.6,
                           st.muted if v is None else
                           m.legible(st.accent, fondo) if destacado else st.text,
                           weight='semibold' if destacado else 'normal', ha='right',
                           va='center', on=eje)
            arriba -= alto + 0.4 * paso
        # qué significa el acento, a la derecha de la cabecera
        cx, cy, cw, _ = m.corner
        rotulo = m.text(cx + cw, cy, t("gas.strictest", lang), 6.2, st.muted, ha='right',
                        va='bottom')
        m.box(cx + cw - m.width(rotulo) - 0.22, cy + 0.03, 0.16, 0.07, st.accent,
              r=0.035 if reporte else 0.0)

    # el titular editorial va en serif y no lleva cifras: la clase de límite baja a la bajada
    clase, bajada = t('gas.' + limit, lang), t("gas.subtitle", lang)
    m = Frame(style, figsize, pintar, eyebrow=t("gas.eyebrow", lang),
              title=f"{title} ({clase})" if reporte else title,
              subtitle=bajada if reporte else f"{clase[:1].upper()}{clase[1:]}  ·  {bajada}",
              lang=lang, cite=" · ".join(RegulatoryConfig.for_standard(s).standard_name for s in standards),
              corner=1.25)
    return m.fig, [ejes[i] for i in range(len(por_unidad))]


__all__ = [
    'plot_blasting_flow_vs_time',
    'plot_dust_flow',
    'plot_thermal_flow_vs_temperature',
    'plot_leakage',
    'plot_gas_limits',
]
