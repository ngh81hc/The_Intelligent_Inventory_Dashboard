# Test Strategy — Intelligent Inventory Dashboard

| Document Information | Value |
| --- | --- |
| Architecture design baseline | V5.5 |
| System Design baseline | V1.2 |
| UI baseline | Revision 15 |
| Review date | 2026-12-20 |
| State | All dedicated automated levels and Core Regression executed |

For environment setup and execution commands, refer to [README — Run Tests](../README.md#run-tests).

## 1. Test Strategy

**Risk-based Continuous Testing with Progressive Test Automation.**

Define scenarios against approved requirements early, automate stable business-critical behavior, run the selected core regression after changes and expand implementation-dependent tests as the solution stabilizes.

| Phase | Verification focus |
| --- | --- |
| During development | Execute stable requirement-based regression tests after each application code change; investigate failures against approved requirements. |
| Feature freeze | Complete and review UT, including structural coverage and negative/boundary cases. |
| Subsequent verification | Complete CT, then extend CIT and UI tests; verify component contracts, data flows and presentation behavior. |
| Before release | Complete browser-based System Test, requirement traceability, review findings and final Windows execution. |

## 2. Test Levels and Regression Scope.

| Level | Scope | Approach / acceptance focus |
| --- | --- | --- |
| Core Regression | Explicit 71-case risk-based subset across UT, CT, CIT and UI. | Run after application changes and before commit; all selected cases must pass. Regression is an execution purpose, not a test level. |
| Unit Test (UT) | Individual functions/classes, including business rules, presentation decisions and observability helpers. | Isolate dependencies with mocks; verify normal, boundary, invalid/empty inputs, failure paths and expected outputs or side effects. |
| Component Test (CT) | Individual architecture components with relevant implementation resources and controlled external collaborators. | Verify business component contracts, temporary JSON/image fixtures, persistence, failure recovery and logging format/rotation/retention. |
| Component Integration Test (CIT) | Interactions between actual components. | Verify DF-01, DF-02.1 and DF-02.2, data preservation, persistence and correlation across components. Mock only dependencies outside the intended integration scope. |
| UI Test | Widget state, dashboard rendering and interaction behavior. | Use Streamlit AppTest for filters, action eligibility/edit/save/cancel, KPIs, images, logging and structural UI checks. Browser checks complement AppTest for actual layout, responsiveness and scrolling. |
| System Test (ST) | Complete dealership-manager workflows in a running browser application. | Verify inventory visibility, filtering, aging, propose/edit/save/cancel, persistence after reload, error handling and runtime observability. |

## 3. Test Organization and Baseline

```text
tests/
├── runners/
│   ├── __init__.py
│   ├── run_all.py
│   ├── run_unit.py
│   ├── run_component.py
│   ├── run_cit.py
│   ├── run_ui.py
│   ├── run_system.py
│   └── run_regression.py
├── utils/
│   ├── __init__.py
│   ├── _test_execution.py
│   └── _test_reporting.py
├── test_suite/
│   ├── unit/
│   ├── component/
│   ├── component_integration/
│   ├── ui/
│   ├── system/
│   └── _observability_helpers.py
├── test_report/               # Generated; excluded from Git
│   ├── All_Test_Summary_report.html
│   ├── unit/
│   ├── component/
│   ├── component_integration/
│   ├── ui/
│   ├── system/
│   ├── regression/
│   └── logs/
├── __init__.py
├── conftest.py                # Test metadata validation at pytest collection
├── requirements-test.txt
├── run_tests.bat              # Unified Windows menu
├── Requirement_Traceability_Matrix.html
└── TEST_STRATEGY.md
```

| Test level | Collected cases | Core regression selection |
| --- | ---: | ---: | --- |
| UT | 173 | 17 |
| CT | 37 | 17 |
| CIT | 22 | 15 |
| UI | 22 | 22 |
| ST | 3 | 0 |
| **Total** | **257** | **71** |

## 4. Test Execution and Reporting

### Selection and execution gates

Use `tests/run_tests.bat` on Windows to select and execute individual test levels, all test levels or the Core Regression suite through the interactive menu. For macOS/Linux and non-interactive execution, refer to the direct commands in the README.

Execute `python -m tests.runners.run_all` for comprehensive automated verification before release, covering UT, CT, CIT, UI and ST. This command assumes that the project virtual environment is active.

Execute Core Regression after application code changes and before each application code commit. Core Regression is executed separately and is not included in the All Tests execution.

All applicable tests must pass before release approval. Investigate and resolve test failures, review the generated reports and complete browser-based verification before final approval.

### Test case metadata

Each test case has one stable ID, requirement IDs, objective and English acceptance criterion
declared beside its implementation using `pytest.mark.test_case`. For example:

```python
@pytest.mark.test_case(
    id="UT-NNN",
    requirements=("RQ-1-2", "RQ-2-3"),
    objective="Describe the intention",
    acceptance_criteria="Describe the expected result.",
)
def test_example():
    ...
```

### Generated reports

| Artifact (relative to `tests/test_report/`) | Purpose |
| --- | --- |
| `All_Test_Summary_report.html` | Aggregate executed, passed and failed counts, per-level status and relative summary links; excludes Core Regression. |
| `ui/UI_Summary_report.html`, `ui/UI_results.xml` | UI execution results. |
| `system/ST_Summary_report.html`, `system/ST_results.xml` | System workflow execution results. |
| `unit/UT_Summary_report.html` | Shared execution summary with collected UT selectors, source-derived steps and assertions; links to native coverage index and coverage JSON in Execution Information after success. |
| `unit/index.html` | Native Coverage.py C0/C1 report. |
| `unit/UT_results.xml` | Native pytest JUnit XML. |
| `component_integration/CIT_Summary_report.html` | CIT-001–022 execution summary, steps and acceptance criteria. |
| `component_integration/CIT_results.xml` | Native pytest JUnit XML. |
| `unit/coverage.json` | Machine-readable C0/C1 counts and coverage data. |
| `component/CT_Summary_report.html` | Same readable execution format as regression, with CT IDs and component contract acceptance criteria. |
| `component/CT_results.xml` | Native pytest JUnit XML for the complete CT suite. |
| `regression/Regression_Summary_report.html` | Execution information, counts by test level, pass rate, test IDs, objectives, executable test steps, acceptance criteria, results, duration and expandable failure details. |
| `regression/Regression_results.xml` | Native pytest JUnit XML used to derive the HTML execution results by matching selected node IDs. |
| `logs/` | Test-only structured observability logs. |