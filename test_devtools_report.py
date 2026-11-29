from devtools_report import ReportInput, report_markdown


def test_rollback_marks_report_for_attention():
    report = ReportInput.model_validate({
        "period": "2026-W38",
        "builds": [{"project": "web-console", "commit": "a19f0c", "result": "passed"}],
        "releases": [{"version": "2.4.1", "environment": "production", "result": "rolled_back"}],
        "diagnostics": [{"area": "bundling", "message": "source maps ready", "severity": "info"}],
    })
    status, markdown = report_markdown(report)
    assert status == "needs-attention"
    assert "Status: needs-attention" in markdown
    assert "2.4.1 to production: rolled_back" in markdown
