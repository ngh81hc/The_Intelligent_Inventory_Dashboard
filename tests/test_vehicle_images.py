"""Vehicle-image reference and inventory regression tests."""
from datetime import date
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from business_logic.inventory_management import get_inventory
from data_layer.repositories.inventory_repository import get_vehicles


class TestVehicleImageReferences(unittest.TestCase):

    def test_all_mock_records_have_local_images(self):
        vehicles = get_vehicles()
        self.assertEqual(len(vehicles), 20)
        self.assertEqual(len({v["vin"] for v in vehicles}), 20)
        self.assertEqual(len({(v["make"], v["model"]) for v in vehicles}), 20)
        self.assertEqual(len({v["image_ref"] for v in vehicles}), 20)
        self.assertEqual(
            len({hashlib.sha256(Path(v["image_path"]).read_bytes()).hexdigest() for v in vehicles}),
            20
        )
        self.assertEqual(
            {v["make"] for v in vehicles},
            {"Toyota", "Honda", "BMW", "Mazda", "Nissan",
             "Mitsubishi", "Renault", "Changan"}
        )

        for vehicle in vehicles:
            with self.subTest(vin=vehicle["vin"]):
                self.assertTrue(vehicle["image_ref"].startswith("vehicle_images/"))
                self.assertTrue(Path(vehicle["image_path"]).is_file())

    def test_missing_invalid_and_valid_references(self):
        with TemporaryDirectory() as folder:
            storage = Path(folder)
            images = storage / "vehicle_images"
            images.mkdir()
            (images / "valid.jpg").write_bytes(b"test file")
            (storage / "other.jpg").write_bytes(b"not an approved image file")
            (images / "invalid.txt").write_text("not an image")

            records = [
                {"vin": "valid", "image_ref": "vehicle_images/valid.jpg"},
                {"vin": "missing", "image_ref": "vehicle_images/missing.jpg"},
                {"vin": "absent"},
                {"vin": "empty", "image_ref": ""},
                {"vin": "invalid-type", "image_ref": 123},
                {"vin": "traversal", "image_ref": "vehicle_images/../other.jpg"},
                {"vin": "absolute", "image_ref": str(images / "valid.jpg")},
                {"vin": "windows-absolute", "image_ref": "C:/private.jpg"},
                {"vin": "outside", "image_ref": "other.jpg"},
                {"vin": "invalid-extension", "image_ref": "vehicle_images/invalid.txt"},
            ]
            inventory = storage / "inventory.json"
            inventory.write_text(json.dumps(records), encoding="utf-8")

            with self.assertLogs(
                "data_layer.repositories.inventory_repository", level="WARNING"
            ) as logs:
                result = get_vehicles(inventory)

            self.assertEqual(len(result), len(records))
            self.assertEqual(result[0]["image_path"], str(images / "valid.jpg"))
            self.assertTrue(all(v["image_path"] is None for v in result[1:]))
            self.assertEqual(len(logs.records), len(records) - 1)

    def test_image_reference_survives_aging_and_filtering(self):
        vehicles = get_inventory(
            make="Nissan",
            reference_date=date(2026, 12, 18)
        )
        self.assertEqual(len(vehicles), 2)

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


if __name__ == "__main__":
    unittest.main()
