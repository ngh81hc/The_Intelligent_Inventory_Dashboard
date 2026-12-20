"""Run the isolated Unit Test suite and generate C0 and C1 coverage reports."""
import json
import ast
import re
from datetime import datetime
from time import perf_counter
import os
from pathlib import Path
import subprocess
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tests.utils._test_reporting import TestCaseSpec, TestResult, read_results, write_summary

PROJECT_ROOT = Path(__file__).resolve().parents[2]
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


def read_acceptance_criteria(source: str, node: ast.FunctionDef) -> dict[str | None, str]:
    """Read the reviewed criteria comments directly inside a UT function.

    Ordinary tests use "# Acceptance Criteria:". Parameterized tests use
    "# Acceptance Criteria [pytest-id]:" for each collected parameter case.
    The following "#   ..." lines are plain-English expected outcomes.
    """
    blocks = {}
    active = False
    parameter = None
    first = node.body[0]
    first_line = min([first.lineno] + [d.lineno for d in getattr(first, "decorator_list", [])])
    for line in source.splitlines()[node.lineno:first_line - 1]:
        comment = line.lstrip()
        header = re.fullmatch(r"# Acceptance Criteria(?: \[(.*)\])?:", comment)
        if header:
            parameter = header.group(1)
            if parameter in blocks:
                raise ValueError(f"Duplicate acceptance criteria for {node.name}: {parameter}")
            blocks[parameter] = []
            active = True
        elif active and comment.startswith("#   "):
            blocks[parameter].append(comment[4:].strip())
        else:
            active = False
    return {key: " ".join(lines) for key, lines in blocks.items()}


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

    # Collect actual pytest node IDs, including parameterized cases.
    xml_path = REPORT_DIR / "UT_results.xml"
    xml_path.unlink(missing_ok=True)
    collected = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "tests/test_suite/unit"], cwd=PROJECT_ROOT, env=environment, capture_output=True, text=True)
    if collected.returncode:
        print(collected.stdout + collected.stderr, file=sys.stderr)
        return collected.returncode
    cases = []
    criteria_by_test = {}
    seen_parameters = {}
    try:
        for line in collected.stdout.splitlines():
            if not line.startswith("tests/test_suite/unit/") or "::" not in line:
                continue
            base, separator, suffix = line.partition("[")
            parameter = suffix[:-1] if separator else None
            if base not in criteria_by_test:
                module, *parts = base.split("::")
                source = (PROJECT_ROOT / module).read_text(encoding="utf-8")
                node = ast.parse(source)
                for name in parts:
                    node = next(child for child in node.body if getattr(child, "name", None) == name)
                criteria_by_test[base] = read_acceptance_criteria(source, node)
                seen_parameters[base] = set()
            criteria = criteria_by_test[base].get(parameter)
            if not criteria:
                raise ValueError(f"Missing reviewed Acceptance Criteria: {line}")
            seen_parameters[base].add(parameter)
            objective = line.split("::")[-1].removeprefix("test_").replace("_", " ")
            cases.append(TestCaseSpec(f"UT-{len(cases)+1:03d}", line, objective, criteria))
        for base, blocks in criteria_by_test.items():
            unused = set(blocks) - seen_parameters[base]
            if unused:
                raise ValueError(f"Unused Acceptance Criteria for {base}: {unused}")
    except (OSError, SyntaxError, StopIteration, ValueError) as exc:
        print(f"Cannot prepare Unit Test report: {exc}", file=sys.stderr)
        return 1
    if not cases:
        return 1
    started_at = datetime.now().astimezone()
    started = perf_counter()
    test_exit = run_coverage(
        environment, "run", "--branch", "--source=.",
        "--omit=tests/*,.venv/*,venv/*",
        "-m", "pytest", "tests/test_suite/unit", "-q", f"--junitxml={xml_path}",
    )
    try:
        results, additional, issues = read_results(xml_path, cases)
    except (OSError, ValueError, __import__('xml.etree.ElementTree', fromlist=['ParseError']).ParseError) as exc:
        results, additional, issues = [TestResult("NOT RUN") for _ in cases], None, [str(exc)]
    overall = write_summary(html_summary, xml_path, results, additional, issues, test_exit, started_at, perf_counter()-started, cases, "Unit Test", "Unit Test Summary Report")
    if test_exit != 0 or overall != "PASS":
        print("Unit Test run failed; no passing coverage report is published.", file=sys.stderr)
        return test_exit or 1

    if run_coverage(environment, "json", f"--include={SOURCE_PATTERNS}", "-o", str(json_path)) != 0:
        return 1
    if run_coverage(environment, "html", f"--include={SOURCE_PATTERNS}", "-d", str(REPORT_DIR)) != 0:
        return 1

    # Keep the native coverage index separate from the execution summary.
    html_summary.write_text(html_summary.read_text(encoding="utf-8").replace("</main>", '<section><h2>4. Structural Coverage</h2><a href="index.html">Coverage.py C0/C1 report</a> · <a href="coverage.json">Raw coverage JSON</a></section></main>'), encoding="utf-8")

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
