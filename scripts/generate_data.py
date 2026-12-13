"""Create the synthetic CSV files in sample_data/. All values are made up.

Usage: python scripts/generate_data.py [--output-dir sample_data]
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
ROWS = 1000


def make_data(rng: np.random.Generator, drift: bool) -> pd.DataFrame:
    """Create one dataset. With drift=True, all features except tenure and plan change."""
    age_mean = 45 if drift else 40
    income_mean = 46_000 if drift else 38_000
    income_missing = 0.10 if drift else 0.03
    regions = ["north", "south", "east", "west", "online"]
    region_shares = [0.20, 0.20, 0.20, 0.15, 0.25] if drift else [0.35, 0.30, 0.20, 0.15, 0]

    data = pd.DataFrame(
        {
            "age": rng.normal(age_mean, 12, ROWS).clip(18, 90).round(),
            "income": rng.normal(income_mean, 9_000, ROWS).clip(0).round(2),
            "tenure_months": rng.exponential(24, ROWS).round(),
            "region": rng.choice(regions, ROWS, p=region_shares),
            "plan_type": rng.choice(["basic", "plus", "premium"], ROWS, p=[0.5, 0.35, 0.15]),
        }
    )
    data = data.astype({"age": int, "tenure_months": int})
    data.loc[rng.random(ROWS) < income_missing, "income"] = np.nan
    data.loc[rng.random(ROWS) < 0.02, "region"] = None
    return data


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Create synthetic sample data.")
    parser.add_argument("--output-dir", type=Path, default=Path("sample_data"))
    args = parser.parse_args(argv)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    rng = np.random.default_rng(SEED)
    files = {"reference.csv": False, "current_no_drift.csv": False, "current_drift.csv": True}
    for name, drift in files.items():
        path = args.output_dir / name
        make_data(rng, drift).to_csv(path, index=False, lineterminator="\n")
        print(f"Wrote {path}")


if __name__ == "__main__":
    main()
