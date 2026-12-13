"""Write the Markdown report and the PNG bar chart."""

from pathlib import Path

from matplotlib.figure import Figure
from matplotlib.patches import Patch

from model_drift_monitor.config import Config
from model_drift_monitor.psi import FeatureResult

REPORT_NAME = "drift_report.md"
CHART_NAME = "psi_chart.png"
COLORS = {"stable": "#0aac23", "moderate": "#fbb315", "significant": "#dc3c3d"}
MAX_UNSEEN_SHOWN = 10


def status_ranges(config: Config) -> dict[str, str]:
    return {
        "stable": f"PSI < {config.moderate:g}",
        "moderate": f"{config.moderate:g} to < {config.significant:g}",
        "significant": f"PSI >= {config.significant:g}",
    }


def draw_chart(results: list[FeatureResult], config: Config) -> Figure:
    """Draw one horizontal bar per feature, highest PSI at the top."""
    figure = Figure(figsize=(9, 1.8 + 0.45 * len(results)), layout="constrained")
    axes = figure.subplots()

    axes.barh(
        range(len(results)),
        [result.psi for result in results],
        height=0.6,
        color=[COLORS[result.status] for result in results],
    )
    # Labels go in a column right of the plot, where no threshold line can cross them.
    # x=1.02 is just past the right edge of the plot; y is the position of the bar.
    for position, r in enumerate(results):
        label = f"{r.psi:.3f} {r.status}"
        axes.text(1.02, position, label, va="center", transform=axes.get_yaxis_transform())
    for threshold in (config.moderate, config.significant):
        axes.axvline(threshold, color="#555555", linewidth=1, linestyle="--")

    # parse_math=False: a "$" in a column name is text, not a formula.
    axes.set_yticks(range(len(results)), [r.name for r in results], parse_math=False)
    axes.invert_yaxis()
    highest = max(config.significant, results[0].psi)
    axes.set_xlim(0, highest * 1.05)
    axes.set_xlabel("Population Stability Index (dashed lines: thresholds)")
    axes.set_title("PSI per feature", loc="left")
    axes.spines[["top", "right"]].set_visible(False)

    ranges = status_ranges(config)
    handles = [Patch(color=COLORS[s], label=f"{s.capitalize()} ({ranges[s]})") for s in COLORS]
    figure.legend(handles=handles, loc="outside lower center", ncols=3, frameon=False)
    return figure


def write_chart(results: list[FeatureResult], config: Config, path: Path) -> None:
    draw_chart(results, config).savefig(path, dpi=150)


def write_report(
    results: list[FeatureResult],
    config: Config,
    reference_rows: int,
    current_rows: int,
    path: Path,
) -> None:
    significant = sum(result.status == "significant" for result in results)
    moderate = sum(result.status == "moderate" for result in results)
    verdict = "Significant drift detected" if significant else "No significant drift"

    lines = [
        "# Drift report",
        "",
        f"**Result: {verdict}**",
        "",
        f"- Features checked: {len(results)} ({significant} significant, {moderate} moderate)",
        f"- Reference rows: {reference_rows}",
        f"- Current rows: {current_rows}",
        "",
        f"![PSI per feature]({CHART_NAME})",
        "",
        "## PSI per feature",
        "",
        "| Feature | Type | PSI | Status | Missing (reference) | Missing (current) |",
        "|---|---|---:|---|---:|---:|",
    ]
    for r in results:
        lines.append(
            f"| {_escape(r.name)} | {r.kind} | {r.psi:.4f} | {r.status} "
            f"| {r.reference_missing:.1%} | {r.current_missing:.1%} |"
        )

    with_unseen = [result for result in results if result.unseen_categories]
    if with_unseen:
        lines += ["", "## Categories not in the reference data", ""]
        lines += [f"- **{_escape(r.name)}**: {_list_unseen(r)}" for r in with_unseen]

    lines += ["", "## How to read this", ""]
    lines += [f"- **{status}**: {text}" for status, text in status_ranges(config).items()]
    lines += ["", "PSI can be high by chance when either file has few rows.", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def _list_unseen(result: FeatureResult) -> str:
    names = result.unseen_categories
    text = ", ".join(_escape(name) for name in names[:MAX_UNSEEN_SHOWN])
    hidden = len(names) - MAX_UNSEEN_SHOWN
    return f"{text} and {hidden} more" if hidden > 0 else text


def _escape(text: str) -> str:
    """Keep a name from breaking the Markdown table."""
    return " ".join(text.split()).replace("|", "\\|")
