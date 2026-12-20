# Intelligent Inventory Dashboard — Frontend Implementation  
Architecture design baseline: V5.5

## Overview

A Streamlit dashboard designed to help dealership managers monitor vehicle inventory, identify aging stock and manage proposed actions (UI Revision 15). The backend is mocked using local JSON data; vehicle inventory is read from local storage, and proposed actions are persisted locally by VIN.

Sample inventory:

- Contains 40 stock units with unique VINs, 25 distinct make/model combinations, and 25 unique illustrative model images across 12 makes.
- Each make has 2–4 units, and 15 models have a second stock unit with its own VIN, price and arrival date.
- The dataset is static and reproducible rather than randomized on each refresh. Stock age is calculated on demand.

## Key Features

- Vehicle inventory visualization with representative, AI-generated model images.
- Inventory filtering by make, model and stock age.
- Automatic identification of aging stock exceeding 90 days.
- Overview of total inventory, aging stock, non-aging stock and aging rate.
- Proposed action creation, editing and local persistence for aging vehicles only.
- Action selection, saving and cancellation; an explicit blank action represents no proposed action.
- Lightweight logging, metrics and correlation-based tracing.
- Automated regression testing.

## Setup & Execution

### Prerequisites

| Software / Technology | Version | Purpose |
| --- | --- | --- |
| Operating system | Windows 10 / 11, macOS, or Linux | Operating environment |
| Python | 3.12.x (recommended; automated tests verified with 3.12.16) | Application runtime |
| pip | Bundled with Python | Dependency management |
| Streamlit | >= 1.68.0, < 2.0 | Web application framework |
| pytest | >= 9.0.0, < 10.0 | Automated test execution |
| Web browser | Modern browser | Dashboard access |

Visual Studio Code and Git are optional development tools and are not required to execute the application. No external database, backend server, Node.js, or additional monitoring infrastructure is required. Dependencies are installed from `requirements.txt`. Coverage.py is an additional test dependency installed from `tests/requirements-test.txt`.

Python 3.12 is the recommended runtime. Local automated verification was performed on Linux; platform-specific launchers and other environments should be verified locally.

### Environment Setup — Windows (Command Prompt)

Open Command Prompt (CMD) in the project root, where `app.py` and `requirements.txt` are located. Create the virtual environment once if it does not already exist:

```cmd
python --version
python -m venv .venv
```

Install the required dependencies into the project environment:

```cmd
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

This command uses the project's Python interpreter directly, so manual activation is not required.

### Environment Setup — macOS / Linux (Terminal)

Open a terminal in the project root. Create the virtual environment once if it does not already exist:

```bash
python3 --version
python3 -m venv .venv
```

Install the required dependencies:

```bash
.venv/bin/python -m pip install -r requirements.txt
```

On Linux distributions that do not include virtual environment support, install the appropriate Python venv package for the distribution before creating `.venv`.

On both platforms, use the same project environment for installation, application execution and testing. If Python has been moved or upgraded and the virtual environment no longer works, recreate the environment and reinstall its dependencies.

### Application Execution — Windows

From the project root:

```cmd
run_app.bat
```

The launcher checks whether the `VIRTUAL_ENV` marker points to this project's `.venv`. If it already matches, activation is skipped; otherwise, the launcher calls the project's activation script and checks the marker again. It then runs the project's Python interpreter with `--version` to confirm that it can start and uses that same explicit interpreter to execute the application. A missing or incomplete environment, failed activation or failed interpreter check produces an explicit error and a nonzero exit code; the application is not started. When launched from an existing Command Prompt, successful activation remains active in that session after execution, so subsequent commands can reuse it. The launchers use standard CMD commands only and do not create the environment or install dependencies automatically.

For troubleshooting or automation, the equivalent direct command is:

```cmd
.venv\Scripts\python.exe -m streamlit run app.py
```

### Application Execution — macOS / Linux

From the project root:

```bash
.venv/bin/python -m streamlit run app.py
```

The Python interpreter can be invoked directly without activating the virtual environment. Alternatively, activate it using `source .venv/bin/activate` before running the usual `python -m streamlit run app.py` command.

### Dashboard access

Open the dashboard in a browser:

```text
http://localhost:8501
```

To stop the application, press Ctrl + C in the terminal.

## Observability

The implementation follows the System Design's lightweight observability
strategy. Python's standard library provides application logging, operation
metrics and correlation-based tracing without introducing new infrastructure,
external services or architectural layers.

### Log format and inspection

Runtime logs are written to the terminal and to the automatically created `logs/`
directory when the dashboard first loads. Each event is a readable block,
separated by one blank line. For example:

```text
[2026-12-19 12:41:50.162Z] [INFO] [DF-01] [Dashboard UI]
Operation=inventory.request
Event=operation.started
Message=Request inventory started
Outcome=STARTED
CID=69c68517ed5c4583ab61ec9de9d4cf06
Depth=0
```

The header contains the UTC timestamp (milliseconds), log level, data-flow
identifier and component name. `Operation` identifies the task; `Event`
identifies its lifecycle stage. `CID` is a correlation ID shared by related
events, while `Depth` identifies the nesting level (0 = root, 1 or greater =
nested component). Non-applicable fields are omitted or displayed as `-`.
The same CID remains in every related block, even if events are interleaved.
Search for a CID in a text editor (e.g. VS Code) to reconstruct a flow.

### Log levels and outcomes

The log level describes the severity of an event; the outcome describes its
processing status. These fields have different purposes.

| Log level | Description |
| --- | --- |
| INFO | Normal execution: operation starts, successful completion and routine housekeeping. |
| WARNING | Non-fatal issues, e.g. an invalid image reference or a superseded UI interaction. |
| ERROR | Failed operation, failed validation/persistence or another application error. |

| Outcome | Description |
| --- | --- |
| STARTED | A user interaction or system operation has started. |
| SUCCESS | The interaction or operation completed successfully. |
| FAILURE | The operation failed, including handled validation or persistence errors. |
| WARNING | A non-fatal issue occurred; processing may continue. |
| SKIPPED | A queued UI interaction was superseded and was not processed. |
| - | No operation outcome applies, e.g. informational initialization or retention events. |

### Logged flows and UI interactions

| Flow | Root operation | Main processing |
| --- | --- | --- |
| DF-01 | inventory.request | Retrieve vehicle records, identify aging stock and process filters. |
| DF-02.1 | actions.request | Retrieve existing proposed actions. |
| DF-02.2 | action.save_request | Validate input and persist the proposed action. |
| UI | ui.action.edit / propose / select / cancel | Track editor interactions without persisting changes until Save. |
| SYSTEM | observability.initialized / retention.cleanup | Initialize logging and perform housekeeping. |

Opening the dashboard, changing a filter, clearing filters, proposing or
editing an action, selecting an action, saving and cancelling are logged as
`user.started` and `user.completed` events. Internal operations use
`operation.started` and `operation.completed`. An ordinary rerender is
not recorded as a user click. DF-01 and DF-02.2 propagate the associated UI
correlation ID; independent DF-02.1 retrieval has its own ID.
This is functional interaction logging, not a raw mouse/scroll capture or
an authenticated user audit trail.

### User activity details

The UI callbacks capture what the dealer actually selected, not just which
component executed. Applicable details are displayed as separate fields
after `Message` and before `Outcome`; technical operation blocks retain
their original format.

| UI interaction | Logged details |
| --- | --- |
| Open dashboard | Make, Model, StockAge and resulting RecordCount. |
| Change filter | Filter (name of changed control), SelectedValue, Make, Model, StockAge and resulting RecordCount. |
| Clear Filters | PreviousMake, PreviousModel, PreviousStockAge, reset Make/Model/StockAge and resulting RecordCount. |
| Edit / Propose | Vehicle, VIN (masked suffix) and CurrentAction (saved value). |
| Select action | Vehicle, masked VIN, PreviousAction and NewAction (draft values, not persisted). |
| Save | Vehicle, masked VIN, PreviousAction (saved value) and NewAction (attempted value at start/failure, confirmed persisted value on success). |
| Cancel | Vehicle, masked VIN, CurrentAction (unchanged saved value) and DraftAction (discarded selection). |

### Metrics and tracing

| Pillar | Implementation |
| --- | --- |
| Logging | Timestamped event blocks with severity, component, flow, operation, message and outcome. |
| Metrics | `Duration` in milliseconds and `RecordCount` when applicable; operation success/failure counts can be derived from logged outcomes. |
| Tracing | UUID correlation IDs and nesting depths propagated across application components using Python ContextVar. |

`Duration` is written on completion; `RecordCount` is the number of
records returned, processed or affected by that specific operation where
applicable (including zero). It is not a cumulative counter. To calculate
success/failure totals, count `Outcome=SUCCESS` or `Outcome=FAILURE` on
`Event=operation.completed`, `Depth=0` and the relevant root operation.
Do not count nested calls, UI completion events or the separately measured
inventory summary again. Separate SuccessCount/FailureCount fields are
unnecessary. Tracing is local rather than distributed.

### Log rotation and retention

| Property | Configuration |
| --- | --- |
| Location | `logs/` (excluded from Git) |
| File name | `dashboard-YYYY-MM-DD-NNN.log` |
| Time basis | UTC (timestamps and daily rotation) |
| Maximum file size | 1 MiB = 1,048,576 bytes per file |
| Rotation | Start a new numbered file before an event would exceed the size limit; start at sequence 001 on each new UTC date. |
| Retention | Delete eligible files when their last modification time is strictly more than seven days old. |
| Cleanup schedule | At application startup and hourly while running, including idle periods. |

## Run Tests

Execute the dedicated runners from the project root. Both runners isolate test logs in `tests/test_report/logs/` (excluded from Git), independently of the application runtime logs in `logs/`.

### Test Dependencies

Install the additional test dependencies once into the existing project environment.

**Windows (CMD)**

```cmd
.venv\Scripts\python.exe -m pip install -r tests/requirements-test.txt
```

**macOS / Linux (Terminal)**

```bash
.venv/bin/python -m pip install -r tests/requirements-test.txt
```

`tests/requirements-test.txt` includes the existing application requirements and Coverage.py (>=7.18.0, <8.0). No new application runtime dependency is required.

### Test Execution

| Test suite | Windows (CMD) | macOS / Linux |
| --- | --- | --- |
| Unit Test + C0/C1 coverage | `tests\run_unit.bat` | `.venv/bin/python tests/run_unit.py` |
| Core Regression | `tests\run_regression.bat` | `.venv/bin/python tests/run_regression.py` |

The Windows batch files use the same check, activate and verify behavior as the application launcher. If the project's virtual environment cannot be verified, the test runner is not started and an explicit error is returned. The working directory is resolved relative to the launcher, so paths remain correct even if launched from another directory. Test results and exit codes are preserved. Run the launchers from an open Command Prompt to retain the terminal output and reuse the activated environment.

The Python runners also remain available on Windows without activation:

```cmd
.venv\Scripts\python.exe tests/run_unit.py
.venv\Scripts\python.exe tests/run_regression.py
```

If the project environment is already active, the original commands `python tests/run_unit.py` and `python tests/run_regression.py` work on all platforms.

### Unit Test Coverage and Reporting

The Unit Test runner executes only `tests/test_suite/unit/`, measures the application Python source with branch measurement enabled, and prints separate C0 (executable statement/line) and C1 (branch) percentages for each module and the total.

| Generated artifact | Purpose |
| --- | --- |
| `tests/test_report/unit/UT_Summary_report.html` | Interactive HTML report, including uncovered lines and branches. |
| `tests/test_report/unit/coverage.json` | Machine-readable statement and branch coverage counts. |

Open `UT_Summary_report.html` in a browser after a successful UT execution. The runner renames the original Coverage.py summary (`index.html`) and updates report navigation links; it does not generate a duplicate summary. All generated reports and test logs under `tests/test_report/` are excluded from Git. MC/DC decision-pair evidence requires a separate manual analysis; Coverage.py does not measure MC/DC. Refer to the test strategy for the testing approach and coverage criteria.

Latest local verification: **171 Unit Test cases passed (13 subtests)**, with C0 = 687/687 (100%) and C1 = 174/174 (100%) across the eight executable application modules. The result was obtained on Linux using Python 3.12.16, Streamlit 1.68.0, pytest 9.2.0 and Coverage.py 7.18.0. Structural coverage alone is not proof that the code is defect-free, and is not formal MC/DC or requirement coverage.

### Core Regression

The regression runner generates the following latest-run reports:

| Generated artifact | Purpose |
| --- | --- |
| `tests/test_report/regression/Regression_Summary_report.html` | Human-readable execution information, summary by test level, objectives, acceptance criteria, per-test results/durations and failure details. |
| `tests/test_report/regression/Regression_results.xml` | Native pytest JUnit XML (raw execution results). |

Open the HTML report after executing the regression runner. The reviewed manifest in `tests/run_regression.py` stores stable test IDs, pytest selectors, objectives and acceptance criteria. Status and duration are derived from the current XML and execution outcome, not hard-coded. Additional subtests are reported separately from the selected case count. An overall PASS requires every selected test to pass, a successful pytest exit code and complete matching XML results. Failed, skipped, errored or missing results cannot produce a passing summary.

The executable manifest explicitly selects 71 approved tests across Unit, Component, Component Integration and UI levels. The latest recorded baseline was **71 passed (62 subtests)**. Newly added UT cases are executed through the unit runner; add selected cases and their reviewed metadata to the regression manifest only after review. Run both runners before release.

Test cases are organized by level under `tests/test_suite/`; report directories for additional levels will be created when their dedicated runners are implemented. Test strategy, test levels and coverage criteria are documented in `tests/TEST_STRATEGY.md`.

## GenAI Collaboration

The collaboration approach and GenAI utilization techniques are described in **System Design Document V1.2, Section 6 — GenAI Collaboration in Design Phase**.

During implementation, the same principles were applied through a controlled, iterative development process. The following highlights capture practical challenges, human decisions and lessons learned when developing software with GenAI.

### Development Highlights & Lessons Learned

| Area | Practical Challenge | Approach & Outcome |
| --- | --- | --- |
| General | AI-generated outputs may vary in consistency, structure, depth of analysis and adherence to project constraints across interactions. | Used role-based instructions, a structured problem-solving workflow and recurring output formats to guide GenAI. The workflow includes requirement analysis, clarification of ambiguities, evaluation of alternatives, assessment of change impacts, and human review before finalizing solutions. Expected outputs cover advantages, disadvantages, risks and trade-offs. This helps improve output consistency, predictability and engineering decision quality. |
| Managing AI-Generated Code Variation | AI-generated changes could introduce extensive modifications and unintended regressions. | Adopted incremental development, established a Core Regression suite and required changes to be verified before approval. |
| UI/UX Development | Generated layouts did not consistently meet visual expectations. | Introduced a design-preview and approval process before implementation to avoid unnecessary code changes and rework. |
| Verification Beyond Automated Tests | A UI layout change resulted in vehicle cards not being displayed correctly. | Combined automated regression testing with browser-based verification and human visual review. |
| Operational Observability | Initial technical logs did not sufficiently describe actual dealer interactions. | Reviewed runtime logs from the user's perspective and refined the implementation to capture filter criteria, action changes and persistence outcomes. |
| Change Governance | Frequent AI-assisted modifications increased the risk of losing control over the implementation baseline. | Used incremental GitHub commits following verification and human approval plus versioning for UI, System Architecture and System Design Document|

### Development Workflow

1. Requirement & Change Impact Analysis
2. Human–AI Solution Review
3. AI-Assisted Code Implementation
4. Execute Core Regression Tests
5. Analyze & Fix Test Failures
6. Human Review & Approval
7. GitHub Commit

The key lesson was that effective GenAI-assisted development requires more than generating functional code. It requires clear engineering constraints, critical evaluation, incremental verification and human ownership of final decisions.
