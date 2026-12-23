"""Charts of each criterion on its own (blasting, dust, thermal, leakage) and of gases.

Functions that sweep a parameter change the given object point by point and restore
it when they finish (VentPy parameter objects cannot be copied).
"""

from __future__ import annotations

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
    _axes,
    _check_matplotlib,
    _cite,
    _figure,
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
    plt,
    standard_label,
)
from ._i18n import CIRCLE, t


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
    """Blasting airflow (total, for CO and for NOx) against the dilution time."""
    if title is None:
        title = t("blasting.title", lang)
    if times_min is None:
        tope = int(2 * config.max_dilution_time)
        times_min = [float(t) for t in range(5, tope + 1, 5)]
    xs, rs = _barrer(params, 'dilution_time_min', times_min,
                     lambda: calculate_blasting_flow(params, config))
    fig, ax = _axes(ax, figsize, style)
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
    _cite(fig, rs[-1].regulation_ref if rs else config.standard_name, style)
    return fig, ax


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
    against the silica content (the four standards)."""
    if title is None:
        title = t("dust.title", lang)
    efficiencies = efficiencies if efficiencies is not None else [i / 10 for i in range(10)]
    silica_percents = (silica_percents if silica_percents is not None
                       else [float(i) for i in range(21)])
    fig, (ax_ef, ax_si) = _figure(style, figsize, 1, 2)
    _suptitle(fig, style, title)

    xs_ef, ys = [], []
    with _restaurar(params, 'water_suppression'), _restaurar(params, 'suppression_efficiency'):
        for ef in efficiencies:
            params.water_suppression = ef > 0
            params.suppression_efficiency = ef
            try:
                ys.append(calculate_dust_flow(params, config).q_dust)
            except ValueError as e:
                warnings.warn(f"suppression_efficiency = {ef} skipped: {e}", UserWarning,
                              stacklevel=2)
                continue
            xs_ef.append(ef)
    ax_ef.plot([100 * e for e in xs_ef], ys, linewidth=2, marker=CIRCLE,
               color=style.standard_colors.get(config.standard, style.colors['dust']),
               label=standard_label(config.standard, lang=lang))
    _style_axes(ax_ef, style, t("dust.by_suppression", lang), t("dust.suppression_axis", lang),
                t("axis.airflow", lang), title_size=style.label_fontsize + 1)

    citas = []
    for s in ALL_STANDARDS:
        cfg = RegulatoryConfig.for_standard(s)
        xs, rs = _barrer(params, 'silica_content_percent', silica_percents,
                         lambda: calculate_dust_flow(params, cfg))
        ax_si.plot(xs, [r.q_dust for r in rs], linewidth=2, color=style.standard_colors.get(s),
                   label=standard_label(s, lang=lang))
        if rs:
            citas.append(f"{standard_label(s, lang=lang)}: {rs[-1].regulation_ref}")
    _style_axes(ax_si, style, t("dust.by_silica", lang), t("dust.silica_axis", lang),
                t("axis.airflow", lang), title_size=style.label_fontsize + 1)
    for ax in (ax_ef, ax_si):
        ax.set_ylim(bottom=0)
        _name_lines(ax, style)
    _cite(fig, " · ".join(citas), style)
    return fig, (ax_ef, ax_si)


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
    """Thermal airflow against the intake air temperature (sweeps ``atm.dry_bulb_temp_c``)."""
    if title is None:
        title = t("thermal.title", lang)
    temps_c = temps_c if temps_c is not None else [float(t) for t in range(10, 33)]
    _, rs = _barrer(atm, 'dry_bulb_temp_c', temps_c,
                    lambda: calculate_thermal_flow(params, atm, config))
    fig, ax = _axes(ax, figsize, style)
    # Infactible: la librería no da el caudal térmico (da 0 o el piso de velocidad);
    # no es «no hace falta aire», es que la ventilación no alcanza el objetivo.
    # shortcut: se reconoce por su advertencia «INFEASIBLE»; si el núcleo expone un
    # indicador booleano, usar ese.
    if not rs:
        _no_data(ax, lang)
    no = [r for r in rs if any("INFEASIBLE" in w for w in r.warnings)]
    ok = [r for r in rs if r not in no]
    ax.plot([r.inlet_temp_c for r in ok], [r.q_thermal for r in ok],
            color=style.colors['total'], linewidth=2, marker=CIRCLE, markersize=5)
    ax.axvspan(24, 29, color=style.status_colors['near'], alpha=0.14, linewidth=0,
               label='24–29 °C')
    arriba = dict(xycoords=ax.get_xaxis_transform(), textcoords='offset points',
                  ha='center', va='top', fontsize=style.tick_fontsize - 1)
    _halo(ax.annotate('24–29 °C', xy=(26.5, 0.0), xytext=(0, 5),
                      color=style.muted_text_color, **{**arriba, 'va': 'bottom'}), style)
    if no:
        # medio paso a cada lado, para que un solo punto infactible también se vea
        ts = sorted(r.inlet_temp_c for r in rs)
        medio = (ts[-1] - ts[0]) / (len(ts) - 1) / 2 if len(ts) > 1 else 0.5
        desde = min(r.inlet_temp_c for r in no) - medio
        hasta = max(r.inlet_temp_c for r in no) + medio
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
    _cite(fig, ok[-1].regulation_ref if ok else config.standard_name, style)
    return fig, ax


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
    """Airflow required at the face and at the fan against the leakage factor."""
    if title is None:
        title = t("leakage.title", lang)
    if ventilation_input.duct_params is not None:
        raise ValueError("with duct_params, leakage comes from the duct, not from leakage_factor")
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
        _no_data(ax, lang)
    ax.plot(pct, q_fan, color=style.colors['total'], linewidth=2.4,
            label=t("leakage.q_fan", lang))
    ax.plot(pct, q_req, color=style.colors['governing'], linestyle=(0, (4, 2)), linewidth=1.8,
            label=t("leakage.q_required", lang))
    ax.fill_between(pct, q_req, q_fan, color=style.colors['leakage'], alpha=0.22, linewidth=0,
                    label=t("leakage", lang))
    _style_axes(ax, style, title, t("leakage.factor_axis", lang), t("axis.airflow", lang))
    ax.set_ylim(bottom=0)
    if rs and _own(ax):
        # las fugas son la cuña entre las dos líneas: se nombra dentro
        i = (3 * len(pct)) // 4
        ax.annotate(t("leakage", lang), xy=(pct[i], (q_req[i] + q_fan[i]) / 2), ha='center',
                    va='center', fontsize=style.tick_fontsize, color=style.muted_text_color)
        _name_lines(ax, style, lines=ax.get_lines()[:2])
    elif rs:
        ax.legend(fontsize=style.legend_fontsize)
    _cite(fig, config.standard_name, style)
    return fig, ax


_LIMITES = ('twa_8h', 'stel', 'ceiling')
_UNIDADES = {ConcentrationUnit.PPM: 'gas.ppm', ConcentrationUnit.PercentVolume: 'gas.pct_volume'}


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
    """Bars grouped by gas, one per standard; one panel per unit.

    The scale is logarithmic when the limits of a panel span several orders of magnitude.
    ``limit`` picks the limit: ``twa_8h``, ``stel`` or ``ceiling``. Oxygen is drawn with its
    minimum (``floor_min``), the only limit it has. Without a value: "n/a" ("s/v" in Spanish).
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
    # un panel de un solo gas no baja de este ancho: caben su título y su eje
    anchos = [max(len(v), 1.8) for v in por_unidad.values()]
    fig, axes = _figure(style, figsize, 1, len(por_unidad),
                        gridspec_kw={'width_ratios': anchos}, squeeze=False)
    axes = list(axes[0])
    _suptitle(fig, style, f"{title} ({t('gas.' + limit, lang)})")
    ancho = 0.8 / len(standards)
    for ax, (unidad, gs) in zip(axes, por_unidad.items()):
        valores = []
        for j, s in enumerate(standards):
            for i, g in enumerate(gs):
                lim = lmp_for(s, g)
                valor = lim.floor_min if g == GasType.O2 else getattr(lim, limit)
                x = i - 0.4 + ancho * (j + 0.5)
                if valor is None:
                    ax.text(x, 0.02, t("gas.no_value", lang), rotation=90, ha='center', va='bottom',
                            fontsize=7, color=style.muted_text_color,
                            transform=ax.get_xaxis_transform())
                    continue
                valores.append(valor)
                ax.bar(x, valor, width=ancho, color=style.standard_colors.get(s),
                       edgecolor=style.bar_edgecolor, linewidth=style.bar_linewidth,
                       label=f"{standard_label(s, lang=lang)}:{g.name}")
                if len(gs) == 1:
                    ax.annotate(f"{valor:g}", xy=(x, valor), xytext=(0, 2),
                                textcoords='offset points', ha='center', va='bottom',
                                fontsize=style.tick_fontsize - 2, color=style.text_color)
        ax.set_xticks(range(len(gs)))
        ax.set_xticklabels([g.name for g in gs])
        _style_axes(ax, style, '', '',
                    t(_UNIDADES[unidad], lang) if unidad in _UNIDADES else str(unidad))
        positivos = [v for v in valores if v > 0]
        if positivos and max(positivos) / min(positivos) > 50:
            _log_scale(ax.yaxis)
        for etiqueta in ax.get_xticklabels():
            etiqueta.set_color(style.text_color)
        if gs == [GasType.O2]:
            _title(ax, style, t("gas.minimum", lang), style.label_fontsize + 1)
    # Leyenda: una entrada por norma, en una fila sobre el primer panel
    from matplotlib.patches import Patch
    axes[0].legend(handles=[Patch(color=style.standard_colors.get(s),
                                  label=standard_label(s, lang=lang))
                            for s in standards], fontsize=style.legend_fontsize,
                   loc='lower left', bbox_to_anchor=(0.0, 1.0), ncols=len(standards),
                   frameon=False, borderaxespad=0.2, columnspacing=1.2, handlelength=1.2)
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
