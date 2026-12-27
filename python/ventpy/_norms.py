"""Normative functions that take the standard by name or by enum.

`shift_factor` and `altitude_factor_chile` correct exposure limits; the
standard may be a `RegulatoryStandard` or a name of the tables and the CLI
(peru, chile, colombia, mexico, chile-small-mining, <country>-coal).
"""
from ventpy import _ventpy_core as _core


def _standard_enum(standard):
    """Name or RegulatoryStandard -> RegulatoryStandard."""
    if isinstance(standard, str):
        from ventpy import _schema   # importado aquí: _schema importa ventpy
        return _schema._standard(standard.lower()).standard
    return standard


def shift_factor(standard, hours_day=8.0, hours_week=None, brief_scala=False):
    """Factor that corrects an 8 h TWA limit for the real shift (ShiftFactor).

    Chile: Fj of DS 594, Art. 62. Colombia: Brief and Scala
    (Decreto 1886 de 2015, Art. 39 par. 2). Mexico: NOM-010-STPS-2014, numeral 10.4.1. Peru:
    DS 024-2016-EM fixes no method (factor 1.0 with a note; brief_scala=True
    applies Brief and Scala as an engineering criterion). Raises ValueError
    outside the hours the standard covers.
    """
    return _core.shift_factor(_standard_enum(standard), float(hours_day),
                              None if hours_week is None else float(hours_week),
                              bool(brief_scala))


altitude_factor_chile = _core.altitude_factor_chile
