"""Tests for `examples/`: each `run.py` is its own check (it ends in `assert`
against the numbers documented in its README.md); this file only confirms
that they run without errors (exit 0) and, for examples 01-04 (the ones with
an `input.json`), that the CLI (`ventpy.cli.main`) reproduces the same key
number when called with that `input.json`. It is the same contract as
`tests/python/test_cli.py`, but against the `input.json` files published in
`examples/` instead of inline payloads.

Example 03 (coverage with one zone in deficit) has an INTENTIONAL
`exit code == 2` from the CLI (result calculated correctly but "not
reliable": see examples/03-coverage-survey/README.md); it is asserted as 2,
not as 0.
"""
import importlib.util
import json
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
]


@pytest.mark.parametrize("example", _ALL_EXAMPLES)
def test_run_py_exits_0(example, tmp_path):
    """Runs `examples/<case>/run.py` with the same interpreter that runs this
    test (subprocess, not in-process `runpy`, so that the global state of
    `ventpy` is not shared between examples) and requires exit 0: the script
    IS its own check through `assert`."""
    run_py = EXAMPLES_DIR / example / "run.py"
    assert run_py.is_file(), f"missing {run_py}"

    # 06-charts takes its output folder as an argument: keep the figures out of the repo.
    args = [str(tmp_path)] if example == "06-charts" else []
    result = subprocess.run(
        [sys.executable, str(run_py), *args],
        capture_output=True, text=True, cwd=str(run_py.parent),
    )

    assert result.returncode == 0, (
        f"{example}/run.py ended with exit {result.returncode}\n"
        f"--- stdout ---\n{result.stdout}\n"
        f"--- stderr ---\n{result.stderr}"
    )


class TestCliReproduceReadmeNumbers:
    """For 01-04: calls `ventpy.cli.main` with the `input.json` published in
    `examples/` and checks the key number documented in the README of each
    example (same `input.json` as the "CLI command" block of each README)."""

    def test_01_demand_peru(self, capsys):
        path = str(EXAMPLES_DIR / "01-demand-peru" / "input.json")

        exit_code = cli.main(["demand", path, "--json"])

        assert exit_code == 0
        data = json.loads(capsys.readouterr().out)
        # (15 x 6 + ceil(89.25 HP x 3)) x 1.15 = (90 + 268) x 1.15 = 411.7 -> 412
        assert data["q_total_m3min"] == 412.0
        assert data["governing_factor"] == "personnel + diesel (Q_Per + Q_Eq)"
        assert data["q_velocity_m3min"] == 240.0   # 12 m2 x 20 m/min, does not govern
        assert data["velocity_ok"] is True

    def test_02_chile_preset(self, capsys):
        path = str(EXAMPLES_DIR / "02-chile-preset" / "input.json")

        exit_code = cli.main(["demand", path, "--standard", "chile", "--json"])

        assert exit_code == 0
        data = json.loads(capsys.readouterr().out)
        assert data["standard"] == "DS132_Chile"
        # (10 x 3 + ceil(89.25 HP x 2.83)) x 1.15 = (30 + 253) x 1.15 = 325.45 -> 326
        assert data["q_total_m3min"] == 326.0
        assert data["governing_factor"] == "personnel + diesel (Q_Per + Q_Eq)"

    def test_03_coverage_survey_intentional_exit_2(self, capsys):
        path = str(EXAMPLES_DIR / "03-coverage-survey" / "input.json")

        exit_code = cli.main(["coverage", path, "--json"])

        # INTENTIONAL exit 2 (see the README of the example): global_compliant=True
        # but the zone "Face N-02" is in deficit -> compliant=False.
        assert exit_code == 2
        data = json.loads(capsys.readouterr().out)
        assert data["global_compliant"] is True
        assert data["all_zones_compliant"] is False
        assert data["compliant"] is False
        assert data["zones"][1]["zone_name"] == "Face N-02"
        assert data["zones"][1]["deficit_m3min"] == 66.0

    def test_04_network_fan(self, capsys):
        path = str(EXAMPLES_DIR / "04-network-fan" / "input.json")

        exit_code = cli.main(["fan", path, "--json"])

        assert exit_code == 0
        data = json.loads(capsys.readouterr().out)
        assert data["q_m3min"] == pytest.approx(2797.4, abs=1.0)
        assert data["stall_ok"] is True
        assert data["network"]["converged"] is True
