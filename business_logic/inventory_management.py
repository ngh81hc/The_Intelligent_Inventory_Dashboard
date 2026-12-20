"""Inventory retrieval, processing, and filtering."""
from observability import observe, record_scope
from datetime import date

from data_layer.repositories.inventory_repository import (
    get_vehicles
)

from business_logic.aging_stock_identification import (
    analyze_aging
)


# [RQ-1-1] [RQ-1-2] [RQ-1-5] [RQ-2-2] [RQ-2-11]
# [RQ-3-1] [RQ-3-4] [RQ-5-5]
# Retrieve, analyze age, merge by VIN, filter, and return records with image references.
@observe("DF-01", "inventory.process")
def get_inventory(
    make: str | None = None,
    model: str | None = None,
    min_age: int | None = None,
    max_age: int | None = None,
    reference_date: date | None = None
) -> list[dict]:
    """Retrieve, process, and filter inventory records."""

    if reference_date is None:
        reference_date = date.today()

    # 1. Retrieve inventory records.
    vehicles = get_vehicles()

    # 2. Prepare input for aging analysis.
    aging_input = []
    for vehicle in vehicles:
        with record_scope():
            aging_input.append({
                "vin": vehicle["vin"],
                "arrival_date": vehicle["arrival_date"]
            })

    # 3. Calculate stock age and aging status.
    aging_results = analyze_aging(
        aging_input,
        reference_date
    )

    # 4. Map aging results by VIN.
    aging_map = {}
    for result in aging_results:
        with record_scope():
            aging_map[result["vin"]] = result

    # 5. Merge inventory and aging results.
    processed_inventory = []

    for vehicle in vehicles:

        with record_scope():
            processed_vehicle = {
                **vehicle,
                **aging_map[vehicle["vin"]]
            }

            processed_inventory.append(processed_vehicle)

    # 6. Apply filtering criteria; nonmatching records are not failures.
    def select(records, predicate):
        selected = []
        for vehicle in records:
            with record_scope():
                if predicate(vehicle):
                    selected.append(vehicle)
        return selected

    if make:
        processed_inventory = select(
            processed_inventory, lambda vehicle: vehicle["make"] == make
        )

    if model:
        processed_inventory = select(
            processed_inventory, lambda vehicle: vehicle["model"] == model
        )

    if min_age is not None:
        processed_inventory = select(
            processed_inventory, lambda vehicle: vehicle["stock_age"] >= min_age
        )

    if max_age is not None:
        processed_inventory = select(
            processed_inventory, lambda vehicle: vehicle["stock_age"] <= max_age
        )

    return processed_inventory



@observe("DF-01", "inventory.summary")
def get_inventory_summary(vehicles: list[dict]) -> dict:
    """Calculate overall KPIs from already-processed inventory records.

    Use the aging classification provided by Aging Stock Identification;
    do not query the repository or recalculate individual vehicle age.
    """
    total = len(vehicles)
    aging = 0
    for vehicle in vehicles:
        with record_scope():
            aging += int(bool(vehicle["is_aging"]))

    return {
        "total_count": total,
        "aging_count": aging,
        "non_aging_count": total - aging,
        "aging_rate": (aging * 100 / total) if total else 0.0,
    }
