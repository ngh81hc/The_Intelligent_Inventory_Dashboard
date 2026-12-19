# Intelligent Inventory Dashboard

Scenario B — Frontend Implementation  
Architecture design baseline: V5.5

A Streamlit dashboard with mock local inventory, stock-age classification,
filters and proposed action persistence. The sample inventory contains 40
stock units with unique VINs, 25 distinct make/model combinations, and 25
unique illustrative model images across 12 makes. Each make has 2–4 units;
15 models have a second stock unit with its own VIN, price and arrival date.
The dataset is static and reproducible rather than randomized on each refresh.

The dashboard uses the approved right-hand overview layout (UI Revision 15,
with the navy header, brand logos and final Edit/Propose labels). It shows four equal-height vehicle cards
alongside the four KPI cards on supported desktop viewports. The inventory
list scrolls independently of the filters and overview. Stock age and status
share a single row, as do the proposed action and its button. Filter labels
sit beside the controls; the native editor keeps its selection and Save/Cancel
buttons in the same card. Desktop browser smoke checks confirmed four complete aligned rows at 1280 × 720, 1510 × 786, 1600 × 830 and 1920 × 900 CSS pixels, including during editing. Smaller viewports use ordinary page scrolling; the right-hand overview moves above the list below 1200 CSS pixels.

### Proposed actions

| State | Display | Control |
| --- | --- | --- |
| Aging, action saved | Saved action | Edit |
| Aging, no record or blank action | Not yet (red) | Propose |
| Non-aging | No action required | None |

In the editor, `None (No action)` is an explicit selection mapped to an
empty string in `actions.json`. It is saved through the existing
VIN-specific upsert operation. A missing selection and whitespace-only
values remain invalid. Cancel leaves persisted data unchanged. No separate
Delete operation or storage schema change is required.

## Run locally (Windows)

From the project root, using an existing Python environment:

```cmd
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Use the same Python environment for dependency installation and execution.

## Vehicle image references

- `data_layer/storage/inventory.json` stores a relative `image_ref` per record.
- `data_layer/storage/vehicle_images/` contains representative, AI-generated
  model images. These are illustrative mock assets, not photographs of
  specific vehicles or evidence of vehicle condition. Two units of the same
  make/model share the model's representative image reference; their actions
  and aging status remain independent by VIN.
- Inventory Repository resolves references to local renderable `image_path`
  values, restricted to the vehicle image directory.
- Inventory Management passes the reference through with the processed record;
  the dashboard renders it with Streamlit. Missing or invalid references
  produce a warning and an "Image unavailable" fallback instead of stopping
  the inventory display.

The repository and storage schema remain unchanged. Action Management accepts an intentional blank string as the only new valid input.

## Observability

The implementation follows the System Design's lightweight observability
strategy. Python's standard library provides application logging, operation
metrics and correlation-based tracing without introducing new infrastructure,
external services or architectural layers.

### Log format and inspection

Logs are written to the terminal and to the automatically created `logs/`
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
Search for a CID in VS Code to reconstruct a flow.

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

For example, a successful filter request can be recorded as:

```text
[2026-12-19 13:30:01.162Z] [INFO] [DF-01] [Dashboard UI]
Operation=ui.filter.apply
Event=user.completed
Message=User applied inventory filters
Filter=Make
SelectedValue=BMW
Make=BMW
Model=All
StockAge=All
Outcome=SUCCESS
CID=69c68517ed5c4583ab61ec9de9d4cf06
Depth=0
Duration=4.820ms
RecordCount=4
```

Filter completion reports the effective criteria after automatic model
resets, rather than the possibly stale initial widget snapshot. The
result count is recorded only after the inventory request completes;
`SKIPPED` retains the superseded request and does not claim it was applied.

`Not yet` represents an absent or blank saved action, `No selection`
represents an unselected draft, and `None (No action)` is the explicit
blank choice in the editor. A blank choice successfully persisted is logged
as `NewAction=Not yet`. Selecting or cancelling an action does not save it.
A completed Save reports `SUCCESS` only after confirmed persistence;
failure retains the attempted choice and reports `FAILURE`. These events
log the known dropdown action labels only. Unknown legacy action text is
represented by `[Custom action omitted]`; complete vehicle records and
full VINs are not included in the added UI context. The six-character VIN
suffix distinguishes mock stock units; it is not necessarily unique in a
production dataset. UI detail values are escaped to remain single-line.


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

For example, `dashboard-2026-12-19-001.log` rolls over to
`dashboard-2026-12-19-002.log` when the next event would exceed 1 MiB.
A restart resumes the latest numbered file if there is sufficient space.
Each event stays intact in one file and UTF-8 bytes, including line breaks,
are counted before writing. An exceptionally oversized message is replaced
by a clear omission marker while retaining the event's structured fields.
If the resulting event cannot fit, a logging error is reported without
writing an oversized file. Console logging remains independent.

This limit was chosen to provide headroom for the local demo while
keeping individual files easy to open and inspect. Detailed user activity
fields increase the size of UI events; additional files are created
automatically if usage exceeds the limit. No total-directory quota
is imposed. Legacy dashboard log filename formats remain eligible for the
same retention policy but are not appended to. Unrelated files, data JSON,
directories and symbolic links are not deletion targets. Cleanup runs only
while the app process is running; expired files are removed at the next
startup. Since retention is file-based, older entries may remain until
their file's latest modification ages out, plus the cleanup interval.
File-logging errors do not block dashboard functionality. This is a
single-process local demo design, not a multi-process production log service.

## Run tests

```cmd
python -m pytest -q
```

The vehicle-image and related regression tests can also run using the standard
library, without pytest:

```cmd
python -m unittest discover -s tests -v
```

## GenAI Collaboration

Development workflow:
1. Requirement & Change Impact Analysis
2. Human–AI Solution Review
3. Code Implementation
4. Execute Core Regression Tests
5. Analyze & Fix Test Failures
6. Human Review & Approval
7. GitHub Commit
