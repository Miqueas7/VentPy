"""Todo lo que la libreria emite esta en ingles, y traducir no cambia ni un
articulo ni un numero.

`test_no_spanish` escanea los literales de texto de cada archivo fuente. Los
archivos que aun no se traducen estan en `PENDING` (xfail estricto): al
traducir uno, se quita de la lista.

`test_citations_unchanged` compara los numeros y articulos de cada salida de
la CLI contra `citations_baseline.json`, generado antes de traducir
(`python tests/python/test_english_only.py` lo regenera; solo se regenera a
proposito, cuando un cambio de numeros es intencional).
"""
import ast
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
BASELINE = Path(__file__).with_name("citations_baseline.json")

# Nombres oficiales de normas: no se traducen, se quitan antes de escanear.
OFFICIAL = re.compile(
    r"Decreto \d+ de \d{4}|Anexo \d+|Reglamento de Seguridad Minera|"
    r"Reglamento de Seguridad en las Labores Mineras Subterr[aá]neas|LMP|"
    # partes de la norma con su nombre: Título XV (DS 132), Tabla I.1 (NOM-010)
    r"T[ií]tulo [IVXLC]+|Tabla I\.\d+|Gu[ií]a N\.º \d+|"
    # nombres anteriores de la CLI, vivos hasta la 0.6
    r"--norma|lang=[\x27\"]es[\x27\"]|"
    # el codigo de idioma solo, como opcion de --lang
    r"^es$")

SPANISH_WORDS = {
    "de", "del", "la", "el", "los", "las", "por", "para", "con", "sin", "que",
    "segun", "según", "es", "se", "un", "una", "y", "o", "entre", "debe",
    "requiere", "mayor", "menor", "fuera", "caudal", "norma", "aviso",
    "velocidad", "ramal", "minimo", "maximo", "mínimo", "máximo", "criterio",
    "ingenieria", "ingeniería", "dominio", "archivo", "salida", "gobernante",
}
ACCENTS = set("áéíóúñÁÉÍÓÚÑ¿¡")

SCANNED_FILES = sorted(
    # sin los alias de nombre anterior (cabeceras de reenvio, vivas hasta la 0.6)
    [p.relative_to(ROOT).as_posix() for p in (ROOT / "include/ventpy").glob("*.hpp")
     if not p.read_text(encoding="utf-8").startswith("// Deprecated name")]
    + ["bindings/bindings.cpp"]
    + [p.relative_to(ROOT).as_posix() for p in (ROOT / "python/ventpy").rglob("*.py")
       if p.name != "_i18n.py"]
)

# Archivos aun sin traducir. Cada tarea de traduccion quita los suyos.
PENDING = set()

_CPP_STRING = re.compile(r'"((?:[^"\\\n]|\\.)*)"')


def literals(path: Path):
    """Literales de texto de un archivo: cadenas de C++ (sin los #include) o
    constantes de texto de Python (docstrings incluidos)."""
    source = path.read_text(encoding="utf-8")
    if path.suffix == ".py":
        return [n.value for n in ast.walk(ast.parse(source))
                if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    source = re.sub(r"/\*.*?\*/", " ", source, flags=re.S)
    lines = []
    for ln in source.splitlines():
        if ln.lstrip().startswith("#include"):
            continue
        cut = ln.find("//")
        # shortcut: un `//` dentro de una cadena (una URL) corta la linea; hoy no hay ninguna.
        lines.append(ln if cut < 0 else ln[:cut])
    # Los literales contiguos de C++ son una sola cadena.
    return _CPP_STRING.findall(re.sub(r'"\s+"', "", "\n".join(lines)))


def spanish_hits(text: str):
    """Palabras o tildes en espanol que quedan en `text` tras quitar los
    nombres oficiales."""
    clean = re.sub(r"%[A-Za-z]", " ", OFFICIAL.sub(" ", text))   # strftime codes (%Y)
    words = re.findall(r"[A-Za-z0-9áéíóúñÁÉÍÓÚÑ]+", clean)
    xy = "x" in words or words == ["y"]          # the y of an x-y fit, not the conjunction
    hits = [w for w in words if w.lower() in SPANISH_WORDS and not (w == "y" and xy)]
    hits += sorted(set(clean) & ACCENTS)
    return hits


def test_spanish_hits_detects_and_spares():
    assert spanish_hits("caudal requerido por la norma") == ["caudal", "por", "la", "norma"]
    assert spanish_hits("Decreto 1886 de 2015, Art. 54 (minimum airflow)") == []
    assert spanish_hits("DS 024-2016-EM, Anexo 38: airflow per worker") == []
    assert spanish_hits("presión") == ["ó"]
    # not language: strftime codes and the y of an x-y fit (when x is named too)
    assert spanish_hits("%m/%d/%Y") == []
    assert spanish_hits("x and y must have the same length") == []
    assert spanish_hits("y") == []
    assert spanish_hits("caudal y presión") == ["caudal", "y", "ó"]


@pytest.mark.parametrize("rel", [
    pytest.param(f, marks=pytest.mark.xfail(strict=True, reason="pendiente de traducir"))
    if f in PENDING else f
    for f in SCANNED_FILES
])
def test_no_spanish(rel):
    found = {}
    for text in literals(ROOT / rel):
        hits = spanish_hits(text)
        if hits:
            found[text[:80]] = hits
    assert not found, f"{rel}: {len(found)} literales con espanol, p. ej. {list(found.items())[:5]}"


# --- Citas y numeros: traducir no los cambia --------------------------------

STANDARDS = ["peru", "chile", "colombia", "mexico"]
# (subcomando, archivo de entrada o None)
CLI_CASES = [
    ("demand", "01-demand-peru/input.json"),
    ("demand", "02-chile-preset/input.json"),
    ("coverage", "03-coverage-survey/input.json"),
    ("fan", "04-network-fan/input.json"),
    ("gas-limits", None),
]

_ARTICLE = re.compile(r"Arts?\. ?\d+|Anexo \d+|DS \d+|Decreto \d+|NOM-\d+")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def _strings(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for value in node.values():
            yield from _strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from _strings(value)


def _numbers(node):
    if isinstance(node, bool):
        return
    if isinstance(node, (int, float)):
        yield node
    elif isinstance(node, dict):
        for value in node.values():
            yield from _numbers(value)
    elif isinstance(node, list):
        for value in node:
            yield from _numbers(value)


def cli_fingerprint():
    """Por cada caso y norma: codigo de salida, los valores numericos del
    JSON de salida y, por cada texto, sus articulos y sus numeros, en orden."""
    import warnings
    import json_casos

    result = {}
    for command, rel in CLI_CASES:
        for standard in STANDARDS:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                code, data = json_casos.run(command, json_casos.load(rel) if rel else None,
                                            standard)
            texts = list(_strings(data))
            result[f"{command}|{rel}|{standard}"] = {
                "exit": code,
                "values": list(_numbers(data)),
                "texts": [[_ARTICLE.findall(t), _NUMBER.findall(t)] for t in texts],
            }
    return result


def test_citations_unchanged():
    expected = json.loads(BASELINE.read_text(encoding="utf-8"))
    actual = json.loads(json.dumps(cli_fingerprint()))
    assert actual.keys() == expected.keys()
    for key in expected:
        # Los valores, con tolerancia: el ultimo decimal depende del procesador (FMA en ARM).
        values, base = actual[key].pop("values"), expected[key].pop("values")
        assert values == pytest.approx(base, rel=1e-9), f"cambio un numero en {key}"
        assert actual[key] == expected[key], f"cambio un articulo o un numero en {key}"


if __name__ == "__main__":
    BASELINE.write_text(json.dumps(cli_fingerprint(), indent=1, ensure_ascii=False) + "\n",
                        encoding="utf-8")
    print(f"escrito {BASELINE}")
