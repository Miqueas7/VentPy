"""Gráficos de VentPy para informes y cursos (requiere matplotlib y numpy).

Cada gráfico llama a las funciones de la librería y dibuja lo que devuelven.
Uso: ``from ventpy import visualization as viz``.
"""

from . import _base, cobertura, criterios, demanda, red, ventilador
from ._base import *  # noqa: F401,F403
from ._base import HAS_MATPLOTLIB, HAS_NUMPY  # noqa: F401
from .cobertura import *  # noqa: F401,F403
from .criterios import *  # noqa: F401,F403
from .demanda import *  # noqa: F401,F403
from .red import *  # noqa: F401,F403
from .ventilador import *  # noqa: F401,F403

__all__ = [*_base.__all__, *demanda.__all__, *criterios.__all__,
           *ventilador.__all__, *cobertura.__all__, *red.__all__]
