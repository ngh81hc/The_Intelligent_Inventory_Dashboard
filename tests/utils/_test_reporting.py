"""Shared execution and HTML/JUnit result reporting for manifest-based test suites."""
import ast
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from html import escape
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter
from xml.etree import ElementTree

LEVELS = {"unit": "UT", "component": "CT", "component_integration": "CIT", "ui": "UI", "system": "ST"}
STATUSES = ("PASS", "FAIL", "SKIPPED", "ERROR", "NOT RUN")


@dataclass(frozen=True)
class TestCaseSpec:
    test_id: str
    requirements: list[str]
    node_id: str
    objective: str
    acceptance_criteria: str

    @property
    def test_steps(self) -> str:
        module, *parts = self.node_id.split("::")
        path = Path(__file__).resolve().parents[2] / module
        source = path.read_text(encoding="utf-8")
        node = ast.parse(source)
        for name in parts:
            node = next(child for child in node.body if getattr(child, "name", None) == name.split("[")[0])
        return "\n".join(ast.get_source_segment(source, step) or ast.unparse(step) for step in node.body)

    @property
    def level(self) -> str:
        return LEVELS[self.node_id.split("/")[2]]

    @property
    def xml_key(self) -> tuple[str, str]:
        module, *parts = self.node_id.split("::")
        return ".".join([module.removesuffix(".py").replace("/", "."), *parts[:-1]]), parts[-1]


@dataclass(frozen=True)
class TestResult:
    status: str
    duration: float | None = None
    details: tuple[str, ...] = ()


def read_results(report_path: Path, cases: list[TestCaseSpec]) -> tuple[list[TestResult], int, list[str]]:
    """Match XML results by pytest node ID, not XML ordering or suite totals."""
    root = ElementTree.parse(report_path).getroot()
    if root.tag not in ("testsuites", "testsuite"):
        raise ValueError("Unexpected JUnit XML root.")
    entries = list(root.iter("testcase"))
    grouped = defaultdict(list)
    for entry in entries:
        grouped[(entry.get("classname", ""), entry.get("name", ""))].append(entry)

    results = []
    for case in cases:
        records = grouped.pop(case.xml_key, [])
        if not records:
            results.append(TestResult("NOT RUN", details=("No result for this selected test in JUnit XML.",)))
            continue

        details = []
        kinds = set()
        duration = 0.0
        for record in records:
            duration += float(record.get("time", "0"))
            for tag in ("error", "failure", "skipped"):
                for element in record.findall(tag):
                    kinds.add(tag)
                    message = (element.get("message", "") + "\n" + (element.text or "")).strip()
                    details.append(f"{tag.upper()}: {message}" if message else tag.upper())
        # Multiple pytest XML records may represent subtest or teardown failures.
        if "error" in kinds:
            status = "ERROR"
        elif "failure" in kinds:
            status = "FAIL"
        elif "skipped" in kinds:
            status = "SKIPPED"
        else:
            status = "PASS"
        results.append(TestResult(status, duration, tuple(details)))

    unmatched = []
    for (classname, name), records in grouped.items():
        for record in records:
            details = [f"Unmatched JUnit result: {classname}::{name}"]
            for tag in ("error", "failure", "skipped"):
                for element in record.findall(tag):
                    details.append((element.get("message", "") + "\n" + (element.text or "")).strip())
            unmatched.append("\n".join(details))
    declared_total = sum(int(suite.get("tests", "0")) for suite in root.iter("testsuite"))
    # Successful subtests in pytest JUnit may be included only in the aggregate count.
    additional = max(0, declared_total - len(entries))
    return results, additional, unmatched


def result_badge(status: str) -> str:
    style = "pass" if status == "PASS" else "fail" if status in ("FAIL", "ERROR") else "warn"
    return f'<span class="badge {style}">{escape(status)}</span>'


def write_summary(
    summary_path: Path,
    report_path: Path,
    results: list[TestResult],
    additional: int | None,
    issues: list[str],
    exit_code: int,
    started_at: datetime,
    elapsed: float,
    cases: list[TestCaseSpec],
    suite_name: str,
    report_title: str,
) -> str:
    """Build the human-readable report from the reviewed manifest and current XML."""
    counts = Counter(result.status for result in results)
    total = len(cases)
    if exit_code or counts["FAIL"] or counts["ERROR"]:
        overall = "FAIL"
    elif issues or counts["PASS"] != total:
        overall = "INCOMPLETE"
    else:
        overall = "PASS"

    by_level = defaultdict(Counter)
    rows = []
    for case, result in zip(cases, results, strict=True):
        by_level[case.level][result.status] += 1
        duration = f"{result.duration:.3f}" if result.duration is not None else "—"
        details = ""
        if result.details:
            label = "Failure details" if result.status in ("FAIL", "ERROR") else "Execution details"
            detail_text = escape("\n\n".join(result.details))
            details = f'<details><summary>{label}</summary><pre>{detail_text}</pre></details>'
        rq_ids = "".join(
            f'<span class="rq">{escape(rq)}</span>'
            for rq in case.requirements
        ) or '<span class="note">N/A</span>'
        rows.append(
            f'<tr id="{escape(case.test_id, quote=True)}"><td class="testid">{escape(case.test_id)}</td><td>{case.level}</td>'
            f'<td>{rq_ids}</td>'
            f'<td><strong>{escape(case.objective)}</strong>'
            f'<details class="selector"><summary>Pytest selector</summary>'
            f'<code>{escape(case.node_id)}</code></details></td>'
            f'<td><details><summary>Executable test steps</summary><pre>{escape(case.test_steps)}</pre></details></td>'
            f'<td>{escape(case.acceptance_criteria)}</td>'
            f'<td>{result_badge(result.status)}{details}</td>'
            f'<td class="number">{duration}</td></tr>'
        )

    level_rows = []
    for level in dict.fromkeys(case.level for case in cases):
        values = by_level[level]
        level_rows.append(
            f"<tr><td>{level}</td><td>{sum(values.values())}</td>"
            + "".join(f"<td>{values[status]}</td>" for status in STATUSES) + "</tr>"
        )
    level_rows.append(
        f'<tr class="total"><td>Total</td><td>{total}</td>'
        + "".join(f"<td>{counts[status]}</td>" for status in STATUSES) + "</tr>"
    )
    metrics = [("Selected tests", total), ("Passed", counts["PASS"]),
               ("Failed", counts["FAIL"]), ("Skipped", counts["SKIPPED"]),
               ("Errors", counts["ERROR"]), ("Not run", counts["NOT RUN"])]
    cards = "".join(
        f'<div class="metric"><span>{label}</span><strong>{value}</strong></div>'
        for label, value in metrics
    )
    issues_html = ""
    if issues:
        issues_html = '<div class="issues"><strong>Execution / report issues</strong>' + "".join(
            f"<pre>{escape(issue)}</pre>" for issue in issues
        ) + "</div>"
    xml_link = (
        f'<a href="{escape(report_path.name, quote=True)}">Raw JUnit XML results</a>'
        if report_path.is_file() else "Raw JUnit XML unavailable"
    )
    additional_text = (
        f"Additional pytest outcomes not represented by individual XML testcases "
        f"(e.g. successful subtests): {additional}. These are not added to selected test counts."
        if additional is not None else "Additional pytest outcomes unavailable."
    )
    pass_rate = 100 * counts["PASS"] / total if total else 0.0
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(report_title)} | Intelligent Inventory Dashboard</title>
<style>
* {{ box-sizing: border-box; }}
body {{ margin:0; font:14px/1.45 system-ui, sans-serif; background:#eff3f7; color:#193149; }}
main {{ max-width:1480px; margin:28px auto; padding:0 22px 32px; }}
header {{ background:#142b42; color:#fff; border-radius:12px; padding:24px 30px; }}
h1 {{ margin:0; font-size:28px; }} h2 {{ margin:0 0 14px; font-size:20px; }}
header p {{ margin:6px 0 0; color:#dbe6ef; }}
section {{ background:#fff; border:1px solid #d7e1ea; border-radius:10px; margin-top:16px; padding:20px; }}
.info {{ max-width:820px; }} .info th {{ width:36%; text-align:left; }}
.metrics {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(130px,1fr)); gap:10px; margin-bottom:16px; }}
.metric {{ border:1px solid #dce4ec; padding:13px 15px; border-radius:8px; background:#f8fafc; }}
.metric span {{ display:block; color:#566e84; font-size:12px; }} .metric strong {{ font-size:27px; }}
table {{ width:100%; border-collapse:collapse; }} th,td {{ border-bottom:1px solid #dce4ec; padding:10px 12px; vertical-align:top; text-align:left; }}
th {{ background:#edf3f8; font-size:13px; }} .counts td:not(:first-child),.counts th:not(:first-child),.number {{ text-align:right; font-variant-numeric:tabular-nums; }}
tbody tr:nth-child(even) {{ background:#fafcfd; }} .total {{ font-weight:700; background:#edf3f8 !important; }}
.badge {{ display:inline-block; white-space:nowrap; border-radius:5px; padding:3px 8px; font-weight:700; }}
.pass {{ background:#dcf4e7;color:#116241; }} .fail {{ background:#fbe2e5;color:#a11c30; }}
.warn {{ background:#fff0cf;color:#735000; }}
.note {{ color:#536a7e; font-size:13px; }} a {{ color:#155b91; }}
.testid {{ white-space:nowrap; font-weight:650; }} .detailed td:nth-child(3) {{ width:9%; }} .detailed td:nth-child(4) {{ width:19%; }} .detailed td:nth-child(5) {{ width:30%; }}
.rq {{ display:block; white-space:nowrap; }}
details {{ margin-top:6px; }} summary {{ cursor:pointer; color:#155b91; font-size:12px; }} code,pre {{ overflow-wrap:anywhere; white-space:pre-wrap; }}
pre {{ background:#f4f6f8; padding:8px; margin:8px 0; font-size:12px; }} .selector code {{ color:#536a7e; font-size:11px; }}
.issues {{ padding:12px; border:1px solid #ecc9cc; background:#fff5f5; margin-top:14px; border-radius:6px; }}
.table-wrap {{ overflow-x:auto; }} .detailed {{ min-width:1150px; }}
@media print {{ body {{ background:white; }} main {{ margin:0; padding:0; }} section {{ break-inside:auto; }} tr {{ break-inside:avoid; }} }}
</style></head><body><main>
<header><h1>{escape(report_title)}</h1><p>Intelligent Inventory Dashboard · Architecture design baseline V5.5</p></header>
<section><h2>1. Execution Information</h2>
<table class="info"><tbody>
<tr><th>Execution Date</th><td>{escape(started_at.isoformat(sep=" ", timespec="seconds"))}</td></tr>
<tr><th>Test Suite</th><td>{escape(suite_name)}</td></tr>
<tr><th>Execution Duration</th><td>{elapsed:.2f} seconds</td></tr>
<tr><th>Pytest Exit Code</th><td>{exit_code}</td></tr>
<tr><th>Overall Result</th><td>{result_badge(overall)}</td></tr>
<tr><th>Source Results</th><td>{xml_link}</td></tr>
</tbody></table>{issues_html}</section>
<section><h2>2. Execution Summary</h2><div class="metrics">{cards}</div>
<p><strong>Pass rate:</strong> {pass_rate:.1f}% of selected tests.</p>
<p class="note">{escape(additional_text)}</p>
<div class="table-wrap"><table class="counts"><thead><tr>
<th>Test Level</th><th>Total</th><th>Passed</th><th>Failed</th><th>Skipped</th><th>Errors</th><th>Not run</th>
</tr></thead><tbody>{"".join(level_rows)}</tbody></table></div>
<p class="note">PASS requires every selected test to pass, successful pytest execution and complete matching XML results. Missing or skipped tests cannot yield an overall PASS.</p></section>
<section><h2>3. Detailed Test Results</h2>
<div class="table-wrap"><table class="detailed"><thead><tr><th>Test ID</th><th>Level</th><th>Requirement ID</th><th>Test Objective</th><th>Test Steps</th><th>Acceptance Criteria</th><th>Result</th><th>Duration (s)</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table></div>
<p class="note">Objectives and acceptance criteria describe the existing automated assertions. Results and per-test durations come from the latest JUnit XML; Requirement IDs are read directly from the test case metadata. N/A indicates a reviewed test with no applicable RQ link; technical or structural tests need not map to a requirement. Mapping does not establish full requirement verification.</p></section>
</main></body></html>"""
    summary_path.write_text(html, encoding="utf-8")
    print(f"{suite_name} summary ({overall}): {summary_path}")
    return overall


def execute_suite(
    project_root: Path,
    cases: list[TestCaseSpec],
    report_level: str,
    prefix: str,
    suite_name: str,
    report_title: str,
    *,
    selectors: list[str] | None = None,
    pytest_command: list[str] | None = None,
    environment: dict[str, str] | None = None,
) -> int:
    """Execute a reviewed manifest or a complete level and publish current results."""
    node_ids = [case.node_id for case in cases]
    if (not cases or len(set(node_ids)) != len(node_ids)
            or len({case.test_id for case in cases}) != len(cases)):
        print("Invalid test manifest: test IDs and selectors must be unique.", file=sys.stderr)
        return 1
    environment = os.environ.copy() if environment is None else environment.copy()
    environment["DASHBOARD_LOG_DIR"] = str(project_root / "tests" / "test_report" / "logs")
    report_dir = project_root / "tests" / "test_report" / report_level
    report_dir.mkdir(parents=True, exist_ok=True)
    report_path = report_dir / f"{prefix}_results.xml"
    summary_path = report_dir / f"{prefix}_Summary_report.html"
    report_path.unlink(missing_ok=True)
    summary_path.unlink(missing_ok=True)

    started_at = datetime.now().astimezone()
    started = perf_counter()
    issues = []
    try:
        exit_code = subprocess.run(
            [*(pytest_command or [sys.executable, "-m", "pytest"]), "-q", f"--junitxml={report_path}", *(selectors if selectors is not None else node_ids)],
            cwd=project_root,
            env=environment,
            check=False,
        ).returncode
    except OSError as exc:
        exit_code = 1
        issues.append(f"Could not start pytest: {exc}")
    except KeyboardInterrupt:
        exit_code = 130
        issues.append(f"{suite_name} execution interrupted.")
    elapsed = perf_counter() - started

    try:
        results, additional, unmatched = read_results(report_path, cases)
        issues.extend(unmatched)
    except (OSError, ValueError, ElementTree.ParseError) as exc:
        issues.append(f"Cannot read valid current JUnit XML: {exc}")
        results = [TestResult("NOT RUN", details=("No reliable current XML result.",))
                   for _ in cases]
        additional = None
    try:
        overall = write_summary(summary_path, report_path, results, additional, issues,
                                exit_code, started_at, elapsed, cases, suite_name, report_title)
    except OSError as exc:
        summary_path.unlink(missing_ok=True)
        print(f"Unable to generate {suite_name} summary: {exc}", file=sys.stderr)
        return exit_code or 1
    return exit_code or (0 if overall == "PASS" else 1)

