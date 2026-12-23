"""Resistance and network charts: system curves, losses, network diagram and pressure profile."""

from __future__ import annotations

from collections import deque
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .._ventpy_core import FanCalculator
from ._base import (
    DEFAULT_STYLE,
    VentPyStyle,
    _axes,
    _check_matplotlib,
    _check_numpy,
    _cite,
    _halo,
    _name_lines,
    _no_data,
    _style_axes,
    _styled,
    _ticks,
    _title,
    np,
    plt,
)
from ._i18n import CIRCLE, TEXTS, t

_GRIS = '#9E9E9E'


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
    """Curves P = R·(Q/60)² for several resistances (Ns²/m⁸), with an optional fan curve."""
    _check_numpy()
    if q_max_m3min <= 0:
        raise ValueError("q_max_m3min must be positive")
    malas = [k for k, r in resistances.items() if r <= 0]
    if malas:
        raise ValueError(f"non-positive resistances: {malas}")
    if title is None:
        title = t("system.title", lang)
    fig, ax = _axes(ax, figsize, style)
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

    With a ``NetworkSolveResult``: Pareto of |ΔP| per branch and cumulative %. With a sequence
    of ``AirwayResistanceResult``: stacked friction and shock bars per working (ΔP split
    by r_friction / r_total and r_shock / r_total).
    """
    if title is None:
        title = t("losses.title", lang)
    fig, ax = _axes(ax, figsize, style)
    if hasattr(results, 'branches'):
        filas = sorted(((abs(b.pressure_drop_pa), b.branch_id) for b in results.branches),
                       reverse=True)[:top]
        if not filas:
            _no_data(ax, lang)
            return fig, ax
        xs = list(range(len(filas)))
        barras = ax.bar(xs, [f[0] for f in filas], width=0.62, color=style.colors['personnel'],
                        edgecolor=style.bar_edgecolor, linewidth=style.bar_linewidth,
                        label=t("pressure_drop", lang))
        total = sum(abs(b.pressure_drop_pa) for b in results.branches)
        if len(filas) <= 10:
            for barra in barras:
                if barra.get_height() >= 0.08 * total:   # dentro solo si cabe
                    ax.annotate(f"{barra.get_height():.0f}",
                                xy=(barra.get_x() + barra.get_width() / 2, 0), xytext=(0, 4),
                                textcoords='offset points', ha='center', va='bottom',
                                fontsize=style.tick_fontsize, color='#FFFFFF',
                                fontweight='bold')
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
        _cite(fig, results.biblio_ref, style)
    else:
        rs = list(results)
        if not rs:
            _no_data(ax, lang)
            return fig, ax
        xs = list(range(len(rs)))
        friccion = [r.pressure_drop_pa * r.r_friction / r.r_total for r in rs]
        choque = [r.pressure_drop_pa * r.r_shock / r.r_total for r in rs]
        ancho = min(0.62, 0.25 + 0.1 * len(rs))   # una sola labor no llena el eje
        ax.bar(xs, friccion, width=ancho, color=style.colors['personnel'],
               edgecolor=style.bar_edgecolor, linewidth=style.bar_linewidth,
               label=t("losses.friction", lang))
        ax.bar(xs, choque, width=ancho, bottom=friccion, color=style.colors['governing'],
               edgecolor=style.bar_edgecolor, linewidth=style.bar_linewidth,
               label=t("losses.shock", lang))
        ax.set_xticks(xs)
        ax.set_xlim(-0.8, len(rs) - 0.2)
        _categorias(ax, style, [r.airway_id for r in rs])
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
    predecesores: Dict[str, List[str]] = {}
    for a, z in flechas:
        predecesores.setdefault(_SALIDA if z == root else z, []).append(a)
    pos: Dict[str, Tuple[float, float]] = {}
    for c in sorted(set(capa.values())):
        columna = [n for n in capa if capa[n] == c]
        def altura(n):
            ys = [pos[p][1] for p in predecesores.get(n, []) if p in pos]
            return sum(ys) / len(ys) if ys else 0.0
        columna.sort(key=altura)
        for i, n in enumerate(columna):
            pos[n] = (float(c), i - (len(columna) - 1) / 2)
    return pos, root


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
    """
    if color_by not in _COLOR_BY:
        raise ValueError(f"color_by must be one of {sorted(_COLOR_BY)}")
    if title is None:
        title = t("network.title", lang)
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import LinearSegmentedColormap, Normalize
    from matplotlib.patches import FancyArrowPatch

    ramales = list(result.branches)
    fig, ax = _axes(ax, figsize, style)
    if not ramales:
        _no_data(ax, lang)
        return fig, ax
    nodos = {n for b in ramales for n in (b.from_node, b.to_node)}
    if root is None:
        # el nodo de superficie se reconoce con su nombre en cualquiera de los dos idiomas
        nombres = [textos["network.root"] for textos in TEXTS.values()]
        root = next((n for n in nombres if n in nodos), nombres[0])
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
    conocidos = [v for v in valores.values() if v is not None]
    norma = Normalize(min(conocidos), max(conocidos)) if conocidos else Normalize(0, 1)
    if conocidos and norma.vmin == norma.vmax:
        norma = Normalize(norma.vmin - 1, norma.vmax + 1)
    # un solo tono, de claro a oscuro: se lee igual impreso en grises
    mapa = LinearSegmentedColormap.from_list('ventpy', style.altitude_colors)
    q_max = max(abs(b.q_m3min) for b in ramales) or 1.0

    # Ramales paralelos entre el mismo par de puntos dibujados: cada uno con su curvatura
    grupos: Dict[frozenset, List[Any]] = {}
    for b in ramales:
        grupos.setdefault(frozenset(extremos(b)), []).append(b)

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
            color = _GRIS if v is None else mapa(norma(v))
            con_aviso = len(b.warnings) > 0
            flecha = FancyArrowPatch(pos[a], pos[z], connectionstyle=f"arc3,rad={rad}",
                                     arrowstyle='-|>', mutation_scale=18, shrinkA=14,
                                     shrinkB=14, linewidth=1.5 + 5 * abs(b.q_m3min) / q_max,
                                     color=color, linestyle='--' if con_aviso else '-',
                                     zorder=2)
            flecha.set_gid(b.branch_id)
            ax.add_patch(flecha)
            (x1, y1), (x2, y2) = pos[a], pos[z]
            rojo = style.status_colors['deficit']
            # Recto: la etiqueta va 9 pt a un costado (en puntos: no depende de la escala)
            horizontal = abs(x2 - x1) >= abs(y2 - y1)
            desvio = (0, 0) if rad else ((0, 9) if horizontal else (9, 0))
            ax.annotate(b.branch_id, xy=((x1 + x2) / 2 + 0.5 * rad * (y2 - y1),
                                         (y1 + y2) / 2 - 0.5 * rad * (x2 - x1)),
                        xytext=desvio, textcoords='offset points',
                        fontsize=8, ha='center', va='center', zorder=4,
                        color=rojo if con_aviso else style.text_color,
                        fontweight='bold' if con_aviso else 'normal',
                        bbox=dict(boxstyle='round,pad=0.15', facecolor='white', alpha=0.85,
                              edgecolor=rojo if con_aviso else 'none'))
            if v is not None:
                # el valor que da el color, bajo el nombre: el esquema se lee sin la escala
                ax.annotate(_formato(v), xy=((x1 + x2) / 2 + 0.5 * rad * (y2 - y1),
                                             (y1 + y2) / 2 - 0.5 * rad * (x2 - x1)),
                            # recto: al otro lado de la línea; curvo: más afuera que el nombre
                            xytext=(desvio[0], 10 if rad * (x2 - x1) < 0 else -10),
                            textcoords='offset points', fontsize=7.5, ha='center',
                            va='center', zorder=4, color=style.muted_text_color,
                            bbox=dict(boxstyle='round,pad=0.1', facecolor='white',
                                      alpha=0.85, edgecolor='none'))

    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    ax.scatter(xs, ys, s=340, color='white', edgecolors=style.colors['total'], linewidths=1.4,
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
    if not result.converged:
        title += t("network.not_converged", lang)
    _title(ax, style, title)
    _cite(fig, result.biblio_ref, style)
    return fig, ax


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
    """
    if len(path) < 2:
        raise ValueError("the path needs at least two nodes")
    if title is None:
        title = t("profile.title", lang)
    acumulado = [0.0]
    for a, z in zip(path[:-1], path[1:]):
        candidatos = [b for b in result.branches if {b.from_node, b.to_node} == {a, z}]
        if not candidatos:
            raise ValueError(f"no branch between '{a}' and '{z}'")
        b = max(candidatos, key=lambda c: abs(c.q_m3min))
        signo = 1.0 if (b.from_node, b.to_node) == (a, z) else -1.0
        acumulado.append(acumulado[-1] + signo * (b.fan_pressure_pa - b.pressure_drop_pa))
    fig, ax = _axes(ax, figsize, style)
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
    _cite(fig, result.biblio_ref, style)
    return fig, ax


__all__ = [
    'plot_system_curves',
    'plot_pressure_losses',
    'plot_network',
    'plot_pressure_profile',
]
