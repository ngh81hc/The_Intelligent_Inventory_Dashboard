"""Component tests for the inventory dataset and local image references."""

import pytest
from collections import Counter
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from data_layer.repositories.inventory_repository import get_vehicles


class TestVehicleImageReferences(unittest.TestCase):
    @pytest.mark.test_case(
        id='CT-001',
        requirements=('RQ-1-4', 'RQ-2-7', 'RQ-2-9', 'RQ-2-10'),
        objective='Verify inventory dataset and image integrity',
        acceptance_criteria='40 unique VINs, 25 models/images, 15 repeated models and 12 makes with 2–4 units each; local image files exist, repeated model images match and repeated prices differ.',
    )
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

    @pytest.mark.test_case(
        id='CT-002',
        requirements=('RQ-2-5', 'RQ-2-10', 'RQ-5-6'),
        objective='Handle invalid image references',
        acceptance_criteria='Preserve every input record; resolve the valid image, assign no path to invalid references and log one WARNING per invalid reference.',
    )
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
