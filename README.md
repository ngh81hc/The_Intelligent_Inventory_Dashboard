# Intelligent Inventory Dashboard

Scenario B — Frontend Implementation  
Architecture design baseline: V5.5

A Streamlit dashboard with mock local inventory, stock-age classification,
filters and proposed action persistence. The sample inventory contains 40
stock units with unique VINs, 25 distinct make/model combinations, and 25
unique illustrative model images across 12 makes. Each make has 2–4 units;
15 models have a second stock unit with its own VIN, price and arrival date.
The dataset is static and reproducible rather than randomized on each refresh.

The responsive desktop layout sizes vehicle cards and photos to fit four
complete rows in the independently scrollable inventory list. It was verified
at 1024 × 650, 1280 × 720, 1510 × 698, 1920 × 900 and 1920 × 1080 CSS
pixels. Desktop KPI labels and values share a horizontal row, and the
filter labels sit beside their more compact controls. Selected dropdown
values and button labels are horizontally and vertically centered; dropdown
options remain left-aligned for readability. Smaller
viewports, text wrapping and open action editors may display fewer rows.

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

The action storage and business rules are unchanged by this enhancement.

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