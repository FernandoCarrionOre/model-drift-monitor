import io
import sys

import pytest

from model_drift_monitor import cli

CONFIG = "numeric_features: [x]\ncategorical_features: [c]\n"
REFERENCE = "x,c\n" + "1,a\n2,b\n3,a\n4,b\n" * 25
DRIFTED = "x,c\n" + "90,z\n" * 100


@pytest.fixture
def run_cli(tmp_path):
    """Write the input files and run the CLI. Pass None to leave a file out."""

    def run(reference=REFERENCE, current=REFERENCE, config=CONFIG):
        args = ["--output-dir", str(tmp_path / "out")]
        for name, text in {"reference": reference, "current": current, "config": config}.items():
            path = tmp_path / name
            if text is not None:
                path.write_text(text, encoding="utf-8")
            args += [f"--{name}", str(path)]
        return cli.main(args)

    return run


def test_exit_0_and_files_without_drift(run_cli, tmp_path):
    assert run_cli() == 0
    assert (tmp_path / "out" / "drift_report.md").exists()
    assert (tmp_path / "out" / "psi_chart.png").exists()


def test_exit_1_with_significant_drift(run_cli, capsys):
    assert run_cli(current=DRIFTED) == 1
    assert "significant" in capsys.readouterr().out


def test_exit_0_with_moderate_drift(run_cli, capsys):
    current = "c\n" + "a\n" * 70 + "b\n" * 30  # 50/50 to 70/30 has a PSI of 0.17
    assert run_cli(current=current, config="categorical_features: [c]") == 0
    assert "moderate" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("files", "message"),
    [
        ({"reference": None}, "Cannot read"),
        ({"config": None}, "Cannot read config"),
        ({"current": ""}, "Cannot read"),
        ({"current": "x,c\n"}, "no data rows"),
        ({"current": "x\n1\n"}, "missing these columns: c"),
        ({"current": "x,c\nhello,a\n"}, "Numeric column 'x'"),
        ({"current": "x,c\ninf,a\n"}, "infinite"),
        ({"current": f"x,c\n{'9' * 400},a\n"}, "Numeric column 'x'"),
    ],
)
def test_exit_2_with_a_message_on_bad_input(run_cli, capsys, files, message):
    assert run_cli(**files) == 2
    assert message in capsys.readouterr().err


def test_exit_2_on_an_unexpected_crash(run_cli, capsys, monkeypatch):
    def crash(*args):
        raise RuntimeError("boom")

    monkeypatch.setattr(cli, "analyse", crash)
    assert run_cli() == 2
    assert "RuntimeError: boom" in capsys.readouterr().err


def test_names_the_console_cannot_print_do_not_crash(run_cli, monkeypatch):
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(io.BytesIO(), encoding="cp1252"))
    text = REFERENCE.replace("x,c", "x,Ωmega")
    config = "categorical_features: [Ωmega]"
    assert run_cli(reference=text, current=text, config=config) == 0


def test_exit_2_on_missing_arguments():
    with pytest.raises(SystemExit) as error:
        cli.main([])
    assert error.value.code == 2
