"""Common frame of the VentPy charts: header, chart zone, side panel and footer.

A framed chart is a function ``paint(m)`` that draws data with the helpers of
``Frame``. Everything is measured in design inches on a page ``WIDTH`` wide (16 cm),
with the origin at the bottom left; the figure can have any size and the drawing is
scaled to it. The guide for writing a chart is in ``_base.py``.
"""

from __future__ import annotations

import functools
import math
import textwrap
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from ._base import (
    VentPyStyle,
    _clean_cite,
    _families,
    _mix,
    _on_resize,
    _rc,
    _spread,
    mpatches,
    plt,
)
from ._i18n import CIRCLE, cite_text

WIDTH = 16 / 2.54      # ancho de diseño [pulgadas]
BRAND = "VentPy"
_ROUND = "round,pad=0,rounding_size={r}"
_WHITE, _DARK = '#FFFFFF', '#1A2433'
_WEIGHTS = dict(light=300, normal=400, semibold=600, bold=700)


def caps(text: str) -> str:
    """Upper case for eyebrows and labels, keeping the units: «50 mg/s», «100 kg»."""
    return ' '.join(p if '/' in p or p.strip('.,;:()') in _UNITS else p.upper()
                    for p in text.split(' '))


_UNITS = {"kg", "g", "mg", "t", "m", "mm", "cm", "km", "m²", "m³", "msnm", "kW", "W", "Pa",
          "kPa", "rpm", "s", "min", "h", "ppm", "°C", "mL", "L"}


def thousands(value: float, decimals: int = 0) -> str:
    """Number with a thin space between thousands (2 797)."""
    return f"{value:,.{decimals}f}".replace(",", "\u2009")


def _contrast(a: str, b: str) -> float:
    """WCAG contrast ratio between two '#RRGGBB' colours."""
    def luminancia(c):
        canales = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        lineal = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in canales]
        return 0.2126 * lineal[0] + 0.7152 * lineal[1] + 0.0722 * lineal[2]
    alto, bajo = sorted((luminancia(a), luminancia(b)), reverse=True)
    return (alto + 0.05) / (bajo + 0.05)


@functools.lru_cache(maxsize=None)
def _weight(family: str, wanted: str, italic: bool) -> Any:
    """The weight of ``family`` nearest to ``wanted`` (asking for a missing one logs a warning)."""
    from matplotlib import font_manager
    numero = _WEIGHTS.get(wanted, 400)
    hay = []
    for fuente in font_manager.fontManager.ttflist:
        if fuente.name == family and (fuente.style != 'normal') == italic:
            peso = fuente.weight
            hay.append(peso if isinstance(peso, (int, float))
                       else font_manager.weight_dict.get(peso, 400))
    return min(hay, key=lambda p: (abs(p - numero), -p)) if hay else wanted


@functools.lru_cache(maxsize=None)
def _glyphs(family: str, weight: Any, italic: bool) -> frozenset:
    """Code points that the font of ``family`` with that weight can draw."""
    from matplotlib import font_manager
    try:
        ruta = font_manager.findfont(
            font_manager.FontProperties(family=family, weight=weight,
                                        style='italic' if italic else 'normal'),
            fallback_to_default=False)
        return frozenset(font_manager.get_font(ruta).get_charmap())
    except (ValueError, OSError, RuntimeError):
        return frozenset()


class Frame:
    """Figure with header, chart zone, optional side panel and footer.

    ``paint(m)`` draws the chart; it runs again whenever the size of the figure
    changes (``savefig(width_cm=...)``), after removing what it drew before. What the
    caller adds to the axes afterwards is kept.

    Geometry, in design inches: ``m.body`` and ``m.side`` are rectangles (left, bottom,
    width, height);
    ``m.corner`` is the zone reserved at the right of the header. ``m.ax`` is the first
    data axes made with ``m.axes`` (the canvas when there is none).
    """

    def __init__(self, style: VentPyStyle, figsize: Tuple[float, float],
                 paint: Callable[["Frame"], None], *, eyebrow: str = "", title: str = "",
                 subtitle: str = "", cite: str = "", side: float = 0.0, corner: float = 0.0,
                 lang: str = "en"):
        self.style = style
        self.theme = style.theme
        self.margin = 0.30 if self.theme == 'report' else 0.32
        self._paint_chart = paint
        self._header = dict(eyebrow=eyebrow, title=title, subtitle=subtitle,
                            cite=cite_text(_clean_cite(cite), lang))
        self._side_w, self._corner_w = side, corner
        self._axes: Dict[str, Any] = {}
        self._fixed: set = set()
        self._drawn: List[Any] = []
        self.ax = None
        self.fig = plt.figure(figsize=figsize, facecolor=style.background)
        self.fig._ventpy_own = True
        self.fig._ventpy_frame = self
        self.canvas = self.fig.add_axes([0, 0, 1, 1], facecolor='none', zorder=-1)
        self.canvas.axis('off')
        self._fixed |= {id(a) for a in self.canvas.get_children()}
        _on_resize(self.fig, self._paint)
        if self.ax is None:
            self.ax = self.canvas

    # --- Ciclo de dibujo ------------------------------------------------------------

    def _paint(self) -> None:
        with plt.rc_context(_rc(self.style)):
            for artista in self._drawn:
                try:
                    artista.remove()
                except (ValueError, NotImplementedError, AttributeError):
                    pass
            ancho, alto = self.fig.get_size_inches()
            self.scale = ancho / WIDTH                             # pulgadas reales por pulgada de diseño
            self.k = self.scale * self.style.label_fontsize / 9    # puntos reales por punto de diseño
            self.H = WIDTH * alto / ancho
            self.canvas.set_xlim(0, WIDTH)
            self.canvas.set_ylim(0, self.H)
            antes = {id(a) for ax in self.fig.axes for a in ax.get_children()}
            self._chrome()
            self._paint_chart(self)
            self._drawn = [a for ax in self.fig.axes for a in ax.get_children()
                           if id(a) not in antes and id(a) not in self._fixed]

    def _chrome(self) -> None:
        """Header and footer; leaves ``body``, ``side`` and ``corner`` ready."""
        st, M, H = self.style, self.margin, self.H
        f = st.label_fontsize / 9
        editorial = self.theme == 'editorial'
        cab = self._header

        def alto(size, lineas=1):
            return lineas * size * f * 1.3 / 72

        ancho = WIDTH - 2 * M - (self._corner_w + 0.12 if self._corner_w else 0)
        if editorial:
            self.rule(M, WIDTH - M, H - 0.15, st.primary, 0.8)
            self.canvas.add_patch(mpatches.Rectangle((M, H - 0.22), 0.52, 0.07, fc=st.accent,
                                                     ec='none'))
            y = H - 0.36
            cuerpo, fuente, tinta, bajada = 12.2, dict(serif=True, weight='bold'), st.text, 7.8
        else:
            y = H - 0.22
            if cab['eyebrow']:
                self.text(M, y, caps(cab['eyebrow']), 6.2, self.legible(st.accent),
                          weight='semibold', va='top', max_w=ancho)
                y -= alto(6.2) + 0.07
            cuerpo, fuente, tinta, bajada = 12.5, dict(weight='semibold'), st.primary, 7.4
        tope = y
        cuerpo *= st.title_fontsize / 12 / f
        titulo = self.wrap(cab['title'], ancho, cuerpo, **fuente) if cab['title'] else ""
        self.fig.suptitle(titulo, x=M / WIDTH, y=y / H, ha='left', va='top',
                          fontsize=cuerpo * self.k, color=tinta, linespacing=1.15,
                          **self.font(**fuente))
        if titulo:
            y -= alto(cuerpo, titulo.count("\n") + 1) * 1.15 / 1.3 + 0.07
        if cab['subtitle']:
            texto = self.wrap(cab['subtitle'], ancho, bajada)
            self.text(M, y, texto, bajada, st.muted, va='top', linespacing=1.25)
            y -= alto(bajada, texto.count("\n") + 1)
        y -= 0.17
        self.corner = (WIDTH - M - self._corner_w, y + 0.17, self._corner_w, tope - y - 0.17)

        letra = 6.4 if editorial else 6.0
        self.text(WIDTH - M, 0.13, BRAND, letra + (1.1 if editorial else 0.6), st.primary,
                  va='bottom', ha='right',
                  **(dict(serif=True, italic=True, weight='bold') if editorial
                     else dict(weight='semibold')))
        lineas = 1
        if cab['cite']:
            texto = self.wrap(cab['cite'], WIDTH - 2 * M - 0.8, letra)
            lineas = texto.count("\n") + 1
            cita = self.text(M, 0.13, texto, letra, st.muted, va='bottom', linespacing=1.25)
            self.fig._ventpy_cita = (cab['cite'], cita)
        base = 0.13 + alto(letra, lineas)
        if editorial:
            self.rule(M, WIDTH - M, base + 0.08, st.grid_color, 0.8)
            base += 0.07
        base += 0.15
        lado = self._side_w
        self.body = (M, base, WIDTH - 2 * M - (lado + 0.1 if lado else 0), y - base)
        self.side = (WIDTH - M - lado, base, lado, y - base) if lado else None

    # --- Texto ------------------------------------------------------------------------

    def font(self, weight: str = 'normal', serif: bool = False, italic: bool = False,
             s: str = "") -> Dict[str, Any]:
        """Font keywords: the sans chain, or the serif one (never for figures).

        A semibold or light weight uses the first installed family alone, with the
        nearest weight it has; if that font cannot draw ``s`` (a superscript, say), the
        whole chain is used with a weight every family has.
        """
        cadena = self.style.serif_family if serif else self.style.font_family
        familias = list(_families(tuple(cadena)))
        estilo = 'italic' if italic else 'normal'
        if weight in ('normal', 'bold'):
            return dict(fontfamily=familias, fontweight=weight, fontstyle=estilo)
        peso = _weight(familias[0], weight, italic)
        if not {ord(c) for c in s if not c.isspace()} <= _glyphs(familias[0], peso, italic):
            return dict(fontfamily=familias, fontstyle=estilo,
                        fontweight='bold' if weight == 'semibold' else 'normal')
        return dict(fontfamily=familias[:1], fontweight=peso, fontstyle=estilo)

    def pt(self, points: float) -> float:
        """Design points (font size, line width, offset) at the current figure size."""
        return points * self.k

    def text(self, x: float, y: float, s: str, size: float = 7.6, color: Optional[str] = None,
             *, weight: str = 'normal', serif: bool = False, italic: bool = False,
             max_w: Optional[float] = None, on: Any = None, **kwargs):
        """Text at a design position. ``on``: the axes that owns it (default, the canvas).

        ``max_w`` shrinks the font until the text fits that width.
        """
        kwargs.setdefault('va', 'baseline')
        texto = (on if on is not None else self.canvas).text(
            x, y, s, fontsize=size * self.k, color=color or self.style.text,
            transform=self.canvas.transData, clip_on=False,
            **self.font(weight, serif, italic, s), **kwargs)
        if max_w is not None:
            self.fit(texto, max_w)
        return texto

    def width(self, texto) -> float:
        """Width of a drawn text, in design inches."""
        return texto.get_window_extent().width / self.fig.dpi / self.scale

    def measure(self, s: str, size: float = 7.6, **font) -> float:
        """Width that ``s`` would take, in design inches."""
        texto = self.text(0, 0, s, size, **font)
        ancho = self.width(texto)
        texto.remove()
        return ancho

    def fit(self, texto, max_w: float, floor: float = 0.6) -> None:
        """Shrink the font of ``texto`` (down to ``floor`` of its size) to fit ``max_w``."""
        ancho = self.width(texto)
        if ancho > max_w > 0:
            texto.set_fontsize(texto.get_fontsize() * max(floor, max_w / ancho))

    def wrap(self, s: str, max_w: float, size: float = 7.6, **font) -> str:
        """``s`` broken into lines no wider than ``max_w`` (measured, not estimated)."""
        ancho = self.measure(s, size, **font)
        if ancho <= max_w or len(s) < 2:
            return s
        columnas = max(8, int(len(s) * max_w / ancho))
        for _ in range(12):
            partido = textwrap.fill(s, columnas)
            if columnas <= 8 or max(self.measure(l, size, **font)
                                    for l in partido.split("\n")) <= max_w:
                break
            columnas -= 2
        return partido

    def ink(self, fill: str) -> str:
        """White or a dark ink, whichever reads over a fill of ``fill``."""
        return _WHITE if _contrast(_WHITE, fill) >= 2.8 else _DARK

    def legible(self, color: str, on: Optional[str] = None) -> str:
        """``color`` for small text over ``on``; darkened with the text ink if too faint."""
        fondo = on or self.style.background
        for parte in (1.0, 0.75, 0.55, 0.35):
            tono = _mix(color, self.style.text, parte)
            if _contrast(tono, fondo) >= 3.0:
                return tono
        return self.style.text

    # --- Formas sobre el lienzo -------------------------------------------------------

    def box(self, x: float, y: float, w: float, h: float, color: Optional[str] = None,
            r: float = 0.1, z: float = 1, on: Any = None):
        """Rounded card (default colour: ``surface``)."""
        r = max(min(r, w / 2, h / 2), 1e-4)
        caja = mpatches.FancyBboxPatch(
            (x, y), w, h, boxstyle=_ROUND.format(r=r), fc=color or self.style.surface,
            ec='none', lw=0, zorder=z, mutation_aspect=1, transform=self.canvas.transData,
            clip_on=False)
        (on if on is not None else self.canvas).add_patch(caja)
        return caja

    def rule(self, x0: float, x1: float, y: float, color: Optional[str] = None,
             lw: float = 0.7, z: float = 2):
        """Thin horizontal rule."""
        return self.canvas.plot([x0, x1], [y, y], color=color or self.style.rule,
                                linewidth=lw * self.k, solid_capstyle='butt', zorder=z)[0]

    def tone(self, name: str) -> Tuple[str, str, str]:
        """(fill, ink, soft ink for labels) of a block: primary, accent, tint or surface."""
        st = self.style
        if name == 'primary':
            tinta = self.ink(st.primary)
            return st.primary, tinta, _mix(st.accent, tinta, 0.45)
        if name == 'accent':
            tinta = self.ink(st.accent)
            return st.accent, tinta, _mix(st.accent, tinta, 0.2)
        if name == 'tint':
            return st.tint, st.primary, self.legible(_mix(st.accent, st.primary, 0.6), st.tint)
        return st.surface, st.primary, st.muted

    def stat(self, x: float, y: float, w: float, h: float, label: str,
             values: Sequence[Tuple[str, str]], lines: Sequence[str] = (),
             tone: str = 'primary', big: float = 24.0) -> float:
        """Block with a small label and one or more large figures ``(value, unit)``.

        ``lines`` go under the figures. Returns the height of the last baseline used.
        """
        fondo, tinta, suave = self.tone(tone)
        self.box(x, y, w, h, fondo)
        yy = y + h - 0.22
        self.text(x + 0.15, yy, caps(label), 6.0, suave, weight='semibold', max_w=w - 0.3)
        for valor, unidad in values:
            yy -= big * 0.0183
            ancho_u = self.measure(unidad, 6.8) + 0.05 if unidad else 0.0
            cifra = self.text(x + 0.14, yy, valor, big, tinta, weight='light',
                              max_w=w - 0.3 - ancho_u)
            if unidad:
                self.text(x + 0.14 + self.width(cifra) + 0.05, yy + 0.012, unidad, 6.8, suave)
        for i, linea in enumerate(lines):
            yy -= 0.22 if i == 0 else 0.15
            self.text(x + 0.15, yy, linea, 6.4, tinta, max_w=w - 0.3)
        return yy

    def table(self, x: float, y: float, w: float, h: float,
              rows: Sequence[Tuple[str, Any]], tone: Optional[str] = 'tint',
              step: float = 0.27, size: float = 6.2) -> None:
        """Key and value rows. A value ``(text, colour)`` is drawn as a status pill.

        With ``tone=None`` there is no card: rows hang from rules, on the page.
        """
        st = self.style
        if tone is None:
            tinta, suave, filete, dx = st.text, st.muted, st.grid_color, 0.0
        else:
            fondo, tinta, _ = self.tone(tone)
            suave, filete, dx = _mix(tinta, fondo, 0.72), st.background, 0.15
            self.box(x, y, w, h, fondo)
        filas = len(rows)
        step = min(step, (h - (0.0 if tone is None else 0.12)) / max(filas, 1))
        for i, (clave, valor) in enumerate(rows):
            yy = y + h - step * (i + 0.5) - (0.0 if tone is None else 0.06)
            rotulo = self.text(x + dx, yy, clave, size, suave, va='center', max_w=0.62 * w)
            derecha = x + w - (dx - 0.02 if dx else 0.0)
            if isinstance(valor, tuple):
                self.pill(derecha - 0.05, yy, valor[0], valor[1], ha='right', size=size)
            else:
                self.text(derecha, yy, valor, size + 0.4, tinta, weight='semibold', ha='right',
                          va='center', max_w=w - 2 * dx - self.width(rotulo) - 0.08)
            if tone is None:
                self.rule(x, x + w, yy + step / 2, filete, 0.7)
            elif i < filas - 1:
                self.rule(x + dx, derecha, yy - step / 2, filete, 0.9)

    def pill(self, x: float, y: float, s: str, color: str, *, size: float = 6.2,
             ha: str = 'center', on: Any = None):
        """Status pill: text over a rounded fill of ``color``."""
        return self.text(x, y, s, size, self.ink(color), weight='semibold', ha=ha, va='center',
                         on=on, zorder=6,
                         bbox=dict(boxstyle='round,pad=0.42,rounding_size=1.0', fc=color,
                                   ec='none'))

    def key(self, x: float, y: float, items: Sequence[Tuple[str, str, str]], max_w: float,
            size: float = 6.4) -> int:
        """Row of line samples with their names: ``(name, colour, kind)``.

        ``kind`` is 'line', 'dash' or 'point'. Wraps to more rows if it does not fit in
        ``max_w``; returns the number of rows.
        """
        cx, filas = x, 1
        for nombre, color, tipo in items:
            ancho = 0.22 + 0.06 + self.measure(nombre, size) + 0.2
            if cx > x and cx + ancho - 0.2 > x + max_w:
                cx, y, filas = x, y - size * 0.027, filas + 1
            if tipo == 'point':
                self.canvas.plot([cx + 0.11], [y], marker=CIRCLE, markersize=4.5 * self.k,
                                 color=color, markeredgewidth=0, linestyle='none')
            else:
                self.canvas.plot([cx, cx + 0.22], [y, y], color=color,
                                 linewidth=(1.3 if tipo == 'dash' else 2.2) * self.k,
                                 linestyle=(0, (3, 2)) if tipo == 'dash' else '-',
                                 solid_capstyle='round')
            self.text(cx + 0.28, y, nombre, size, self.style.text, va='center')
            cx += ancho
        return filas

    def icon(self, kind: str, cx: float, cy: float, s: float, color: str, z: float = 5):
        """Small pictogram centred at (cx, cy), ``s`` inches: person, drop, fan, leak, check."""
        lienzo = self.canvas

        def forma(clase, *args, **kw):
            kw.setdefault('fc', color)
            kw.setdefault('ec', 'none')
            lienzo.add_patch(clase(*args, zorder=kw.pop('z', z), **kw))

        if kind == 'person':
            forma(mpatches.Circle, (cx, cy + 0.26 * s), 0.2 * s)
            forma(mpatches.Wedge, (cx, cy - 0.42 * s), 0.4 * s, 0, 180)
        elif kind == 'drop':
            forma(mpatches.Circle, (cx, cy - 0.14 * s), 0.3 * s)
            forma(mpatches.Polygon, [(cx - 0.262 * s, cy + 0.005 * s), (cx, cy + 0.5 * s),
                                     (cx + 0.262 * s, cy + 0.005 * s)], closed=True)
        elif kind == 'fan':
            forma(mpatches.Circle, (cx, cy), 0.46 * s, fc='none', ec=color, lw=1.0 * self.k)
            for grados in (20, 110, 200, 290):   # cuatro álabes inclinados respecto del radio
                r = math.radians(grados)
                forma(mpatches.Ellipse, (cx + 0.2 * s * math.cos(r), cy + 0.2 * s * math.sin(r)),
                      0.34 * s, 0.15 * s, angle=grados + 28)
            forma(mpatches.Circle, (cx, cy), 0.075 * s, z=z + 1)
        elif kind == 'leak':
            for dy in (-0.25, 0.0, 0.25):
                lienzo.annotate("", (cx + 0.42 * s, cy + dy * s), xytext=(cx - 0.42 * s, cy + dy * s),
                                arrowprops=dict(arrowstyle='-|>', color=color, lw=0.9 * self.k,
                                                mutation_scale=4.5 * self.k, shrinkA=0,
                                                shrinkB=0), zorder=z)
        elif kind == 'check':
            forma(mpatches.Circle, (cx, cy), 0.5 * s)
            lienzo.plot([cx - 0.22 * s, cx - 0.05 * s, cx + 0.24 * s],
                        [cy, cy - 0.17 * s, cy + 0.19 * s], color=self.ink(color),
                        linewidth=1.1 * self.k, solid_capstyle='round', solid_joinstyle='round',
                        zorder=z + 1)
        else:
            raise ValueError(f"unknown icon: {kind}")

    # --- Ejes de datos ----------------------------------------------------------------

    def axes(self, x: float, y: float, w: float, h: float, name: str = 'main'):
        """Data axes over a design rectangle: made once per ``name``, moved afterwards."""
        rect = [x / WIDTH, y / self.H, w / WIDTH, h / self.H]
        ax = self._axes.get(name)
        if ax is None:
            ax = self.fig.add_axes(rect, facecolor='none')
            self._axes[name] = ax
            self._fixed |= {id(a) for a in ax.get_children()}
            if self.ax is None or self.ax is self.canvas:
                self.ax = ax
        else:
            ax.set_position(rect)
        return ax

    def style_axes(self, ax, xlabel: str = "", ylabel: str = "", size: float = 6.4) -> None:
        """Axes in the theme: white grid on a card (report) or a ruled sheet (editorial)."""
        st, k = self.style, self.k
        letra = dict(fontsize=size * k, color=st.muted, fontfamily=self.font()['fontfamily'])
        editorial = self.theme == 'editorial'
        for lado, espina in ax.spines.items():
            espina.set_visible(editorial and lado == 'bottom')
            espina.set_color(st.text)
            espina.set_linewidth(0.8 * k)
        ax.grid(False)
        ax.yaxis.grid(True, color=st.grid_color if editorial else st.background,
                      linewidth=(0.7 if editorial else 1.0) * k)
        if not editorial:
            ax.xaxis.grid(True, color=st.background, linewidth=1.0 * k)
        ax.set_axisbelow(True)
        ax.tick_params(which='both', length=0, labelsize=(size - 0.2) * k, labelcolor=st.muted,
                       pad=4 * k)
        if editorial:
            ax.tick_params(axis='x', length=3 * k, width=0.8 * k, color=st.text)
            ax.set_xlabel(xlabel, loc='right', labelpad=3 * k, **letra)
            ax.set_ylabel(ylabel, rotation=0, ha='left', va='bottom', **letra)
            ax.yaxis.set_label_coords(0.0, 1.03)
        else:
            ax.set_xlabel(xlabel, labelpad=3 * k, **letra)
            ax.set_ylabel(ylabel, labelpad=3 * k, **letra)
        from matplotlib.ticker import FuncFormatter
        for eje in (ax.xaxis, ax.yaxis):
            eje.set_major_formatter(FuncFormatter(lambda v, _pos=None: thousands(v, 0)
                                                  if float(v).is_integer() else f"{v:g}"))
            try:   # la fuente de las marcas se fija en el eje (matplotlib 3.8)
                eje.set_tick_params(labelfontfamily=letra['fontfamily'][0])
            except (AttributeError, ValueError):
                pass

    def bar(self, ax, x0: float, x1: float, y: float, height: float, color: str,
            label: Optional[str] = None, z: float = 3, rounded: bool = True):
        """Horizontal bar in data coordinates; rounded ends whatever the axis scales.

        Set the limits of ``ax`` before calling. For a bar on a track, draw the track
        first (the full range, in ``style.track``) and the value over it.
        """
        if not rounded:
            barra = mpatches.Rectangle((x0, y - height / 2), x1 - x0, height, fc=color,
                                       ec='none', zorder=z)
        else:
            caja = ax.get_position()
            ancho, alto = self.fig.get_size_inches()
            ux = abs(ax.get_xlim()[1] - ax.get_xlim()[0]) / (caja.width * ancho)
            uy = abs(ax.get_ylim()[1] - ax.get_ylim()[0]) / (caja.height * alto)
            radio = height / 2 / uy * ux            # el radio, en unidades de x
            barra = mpatches.FancyBboxPatch(
                (x0, y - height / 2), max(x1 - x0, 2 * radio), height,
                boxstyle=_ROUND.format(r=radio), mutation_aspect=uy / ux, fc=color, ec='none',
                lw=0, zorder=z)
        if label:
            barra.set_label(label)
        ax.add_patch(barra)
        return barra

    def tag(self, ax, s: str, xy: Tuple[float, float], color: str, *,
            offset: Tuple[float, float] = (0, 0), ha: str = 'center', va: str = 'center',
            size: float = 6.2, z: float = 7):
        """Pill anchored to a data point of ``ax``; ``offset`` in design points."""
        return ax.annotate(
            s, xy, xytext=(offset[0] * self.k, offset[1] * self.k), textcoords='offset points',
            ha=ha, va=va, fontsize=size * self.k, color=self.ink(color), zorder=z,
            annotation_clip=False, **self.font('semibold', s=s),
            bbox=dict(boxstyle='round,pad=0.42,rounding_size=1.0', fc=color, ec='none'))

    def end_labels(self, ax, items: Sequence[Tuple[float, float, str, str, str]],
                   size: float = 7.8) -> None:
        """Name each line at the right of the axes: ``(px, py, name, colour, note)``.

        The point is the last visible one of the line; a thin guide joins it to the
        name. ``note`` goes under the name in the secondary ink. Names that would
        overlap are spread apart. Leave room at the right of the axes for them.
        """
        if not items:
            return
        k, st = self.k, self.style
        px = self.fig.dpi / 72
        alto = (size * 1.3 + 6.4 * 1.5) * k * px
        centros = [ax.transData.transform((x, y))[1] for x, y, *_ in items]
        caja = ax.get_window_extent()
        nuevos = _spread(centros, alto + 3 * k * px, caja.y0 + alto / 2, caja.y1 - alto / 2)
        a_datos = ax.transData.inverted()
        for (x, y, nombre, color, nota), centro in zip(items, nuevos):
            yd = a_datos.transform((0, centro))[1]
            solo_nota = not nombre           # sin nombre, la nota hace de nombre (en la sans)
            ax.annotate(
                nota if solo_nota else nombre, xy=(x, y), xytext=(1.035, yd),
                textcoords=ax.get_yaxis_transform(), ha='left',
                va='center' if solo_nota or not nota else 'bottom',
                fontsize=(6.4 if solo_nota else size) * k, color=color, annotation_clip=False,
                **(self.font() if solo_nota else self.font('bold', serif=True)),
                arrowprops=dict(arrowstyle='-', color=color, linewidth=0.8 * k, shrinkA=3 * k,
                                shrinkB=2 * k,
                                relpos=(0, 0.5 if solo_nota or not nota else 0.0)))
            if nota and not solo_nota:
                ax.annotate(nota, xy=(1.035, yd), xycoords=ax.get_yaxis_transform(),
                            xytext=(0, -2 * k), textcoords='offset points', ha='left', va='top',
                            fontsize=6.4 * k, color=st.muted, annotation_clip=False,
                            **self.font())


__all__: List[str] = []
