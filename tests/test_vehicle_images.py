"""Vehicle-image reference and inventory regression tests."""
from collections import Counter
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
        self.assertEqual(len(vehicles), 40)
        self.assertEqual(len({v["vin"] for v in vehicles}), 40)
        model_counts = Counter((v["make"], v["model"]) for v in vehicles)
        self.assertEqual(len(model_counts), 25)
        # Fifteen distinct models occur twice; the other ten occur once.
        self.assertEqual(Counter(model_counts.values()), {1: 10, 2: 15})
        make_counts = Counter(v["make"] for v in vehicles)
        self.assertEqual(len(make_counts), 12)
        self.assertTrue(all(2 <= count <= 4 for count in make_counts.values()))
        self.assertEqual(set(make_counts.values()), {2, 3, 4})
        self.assertEqual(len({v["image_ref"] for v in vehicles}), 25)
        self.assertEqual(
            len({hashlib.sha256(Path(v["image_path"]).read_bytes()).hexdigest() for v in vehicles}),
            25
        )
        self.assertEqual(
            set(make_counts),
            {"Toyota", "Honda", "BMW", "Mazda", "Nissan",
             "Mitsubishi", "Renault", "Changan", "Ford", "Hyundai", "Kia", "Audi"}
        )

        for make_model in model_counts:
            group = [v for v in vehicles if (v["make"], v["model"]) == make_model]
            self.assertEqual(len({v["image_ref"] for v in group}), 1)
            self.assertEqual(len({v["price"] for v in group}), len(group))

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


if __name__ == "__main__":
    unittest.main()
