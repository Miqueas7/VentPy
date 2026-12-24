"""Sin matplotlib (las ruedas se prueban sin él) las pruebas de gráficos no se recolectan."""

import importlib.util

if importlib.util.find_spec("matplotlib") is None:
    collect_ignore_glob = ["test_viz*.py", "test_visualization*.py"]
