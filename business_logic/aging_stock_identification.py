"""Stock age calculation and aging classification."""
from observability import observe, record_scope
from datetime import date


AGING_THRESHOLD_DAYS = 90


# [RQ-1-2] [RQ-2-3] [RQ-3-1] [RQ-3-4]
# Calculate elapsed calendar days using the supplied reference date.
def calculate_stock_age(
    arrival_date: str,
    reference_date: date
) -> int:
    """Calculate the number of days a vehicle has been in stock."""

    arrival = date.fromisoformat(arrival_date)

    return (reference_date - arrival).days


# [RQ-1-2] [RQ-2-3] [RQ-3-1] [RQ-3-4] [RQ-5-5]
# Classify stock strictly above the 90-day threshold.
@observe("DF-01", "aging.analyze")
def analyze_aging(
    vehicles: list[dict],
    reference_date: date
) -> list[dict]:
    """Calculate stock age and classify aging vehicles."""

    results = []

    for vehicle in vehicles:

        with record_scope():
            stock_age = calculate_stock_age(
                vehicle["arrival_date"],
                reference_date
            )

            results.append({
                "vin": vehicle["vin"],
                "stock_age": stock_age,
                "is_aging": stock_age > AGING_THRESHOLD_DAYS
            })

    return results
