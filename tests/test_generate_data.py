"""Check the sample data script and run the tool on the files it creates."""

import runpy
from pathlib import Path

import pytest

from model_drift_monitor.cli import main

ROOT = Path(__file__).parents[1]
FILES = ["reference.csv", "current_no_drift.csv", "current_drift.csv"]


@pytest.fixture(scope="module")
def data_dir(tmp_path_factory):
    directory = tmp_path_factory.mktemp("data")
    script = runpy.run_path(str(ROOT / "scripts" / "generate_data.py"))
    script["main"](["--output-dir", str(directory)])
    return directory


@pytest.mark.parametrize("name", FILES)
def test_script_recreates_the_files_in_the_repository(data_dir, name):
    # read_text ignores line endings, which git may change on Windows.
    created = (data_dir / name).read_text(encoding="utf-8")
    assert created == (ROOT / "sample_data" / name).read_text(encoding="utf-8")


@pytest.mark.parametrize(("name", "code"), [(FILES[1], 0), (FILES[2], 1)])
def test_sample_files_give_the_expected_exit_code(data_dir, tmp_path, name, code):
    args = ["--reference", str(data_dir / FILES[0]), "--current", str(data_dir / name)]
    args += ["--config", str(ROOT / "config.example.yaml"), "--output-dir", str(tmp_path)]
    assert main(args) == code
