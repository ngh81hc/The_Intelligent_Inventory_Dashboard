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
    with patch.object(inv, "date") as clock, \
         patch.object(inv, "get_vehicles", return_value=[]), \
         patch.object(inv, "analyze_aging", return_value=[]) as analyze:
        clock.today.return_value = TODAY
        assert inv.get_inventory() == []
        clock.today.assert_called_once_with()
        analyze.assert_called_once_with([], TODAY)


@pytest.mark.parametrize("dependency", ["get_vehicles", "analyze_aging"])
def test_dependency_failure_is_propagated(dependency):
    with patch.object(inv, "get_vehicles", return_value=VEHICLES) as repo, \
         patch.object(inv, "analyze_aging", return_value=AGES) as aging:
        {"get_vehicles": repo, "analyze_aging": aging}[dependency].side_effect = OSError("unavailable")
        with pytest.raises(OSError, match="unavailable"):
            inv.get_inventory(reference_date=TODAY)
        if dependency == "get_vehicles":
            aging.assert_not_called()
