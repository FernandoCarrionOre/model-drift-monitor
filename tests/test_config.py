import pytest

from model_drift_monitor.config import load_config
from model_drift_monitor.errors import ToolError


def write_config(tmp_path, text):
    path = tmp_path / "config.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def test_defaults_are_used(tmp_path):
    config = load_config(write_config(tmp_path, "numeric_features: [age]"))
    assert config.numeric_features == ["age"]
    assert config.categorical_features == []
    assert (config.bins, config.moderate, config.significant) == (10, 0.10, 0.25)


def test_custom_values_are_read(tmp_path):
    text = "categorical_features: [city]\nbins: 5\nthresholds: {moderate: 0.2, significant: 0.4}"
    config = load_config(write_config(tmp_path, text))
    assert (config.bins, config.moderate, config.significant) == (5, 0.2, 0.4)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("", "must contain settings"),
        ("numeric_features: [age", "Cannot read config"),
        ("bins: 10", "at least one feature"),
        ("numeric_features: age", "must be a list"),
        ("numeric_features: [2024]", "must be a list"),
        ("numeric_features: [age]\ncategorical_features: [age]", "more than once"),
        ("numeric_features: [age]\nbins: 1", "'bins'"),
        ("numeric_features: [age]\nbins: true", "'bins'"),
        ("numeric_features: [age]\ntresholds: {}", "Unknown setting in config: tresholds"),
        ("numeric_features: [age]\nthresholds: [0.1]", "'thresholds' must contain"),
        ("numeric_features: [age]\nthresholds: {high: 1}", "Unknown setting in thresholds"),
        ("numeric_features: [age]\nthresholds: {moderate: low}", "must be numbers"),
        ("numeric_features: [age]\nthresholds: {moderate: 0.5}", "0 < moderate < significant"),
        ("numeric_features: [age]\nthresholds: {significant: .nan}", "0 < moderate < significant"),
    ],
)
def test_invalid_config_is_rejected(tmp_path, text, message):
    with pytest.raises(ToolError, match=message):
        load_config(write_config(tmp_path, text))


def test_missing_config_file(tmp_path):
    with pytest.raises(ToolError, match="Cannot read config"):
        load_config(tmp_path / "nope.yaml")
