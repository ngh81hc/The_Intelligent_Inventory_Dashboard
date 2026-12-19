# Test Strategy — Intelligent Inventory Dashboard

Architecture baseline: V5.5

## Strategy

**Risk-based Continuous Testing with Progressive Test Automation.**

| Phase | Focus |
| --- | --- |
| During development | Define requirement-based scenarios early and continuously run stable, business-critical regression tests. |
| Feature freeze | Expand implementation-dependent unit and integration coverage; review failure paths and code quality. |
| Before release | Perform browser-based system and UI/UX testing and review requirement coverage. |

## Core regression scope

| Test file | Scope | Level | Cases at this baseline |
| --- | --- | --- | ---: |
| test_aging_stock_identification.py | Stock age, strict >90-day rule, recalculation and empty inventory | Unit | 4 |
| test_inventory_management.py | Record enrichment, make/model/age filters, combined filters and no results | Component integration | 5 |
| test_action_management.py | Action retrieval, input validation, persistence outcome and failures with an isolated repository boundary, including an explicit blank | Unit | 6 |
| test_repositories.py | Read-only inventory retrieval, action creation, updating by VIN and filtered retrieval with temporary JSON files | Component (real local storage) | 5 |
| test_vehicle_images.py | Mock inventory integrity, image references and aging/filter interactions | Component / integration | 6 |
| test_dashboard_vehicle_images.py | Image display, filtering and missing/unreadable image fallback | UI-oriented integration | 2 |
| test_dashboard_actions.py | Action eligibility, create/update/cancel, failure handling, refresh isolation, filtering, independent actions for same-model units, and blank/hidden action states | UI-oriented integration | 7 |
| test_inventory_kpis.py | Overall counts and aging rate, empty inventory, fixed KPI scope during filtering, retrieval failure | Unit / UI-oriented integration | 7 |
| test_dashboard_layout.py | KPI/header separation, sidebar links and placeholders, clear filters and positive list height guard | UI-oriented integration | 4 |
| **Total** | | | **46** |

## Execution and maintenance

From the project root, in the activated Python environment:

```cmd
python -m pytest -v
```

- Mandatory working agreement: execute the entire core regression suite after every application code update and before each commit; investigate unexpected failures against approved requirements rather than changing expected results to make tests pass.
- Fixed-date, synthetic records avoid dependence on the current day and on incidental mock inventory values. Repository persistence tests and dashboard Action tests use temporary action stores, not the demo action file.
- Mock-dataset integrity checks explicitly verify 40 unique VINs, 25 distinct model combinations, 15 repeated models, and 2–4 units per make. These checks are dataset-specific, not general functional requirements; update them deliberately if the mock dataset changes.
- AppTest simulates Streamlit interactions; it does not verify real-browser rendering, smoothness or responsive layout. Final browser-based and requirement-coverage verification remain pending.
- The action eligibility rule is enforced by the Presentation Layer in the approved frontend architecture; these Unit Tests do not imply server-side eligibility enforcement.

## GenAI collaboration record — development/testing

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
