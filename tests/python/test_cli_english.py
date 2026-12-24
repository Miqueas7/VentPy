"""La CLI en ingles: subcomandos y opciones nuevas, y los nombres anteriores
que siguen funcionando una version mas con su aviso de retiro."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import ventpy
from ventpy import cli

EX = Path(__file__).resolve().parents[2] / "examples"
_EX = {p.name[:2]: p for p in EX.iterdir() if p.is_dir()}

# (nombre anterior, nombre nuevo, input.json del ejemplo o None)
RENAMED = [
    ("demanda", "demand", _EX["01"] / "input.json"),
    ("cobertura", "coverage", _EX["03"] / "input.json"),
    ("ventilador", "fan", _EX["04"] / "input.json"),
    ("lmp", "gas-limits", None),
]


def _run(capsys, argv):
    code = cli.main(argv)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def _argv(command, path, *extra):
    return [command] + ([str(path)] if path else []) + list(extra)


@pytest.fixture
def fan_input(tmp_path):
    """El ejemplo 04 con el modo nuevo, para que solo avise el subcomando."""
    data = json.loads((_EX["04"] / "input.json").read_text(encoding="utf-8"))
    path = tmp_path / "fan.json"
    path.write_text(json.dumps({**data, "mode": "network"}), encoding="utf-8")
    return path


@pytest.mark.parametrize("old,new,path", RENAMED)
def test_new_name_gives_same_result_as_old(capsys, fan_input, old, new, path):
    path = fan_input if new == "fan" else path
    code_new, out_new, err_new = _run(capsys, _argv(new, path, "--json"))
    code_old, out_old, _ = _run(capsys, _argv(old, path, "--json"))

    assert out_new and out_new == out_old
    assert code_new == code_old
    assert err_new == ""


@pytest.mark.parametrize("old,new,path", RENAMED)
def test_old_name_warns_on_stderr(capsys, fan_input, old, new, path):
    path = fan_input if new == "fan" else path
    _, _, err = _run(capsys, _argv(old, path, "--json"))

    assert err.strip() == (
        f"warning: 'ventpy {old}' is deprecated and will be removed in 0.6; "
        f"use 'ventpy {new}'")


def test_network_subcommand_replaces_red(tmp_path, capsys):
    data = json.loads((_EX["04"] / "input.json").read_text(encoding="utf-8"))["network"]
    path = tmp_path / "net.json"
    path.write_text(json.dumps(data), encoding="utf-8")

    code_new, out_new, err_new = _run(capsys, ["network", str(path), "--json"])
    code_old, out_old, err_old = _run(capsys, ["red", str(path), "--json"])

    assert code_new == code_old == 0
    assert out_new == out_old
    assert err_new == ""
    assert "'ventpy red' is deprecated" in err_old


def test_standard_option_replaces_norma(capsys):
    path = _EX["01"] / "input.json"

    _, out_new, err_new = _run(capsys, ["demand", str(path), "--standard", "chile", "--json"])
    _, out_old, err_old = _run(capsys, ["demand", str(path), "--norma", "chile", "--json"])

    assert json.loads(out_new)["standard"] == "DS132_Chile"
    assert out_new == out_old
    assert err_new == ""
    assert err_old.strip() == (
        "warning: '--norma' is deprecated and will be removed in 0.6; use '--standard'")


def test_fan_mode_network_replaces_red(tmp_path, capsys):
    data = json.loads((_EX["04"] / "input.json").read_text(encoding="utf-8"))
    old = tmp_path / "old.json"
    old.write_text(json.dumps({**data, "mode": "red"}), encoding="utf-8")
    new = tmp_path / "new.json"
    new.write_text(json.dumps({**data, "mode": "network"}), encoding="utf-8")

    _, out_new, err_new = _run(capsys, ["fan", str(new), "--json"])
    _, out_old, err_old = _run(capsys, ["fan", str(old), "--json"])

    assert out_new and out_new == out_old
    assert err_new == ""
    assert err_old.strip() == (
        "warning: mode 'red' is deprecated and will be removed in 0.6; use 'network'")


def test_unknown_key_message_in_english(tmp_path, capsys):
    path = tmp_path / "in.json"
    path.write_text(json.dumps({"trabajadores": 5}), encoding="utf-8")

    code, _, err = _run(capsys, ["demand", str(path)])

    assert code == 1
    assert err.startswith("error: unknown key 'trabajadores' in VentilationInput (valid: ")


def test_coverage_status_labels_in_english():
    from ventpy import _schema

    def zone(compliant=True, overventilated=False, near=False, deficit=0.0):
        return SimpleNamespace(compliant=compliant, overventilated=overventilated,
                               near_deficit_warning=near, deficit_m3min=deficit)

    assert _schema._coverage_status(zone(compliant=False, deficit=10.0)) == "DEFICIT"
    assert _schema._coverage_status(zone(compliant=False)) == "VELOCITY"
    assert _schema._coverage_status(zone(overventilated=True)) == "OVERVENTILATED"
    assert _schema._coverage_status(zone(near=True)) == "WARNING"
    assert _schema._coverage_status(zone()) == "OK"


# --- Claves que antes solo estaban en la API ---------------------------------

_BASE = {
    "zone_type": "GeneralMine", "num_workers": 20, "altitude_masl": 3000.0,
    "face_area_m2": 12.0,
    "blasting_params": {"explosive_kg": 40, "dilution_time_min": 30,
                        "face_area_m2": 12, "face_length_m": 100},
}


def _demand(tmp_path, capsys, data, standard="peru"):
    path = tmp_path / "in.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    code, out, err = _run(capsys, ["demand", str(path), "--standard", standard, "--json"])
    assert code == 0, err
    return json.loads(out)


def test_cli_accepts_blasting_levels(tmp_path, capsys):
    data = json.loads(json.dumps(_BASE))
    data["blasting_params"]["blasting_levels"] = 3

    report = _demand(tmp_path, capsys, data)

    vi = cli._build_ventilation_input(_BASE)
    vi.blasting_params.blasting_levels = 3
    expected = ventpy.VentilationGovernor(
        ventpy.RegulatoryConfig.peru()).calculate_total_demand(vi)
    assert report["q_total_m3min"] == expected.q_total_m3min
    assert report["q_blasting_m3min"] == expected.q_blasting_m3min


def test_cli_accepts_coal_mine(tmp_path, capsys):
    report = _demand(tmp_path, capsys, {**_BASE, "coal_mine": True}, "colombia")

    vi = cli._build_ventilation_input(_BASE)
    vi.coal_mine = True
    expected = ventpy.VentilationGovernor(ventpy.RegulatoryConfig.for_standard(
        ventpy.RegulatoryStandard.D1886_Colombia)).calculate_total_demand(vi)
    assert report["q_total_m3min"] == expected.q_total_m3min


def test_cli_accepts_silica_form(tmp_path, capsys):
    dust = {"dust_generation_rate_mg_s": 50.0, "silica_content_percent": 10.0,
            "face_area_m2": 12.0}
    with_flag = _demand(tmp_path, capsys, {**_BASE, "dust_params": {
        **dust, "silica_cristobalite_or_tridymite": True}}, "chile")
    without = _demand(tmp_path, capsys, {**_BASE, "dust_params": dust}, "chile")

    # DS 594 Art. 66: cristobalita o tridimita, limite a la mitad del cuarzo.
    assert with_flag["q_dust_m3min"] > without["q_dust_m3min"]


def _write(tmp_path, text, encoding="utf-8"):
    path = tmp_path / "in.json"
    path.write_text(text, encoding=encoding)
    return path


def test_input_file_with_utf8_bom_is_read(capsys, tmp_path):
    path = _write(tmp_path, '{"num_workers": 10}', encoding="utf-8-sig")
    code, out, _ = _run(capsys, ["demand", str(path), "--json"])
    assert code == 0 and json.loads(out)["q_total_m3min"] > 0


def test_standard_name_ignores_case(capsys, tmp_path):
    path = _write(tmp_path, '{"num_workers": 10}')
    code, _, _ = _run(capsys, ["demand", str(path), "--standard", "PERU"])
    assert code == 0


def test_duplicate_json_key_is_an_error(capsys, tmp_path):
    path = _write(tmp_path, '{"num_workers": 10, "num_workers": 20}')
    code, _, err = _run(capsys, ["demand", str(path)])
    assert code != 0 and "duplicate key 'num_workers'" in err


def test_boolean_where_a_number_is_expected_is_an_error(capsys, tmp_path):
    path = _write(tmp_path, '{"num_workers": true}')
    code, _, err = _run(capsys, ["demand", str(path)])
    assert code != 0 and "num_workers" in err


def test_wrong_number_type_gives_a_short_message(capsys, tmp_path):
    path = _write(tmp_path, '{"num_workers": 15.5}')
    code, _, err = _run(capsys, ["demand", str(path)])
    assert code != 0 and "num_workers" in err and "nanobind" not in err
    assert "Invoked with" not in err
