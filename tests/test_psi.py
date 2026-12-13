import math

import numpy as np
import pandas as pd
import pytest

from model_drift_monitor.config import Config
from model_drift_monitor.errors import ToolError
from model_drift_monitor.psi import (
    analyse,
    calculate_psi,
    categorical_counts,
    classify,
    numeric_counts,
    quantile_edges,
)


def numeric_psi(reference, current, bins=10):
    return calculate_psi(*numeric_counts(pd.Series(reference), pd.Series(current), bins))


def test_psi_matches_hand_calculation():
    # Shares go from 50/50 to 80/20:
    # (0.8 - 0.5) * ln(0.8 / 0.5) + (0.2 - 0.5) * ln(0.2 / 0.5) = 0.4159
    assert calculate_psi(np.array([50, 50]), np.array([80, 20])) == pytest.approx(0.4159, abs=1e-4)


def test_psi_is_zero_for_equal_shares():
    assert calculate_psi(np.array([1, 3]), np.array([10, 30])) == 0


def test_empty_bins_give_a_finite_psi():
    psi = calculate_psi(np.array([10, 0, 0]), np.array([0, 10, 0]))
    assert math.isfinite(psi)
    assert psi > 0.25


@pytest.mark.parametrize(
    ("psi", "status"),
    [
        (0, "stable"),
        (0.0999, "stable"),
        (0.10, "moderate"),
        (0.2499, "moderate"),
        (0.25, "significant"),
    ],
)
def test_classify_at_the_boundaries(psi, status):
    assert classify(psi, Config([], [])) == status


def test_quantile_bins_hold_equal_reference_shares():
    reference = pd.Series(np.arange(100.0))
    counts, _ = numeric_counts(reference, reference, bins=4)
    assert counts.tolist() == [25, 25, 25, 25, 0]  # the last bin is for missing values


def test_values_outside_the_reference_range_are_counted():
    _, counts = numeric_counts(pd.Series(np.arange(100.0)), pd.Series([-999.0, 999.0]), bins=4)
    assert counts.tolist() == [1, 0, 0, 1, 0]


def test_edges_are_sorted_and_unique():
    edges = quantile_edges(np.array([0.0] * 60 + list(range(1, 41))), bins=10)
    assert (np.diff(edges) > 0).all()


@pytest.mark.parametrize("bins", [2, 10])
@pytest.mark.parametrize("new_value", [4.0, 6.0])
def test_constant_column_detects_a_change_in_either_direction(bins, new_value):
    assert numeric_psi([5.0] * 100, [5.0] * 100, bins) == 0
    assert numeric_psi([5.0] * 100, [new_value] * 100, bins) > 0.25


def test_unbalanced_binary_column_detects_drift():
    assert numeric_psi([1.0] * 95 + [0.0] * 5, [1.0] * 50 + [0.0] * 50) > 0.25


def test_missing_numeric_values_have_their_own_bin():
    reference = pd.Series([1.0, 2.0, 3.0, 4.0])
    _, counts = numeric_counts(reference, pd.Series([1.0, None, None]), bins=2)
    assert counts.tolist() == [1, 0, 2]


def test_unseen_and_missing_categories_have_their_own_bins():
    reference = pd.Series(["a", "a", "b", None])
    current = pd.Series(["a", "z", "y", None, None])
    ref_counts, cur_counts, unseen = categorical_counts(reference, current)
    assert ref_counts.tolist() == [2, 1, 0, 1]
    assert cur_counts.tolist() == [1, 0, 2, 2]
    assert unseen == ["y", "z"]


def test_analyse_sorts_by_psi_and_reports_missing_shares():
    reference = pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0], "c": ["a", "a", "b", "b"]})
    current = pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0], "c": ["a", "new", "new", None]})
    results = analyse(reference, current, Config(["x"], ["c"]))
    assert [result.name for result in results] == ["c", "x"]
    assert results[0].status == "significant"
    assert results[0].current_missing == 0.25
    assert results[0].unseen_categories == ["new"]
    assert results[1].psi == 0


def test_all_missing_current_column_is_drift():
    reference = pd.DataFrame({"x": [1.0, 2.0, 3.0]})
    current = pd.DataFrame({"x": [np.nan, np.nan]})
    assert analyse(reference, current, Config(["x"], []))[0].status == "significant"


def test_all_missing_reference_column_is_an_error():
    reference = pd.DataFrame({"x": [np.nan, np.nan]})
    with pytest.raises(ToolError, match="no values"):
        analyse(reference, reference, Config(["x"], []))
