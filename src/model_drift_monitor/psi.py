"""Calculate the Population Stability Index (PSI) per feature."""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from model_drift_monitor.config import Config
from model_drift_monitor.errors import ToolError

# Smallest share a bin can have. Avoids ln(0) and division by zero for empty bins.
MIN_SHARE = 0.0001


@dataclass
class FeatureResult:
    name: str
    kind: str
    psi: float
    status: str
    reference_missing: float
    current_missing: float
    unseen_categories: list[str] = field(default_factory=list)


def calculate_psi(reference_counts: np.ndarray, current_counts: np.ndarray) -> float:
    """PSI = sum of (current - reference) * ln(current / reference) over all bins."""
    reference = np.maximum(reference_counts / reference_counts.sum(), MIN_SHARE)
    current = np.maximum(current_counts / current_counts.sum(), MIN_SHARE)
    return float(np.sum((current - reference) * np.log(current / reference)))


def classify(psi: float, config: Config) -> str:
    if psi < config.moderate:
        return "stable"
    if psi < config.significant:
        return "moderate"
    return "significant"


def quantile_edges(reference: np.ndarray, bins: int) -> np.ndarray:
    """Return the inner bin edges, using the reference data only.

    The first and last bins are open-ended, so every new value falls in some bin.
    A value holding more than one bin's share of the rows gets a bin of its own.
    Without that, a column that is 95% ones would end up with a single bin.
    """
    edges = np.quantile(reference, np.linspace(0, 1, bins + 1)[1:-1])

    values, counts = np.unique(reference, return_counts=True)
    common = values[counts / len(reference) > 1 / bins]
    just_below = np.nextafter(common, -np.inf)
    return np.unique(np.concatenate([edges, common, just_below]))


def numeric_counts(
    reference: pd.Series, current: pd.Series, bins: int
) -> tuple[np.ndarray, np.ndarray]:
    """Count the rows per quantile bin, plus a last bin for missing values."""
    edges = quantile_edges(reference.dropna().to_numpy(), bins)

    def count(column: pd.Series) -> np.ndarray:
        # A value equal to an edge belongs to the bin on its left.
        positions = np.searchsorted(edges, column.dropna().to_numpy(), side="left")
        per_bin = np.bincount(positions, minlength=len(edges) + 1)
        return np.append(per_bin, column.isna().sum())

    return count(reference), count(current)


def categorical_counts(
    reference: pd.Series, current: pd.Series
) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Count the rows per reference category, plus unseen and missing bins."""
    categories = reference.dropna().unique()
    unseen = current[current.notna() & ~current.isin(categories)]

    def count(column: pd.Series, unseen_rows: int) -> np.ndarray:
        per_category = column.value_counts().reindex(categories, fill_value=0).to_numpy()
        return np.append(per_category, [unseen_rows, column.isna().sum()])

    return count(reference, 0), count(current, len(unseen)), sorted(unseen.unique())


def analyse(reference: pd.DataFrame, current: pd.DataFrame, config: Config) -> list[FeatureResult]:
    """Return one result per configured feature, highest PSI first."""
    results = []
    for name in config.numeric_features + config.categorical_features:
        ref_column, cur_column = reference[name], current[name]
        if ref_column.isna().all():
            raise ToolError(f"Reference column '{name}' has no values to compare with.")

        unseen: list[str] = []
        if name in config.numeric_features:
            kind = "numeric"
            ref_counts, cur_counts = numeric_counts(ref_column, cur_column, config.bins)
        else:
            kind = "categorical"
            ref_counts, cur_counts, unseen = categorical_counts(ref_column, cur_column)

        psi = calculate_psi(ref_counts, cur_counts)
        results.append(
            FeatureResult(
                name=name,
                kind=kind,
                psi=psi,
                status=classify(psi, config),
                reference_missing=float(ref_column.isna().mean()),
                current_missing=float(cur_column.isna().mean()),
                unseen_categories=unseen,
            )
        )
    return sorted(results, key=lambda result: result.psi, reverse=True)
