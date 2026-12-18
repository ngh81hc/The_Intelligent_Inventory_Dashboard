# Intelligent Inventory Dashboard

Scenario B — Frontend Implementation  
Architecture design baseline: V5.5

A Streamlit dashboard with mock local inventory, stock-age classification,
filters and proposed action persistence. The sample inventory contains 20
distinct vehicle models and 20 unique illustrative images across eight makes.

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
  specific vehicles or evidence of vehicle condition.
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