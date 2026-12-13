from model_drift_monitor.config import Config
from model_drift_monitor.psi import FeatureResult
from model_drift_monitor.report import draw_chart, write_chart, write_report

CONFIG = Config([], [])


def make_result(name="age", psi=0.05, status="stable", unseen=()):
    return FeatureResult(name, "numeric", psi, status, 0.0, 0.125, list(unseen))


def report_text(tmp_path, results):
    path = tmp_path / "report.md"
    write_report(results, CONFIG, 100, 200, path)
    return path.read_text(encoding="utf-8")


def test_report_without_drift(tmp_path):
    text = report_text(tmp_path, [make_result()])
    assert "**Result: No significant drift**" in text
    assert "| age | numeric | 0.0500 | stable | 0.0% | 12.5% |" in text
    assert "- Current rows: 200" in text
    assert "not in the reference" not in text


def test_report_with_drift_lists_unseen_categories(tmp_path):
    text = report_text(tmp_path, [make_result("city", 0.9, "significant", ["Lima"])])
    assert "**Result: Significant drift detected**" in text
    assert "- **city**: Lima" in text


def test_long_unseen_list_is_shortened(tmp_path):
    unseen = [f"id{number}" for number in range(15)]
    assert "id9 and 5 more" in report_text(tmp_path, [make_result(unseen=unseen)])


def test_names_cannot_break_the_table(tmp_path):
    assert "| a\\|b c | numeric |" in report_text(tmp_path, [make_result("a|b\nc")])


def test_threshold_lines_do_not_touch_the_labels():
    results = [make_result("big", 2.134, "significant"), make_result("small", 0.014)]
    figure = draw_chart(results, CONFIG)
    figure.draw_without_rendering()  # applies the layout, so positions are final
    axes = figure.axes[0]

    labels = [text for text in axes.texts if text.get_text()]
    assert [label.get_text() for label in labels] == ["2.134 significant", "0.014 stable"]
    for label in labels:
        box = label.get_window_extent()
        for threshold in (CONFIG.moderate, CONFIG.significant):
            line_x = axes.transData.transform((threshold, 0))[0]
            assert not box.x0 <= line_x <= box.x1
        assert box.x1 <= figure.bbox.x1  # the label is not cut off


def test_chart_is_a_png_even_with_symbols_in_names(tmp_path):
    path = tmp_path / "chart.png"
    write_chart([make_result("$bad_{$", 0.9, "significant"), make_result(psi=0.0)], CONFIG, path)
    assert path.read_bytes().startswith(b"\x89PNG")
