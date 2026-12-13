"""Load and validate the YAML config."""

from dataclasses import dataclass
from pathlib import Path

import yaml

from model_drift_monitor.errors import ToolError

ALLOWED_KEYS = {"numeric_features", "categorical_features", "bins", "thresholds"}
ALLOWED_THRESHOLDS = {"moderate", "significant"}


@dataclass
class Config:
    numeric_features: list[str]
    categorical_features: list[str]
    bins: int = 10
    moderate: float = 0.10
    significant: float = 0.25


def load_config(path: Path) -> Config:
    """Read the YAML file and return a checked Config."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as error:
        raise ToolError(f"Cannot read config '{path}': {error}") from error

    if not isinstance(data, dict):
        raise ToolError("Config must contain settings such as 'numeric_features'.")
    _reject_unknown_keys(data, ALLOWED_KEYS, "config")

    numeric = _read_feature_list(data, "numeric_features")
    categorical = _read_feature_list(data, "categorical_features")
    features = numeric + categorical
    if not features:
        raise ToolError("Config must list at least one feature.")
    if len(set(features)) != len(features):
        raise ToolError("Config lists the same feature more than once.")

    bins = data.get("bins", 10)
    if type(bins) is not int or bins < 2:
        raise ToolError("'bins' must be a whole number of 2 or more.")

    moderate, significant = _read_thresholds(data)
    return Config(numeric, categorical, bins, moderate, significant)


def _reject_unknown_keys(data: dict, allowed: set[str], where: str) -> None:
    """Catch typos, which would otherwise silently fall back to a default."""
    unknown = [str(key) for key in data if key not in allowed]
    if unknown:
        raise ToolError(f"Unknown setting in {where}: {', '.join(unknown)}")


def _read_feature_list(data: dict, key: str) -> list[str]:
    features = data.get(key) or []
    if not isinstance(features, list) or not all(isinstance(name, str) for name in features):
        raise ToolError(f"'{key}' must be a list of column names (quote names like '2024').")
    return features


def _read_thresholds(data: dict) -> tuple[float, float]:
    thresholds = data.get("thresholds") or {}
    if not isinstance(thresholds, dict):
        raise ToolError("'thresholds' must contain 'moderate' and 'significant'.")
    _reject_unknown_keys(thresholds, ALLOWED_THRESHOLDS, "thresholds")

    moderate = thresholds.get("moderate", 0.10)
    significant = thresholds.get("significant", 0.25)
    if type(moderate) not in (int, float) or type(significant) not in (int, float):
        raise ToolError("Thresholds must be numbers.")
    if not 0 < moderate < significant < float("inf"):
        raise ToolError("Thresholds must satisfy 0 < moderate < significant.")
    return moderate, significant
