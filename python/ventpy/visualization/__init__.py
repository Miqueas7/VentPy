"""VentPy charts for reports and courses (requires matplotlib and numpy).

Each chart calls the library functions and draws what they return. Chart texts
are in English by default; ``lang`` takes the two-letter ISO code for Spanish.
Usage: ``from ventpy import visualization as viz``.
"""

from . import _base, _frame, cobertura, criterios, cumplimiento, demanda, red, ventilador
from ._base import *  # noqa: F401,F403
from ._base import HAS_MATPLOTLIB, HAS_NUMPY  # noqa: F401
from .cobertura import *  # noqa: F401,F403
from .criterios import *  # noqa: F401,F403
from .cumplimiento import *  # noqa: F401,F403
from .demanda import *  # noqa: F401,F403
from .red import *  # noqa: F401,F403
from .ventilador import *  # noqa: F401,F403

__all__ = [*_base.__all__, *demanda.__all__, *criterios.__all__,
           *ventilador.__all__, *cobertura.__all__, *red.__all__,
           *cumplimiento.__all__]
