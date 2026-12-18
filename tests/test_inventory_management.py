"""Component-integration tests for inventory and aging (DF-01).

Use a small independent fixture and the real aging logic. The repository
boundary is simulated so results do not depend on live demo data.
"""

from copy import deepcopy
from datetime import date
import unittest
from unittest.mock import patch

from business_logic.inventory_management import get_inventory


REFERENCE_DATE = date(2026, 12, 18)
VEHICLES = [
    {"vin": "VIN-A", "make": "Toyota", "model": "Camry", "year": 2025,
     "arrival_date": "2026-09-18", "price": 28000,
     "image_ref": "vehicle_images/camry.jpg", "image_path": "camry.jpg"},
    {"vin": "VIN-B", "make": "Toyota", "model": "Corolla", "year": 2026,
     "arrival_date": "2026-09-19", "price": 22000,
     "image_ref": "vehicle_images/corolla.jpg", "image_path": "corolla.jpg"},
    {"vin": "VIN-C", "make": "Nissan", "model": "Qashqai", "year": 2026,
     "arrival_date": "2026-12-18", "price": 30000,
     "image_ref": "vehicle_images/qashqai.jpg", "image_path": None},
]


class TestInventoryManagement(unittest.TestCase):
    def load_inventory(self, records=None, **filters):
        source = deepcopy(VEHICLES if records is None else records)
        with patch(
            "business_logic.inventory_management.get_vehicles",
            return_value=source,
        ):
            return get_inventory(reference_date=REFERENCE_DATE, **filters)

    def test_inventory_enriches_all_records_by_vin(self):
        result = self.load_inventory()
        by_vin = {vehicle["vin"]: vehicle for vehicle in result}
        self.assertEqual(set(by_vin), {"VIN-A", "VIN-B", "VIN-C"})
        for source, age, aging in zip(VEHICLES, (91, 90, 0), (True, False, False)):
            with self.subTest(vin=source["vin"]):
                current = by_vin[source["vin"]]
                self.assertEqual(
                    {key: current[key] for key in source}, source
                )
                self.assertEqual((current["stock_age"], current["is_aging"]), (age, aging))

    def test_make_and_model_filters_individually(self):
        cases = [
            ({"make": "Toyota"}, {"VIN-A", "VIN-B"}),
            ({"model": "Qashqai"}, {"VIN-C"}),
        ]
        for filters, expected in cases:
            with self.subTest(filters=filters):
                self.assertEqual(
                    {vehicle["vin"] for vehicle in self.load_inventory(**filters)}, expected
                )

    def test_stock_age_filters_include_boundaries(self):
        cases = [
            ({"min_age": 91}, {"VIN-A"}),
            ({"max_age": 90}, {"VIN-B", "VIN-C"}),
            ({"min_age": 90, "max_age": 90}, {"VIN-B"}),
            ({"min_age": 0, "max_age": 30}, {"VIN-C"}),
        ]
        for filters, expected in cases:
            with self.subTest(filters=filters):
                self.assertEqual(
                    {vehicle["vin"] for vehicle in self.load_inventory(**filters)}, expected
                )

    def test_multiple_filters_are_combined(self):
        result = self.load_inventory(make="Toyota", model="Corolla", max_age=90)
        self.assertEqual([vehicle["vin"] for vehicle in result], ["VIN-B"])

    def test_no_match_and_empty_inventory(self):
        self.assertEqual(self.load_inventory(make="Unknown"), [])
        self.assertEqual(self.load_inventory(records=[]), [])


if __name__ == "__main__":
    unittest.main()
