"""Run the isolated Unit Test suite and generate C0 and C1 coverage reports."""
import json
import os
from pathlib import Path
import subprocess
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = PROJECT_ROOT / "tests" / "test_report" / "unit"
# Measure all executable Python application source, not tests or dependencies.
SOURCE_PATTERNS = "app.py,observability.py,business_logic/*,data_layer/*,presentation/*"


def run_coverage(environment: dict[str, str], *args: str) -> int:
    return subprocess.run(
        [sys.executable, "-m", "coverage", *args],
        cwd=PROJECT_ROOT, env=environment, check=False,
    ).returncode


def percentage(covered: int, total: int) -> str:
    return f"{100 * covered / total:.2f}%" if total else "N/A"


def main() -> int:
    try:
        import coverage  # noqa: F401
    except ImportError:
        print("Install test dependencies: python -m pip install -r tests/requirements-test.txt",
              file=sys.stderr)
        return 1

    environment = os.environ.copy()
    environment["DASHBOARD_LOG_DIR"] = str(PROJECT_ROOT / "tests" / "test_report" / "logs")
    environment["COVERAGE_FILE"] = str(REPORT_DIR / ".coverage")
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    json_path = REPORT_DIR / "coverage.json"
    # Do not present a stale report if test collection or coverage fails.
    json_path.unlink(missing_ok=True)
    html_index = REPORT_DIR / "index.html"
    html_summary = REPORT_DIR / "UT_Summary_report.html"
    html_index.unlink(missing_ok=True)
    html_summary.unlink(missing_ok=True)
    if run_coverage(environment, "erase") != 0:
        return 1

    test_exit = run_coverage(
        environment, "run", "--branch", "--source=.",
        "--omit=tests/*,.venv/*,venv/*",
        "-m", "pytest", "tests/test_suite/unit", "-q",
    )
    if test_exit != 0:
        print("Unit Test run failed; no passing coverage report is published.", file=sys.stderr)
        return test_exit

    if run_coverage(environment, "json", f"--include={SOURCE_PATTERNS}", "-o", str(json_path)) != 0:
        return 1
    if run_coverage(environment, "html", f"--include={SOURCE_PATTERNS}", "-d", str(REPORT_DIR)) != 0:
        return 1

    # Rename Coverage.py's own summary, not generate an additional report.
    # Adjust backlinks, including previous/next navigation on detail pages.
    try:
        for page in REPORT_DIR.glob("*.html"):
            original = page.read_bytes()
            updated = original.replace(b'href="index.html"', b'href="UT_Summary_report.html"')
            updated = updated.replace(b"href='index.html'", b"href='UT_Summary_report.html'")
            if updated != original:
                page.write_bytes(updated)
        html_index.replace(html_summary)
    except OSError as exc:
        html_index.unlink(missing_ok=True)
        html_summary.unlink(missing_ok=True)
        json_path.unlink(missing_ok=True)
        print(f"Unable to publish UT coverage summary: {exc}", file=sys.stderr)
        return 1

    report = json.loads(json_path.read_text(encoding="utf-8"))
    print("\nUnit Test structural coverage (C0 / C1)")
    print(f"{'Application module':<58} {'C0 statements':>16} {'C1 branches':>16}")
    for module, info in sorted(report["files"].items()):
        summary = info["summary"]
        if not summary["num_statements"]:
            continue
        c0 = percentage(summary["covered_lines"], summary["num_statements"])
        c1 = percentage(summary["covered_branches"], summary["num_branches"])
        print(f"{module:<58} {c0:>16} {c1:>16}")
    totals = report["totals"]
    c0 = percentage(totals["covered_lines"], totals["num_statements"])
    c1 = percentage(totals["covered_branches"], totals["num_branches"])
    print(f"{'TOTAL':<58} {c0:>16} {c1:>16}")
    print(f"C0: {totals['covered_lines']}/{totals['num_statements']} executable statements (lines)")
    print(f"C1: {totals['covered_branches']}/{totals['num_branches']} branch opportunities")
    print(f"HTML: {html_summary}")
    print(f"JSON: {json_path}")
    print("MC/DC: see tests/TEST_STRATEGY.md for the approach; not measured by Coverage.py.")
    # A successful test run can still reveal structural coverage gaps.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
