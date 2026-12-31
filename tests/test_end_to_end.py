import json

from promolens import analyze, report


def test_analysis_report_and_extracts(built, tmp_path):
    results = analyze.analyze(built)
    report.render(built, docs_dir=tmp_path / "docs", dashboard=tmp_path / "index.html")
    saved = json.loads((built.output_dir / "results.json").read_text())
    assert saved["totals"] == results["totals"]
    assert "__DATA__" not in (tmp_path / "index.html").read_text()
    summary = (tmp_path / "docs" / "EXECUTIVE_SUMMARY.md").read_text()
    assert "nan" not in summary.lower().split()
    assert len(list(built.bi_dir.glob("*.parquet"))) == len(analyze.BI_QUERIES) + 4
