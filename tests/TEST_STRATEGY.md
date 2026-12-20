# Test Strategy — Intelligent Inventory Dashboard

| Document Information | Value |
| --- | --- |
| Architecture baseline | V5.5 |
| System Design baseline | V1.2 |
| UI baseline | Revision 15 |
| Review date | 2026-12-20 |
| State | Unit Test expansion implemented; structural results recorded; Windows and human review pending |

## 1. Strategy

**Risk-based Continuous Testing with Progressive Test Automation.**

Define and review test scenarios against approved requirements. Automate stable business-critical scenarios early, execute a selected regression suite continuously, and expand the test coverage at each test level as implementation stabilizes. Separate test intent from implementation details to reduce unnecessary maintenance during GenAI-assisted development.

| Phase | Focus |
| --- | --- |
| During development | Maintain stable, requirement-based core regression tests. |
| Feature freeze (current phase) | Maintain the reorganized test levels and dedicated regression runner. Review the expanded Unit Test suite and its structural coverage first. |
| Subsequent verification | Review component, component integration and UI test coverage. Map requirements to test cases and close identified gaps. |
| Before release | Complete browser-based system tests, review requirement traceability, and execute final regression on Windows. |

## 2. Test levels and directory structure

```text
tests/
├── test_suite/
│   ├── unit/
│   ├── component/
│   ├── component_integration/
│   ├── ui/
│   ├── system/
│   └── _observability_helpers.py
├── test_report/            # Generated; excluded from Git
│   ├── unit/               # UT_Summary_report.html, coverage.json and module reports
│   ├── regression/         # Regression_Summary_report.html and Regression_results.xml
│   └── logs/               # Test-only logs
├── requirements-test.txt   # Test dependencies
├── run_unit.py
├── run_unit.bat
├── run_regression.py
├── run_regression.bat
└── TEST_STRATEGY.md
```

Test cases are version-controlled under `test_suite/`.
The original Coverage.py `index.html` is renamed to `UT_Summary_report.html`
after a successful UT run, with links updated to preserve navigation.
No additional summary HTML or coverage subdirectory is generated. Regression uses pytest's native JUnit XML output and generates a human-readable HTML summary from the reviewed manifest and current XML. Report directories for other levels are added
when their dedicated runners are implemented.

| Test level | Scope | Test approach |
| --- | --- | --- |
| Unit Test (UT) | Individual functions or classes across the application layers, including pure business rules and observability helpers. | Isolate the unit under test; simulate external dependencies where appropriate. Verify normal, boundary, empty and invalid inputs, failure handling, and expected outputs or side effects. |
| Component Test | Individual architectural components with their own relevant implementation resources. | Exercise repositories with temporary JSON and image fixtures, and logging components with temporary log files. Verify component contracts and persistence behavior. |
| Component Integration Test | Interaction between two or more actual application components. | Exercise DF-01, DF-02.1 and DF-02.2 across relevant business logic and repositories; simulate only dependencies outside the intended integration scope. |
| UI Test | Dashboard interaction, widget state and presentation behavior. | Use Streamlit AppTest for automated UI interactions and component-level rendering checks. Use real-browser checks for visual layout, responsiveness and scrolling where needed. |
| System Test | Complete application behavior in a running browser-based environment. | Execute dealership-manager scenarios end to end against the local mock backend, including inventory filters, aging identification, proposed actions, persistence after reload, and observability. Document manual cases separately; automate system cases when justified. |

The distinction between Unit Test and Component Test is an agreed project convention based on the degree of isolation. Regression is an execution purpose, not a separate test level.

## 3. Original regression baseline (preserved)

The original source baseline contained 71 automated test methods across ten files. Restructuring has preserved all 71 test methods and their test intent, without adding or removing any cases. Only the file locations, application fixture paths and shared test helper organization have changed.

| Test level | Automated regression methods |
| --- | ---: |
| Unit | 17 |
| Component | 17 |
| Component integration | 15 |
| UI | 22 |
| System | 0 |
| **Total** | **71** |

### Current test inventory

| Test level | Test file (relative to tests/test_suite/) | Methods |
| --- | --- | ---: |
| Unit | `unit/test_action_management.py` | 6 |
| Unit | `unit/test_aging_stock_identification.py` | 4 |
| Unit | `unit/test_dashboard_banner.py` | 1 |
| Unit | `unit/test_inventory_kpis.py` | 4 |
| Unit | `unit/test_observability_unit.py` | 2 |
| Component | `component/test_inventory_image_repository.py` | 2 |
| Component | `component/test_observability_component.py` | 10 |
| Component | `component/test_repositories.py` | 5 |
| Component integration | `component_integration/test_inventory_image_processing.py` | 4 |
| Component integration | `component_integration/test_inventory_management.py` | 5 |
| Component integration | `component_integration/test_observability_integration.py` | 6 |
| UI | `ui/test_dashboard_actions.py` | 7 |
| UI | `ui/test_dashboard_kpis.py` | 3 |
| UI | `ui/test_dashboard_layout.py` | 5 |
| UI | `ui/test_dashboard_observability.py` | 5 |
| UI | `ui/test_dashboard_vehicle_images.py` | 2 |
| **Total** | | **71** |

### Regression verification (earlier baseline)

| Check | Result |
| --- | --- |
| Baseline before restructuring | 71 passed, 62 subtests passed |
| Regression after restructuring | **71 passed, 62 subtests passed, 0 failed** (10.95 s) |
| Regression manifest and pytest discovery | 71 distinct selected node IDs; all 71 collected methods match |
| Test logic preservation | All 71 test method bodies reconciled; only required application fixture paths changed |
| Runtime log isolation | Test logs generated in the dedicated test-log directory; seeded runtime log files, including an expired file, were not changed or deleted |
| Mock inventory and action persistence | All data-layer source files and stored data/assets remained byte-identical, excluding generated bytecode caches |
| Environment | Local Linux review environment, Python 3.12.16, Streamlit 1.68.0, pytest 9.2.0; Windows verification remains pending |

Latest folder reorganization verification (2026-12-20, Linux): 171 UT cases passed (13 subtests); core regression: 71 passed (62 subtests). C0 = 687/687 and C1 = 174/174. The original test assertions and BAT launchers were preserved, and the new report paths and test-log isolation were verified.

Subtests exercise additional cases within test methods and are not added to the 71-method count. These results do not establish complete requirement coverage or completion of formal System Testing.

### Expanded Unit Test baseline

| Test level | Collected automated cases |
| --- | ---: |
| Unit | 171 (17 original + 154 new collected cases, including parameterizations) |
| Component | 17 |
| Component integration | 15 |
| UI | 22 |
| System | 0 |
| **Total** | **225** |

Combined test discovery was also verified: 225 passed, 62 subtests passed. The original regression case selection is deliberately unchanged at 71.
The expanded Unit Test suite is executed separately; after human review,
select the most appropriate new UT cases for permanent core regression.
The uploaded archive contained duplicate pre-restructuring test files.
They have been removed from this patch's test tree after verifying that
all 71 methods were preserved in the level-specific files (only five
application fixture paths differ from the older copies).

## 4. Regression execution

`tests/run_regression.py` acts as an executable test-suite manifest. Each selected test has a stable REG ID, pytest node ID, objective and acceptance criteria reviewed against its existing assertions. The runner invokes only this selection and produces `tests/test_report/regression/Regression_results.xml` (native pytest results) and `Regression_Summary_report.html` (human-readable report). The HTML report combines manifest metadata with current execution results by matching pytest node IDs. It includes counts by level, per-test duration, failure/error details and missing/skipped outcomes, without adding subtests to the selected case count. A passing result requires every selected test to pass and valid, complete XML. The runner preserves a nonzero pytest exit code and returns a nonzero result if reporting is incomplete.

The initial manifest retains all 71 existing test methods. New tests are not automatically included; add their node IDs after review. Review new tests for inclusion based on business criticality, risk, recurrence of defects and execution time. Remove or replace a regression case only after reviewing its test intent and maintaining equivalent coverage.

Commands from the project root, using the activated Python environment:

| Purpose | Command |
| --- | --- |
| Execute the selected automated regression suite | `python tests/run_regression.py` |
| Execute Unit Tests with C0/C1 coverage | `python tests/run_unit.py` |
| Execute Component Tests only | `python -m pytest tests/test_suite/component -v` |
| Execute Component Integration Tests only | `python -m pytest tests/test_suite/component_integration -v` |
| Execute UI Tests only | `python -m pytest tests/test_suite/ui -v` |

Manual system tests are executed and recorded separately and are not claimed as automated regression results.

**Execution gate:** Run the selected core regression suite after every application code update and before each commit. Investigate unexpected failures against the approved requirements instead of weakening assertions to obtain a passing result.

## 5. Test environment and isolation

| Area | Approach |
| --- | --- |
| Application runtime logs | Continue writing to the existing `logs/` directory. |
| Regression test logs | Both dedicated runners set `DASHBOARD_LOG_DIR` to `tests/test_report/logs/` in the pytest subprocess before application logging is initialized. Preserve the existing log format, rotation and retention behavior. |
| Git exclusions | Exclude runtime logs and the entire generated `tests/test_report/` tree from the repository. |
| Mock data | Use deterministic synthetic records, fixed reference dates, and temporary JSON stores for persistence tests. Do not overwrite the demonstration inventory or proposed-action data. |
| Test configuration | Test-log isolation is implemented through both dedicated runners. A shared `conftest.py` is deferred. |

Direct pytest execution bypasses runner-level logging configuration. On Windows CMD, use these commands to isolate a direct test run (including level-specific execution):

```cmd
set "DASHBOARD_LOG_DIR=%CD%\tests\test_report\logs"
python -m pytest tests/test_suite/unit -v
set "DASHBOARD_LOG_DIR="
```

Use the dedicated runners for routine isolated regression and unit execution. Direct level-specific commands for other levels are temporary until their dedicated runners are implemented. Clear the environment variable before starting the application in that same CMD session. The configured directory is used by both the log handler and retention worker. The isolated regression verification confirmed that runtime log files and their retention were unaffected.

Dataset integrity checks for the 40 stock units, 25 distinct make/model combinations, 15 repeated models and 2–4 units per make are specific to the approved mock dataset; they are not general inventory requirements.

## 6. Test implementation plan

| Step | Activity | Completion criterion | Status |
| --- | --- | --- | --- |
| 1 | Establish and review the existing regression baseline. | Existing test inventory and latest result are recorded. | Complete |
| 2 | Classify and restructure tests by test level. | All 71 existing methods are retained; moved files have correct imports and fixture paths, and no test intent or expected result is changed solely because of restructuring. | Complete |
| 3 | Implement the regression manifest and isolate test logs. | Runner collects all existing regression methods and passes with no unintended skips. Application data and runtime logs remain unchanged. | Complete |
| 4 | Complete the Unit Test suite first. | Review units across relevant components, map approved requirements and testable contracts, and add missing positive, boundary, negative and failure-path cases. Review expected results, measure C0/C1, document MC/DC pairs and rerun regression. | Implemented; review pending |
| 5 | Review and extend component, component integration and UI tests. | Verify interfaces, data flow, persistence and UI interactions; close approved coverage gaps and include relevant tests in regression. | Pending |
| 6 | Complete System Test and traceability review. | Verify end-to-end scenarios in the target Windows browser, record results and outstanding issues, reconcile requirement coverage, and rerun regression before submission. | Pending |


### Unit Test completion criteria

- Define test intent, test input, expected result and relevant requirement ID before generating or expanding test cases.
- Prioritize Aging Stock Identification, Inventory Management, Action Management, and other independently testable application functions, including observability helpers.
- Cover applicable normal inputs, the 90-day aging boundary, empty/invalid inputs, explicit blank action handling, and dependency failures according to the approved contracts.
- Mock relevant external dependencies; avoid unnecessary UI or filesystem coupling in isolated Unit Tests.
- Review each expected result against the specification, not just the current implementation. A high test count alone does not prove adequate coverage.
- Execute the full regression manifest after adding or changing tests.

The approved frontend design enforces aging eligibility in the Presentation Layer. Unit Tests for Action Management must not imply server-side eligibility validation unless the design baseline changes.

## 7. Requirement-to-test traceability and release evidence

Map approved System Design V1.2 requirement IDs to test cases at the appropriate levels. Identify each test's purpose, expected result, execution method and observed result. Record missing coverage explicitly rather than claiming compliance from a passing suite alone.

Before submission, review the mapping, exercise the complete dealer workflows, inspect relevant runtime logs, verify the final Windows demo, and record any accepted limitations or deferred findings.

## Appendix A — GenAI collaboration history

The following entries preserve development-time testing decisions and historical milestones. Their test counts refer to the respective earlier baselines, not the current 71-method regression baseline.



The human reviewer identified high implementation variability in iterative GenAI development and the resulting risk of automated test maintenance and rework. The AI proposed risk-based continuous testing with progressive automation; the reviewer requested a concise strategy and immediate implementation of the business-critical test suite. The AI created 19 additional tests in the four existing placeholder files and retained the 11 existing regression tests. No application logic, inventory records, or persisted action data were changed.

The agreed approach is to define scenarios from approved requirements early, continuously test stable business rules, expand implementation-dependent coverage as features stabilize, and complete browser/system verification before release. The human reviewer retains responsibility for confirming requirements, expected results and changes to test intent. Passing AI-generated tests alone does not establish requirement compliance.

### KPI enhancement

The human reviewer requested removal of the previous description and manual Refresh Inventory button and approved four overall KPI cards: total inventory, aging stock, non-aging stock, and aging rate. The AI recommended calculating these in Inventory Management from the existing aging status, while the Presentation Layer renders the cards without applying vehicle-list filters. The reviewer approved this approach. No architecture component or data layer changes were introduced. The DF-01 result may now include an inventory KPI summary; the physical/topological architecture remains V5.5.

The KPI update adds seven automated tests and exercises the 30 existing tests. One existing Action test now triggers a full dashboard rerun directly in AppTest instead of clicking the intentionally removed refresh button; the persistence assertions remain unchanged. An empty inventory displays a 0.0% aging rate as an explicitly defined convention; a retrieval failure displays an error rather than misleading zero KPIs.

### Presentation refinement

The human reviewer approved the navy/blue enterprise styling concept, requested elimination of the duplicated unfiltered vehicle count, a fixed overview and inventory-header area, and a narrow left navigation rail. The presentation-only implementation retains the existing KPI and inventory logic, puts vehicle widgets in a native scrolling container, and includes only shortcuts to implemented sections. The filtered result count is retained when useful; illustrative-image disclosure remains visible. Desktop CSS expands the vehicle list into the remaining viewport, while smaller screens use ordinary page scrolling for accessibility.

The existing image-fallback regression was updated for the approved removal of the duplicate count: all records must still be represented by the unchanged total-inventory KPI, available images and image-unavailable notices. Two structural UI tests verify the scrolling container and valid sidebar section links. Browser-based visual and scroll-position validation is still required on the delivery environment.

### UI defect correction and filter reset

The human reviewer found that the previous desktop CSS collapsed the vehicle list to nearly zero height, despite 39 automated AppTest tests passing. This was a Release-blocking presentation defect that illustrates the limits of structural UI tests. The AI removed the zero-height flex sizing, retained a native fixed-height scroll container, and bounded the desktop height with a positive minimum. The reviewer also requested a Clear Filters button and visual-only Statistics and Settings items. The latter are explicitly disabled; no new functionality or architectural components are implied.

Two new regression cases cover resetting all filters from an empty search result and the positive list-height CSS invariant. The full automated suite passes 41 tests. Separate browser verification using a local headless Chromium test harness confirmed visible vehicle cards and independent list scrolling (the KPI/title and inventory header remain stationary) at 1510×698, 1920×900, 1280×720 and 1024×650 CSS pixels. The browser also verified Clear Filters, disabled sidebar placeholders, and opening/canceling an existing Action editor. These are additional local browser smoke checks, not part of the 41 Pytest cases. Final visual validation on the user's Windows environment remains required.

No business logic, repositories, data or architecture changes were made.


### Compact layout and expanded inventory

The human reviewer identified an inefficient use of vertical space and
requested four complete vehicle rows without scrolling, shorter KPI cards,
smaller vehicle images, and less top padding. The AI provided a visual
mockup first. The reviewer approved it before implementation and requested
40 stock units, including 15 repeat model entries and 2–4 units per make.
The AI interpreted repeats as additional physical stock units with unique
VINs, retaining the 20 original records and their action associations.
Five additional models were added across four new makes; a fixed random
selection of 15 models was duplicated once each with distinct stock data.
Model-level illustrative asset references may be shared; aging status and
proposed actions remain VIN-specific.

Changes are restricted to presentation, mock data, assets, and related
regression tests/documentation. No Business Logic, Repository, persistence
schema, technology-stack or architecture changes were introduced. The
existing test intents are retained; dataset-dependent expected counts were
updated to the approved data baseline. Two additional integration cases
verify independent proposed-action persistence and aging eligibility for
two units of the same make/model. Core regression: 43 passed.

A separate browser smoke check on local headless Chromium verified four
complete rows at 1510 × 698 and 1280 × 720 CSS pixels, six at 1920 × 900,
and three at 1024 × 650. At these desktop sizes the vehicle list scrolls
to the 40th unit without moving the title or filter header. The 800 × 600
fallback uses page scrolling and reaches the last unit. The browser also
verified opening/canceling the editor, make/model filtering of duplicate
units, and Clear Filters returning all 40 records. Opening an action
editor naturally increases that row's height. Actual visible row count
depends on viewport, browser zoom, and edit state. Final Windows visual
review remains required.


### Responsive four-row layout and centered controls

The human reviewer observed five visible stock units on their desktop and
requested four larger cards and consistently centered text within buttons
and input boxes. The AI replaced the fixed photo height with a row height
calculated from the available list height, minus spacing for four cards.
Vehicle photos scale with that row height and retain their original aspect
ratio. Native input values and button content are centered; dropdown labels
and options remain left-aligned for readability. Save and Cancel use equal
widths. An open action editor or wrapped content can expand the associated
card instead of clipping data. Small-screen page scrolling is preserved.

No inventory data, business logic, repositories, persisted actions or
architecture changes were made. The existing core regression tests remain
unchanged. Local headless Chromium verification confirmed exactly four
complete rows and no visible portion of the fifth at 1024 × 650, 1280 × 720,
1510 × 698, 1920 × 900 and 1920 × 1080 CSS pixels. At 1920 × 900 the
photo height increased from 81 to approximately 135 CSS pixels. Browser
checks also confirmed centered filter and Action input values, centered
Clear Filters, Save and Cancel labels, editor open/cancel, filtering,
filter reset, stationary overview/filter controls during list scrolling,
and reaching the last of the 40 stock units. At 800 × 600 the page-scroll
fallback reaches the last stock unit. Final Windows review is still
required.

Core Regression after the final UI changes: 43 passed (63 subtests).


### Alignment and header-space refinement

The human reviewer marked three areas in the Windows dashboard: KPI values
should share the horizontal row with their labels, filter labels should
sit beside narrower and shorter dropdowns, and Save/Cancel text should be
centered both horizontally and vertically. The AI implemented these changes
in the presentation stylesheet while retaining Streamlit's native controls,
existing labels, and business behavior. KPI cards are reduced from 74 to
58 CSS pixels in height, and desktop filter controls from 40 to 32 CSS
pixels. The list begins about 43 CSS pixels higher, making approximately
44 CSS pixels of additional list height available and adding about 11 CSS
pixels to each of the four photos. The original image aspect ratio and
independent list scrolling are preserved.

Headless Chromium checks confirmed exactly four complete rows without a
visible fifth at 1024 × 650, 1280 × 720, 1510 × 698, 1510 × 786,
1920 × 900 and 1920 × 1080 CSS pixels in the normal viewing state. The
actual KPI label/value and filter label/control vertical center differences
were less than 1 CSS pixel, and Save/Cancel text bounding boxes (including
the text ranges) were centered within 1 CSS pixel on both axes in the
open editor at 1510 × 786. The checks also verified filter selection and
reset, editor open/cancel, all 40 records, fixed headers and reaching the
last unit through scrolling. As before, an active editor can expand a
card and reduce the visible row count; small screens retain stacked
controls and ordinary page scrolling.

This update changes presentation styling and documentation only; no
inventory, proposed-action records, business logic, architecture,
requirements or automated test expectations were changed. Final review
on the user's Windows environment remains required.

Core Regression after this alignment change: 43 passed (63 subtests).


### Final KPI typography and fixed-height action editor

The human reviewer requested removal of redundant KPI captions, matching
font sizes for KPI titles, icons and values, and an Action Editor that
does not expand the vehicle card. The AI removed the three requested KPI
captions while retaining the aging definition in the metric help text;
the per-vehicle aging status remains visible. The responsive KPI row is
vertically centered and the progress track is reduced to 3 CSS pixels.
In editing mode the selection control replaces the saved display value
instead of repeating it, with a 30 CSS pixel dropdown and compact
Save/Cancel controls. Failed saves use a toast instead of an inline error,
preserving the selected draft and the existing persistence behavior.

Headless Chromium verification exercised both Edit Action on an existing
action and Propose Action on an unassigned aging vehicle at 1024 × 650,
1280 × 720, 1510 × 698, 1510 × 786, 1920 × 900 and 1920 × 1080 CSS
pixels. The measured card height and positions of the first five rows
did not change on opening either editor or cancelling (0 CSS pixel
difference). Four complete rows were visible before and during editing.
At 1510 × 786 CSS pixels (device scale factor 1.25), the measured card
height was approximately 137.59 CSS pixels in both states. KPI label,
main icon and value font sizes matched at every tested desktop size;
the progress track remained separated from text. Native input values
and actual Save/Cancel text remained centered. Filter selection/reset,
40 vehicle images, fixed overview during list scrolling and access to
the final vehicle were verified. At 800 × 600, ordinary page scrolling
still reached the last vehicle; the four-row and fixed-editor geometry
guarantee is limited to the tested desktop layout.

Core Regression after the final changes: 43 passed (63 subtests).
The failed-save UI test was updated to assert the toast notification,
retained draft and unchanged stored record. One dependency deprecation
warning was reported by the test runner. No business logic, repositories,
data files, architecture or dependency changes were required. Final
Windows visual review by the human reviewer remains required.


### Approved right-hand overview and explicit blank action

The human reviewer iteratively approved the UI preview before implementation,
requesting bordered, edge-aligned four-row inventory and KPI panels,
right-hand KPI icons, inline age/status and action controls, and compact
Edit/Propose buttons. The reviewer challenged the distinction between
non-aging vehicles and aging vehicles without an action; the accepted
states are No action required (no button), Not yet (red, Propose), and a
saved action (Edit).

The AI initially proposed a separate deletion operation. The human reviewer
rejected the additional scope and selected explicit blank-action persistence
through the existing upsert operation. The Presentation Layer maps the
explicit None (No action) choice to an empty string; Action Management
accepts that string while still rejecting missing selections, whitespace-only
inputs and invalid types. This preserves the architecture V5.5 components,
repository operations, JSON schema and data-flow sequence; only the input
validation contract and UI state rules are extended.

Regression maintenance retains existing scenario intent and adjusts assertions
for approved label changes, hidden non-aging controls and removal of the
illustrative caption (the disclosure remains in README). Tests add explicit
blank input validation, blank save/cancel/re-propose across reruns and
missing/non-aging state display. The same-model VIN independence and
no-inventory-reload checks remain intact. All persisted-action tests use
temporary stores; the user's actual JSON files are excluded from the patch.

Core regression after the approved UI/blank changes: **46 passed, 62 subtests
passed** on Python 3.12 and Streamlit 1.68.0. One dependency deprecation
warning was reported. The separate headless Chromium smoke verification
confirmed four complete aligned vehicle/KPI cards and unchanged card positions
during editing at 1280 × 720, 1510 × 786, 1600 × 830 and 1920 × 900 CSS pixels.
At 1600 × 830, it also verified Save Blank, page reload, Propose and re-save,
non-aging controls hidden, filtering, Clear Filters, fixed KPIs while
scrolling and access to the final stock unit. Narrower viewports (1024 × 650,
800 × 600) use a page-scroll fallback and reached all 40 units. The four-row
layout is intentionally restricted to sufficiently wide/tall desktop
viewports. Final review on the user's Windows environment remains required.

### Test restructuring and isolated regression execution

The human reviewer proposed separating test cases by level and maintaining an explicit executable regression manifest. After independent AI cross-review identified contamination of runtime logs by AppTest, the reviewer approved a separate test-log directory and deferred a shared conftest.py. The AI preserved all existing test method bodies (apart from fixture paths required by relocation), grouped them into the agreed levels, and created a subprocess-based runner with a test-specific environment variable. The normal application log path and retention configuration remain unchanged. The 71-test regression passed and seeded runtime logs and mock data remained unchanged. Unit Test expansion and formal System Test design are the next activities.


## 7. Unit Test structural coverage

| Metric | Target / approach | Verified result |
| --- | --- | --- |
| C0 (statement coverage) | Exercise every executable Python statement/line in application modules. | 687/687 = 100% |
| C1 (branch coverage) | Exercise every measurable source-line branch opportunity. | 174/174 = 100% |
| MC/DC | Review independent condition-pair evidence for compound decisions. Use masking where guard-controlled conditions are not evaluated; document infeasible evaluations. | 22 compound decisions manually analyzed; one locally infeasible condition. No tool-measured MC/DC percentage claimed. |

Install `tests/requirements-test.txt` and execute `python tests/run_unit.py`.
The runner runs only UT, sets the test log directory, and generates separate
coverage percentages plus HTML/JSON directly under `tests/test_report/unit/`.
Open `UT_Summary_report.html` to inspect the coverage summary and linked module details.
The previous verification baseline is recorded in this strategy; MC/DC
requires manual test-pair analysis and is not measured by Coverage.py. Test counts and coverage are reported independently;
the runner propagates test/report execution failures, while coverage
thresholds are review targets rather than a hard-coded release gate.

C0/C1 targets have been met in the local Linux verification environment.
Structural coverage does not replace test-oracle review, requirement
traceability, integration/system testing or resolution of Code Review findings.
MC/DC is a structural evidence activity, not a claim of certification.
