"""Component integration tests for image references, aging and filtering."""

from datetime import date
from pathlib import Path
import unittest
from unittest.mock import patch
from business_logic.inventory_management import get_inventory


class TestVehicleImageReferences(unittest.TestCase):
    def test_image_reference_survives_aging_and_filtering(self):
        vehicles = get_inventory(
            make="Nissan",
            reference_date=date(2026, 12, 18)
        )
        self.assertEqual(len(vehicles), 4)

        for vehicle in vehicles:
            self.assertTrue(Path(vehicle["image_path"]).is_file())
            self.assertEqual(
                vehicle["stock_age"],
                (date(2026, 12, 18) - date.fromisoformat(vehicle["arrival_date"])).days
            )
            self.assertEqual(vehicle["is_aging"], vehicle["stock_age"] > 90)

    def test_aging_boundary_unchanged(self):
        vehicles = get_inventory(make="Mazda", reference_date=date(2026, 12, 18))
        by_vin = {v["vin"]: v for v in vehicles}
        self.assertEqual(by_vin["TEST0000000000007"]["stock_age"], 90)
        self.assertFalse(by_vin["TEST0000000000007"]["is_aging"])
        self.assertEqual(by_vin["TEST0000000000008"]["stock_age"], 91)
        self.assertTrue(by_vin["TEST0000000000008"]["is_aging"])

    def test_max_age_filter_preserves_references(self):
        vehicles = get_inventory(max_age=90, reference_date=date(2026, 12, 18))
        self.assertTrue(vehicles)
        self.assertTrue(all(not v["is_aging"] for v in vehicles))
        self.assertTrue(all(v["image_path"] for v in vehicles))

    def test_missing_image_does_not_remove_vehicle(self):
        example = {
            "vin": "TEST", "arrival_date": "2026-01-01",
            "make": "Toyota", "model": "Camry", "image_ref": None,
            "image_path": None
        }
        with patch("business_logic.inventory_management.get_vehicles", return_value=[example]):
            vehicles = get_inventory(reference_date=date(2026, 12, 18))

        self.assertEqual(len(vehicles), 1)
        self.assertIsNone(vehicles[0]["image_path"])
        self.assertTrue(vehicles[0]["is_aging"])
