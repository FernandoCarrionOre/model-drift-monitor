"""Command line entry point."""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from model_drift_monitor.config import Config, load_config
from model_drift_monitor.errors import ToolError
from model_drift_monitor.psi import analyse
from model_drift_monitor.report import CHART_NAME, REPORT_NAME, write_chart, write_report

EXIT_OK = 0
EXIT_DRIFT = 1
EXIT_ERROR = 2


def load_csv(path: Path, config: Config) -> pd.DataFrame:
    """Read the configured columns. Numeric ones become floats, the rest stay text."""
    try:
        data = pd.read_csv(path, dtype=str, index_col=False)
    except (OSError, ValueError) as error:  # pandas parsing errors are ValueErrors
        raise ToolError(f"Cannot read '{path}': {error}") from error

    features = config.numeric_features + config.categorical_features
    absent = [name for name in features if name not in data.columns]
    if absent:
        raise ToolError(f"'{path}' is missing these columns: {', '.join(absent)}")
    if data.empty:
        raise ToolError(f"'{path}' has no data rows.")

    for name in config.numeric_features:
        try:
            data[name] = pd.to_numeric(data[name]).astype(float)
        except (ValueError, OverflowError) as error:
            raise ToolError(f"Numeric column '{name}' in '{path}': {error}") from error
        if np.isinf(data[name]).any():
            raise ToolError(f"Numeric column '{name}' in '{path}' has infinite values.")
    return data[features]


def run(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    reference = load_csv(args.reference, config)
    current = load_csv(args.current, config)
    results = analyse(reference, current, config)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_chart(results, config, args.output_dir / CHART_NAME)
    report_path = args.output_dir / REPORT_NAME
    write_report(results, config, len(reference), len(current), report_path)

    for result in results:
        print(f"{result.status:<12} {result.psi:.4f}  {result.name}")
    print(f"Report: {report_path}")

    has_drift = any(result.status == "significant" for result in results)
    return EXIT_DRIFT if has_drift else EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="model-drift-monitor",
        description="Compare two CSV files and measure drift per feature with PSI.",
        epilog="Exit codes: 0 = no significant drift, 1 = significant drift, 2 = tool error.",
    )
    parser.add_argument("--reference", type=Path, required=True, help="CSV the model learned from")
    parser.add_argument("--current", type=Path, required=True, help="CSV with new data")
    parser.add_argument("--config", type=Path, required=True, help="YAML config file")
    parser.add_argument("--output-dir", type=Path, default=Path("reports"), help="default: reports")
    args = parser.parse_args(argv)

    # Print "\u03a9" instead of crashing when the console cannot show a character.
    sys.stdout.reconfigure(errors="backslashreplace")

    try:
        return run(args)
    except (ToolError, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
    except Exception as error:
        # Python exits with 1 on a crash, which would look like drift.
        print(f"Unexpected error: {type(error).__name__}: {error}", file=sys.stderr)
    return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
