"""Tests for `examples/`: each `run.py` is its own check (it ends in `assert`
against the numbers documented in its README.md); this file only confirms
that they run without errors (exit 0) and, for examples 01-04 (the ones with
CSV tables), that the CLI (`ventpy.cli.main`) reproduces the same key number
when called with those tables, as in the "CLI command" block of each README.

Example 03 (coverage with one zone in deficit) has an INTENTIONAL
`exit code == 2` from the CLI (result calculated correctly but "not
reliable": see examples/03-coverage-survey/README.md); it is asserted as 2,
not as 0.
"""
import csv
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

from ventpy import cli

EXAMPLES_DIR = Path(__file__).resolve().parents[2] / "examples"

_ALL_EXAMPLES = [
    "01-demand-peru",
    "02-chile-preset",
    "03-coverage-survey",
    "04-network-fan",
    "05-duct-selection",
    pytest.param("06-charts", marks=pytest.mark.skipif(
        importlib.util.find_spec("matplotlib") is None, reason="matplotlib not installed")),
    pytest.param("07-validation", marks=pytest.mark.skipif(
        importlib.util.find_spec("scipy") is None, reason="scipy not installed")),
    "08-synthetic-mine",
    pytest.param("09-tables"),
    pytest.param("10-fan-design", marks=pytest.mark.skipif(
        importlib.util.find_spec("matplotlib") is None, reason="matplotlib not installed")),
    "11-compliance",
    pytest.param("12-solved-problems", marks=pytest.mark.skipif(
        importlib.util.find_spec("scipy") is None, reason="scipy not installed")),
    pytest.param("13-published-networks", marks=pytest.mark.skipif(
        importlib.util.find_spec("scipy") is None, reason="scipy not installed")),
    pytest.param("14-exam-problems", marks=pytest.mark.skipif(
        importlib.util.find_spec("scipy") is None, reason="scipy not installed")),
]


@pytest.mark.parametrize("example", _ALL_EXAMPLES)
def test_run_py_exits_0(example, tmp_path):
    """Runs `examples/<case>/run.py` with the same interpreter that runs this
    test (subprocess, not in-process `runpy`, so that the global state of
    `ventpy` is not shared between examples) and requires exit 0: the script
    IS its own check through `assert`."""
    run_py = EXAMPLES_DIR / example / "run.py"
    assert run_py.is_file(), f"missing {run_py}"

    # 06, 10 and 11 take their output folder as an argument: keep the figures out of the repo.
    args = [str(tmp_path)] if example in ("06-charts", "10-fan-design", "11-compliance") else []
    result = subprocess.run(
        [sys.executable, str(run_py), *args],
        capture_output=True, text=True, cwd=str(run_py.parent),
    )

    assert result.returncode == 0, (
        f"{example}/run.py ended with exit {result.returncode}\n"
        f"--- stdout ---\n{result.stdout}\n"
        f"--- stderr ---\n{result.stderr}"
    )


def _cli_rows(tmp_path, argv, expected_exit=0):
    """Runs the CLI with `--out` and returns the rows of the result table."""
    out = tmp_path / "result.csv"
    assert cli.main([*argv, "--out", str(out)]) == expected_exit
    with open(out, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _ex(name, table):
    return str(EXAMPLES_DIR / name / table)


class TestCliReproduceReadmeNumbers:
    """For 01-04: calls `ventpy.cli.main` with the CSV tables published in
    `examples/` and checks the key number documented in the README of each
    example (same tables as the "CLI command" block of each README)."""

    def test_01_demand_peru(self, tmp_path):
        row = _cli_rows(tmp_path, ["demand", _ex("01-demand-peru", "scenarios.csv"),
                                   "--fleet", _ex("01-demand-peru", "fleet.csv")])[0]
        # (15 x 6 + ceil(89.25 HP x 3)) x 1.15 = (90 + 268) x 1.15 = 411.7 -> 412
        assert float(row["q_total_m3min"]) == 412.0
        assert row["governing_factor"] == "personnel + diesel (Q_Per + Q_Eq)"
        assert float(row["q_velocity_m3min"]) == 240.0   # 12 m2 x 20 m/min, does not govern
        assert row["velocity_ok"] == "True"

    def test_02_chile_preset(self, tmp_path):
        row = _cli_rows(tmp_path, ["demand", _ex("02-chile-preset", "scenarios.csv"),
                                   "--fleet", _ex("02-chile-preset", "fleet.csv"),
                                   "--standard", "chile"])[0]
        assert row["standard"] == "DS132_Chile"
        # (10 x 3 + ceil(89.25 HP x 2.83)) x 1.15 = (30 + 253) x 1.15 = 325.45 -> 326
        assert float(row["q_total_m3min"]) == 326.0
        assert row["governing_factor"] == "personnel + diesel (Q_Per + Q_Eq)"

    def test_03_coverage_survey_intentional_exit_2(self, tmp_path, capsys):
        # INTENTIONAL exit 2 (see the README of the example): global coverage is met
        # but the zone "Face N-02" is in deficit -> compliant=False.
        rows = _cli_rows(tmp_path, ["coverage", _ex("03-coverage-survey", "zones.csv")], 2)
        out = capsys.readouterr().out
        assert "global_compliant=True  all_zones_compliant=False  compliant=False" in out
        assert rows[1]["zone_name"] == "Face N-02"
        assert float(rows[1]["deficit_m3min"]) == 66.0

    def test_04_network_fan(self, tmp_path, capsys):
        row = _cli_rows(tmp_path, ["fan", _ex("04-network-fan", "curve.csv"),
                                   "--branches", _ex("04-network-fan", "branches.csv"),
                                   "--fan-branch", "F"])[0]
        assert float(row["q_m3min"]) == pytest.approx(2797.4, abs=1.0)
        assert row["stall_ok"] == "True"
        assert "converged=True" in capsys.readouterr().out
