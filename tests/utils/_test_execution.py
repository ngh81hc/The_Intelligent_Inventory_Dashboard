"""Shared test selection, collection, execution, coverage and reporting.

Test definitions and their metadata live in test_suite. The temporary collection
result is produced by pytest itself and is never an independently maintained
catalog. Runners select a level or a list of canonical IDs.
"""
from datetime import datetime
from html import escape
import json
import re
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from tests.utils._test_reporting import TestCaseSpec, execute_suite

PROJECT_ROOT = Path(__file__).resolve().parents[2]
REPORT_ROOT = PROJECT_ROOT / "tests" / "test_report"
LEVELS = {
    "UT": ("unit", "Unit Test", "Unit Test Summary Report"),
    "CT": ("component", "Component Test", "Component Test Summary Report"),
    "CIT": ("component_integration", "Component Integration Test", "Component Integration Test Summary Report"),
    "UI": ("ui", "UI Test", "UI Test Summary Report"),
    "ST": ("system", "System Test", "System Test Summary Report"),
}
SOURCE_PATTERNS = "app.py,observability.py,business_logic/*,data_layer/*,presentation/*"


def _environment() -> dict[str, str]:
    env = os.environ.copy()
    env["DASHBOARD_LOG_DIR"] = str(REPORT_ROOT / "logs")
    return env


def collect_cases(selectors: list[str]) -> list[TestCaseSpec]:
    """Collect exact pytest node IDs and metadata using the registered hook."""
    with TemporaryDirectory(prefix="inventory-test-collection-") as folder:
        output = Path(folder) / "cases.json"
        command = [
            sys.executable, "-m", "pytest", "--collect-only", "-q",
            *selectors, "--test-case-metadata", str(output),
        ]
        run = subprocess.run(command, cwd=PROJECT_ROOT, env=_environment(),
                             capture_output=True, text=True, errors="replace", check=False)
        if run.returncode:
            raise ValueError(f"Test collection failed (exit {run.returncode}):\n{run.stdout}\n{run.stderr}")
        if not output.is_file():
            raise ValueError("Pytest did not publish collected test metadata.")
        cases = [TestCaseSpec(**item) for item in json.loads(output.read_text(encoding="utf-8"))]
    if not cases:
        raise ValueError("No application test cases collected.")
    if len({case.test_id for case in cases}) != len(cases) or len({case.node_id for case in cases}) != len(cases):
        raise ValueError("Collected Test IDs and pytest selectors must be unique.")
    return cases


def _clear_outputs(folder: str, prefix: str) -> Path:
    report_dir = REPORT_ROOT / folder
    report_dir.mkdir(parents=True, exist_ok=True)
    for name in (f"{prefix}_Summary_report.html", f"{prefix}_results.xml"):
        (report_dir / name).unlink(missing_ok=True)
    return report_dir


def _coverage(env: dict[str, str], *args: str) -> int:
    return subprocess.run([sys.executable, "-m", "coverage", *args],
                          cwd=PROJECT_ROOT, env=env, check=False).returncode


def _coverage_report(report_dir: Path, env: dict[str, str]) -> int:
    json_path = report_dir / "coverage.json"
    if _coverage(env, "json", f"--include={SOURCE_PATTERNS}", "-o", str(json_path)):
        return 1
    if _coverage(env, "html", f"--include={SOURCE_PATTERNS}", "-d", str(report_dir)):
        return 1
    summary = report_dir / "UT_Summary_report.html"
    summary.write_text(summary.read_text(encoding="utf-8").replace(
        "</tbody></table>",
        '<tr><th>Structural Coverage</th><td><a href="index.html">Coverage.py C0/C1 report</a> · '
        '<a href="coverage.json">Raw coverage JSON</a></td></tr></tbody></table>',
        1,
    ), encoding="utf-8")
    report = json.loads(json_path.read_text(encoding="utf-8"))

    def percentage(covered: int, total: int) -> str:
        return f"{100 * covered / total:.2f}%" if total else "N/A"

    print("\nUnit Test structural coverage (C0 / C1)")
    print(f"{'Application module':<58} {'C0 statements':>16} {'C1 branches':>16}")
    for module, info in sorted(report["files"].items()):
        s = info["summary"]
        if s["num_statements"]:
            c0 = percentage(s["covered_lines"], s["num_statements"])
            c1 = percentage(s["covered_branches"], s["num_branches"])
            print(f"{module:<58} {c0:>16} {c1:>16}")
    totals = report["totals"]
    c0 = percentage(totals["covered_lines"], totals["num_statements"])
    c1 = percentage(totals["covered_branches"], totals["num_branches"])
    print(f"{'TOTAL':<58} {c0:>16} {c1:>16}")
    print(f"C0: {totals['covered_lines']}/{totals['num_statements']} executable statements (lines)")
    print(f"C1: {totals['covered_branches']}/{totals['num_branches']} branch opportunities")
    print(f"HTML: {summary}\nJSON: {json_path}")
    print("MC/DC: see tests/TEST_STRATEGY.md for the approach; not measured by Coverage.py.")
    return 0


def run_level(level: str, test_path: str) -> int:
    """Run all collected cases in one dedicated level."""
    folder, suite_name, title = LEVELS[level]
    report_dir = _clear_outputs(folder, level)
    env = _environment()
    pytest_command = None
    try:
        if level == "UT":
            for name in ("index.html", "coverage.json"):
                (report_dir / name).unlink(missing_ok=True)
            env["COVERAGE_FILE"] = str(report_dir / ".coverage")
            if _coverage(env, "erase"):
                return 1
            pytest_command = [
                sys.executable, "-m", "coverage", "run", "--branch", "--source=.",
                "--omit=tests/*,.venv/*,venv/*", "-m", "pytest",
            ]
        cases = collect_cases([test_path])
        if any(case.level != level for case in cases):
            raise ValueError(f"Selection {test_path} contains a test outside level {level}.")
        # Keep reports in stable numeric Test ID order, independent of collection order.
        cases.sort(key=lambda case: int(case.test_id.split("-")[1]))
        result = execute_suite(
            PROJECT_ROOT, cases, folder, level, suite_name, title,
            selectors=[test_path], pytest_command=pytest_command, environment=env,
        )
        if result or level != "UT":
            return result
        return _coverage_report(report_dir, env)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(f"{suite_name}: {exc}", file=sys.stderr)
        return 1


def run_regression(test_ids: list[str]) -> int:
    """Resolve canonical IDs at runtime; the runner stores only membership."""
    _clear_outputs("regression", "Regression")
    try:
        if not test_ids or len(test_ids) != len(set(test_ids)):
            raise ValueError("Core Regression selection must contain unique Test IDs.")
        by_id = {case.test_id: case for case in collect_cases(["tests/test_suite"])}
        missing = [case_id for case_id in test_ids if case_id not in by_id]
        if missing:
            raise ValueError("Unknown Core Regression Test IDs: " + ", ".join(missing))
        cases = [by_id[case_id] for case_id in test_ids]
        return execute_suite(PROJECT_ROOT, cases, "regression", "Regression",
                             "Core Regression", "Regression Test Summary Report")
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(f"Core Regression: {exc}", file=sys.stderr)
        return 1


def run_all_levels(levels: list[tuple[str, str, str]]) -> int:
    """Run the selected dedicated runners and produce their linked overview."""
    REPORT = REPORT_ROOT
    ROOT = PROJECT_ROOT
    LABELS = ("Selected tests", "Passed", "Failed", "Skipped", "Errors", "Not run")
    REPORT.mkdir(parents=True, exist_ok=True)
    output = REPORT / 'All_Test_Summary_report.html'
    output.unlink(missing_ok=True)
    rows = []
    totals = [0]*6
    success = True
    for prefix, runner, folder in levels:
        summary = REPORT / folder / f'{prefix}_Summary_report.html'
        xml = REPORT / folder / f'{prefix}_results.xml'
        values = None
        try:
            summary.unlink(missing_ok=True)
            xml.unlink(missing_ok=True)
            print(f'\n=== {prefix} ===', flush=True)
            code = subprocess.run([sys.executable, '-m', f'tests.runners.run_{runner}'], cwd=ROOT).returncode
            if summary.is_file():
                source = summary.read_text(encoding='utf-8')
                metrics = dict(re.findall(r'<div class="metric"><span>([^<]+)</span><strong>(\d+)</strong></div>', source))
                values = [int(metrics[label]) for label in LABELS]
                if values[0] != sum(values[1:]):
                    raise ValueError('Inconsistent summary counts')
            ok = code == 0 and values is not None and values[0] > 0 and values[0] == values[1]
        except (OSError, ValueError, KeyError) as exc:
            print(f'{prefix}: {exc}', file=sys.stderr)
            values = None
            ok = False
        success &= ok
        if values is not None:
            totals = [a+b for a,b in zip(totals, values)]
        counts = [values[0]-values[3]-values[5], values[1], values[2]+values[4]] if values is not None else ['—']*3
        link = f'<a href="{folder}/{prefix}_Summary_report.html">Summary report</a>' if summary.is_file() else 'Unavailable'
        rows.append(f'<tr><td>{prefix}</td>'+''.join(f'<td>{v}</td>' for v in counts)+f'<td>{"PASS" if ok else "INCOMPLETE / FAIL"}</td><td>{link}</td></tr>')
    executed = totals[0]-totals[3]-totals[5]
    failed = totals[2]+totals[4]
    status = 'PASS' if success else 'FAIL / INCOMPLETE'
    output.write_text(f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><title>All Test Summary Report</title><style>
body{{font:15px Arial,sans-serif;background:#f3f6fa;color:#183454;margin:40px}}main{{max-width:960px;margin:auto;background:white;padding:30px;border-radius:8px}}table{{border-collapse:collapse;width:100%}}th,td{{padding:12px;border-bottom:1px solid #dce3eb;text-align:left}}th{{background:#183454;color:white}}tfoot{{font-weight:bold;background:#eef2f7}}a{{color:#155b91}}.metrics{{display:flex;gap:24px;flex-wrap:wrap}}.metrics p{{background:#eef2f7;padding:18px;flex:1}}strong{{font-size:24px}}</style></head><body><main><h1>All Test Summary Report</h1><p>{escape(datetime.now().astimezone().isoformat(timespec='seconds'))} | Overall: {status}</p><div class="metrics"><p>Executed<br><strong>{executed}</strong></p><p>Passed<br><strong>{totals[1]}</strong></p><p>Failed<br><strong>{failed}</strong></p></div><table><thead><tr><th>Test level</th><th>Executed</th><th>Passed</th><th>Failed</th><th>Status</th><th>Details</th></tr></thead><tbody>{''.join(rows)}</tbody><tfoot><tr><td>Total (available results)</td><td>{executed}</td><td>{totals[1]}</td><td>{failed}</td><td colspan="2">{status}</td></tr></tfoot></table><p>Core Regression excluded. Counts use selected test cases, not additional subtests. Failed includes errors. Skipped: {totals[3]}; not run: {totals[5]}. Unavailable results are excluded from totals and prevent overall PASS.</p></main></body></html>''', encoding='utf-8')
    print(f'\n{status}: {output}')
    return 0 if success else 1

