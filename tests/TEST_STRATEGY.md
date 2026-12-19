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
| test_action_management.py | Action retrieval, input validation, persistence outcome and failures with an isolated repository boundary | Unit | 5 |
| test_repositories.py | Read-only inventory retrieval, action creation, updating by VIN and filtered retrieval with temporary JSON files | Component (real local storage) | 5 |
| test_vehicle_images.py | Mock inventory integrity, image references and aging/filter interactions | Component / integration | 6 |
| test_dashboard_vehicle_images.py | Image display, filtering and missing/unreadable image fallback | UI-oriented integration | 2 |
| test_dashboard_actions.py | Action eligibility, create/update/cancel, failure handling, refresh isolation and filtering | UI-oriented integration | 3 |
| test_inventory_kpis.py | Overall counts and aging rate, empty inventory, fixed KPI scope during filtering, retrieval failure | Unit / UI-oriented integration | 7 |
| test_dashboard_layout.py | KPI/header separation, sidebar links and placeholders, clear filters and positive list height guard | UI-oriented integration | 4 |
| **Total** | | | **41** |

## Execution and maintenance

From the project root, in the activated Python environment:

```cmd
python -m pytest -v
```

- Mandatory working agreement: execute the entire core regression suite after every application code update and before each commit; investigate unexpected failures against approved requirements rather than changing expected results to make tests pass.
- Fixed-date, synthetic records avoid dependence on the current day and on incidental mock inventory values. Repository persistence tests and dashboard Action tests use temporary action stores, not the demo action file.
- Existing checks for exactly 20 distinct vehicles are baseline mock-dataset integrity checks, not general functional requirements; update them deliberately if the dataset is expanded.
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
