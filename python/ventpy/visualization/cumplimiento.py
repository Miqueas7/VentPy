"""Regulatory compliance chart: the margin of each check against its limit."""

from __future__ import annotations

from typing import Any, Optional, Tuple

from ._base import DEFAULT_STYLE, VentPyStyle
from ._frame import Frame
from ._i18n import t
from .cobertura import _rows, _side, _top

_ESTADOS = ("compliant", "non_compliant", "not_regulated", "insufficient_data")
_RECORTE = 200.0   # % : un margen de +1500 % no debe aplastar las demás barras


def _rotulo_sin_barra(fila, lang: str) -> str:
    """Text of a check with no margin: not regulated, no data, or a yes/no requirement."""
    return t({"not_regulated": "compliance.not_regulated",
              "insufficient_data": "compliance.no_data",
              "compliant": "compliance.met",
              "non_compliant": "compliance.not_met"}[fila["status"]], lang)


def _margen_rotulos(largo: int, k: float, ancho: float) -> float:
    """Room on the left for the row labels [in]: about 0.05 in per character at 6.2 pt."""
    return min(max(1.2, 0.25 + 0.052 * k * largo), 0.5 * ancho)


def plot_compliance(
    table: Any,
    title: Optional[str] = None,
    style: VentPyStyle = DEFAULT_STYLE,
    figsize: Optional[Tuple[float, float]] = None,
    *,
    lang: str = "en",
    cite: Optional[str] = None,
) -> Tuple[Any, Any]:
    """Margin of each regulatory check, one horizontal bar per check.

    ``table`` is the table of ``ventpy.tables.compliance_table``. The bar is the margin
    in percent (positive = room below a maximum or above a minimum), in the ``ok``
    colour when the check is compliant and in the ``deficit`` colour when it is not.
    A strict limit reached (``<``) has margin 0 and is not compliant: its label reads
    "0 %" in the ``deficit`` colour. The axis stops at +/-200 %: a longer bar is cut at
    the edge and keeps its true value in the label.
    A check the standard does not regulate, one with no data and a yes/no requirement
    have no bar: their state is written at zero. The citation of each check is in the
    table, not in the chart.

    ``figsize`` defaults to 12 in wide and tall enough for one row per check.

    The report theme adds a side panel with the count of each state; the editorial
    theme puts the count of non-compliant checks in the lead.
    """
    filas = _rows(table)
    if not filas or "status" not in filas[0] or "check" not in filas[0]:
        raise ValueError("table must be the table of tables.compliance_table")
    if title is None:
        title = t("compliance.title", lang)
    cuenta = {s: sum(f["status"] == s for f in filas) for s in _ESTADOS}
    malas = cuenta["non_compliant"]
    if malas:
        rotulo = t("compliance.failing", lang)
        cifra = (str(malas), t("compliance.of_checks", lang, total=len(filas)))
    else:
        rotulo = t("compliance.all_ok", lang)
        cifra = (str(cuenta["compliant"]), t("compliance.of_checks", lang, total=len(filas)))
    lineas = [t("compliance.not_regulated_line", lang, n=cuenta["not_regulated"]),
              t("compliance.no_data_line", lang, n=cuenta["insufficient_data"])]
    reporte = style.theme == 'report'
    ejes: list = []
    if figsize is None:
        figsize = (12.0, max(8.0, 3.6 + 0.3 * len(filas)))
    rotulos = [f"{f['id']} · {f['topic']} · {f['check']}".replace('_', ' ') for f in filas]
    largo = max(len(r) for r in rotulos)

    def pintar(m):
        st, k = m.style, m.k
        x, y, w, h = m.body
        bien, mal = st.status_colors['ok'], st.status_colors['deficit']
        muestras = [(t("compliance.compliant", lang), bien, 'bar'),
                    (t("compliance.non_compliant", lang), mal, 'bar')]
        arriba = _top(m, m.body, muestras, reporte, rotulo, cifra[0] + cifra[1])
        if reporte:
            izq, der, pie = x + _margen_rotulos(largo, k, w), x + w - 0.3, 0.42
            arriba -= 0.04
        else:
            izq, der, pie = x + _margen_rotulos(largo, k, w), x + w - 0.2, 0.4
            arriba -= 0.16
        eje = m.axes(izq, y + pie, der - izq, arriba - y - pie, 'main')
        ejes.append(eje)
        n = len(filas)
        margenes = [100.0 * f["margin"] for f in filas if f["margin"] is not None]
        tope = min(max([10.0] + [abs(v) for v in margenes]), _RECORTE) * 1.6   # holgura: la etiqueta de la barra más larga no toca los rótulos
        m.style_axes(eje, t("compliance.axis", lang), "")
        eje.set_yticks(range(n))
        eje.set_yticklabels(list(reversed(rotulos)))
        eje.tick_params(axis='y', labelsize=6.2 * k)
        eje.yaxis.grid(False)
        eje.axvline(0.0, color=st.text, linewidth=0.8 * k, zorder=3)
        for i, f in enumerate(filas):
            yy = n - 1 - i
            if f["margin"] is None:
                color = {"compliant": bien, "non_compliant": mal}.get(f["status"], st.muted)
                eje.text(tope * 0.02, yy, _rotulo_sin_barra(f, lang), va='center',
                         ha='left', fontsize=6.4 * k, color=color, zorder=4)
                continue
            v = 100.0 * f["margin"]
            color = bien if f["status"] == "compliant" else mal
            barra = max(-_RECORTE, min(v, _RECORTE))   # la etiqueta lleva el valor real
            eje.barh(yy, barra, height=0.56, color=color, zorder=2)
            # límite estricto alcanzado: margen 0 y no cumple, no debe leerse «+0 %»
            cero_malo = f["status"] == "non_compliant" and round(v) == 0
            eje.text(barra + (tope * 0.02 if barra >= 0 else -tope * 0.02), yy,
                     f"{abs(v):.0f} %" if cero_malo else f"{v:+.0f} %",
                     va='center', ha='left' if barra >= 0 else 'right', fontsize=6.2 * k,
                     color=mal if cero_malo else st.text, zorder=4)
        eje.set_xlim(-tope, tope)   # al final: style_axes y barh reajustan los límites
        eje.set_ylim(-0.7, n - 0.3)
        if reporte:
            filas_p = [(t("compliance.checks_row", lang), str(len(filas)))] + [
                (t(f"compliance.{s}", lang), str(cuenta[s])) for s in _ESTADOS]
            _side(m, rotulo, [cifra], lineas, filas_p)

    m = Frame(style, figsize, pintar, eyebrow=t("compliance.eyebrow", lang), title=title,
              subtitle=t("compliance.subtitle", lang), side=1.62 if reporte else 0.0,
              cite=t("compliance.cite", lang) if cite is None else cite)
    return m.fig, ejes[0]


__all__ = ['plot_compliance']
