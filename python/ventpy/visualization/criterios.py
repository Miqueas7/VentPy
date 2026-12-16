"""Gráficos de cada criterio por separado (voladura, polvo, térmico, fugas) y de gases.

Las funciones que barren un parámetro cambian el objeto recibido punto por punto y
lo dejan como estaba al terminar (los parámetros de VentPy no se pueden copiar).
"""

from __future__ import annotations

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
    _axes,
    _check_matplotlib,
    _cite,
    _no_data,
    _style_axes,
    plt,
    standard_label,
)


@contextmanager
def _restaurar(obj, campo: str):
    """Deja ``obj.campo`` como estaba, pase lo que pase en el barrido."""
    original = getattr(obj, campo)
    try:
        yield
    finally:
        setattr(obj, campo, original)


def _barrer(obj, campo: str, valores: Sequence[float], calcular: Callable[[], Any]):
    """Calcula en cada valor; omite (con aviso) los que la librería rechaza."""
    xs, resultados = [], []
    with _restaurar(obj, campo):
        for v in valores:
            setattr(obj, campo, v)
            try:
                resultados.append(calcular())
            except ValueError as e:
                warnings.warn(f"{campo} = {v} omitido: {e}", UserWarning, stacklevel=3)
                continue
            xs.append(v)
    return xs, resultados


def plot_blasting_flow_vs_time(
    params: Any,
    config: Any,
    times_min: Optional[Sequence[float]] = None,
    title: str = "Caudal de voladura según el tiempo de dilución",
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (10, 6),
    ax: Optional[Any] = None,
) -> Tuple[Any, Any]:
    """Caudal de voladura (total, por CO y por NOx) contra el tiempo de dilución."""
    _check_matplotlib()
    if times_min is None:
        tope = int(2 * config.max_dilution_time)
        times_min = [float(t) for t in range(5, tope + 1, 5)]
    xs, rs = _barrer(params, 'dilution_time_min', times_min,
                     lambda: calculate_blasting_flow(params, config))
    fig, ax = _axes(ax, figsize, style)
    if not rs:
        _no_data(ax)
    ax.plot(xs, [r.q_blasting for r in rs], color=style.colors['blasting'], linewidth=2.5,
            label='Q voladura')
    ax.plot(xs, [r.q_for_co_dilution for r in rs], linestyle='--', color='#6C757D',
            label='Dilución de CO')
    ax.plot(xs, [r.q_for_nox_dilution for r in rs], linestyle=':', color='#3B1F2B',
            label='Dilución de NOx')
    ax.axvline(config.max_dilution_time, color=style.status_colors['deficit'], linewidth=1,
               label=f'Tiempo máximo ({config.max_dilution_time:g} min)')
    _style_axes(ax, style, title, 'Tiempo de dilución [min]', 'Caudal [m³/min]')
    ax.set_ylim(bottom=0)
    ax.legend(fontsize=style.legend_fontsize)
    _cite(fig, rs[-1].regulation_ref if rs else config.standard_name, style)
    return fig, ax


def plot_dust_flow(
    params: Any,
    config: Any,
    efficiencies: Optional[Sequence[float]] = None,
    silica_percents: Optional[Sequence[float]] = None,
    title: str = "Caudal de polvo",
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (12, 7),
) -> Tuple[Any, Tuple[Any, Any]]:
    """Caudal de polvo contra la eficiencia de supresión (norma de ``config``) y contra
    el contenido de sílice (las cuatro normas)."""
    _check_matplotlib()
    efficiencies = efficiencies if efficiencies is not None else [i / 10 for i in range(10)]
    silica_percents = (silica_percents if silica_percents is not None
                       else [float(i) for i in range(21)])
    fig, (ax_ef, ax_si) = plt.subplots(1, 2, figsize=figsize, layout='constrained',
                                       facecolor=style.figure_facecolor)
    fig.suptitle(title, fontsize=style.title_fontsize, fontweight='bold')

    xs_ef, ys = [], []
    with _restaurar(params, 'water_suppression'), _restaurar(params, 'suppression_efficiency'):
        for ef in efficiencies:
            params.water_suppression = ef > 0
            params.suppression_efficiency = ef
            try:
                ys.append(calculate_dust_flow(params, config).q_dust)
            except ValueError as e:
                warnings.warn(f"suppression_efficiency = {ef} omitido: {e}", UserWarning,
                              stacklevel=2)
                continue
            xs_ef.append(ef)
    ax_ef.plot([100 * e for e in xs_ef], ys, color=style.colors['dust'], linewidth=2,
               marker='o', label=standard_label(config.standard))
    _style_axes(ax_ef, style, 'Según la supresión', 'Eficiencia de supresión [%]',
                'Caudal [m³/min]')

    citas = []
    for s in ALL_STANDARDS:
        cfg = RegulatoryConfig.for_standard(s)
        xs, rs = _barrer(params, 'silica_content_percent', silica_percents,
                         lambda: calculate_dust_flow(params, cfg))
        ax_si.plot(xs, [r.q_dust for r in rs], linewidth=2, color=style.standard_colors.get(s),
                   label=standard_label(s))
        if rs:
            citas.append(f"{standard_label(s)}: {rs[-1].regulation_ref}")
    _style_axes(ax_si, style, 'Según el contenido de sílice', 'Sílice cristalina [%]',
                'Caudal [m³/min]')
    for ax in (ax_ef, ax_si):
        ax.title.set_fontsize(style.label_fontsize)
        ax.set_ylim(bottom=0)
        ax.legend(fontsize=style.legend_fontsize)
    _cite(fig, " · ".join(citas), style)
    return fig, (ax_ef, ax_si)


def plot_thermal_flow_vs_temperature(
    params: Any,
    atm: Any,
    config: Any,
    temps_c: Optional[Sequence[float]] = None,
    title: str = "Caudal térmico según la temperatura",
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (10, 6),
    ax: Optional[Any] = None,
) -> Tuple[Any, Any]:
    """Caudal térmico contra la temperatura del aire que ingresa (barre ``atm.dry_bulb_temp_c``)."""
    _check_matplotlib()
    temps_c = temps_c if temps_c is not None else [float(t) for t in range(10, 33)]
    _, rs = _barrer(atm, 'dry_bulb_temp_c', temps_c,
                    lambda: calculate_thermal_flow(params, atm, config))
    fig, ax = _axes(ax, figsize, style)
    # Infactible: la librería no da el caudal térmico (da 0 o el piso de velocidad);
    # no es «no hace falta aire», es que la ventilación no alcanza el objetivo.
    # shortcut: se reconoce por su advertencia «INFACTIBLE»; si el núcleo expone un
    # indicador booleano, usar ese.
    if not rs:
        _no_data(ax)
    no = [r for r in rs if any("INFACTIBLE" in w for w in r.warnings)]
    ok = [r for r in rs if r not in no]
    ax.plot([r.inlet_temp_c for r in ok], [r.q_thermal for r in ok],
            color=style.colors['thermal'], linewidth=2, marker='o', markersize=3)
    ax.axvspan(24, 29, color=style.status_colors['near'], alpha=0.15, label='24–29 °C')
    if no:
        # medio paso a cada lado, para que un solo punto infactible también se vea
        ts = sorted(r.inlet_temp_c for r in rs)
        medio = (ts[-1] - ts[0]) / (len(ts) - 1) / 2 if len(ts) > 1 else 0.5
        ax.axvspan(min(r.inlet_temp_c for r in no) - medio,
                   max(r.inlet_temp_c for r in no) + medio,
                   facecolor='none', edgecolor=style.status_colors['deficit'], hatch='//',
                   linewidth=0, label='No alcanzable por ventilación')
    _style_axes(ax, style, title, 'Temperatura de ingreso [°C]', 'Caudal [m³/min]')
    ax.set_ylim(bottom=0)
    ax.legend(fontsize=style.legend_fontsize)
    _cite(fig, ok[-1].regulation_ref if ok else config.standard_name, style)
    return fig, ax


def plot_leakage(
    ventilation_input: Any,
    config: Any,
    leakage_factors: Optional[Sequence[float]] = None,
    title: str = "Caudal en el ventilador según las fugas",
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (10, 6),
    ax: Optional[Any] = None,
) -> Tuple[Any, Any]:
    """Caudal requerido en el frente y en el ventilador contra el factor de fugas."""
    _check_matplotlib()
    if ventilation_input.duct_params is not None:
        raise ValueError("con duct_params las fugas salen del ducto, no de leakage_factor")
    leakage_factors = (leakage_factors if leakage_factors is not None
                       else [i / 20 for i in range(11)])
    governor = VentilationGovernor(config)
    xs, rs = _barrer(ventilation_input, 'leakage_factor', leakage_factors,
                     lambda: governor.calculate_total_demand(ventilation_input))
    pct = [100 * x for x in xs]
    q_fan = [r.q_at_fan_m3min for r in rs]
    q_req = [r.q_governing_m3min for r in rs]
    fig, ax = _axes(ax, figsize, style)
    if not rs:
        _no_data(ax)
    ax.plot(pct, q_fan, color=style.colors['total'], linewidth=2, label='Q en el ventilador')
    ax.plot(pct, q_req, color=style.colors['governing'], linestyle='--', linewidth=2,
            label='Q requerido')
    ax.fill_between(pct, q_req, q_fan, color=style.colors['leakage'], alpha=0.35,
                    label='Fugas')
    _style_axes(ax, style, title, 'Factor de fugas [%]', 'Caudal [m³/min]')
    ax.set_ylim(bottom=0)
    ax.legend(fontsize=style.legend_fontsize)
    _cite(fig, config.standard_name, style)
    return fig, ax


_LIMITES = {'twa_8h': '8 horas', 'stel': 'corta duración', 'ceiling': 'techo'}
_UNIDADES = {ConcentrationUnit.PPM: 'ppm', ConcentrationUnit.PercentVolume: '% en volumen'}


def plot_gas_limits(
    standards: Sequence[Any] = ALL_STANDARDS,
    gases: Optional[Sequence[Any]] = None,
    limit: str = "twa_8h",
    title: str = "Límites de exposición por norma",
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Tuple[float, float] = (12, 6),
) -> Tuple[Any, List[Any]]:
    """Barras agrupadas por gas, una por norma; un panel por unidad, escala logarítmica.

    ``limit`` elige el límite: ``twa_8h``, ``stel`` o ``ceiling``. El O₂ se dibuja con su
    mínimo (``floor_min``), que es el único límite que tiene. Sin valor: «s/v».
    """
    _check_matplotlib()
    if limit not in _LIMITES:
        raise ValueError(f"limit debe ser uno de {sorted(_LIMITES)}")
    if gases is None:
        gases = [g.gas for g in gas_limits(standards[0])]
    por_unidad = {}
    for g in gases:
        por_unidad.setdefault(lmp_for(standards[0], g).unit, []).append(g)
    anchos = [len(v) for v in por_unidad.values()]
    fig, axes = plt.subplots(1, len(por_unidad), figsize=figsize, layout='constrained',
                             facecolor=style.figure_facecolor,
                             gridspec_kw={'width_ratios': anchos}, squeeze=False)
    axes = list(axes[0])
    fig.suptitle(f"{title} ({_LIMITES[limit]})", fontsize=style.title_fontsize,
                 fontweight='bold')
    ancho = 0.8 / len(standards)
    for ax, (unidad, gs) in zip(axes, por_unidad.items()):
        for j, s in enumerate(standards):
            for i, g in enumerate(gs):
                lim = lmp_for(s, g)
                valor = lim.floor_min if g == GasType.O2 else getattr(lim, limit)
                x = i - 0.4 + ancho * (j + 0.5)
                if valor is None:
                    ax.text(x, 0.02, 's/v', rotation=90, ha='center', va='bottom',
                            fontsize=7, transform=ax.get_xaxis_transform())
                    continue
                ax.bar(x, valor, width=ancho, color=style.standard_colors.get(s),
                       edgecolor=style.bar_edgecolor, linewidth=0.5,
                       label=f"{standard_label(s)}:{g.name}")
        ax.set_yscale('log')
        ax.set_xticks(range(len(gs)))
        ax.set_xticklabels([g.name for g in gs])
        _style_axes(ax, style, '', '', _UNIDADES.get(unidad, str(unidad)))
        if gs == [GasType.O2]:
            ax.set_title('mínimo', fontsize=style.label_fontsize)
    # Leyenda: una entrada por norma
    from matplotlib.patches import Patch
    axes[0].legend(handles=[Patch(color=style.standard_colors.get(s), label=standard_label(s))
                            for s in standards], fontsize=style.legend_fontsize)
    _cite(fig, " · ".join(RegulatoryConfig.for_standard(s).standard_name for s in standards),
          style)
    return fig, axes


__all__ = [
    'plot_blasting_flow_vs_time',
    'plot_dust_flow',
    'plot_thermal_flow_vs_temperature',
    'plot_leakage',
    'plot_gas_limits',
]
