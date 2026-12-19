# Intelligent Inventory Dashboard

Scenario B — Frontend Implementation  
Architecture design baseline: V5.5

A Streamlit dashboard with mock local inventory, stock-age classification,
filters and proposed action persistence. The sample inventory contains 40
stock units with unique VINs, 25 distinct make/model combinations, and 25
unique illustrative model images across 12 makes. Each make has 2–4 units;
15 models have a second stock unit with its own VIN, price and arrival date.
The dataset is static and reproducible rather than randomized on each refresh.

The dashboard uses the approved right-hand overview layout (UI Revision 14,
with the final Edit/Propose labels). It shows four equal-height vehicle cards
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

## Run tests

```cmd
python -m pytest -q
```

The vehicle-image and related regression tests can also run using the standard
library, without pytest:

```cmd
python -m unittest discover -s tests -v
```
GenAI Collaboration

Development workflow:
1. Requirement & Change Impact Analysis
2. Human–AI Solution Review
3. Code Implementation
4. Execute Core Regression Tests
5. Analyze & Fix Test Failures
6. Human Review & Approval
7. GitHub Commit