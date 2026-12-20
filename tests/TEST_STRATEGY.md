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

Define scenarios against approved requirements early, automate stable business-critical behavior, run the selected core regression after changes and expand implementation-dependent tests as the solution stabilizes. Separate test intent from implementation details to limit unnecessary maintenance during GenAI-assisted development.

| Phase | Verification focus |
| --- | --- |
| During development | Execute stable requirement-based regression tests after each application code change; investigate failures against approved requirements. |
| Feature freeze | Complete and review UT, including structural coverage and negative/boundary cases. |
| Subsequent verification | Complete CT, then extend CIT and UI tests; verify component contracts, data flows and presentation behavior. |
| Before release | Complete browser-based System Test, requirement traceability, review findings and final Windows execution. |

## 2. Test Levels and Scope

| Level | Scope | Approach / acceptance focus |
| --- | --- | --- |
| Core Regression | Explicit 71-case risk-based subset across UT, CT, CIT and UI. | Run after application changes and before commit; all selected cases must pass. Regression is an execution purpose, not a test level. |
| Unit Test (UT) | Individual functions/classes, including business rules, presentation decisions and observability helpers. | Isolate dependencies with mocks; verify normal, boundary, invalid/empty inputs, failure paths and expected outputs or side effects. |
| Component Test (CT) | Individual architecture components with relevant implementation resources and controlled external collaborators. | Verify business component contracts, temporary JSON/image fixtures, persistence, failure recovery and logging format/rotation/retention. |
| Component Integration Test (CIT) | Interactions between actual components. | Verify DF-01, DF-02.1 and DF-02.2, data preservation, persistence and correlation across components. Mock only dependencies outside the intended integration scope. |
| UI Test | Widget state, dashboard rendering and interaction behavior. | Use Streamlit AppTest for filters, action eligibility/edit/save/cancel, KPIs, images, logging and structural UI checks. Browser checks complement AppTest for actual layout, responsiveness and scrolling. |
| System Test (ST) | Complete dealership-manager workflows in a running browser application. | Verify inventory visibility, filtering, aging, propose/edit/save/cancel, persistence after reload, error handling and runtime observability. Record actual results on Windows; formal scenarios are pending. |

The UT/CT distinction is based on the degree of isolation. Regression is an execution purpose, not a test level.

**UT completion criteria:** Define test purpose, input, expected result and relevant requirement ID before generating tests. Exercise the approved 90-day aging boundary (89/90/91 days), filtering, empty inventory, explicit blank actions, invalid/missing input and dependency failures. Aging eligibility is enforced by the Presentation Layer under V5.5; Action Management tests must not imply an independent server-side aging validation requirement.

**CT completion criteria:** Verify public component behavior, data contracts, negative cases and recovery without relying on other real architecture components (CIT covers those interactions). Check operation outcomes, record counts and trace context where applicable. Verify repositories against temporary files and existing mock inventory/image references. CT is behavioral verification rather than a separate C0/C1/MC/DC coverage gate.

| Component | Cases | Principal verification |
| --- | ---: | --- |
| Inventory Management | 4 | VIN-based enrichment, filters, overall KPIs, empty result and dependency failure/recovery. |
| Aging Stock Identification | 3 | Batch results, 89/90/91-day boundary, on-demand recalculation and invalid date behavior. |
| Action Management | 5 | Retrieval, creation, update, explicit blank action, input rejection, UTC timestamp and dependency failures. |
| Inventory Repository | 7 | Read-only JSON, dataset and image references, missing/malformed/empty storage. |
| Action Repository | 8 | VIN filtering, create/update, blank and Unicode persistence, malformed storage and replacement failures. |
| Observability | 10 | Log formatting, rotation, retention, idempotent setup, escaped details and write failures. |
| **Total** | **37** | |

Dashboard UI component behavior is verified at the dedicated UI test level; real inter-component interactions belong to CIT. These CTs verify the approved mock implementation, not new production security/concurrency requirements.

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
├── requirements-test.txt
├── run_tests.bat              # Unified Windows menu
└── TEST_STRATEGY.md
```

| Test level | Collected cases | Core regression selection | Status |
| --- | ---: | ---: | --- |
| UT | 171 | 17 | Review DONE |
| CT | 37 | 17 | Review DONE |
| CIT | 18 | 15 | Review DONE |
| UI | 22 | 22 | Review DONE |
| ST | 3 | 0 | Review DONE |
| **Total** | **251** | **71** | |

Subtests are additional scenarios within test methods, not independent selected cases. The approved 71-case regression selection is unchanged; it represents a risk-based subset of the 251 collected cases. The executable manifest is the source of truth for individual regression cases, not a duplicated list in this document.

## 4. Unit Test Structural Coverage

| Metric | Scope and target / method | Recorded result |
| --- | --- | --- |
| C0 (statement/line) | Exercise every executable application source statement/line. | 687/687 (100%) |
| C1 (branch) | Exercise every measurable application source-line branch opportunity. | 174/174 (100%) |
| MC/DC | Evaluate independent effects of conditions using manually reviewed decision pairs; use masking for short-circuit guards and identify infeasible conditions. | Prior analysis recorded 22 compound decisions, including one locally infeasible condition; no tool-measured percentage claimed. |

Coverage.py measures C0/C1 across the eight executable application Python modules (`app.py`, `observability.py`, business logic, repositories and the dashboard); tests, generated reports and environment packages are excluded. It does not measure MC/DC. The C0/C1 targets are review criteria, not hard-coded release gates. MC/DC requires separate test-pair evidence and human review; the current recorded analysis is not a certified measurement.

## 5. Test Execution and Reporting

### Selection and execution gates

Use `tests/run_tests.bat` for interactive Windows execution. Option 1
runs UT, CT, CIT, UI and ST, excludes Core Regression, and generates
the aggregate HTML with relative links to each level's summary. Option 7
executes Core Regression separately. For automation, execute
`python -m tests.runners.run_all` or the corresponding dedicated runner
module from the project root using the project interpreter. Test IDs,
selectors, objectives and acceptance criteria are unchanged.


`runners/run_component.py` executes the entire component directory; its explicit manifest assigns CT-001–CT-037, objectives and acceptance criteria. Any newly collected test missing from the manifest makes the report incomplete and returns a failure exit code until the manifest is updated. The same report generator is shared with the regression runner.

`runners/run_regression.py` is the executable manifest: each selected case defines a stable REG ID, pytest selector, objective and acceptance criteria based on its assertions. New UT/CT/CIT/UI cases are **not automatically added**. Review business criticality, defect recurrence, change risk and execution cost before modifying the selection. Preserve equivalent coverage when replacing a test.

- Execute core regression after every application code change and before commit. Execute the complete UT suite when changing units or test coverage, and the full CT suite when changing component contracts or storage behavior.
- A UT, CT, CIT or regression PASS requires all listed cases to pass, a successful pytest exit code and valid, complete matching XML results. Failed, skipped, errored or missing tests cannot produce an overall PASS. Runners propagate execution/reporting failures through nonzero exit codes.
- Review test intent and expected outcomes independently of AI-generated implementation. Do not weaken assertions merely to obtain a passing run.

### Generated reports

| Artifact (relative to `tests/test_report/`) | Purpose |
| --- | --- |
| `All_Test_Summary_report.html` | Aggregate executed, passed and failed counts, per-level status and relative summary links; excludes Core Regression. |
| `ui/UI_Summary_report.html`, `ui/UI_results.xml` | UI execution results. |
| `system/ST_Summary_report.html`, `system/ST_results.xml` | System workflow execution results. |
| `unit/UT_Summary_report.html` | Shared execution summary with collected UT selectors, source-derived steps and assertions; links to native coverage index after success. |
| `unit/index.html` | Native Coverage.py C0/C1 report. |
| `unit/UT_results.xml` | Native pytest JUnit XML. |
| `component_integration/CIT_Summary_report.html` | CIT-001–018 execution summary, steps and acceptance criteria. |
| `component_integration/CIT_results.xml` | Native pytest JUnit XML. |
| `unit/coverage.json` | Machine-readable C0/C1 counts and coverage data. |
| `component/CT_Summary_report.html` | Same readable execution format as regression, with independent CT IDs and component contract acceptance criteria. |
| `component/CT_results.xml` | Native pytest JUnit XML for the complete CT suite. |
| `regression/Regression_Summary_report.html` | Execution information, counts by test level, pass rate, test IDs, objectives, executable test steps, acceptance criteria, results, duration and expandable failure details. |
| `regression/Regression_results.xml` | Native pytest JUnit XML used to derive the HTML execution results by matching selected node IDs. |
| `logs/` | Test-only structured observability logs. |

UT executes only `test_suite/unit/` and prints C0/C1 for each module and the total; a shared execution summary and separate native coverage index are generated in the same directory. Before UT test execution, the runner removes previous summary/JSON outputs; failed tests do not publish passing coverage.

CT and regression metadata are defined in their manifests; execution status and duration come from actual XML and process outcome. Additional pytest subtest outcomes are shown separately. Reports reflect the latest run; preserve historical copies outside the generated output tree if needed. Dedicated CIT, UI and System Test runners are available.

### Latest recorded verification

| Verification | Recorded result (2026-12-20, Linux) |
| --- | --- |
| Dedicated UT | 171 passed; 13 additional subtests passed; C0/C1 results in Section 4 |
| Dedicated CT | 37 passed; 43 additional subtests passed; all 37 CT cases matched XML |
| Core regression | 71 passed; 62 additional subtests passed |
| Combined automated discovery | 245 passed; 65 additional subtests passed |
| HTML regression reporting | All 71 manifest cases matched XML; failure, skip, subtest failure, setup error, missing XML, duplicate testcase and unmatched collection results checked using isolated scenarios |
| Environment | Python 3.12.16; Streamlit 1.68.0; pytest 9.2.0; Coverage.py 7.18.0 |

The 251 collected cases and 71 regression cases overlap; do not add their totals. These results establish only the verified scenarios on the local Linux baseline. Final Windows execution, formal ST, test-oracle review and requirement coverage remain outstanding.

## 6. Test Isolation

| Area | Control |
| --- | --- |
| Runtime logs | Application continues writing to `logs/`, with the existing retention and rotation policy. |
| Test logs | Dedicated runners set `DASHBOARD_LOG_DIR` to `tests/test_report/logs/` in the subprocess. Direct pytest execution must explicitly set a separate directory; see the README instructions. A shared `conftest.py` is deferred. |
| Test data | Use deterministic synthetic records, fixed dates, mocks and temporary stores. Do not overwrite demonstration inventory or saved actions. |
| Shared test utility | `_observability_helpers.py` captures structured log entries and restores logging state for reuse across levels. |
| Git exclusions | Exclude runtime logs and the entire generated `tests/test_report/` tree from Git. |

Previous regression verification confirmed that seeded runtime logs (including expired files), application data and assets remained unchanged. Checks for 40 unique stock units, 25 distinct make/model combinations and images, 15 repeated models and 2–4 units per make apply to the approved mock dataset, not a general inventory requirement.