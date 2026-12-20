"""Isolated DF-01 orchestration and filtering; fixed dates and mocked collaborators."""
from datetime import date
from unittest.mock import patch
import pytest
from business_logic import inventory_management as inv

TODAY = date(2026, 12, 18)
VEHICLES = [
    {"vin": "A", "make": "Toyota", "model": "Camry", "arrival_date": "2026-09-19", "image_path": "/camry.jpg"},
    {"vin": "B", "make": "Toyota", "model": "Corolla", "arrival_date": "2026-09-18", "image_path": None},
    {"vin": "C", "make": "Honda", "model": "Civic", "arrival_date": "2026-12-18"},
]
AGES = [
    {"vin": "C", "stock_age": 0, "is_aging": False},
    {"vin": "B", "stock_age": 91, "is_aging": True},
    {"vin": "A", "stock_age": 90, "is_aging": False},
]

@pytest.mark.parametrize("criteria,expected", [
    ({}, ["A", "B", "C"]),
    ({"make": "Toyota"}, ["A", "B"]),
    ({"make": "Unknown"}, []),
    ({"model": "Camry"}, ["A"]),
    ({"model": "Unknown"}, []),
    ({"min_age": 90}, ["A", "B"]),
    ({"max_age": 90}, ["A", "C"]),
    ({"min_age": 0, "max_age": 0}, ["C"]),
    ({"make": "Toyota", "model": "Corolla", "min_age": 91, "max_age": 91}, ["B"]),
    ({"make": "Honda", "model": "Camry"}, []),
], ids=["all","make","make-no-match","model","model-no-match","min","max","zero","combined","conflict"])
def test_filter_contract(criteria, expected):
    # Acceptance Criteria [all]:
    #   Without filters, return VINs A, B and C in source order.
    #   Merge each returned vehicle with its correct VIN-specific age/aging flag, preserving all original
    #   fields and source order.
    #   Read the repository once and analyze all three VIN/arrival-date pairs once using 18 Dec 2026; do not
    #   mutate the input records.
    # Acceptance Criteria [make]:
    #   With Make=Toyota, return VINs A and B in source order.
    #   Merge each returned vehicle with its correct VIN-specific age/aging flag, preserving all original
    #   fields and source order.
    #   Read the repository once and analyze all three VIN/arrival-date pairs once using 18 Dec 2026; do not
    #   mutate the input records.
    # Acceptance Criteria [make-no-match]:
    #   With an unknown make, return no records.
    #   Merge each returned vehicle with its correct VIN-specific age/aging flag, preserving all original
    #   fields and source order.
    #   Read the repository once and analyze all three VIN/arrival-date pairs once using 18 Dec 2026; do not
    #   mutate the input records.
    # Acceptance Criteria [model]:
    #   With Model=Camry, return only VIN A.
    #   Merge each returned vehicle with its correct VIN-specific age/aging flag, preserving all original
    #   fields and source order.
    #   Read the repository once and analyze all three VIN/arrival-date pairs once using 18 Dec 2026; do not
    #   mutate the input records.
    # Acceptance Criteria [model-no-match]:
    #   With an unknown model, return no records.
    #   Merge each returned vehicle with its correct VIN-specific age/aging flag, preserving all original
    #   fields and source order.
    #   Read the repository once and analyze all three VIN/arrival-date pairs once using 18 Dec 2026; do not
    #   mutate the input records.
    # Acceptance Criteria [min]:
    #   With minimum age 90 days (inclusive), return VINs A and B.
    #   Merge each returned vehicle with its correct VIN-specific age/aging flag, preserving all original
    #   fields and source order.
    #   Read the repository once and analyze all three VIN/arrival-date pairs once using 18 Dec 2026; do not
    #   mutate the input records.
    # Acceptance Criteria [max]:
    #   With maximum age 90 days (inclusive), return VINs A and C.
    #   Merge each returned vehicle with its correct VIN-specific age/aging flag, preserving all original
    #   fields and source order.
    #   Read the repository once and analyze all three VIN/arrival-date pairs once using 18 Dec 2026; do not
    #   mutate the input records.
    # Acceptance Criteria [zero]:
    #   With minimum and maximum age both zero, return only VIN C.
    #   Merge each returned vehicle with its correct VIN-specific age/aging flag, preserving all original
    #   fields and source order.
    #   Read the repository once and analyze all three VIN/arrival-date pairs once using 18 Dec 2026; do not
    #   mutate the input records.
    # Acceptance Criteria [combined]:
    #   With Toyota, Corolla and age exactly 91 days, return only VIN B.
    #   Merge each returned vehicle with its correct VIN-specific age/aging flag, preserving all original
    #   fields and source order.
    #   Read the repository once and analyze all three VIN/arrival-date pairs once using 18 Dec 2026; do not
    #   mutate the input records.
    # Acceptance Criteria [conflict]:
    #   With conflicting Honda and Camry filters, return no records.
    #   Merge each returned vehicle with its correct VIN-specific age/aging flag, preserving all original
    #   fields and source order.
    #   Read the repository once and analyze all three VIN/arrival-date pairs once using 18 Dec 2026; do not
    #   mutate the input records.
    with patch.object(inv, "get_vehicles", return_value=VEHICLES) as read, \
         patch.object(inv, "analyze_aging", return_value=AGES) as analyze:
        result = inv.get_inventory(reference_date=TODAY, **criteria)
    assert [row["vin"] for row in result] == expected
    assert result == [{**v, **next(a for a in AGES if a["vin"] == v["vin"])}
                      for v in VEHICLES if v["vin"] in expected]
    read.assert_called_once_with()
    analyze.assert_called_once_with(
        [{"vin": v["vin"], "arrival_date": v["arrival_date"]} for v in VEHICLES], TODAY)
    assert all("stock_age" not in v for v in VEHICLES)


def test_default_date_and_empty_inventory():
    # Acceptance Criteria:
    #   With no reference date and empty inventory, use the current mocked date (18 Dec 2026) and return an
    #   empty list.
    #   Call the clock and aging analysis once; pass the empty list and date to aging.
    with patch.object(inv, "date") as clock, \
         patch.object(inv, "get_vehicles", return_value=[]), \
         patch.object(inv, "analyze_aging", return_value=[]) as analyze:
        clock.today.return_value = TODAY
        assert inv.get_inventory() == []
        clock.today.assert_called_once_with()
        analyze.assert_called_once_with([], TODAY)


@pytest.mark.parametrize("dependency", ["get_vehicles", "analyze_aging"])
def test_dependency_failure_is_propagated(dependency):
    # Acceptance Criteria [get_vehicles]:
    #   Propagate the repository OSError ("unavailable") and do not invoke aging analysis.
    # Acceptance Criteria [analyze_aging]:
    #   Propagate the aging analysis OSError ("unavailable").
    with patch.object(inv, "get_vehicles", return_value=VEHICLES) as repo, \
         patch.object(inv, "analyze_aging", return_value=AGES) as aging:
        {"get_vehicles": repo, "analyze_aging": aging}[dependency].side_effect = OSError("unavailable")
        with pytest.raises(OSError, match="unavailable"):
            inv.get_inventory(reference_date=TODAY)
        if dependency == "get_vehicles":
            aging.assert_not_called()
