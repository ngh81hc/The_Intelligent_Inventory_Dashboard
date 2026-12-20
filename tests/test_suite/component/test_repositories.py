"""Component tests for the mock JSON repositories and VIN persistence."""

import pytest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from data_layer.repositories import action_repository, inventory_repository


def action(vin, proposed_action, updated_at="2026-12-18T00:00:00+00:00"):
    return {"vin": vin, "proposed_action": proposed_action, "updated_at": updated_at}


class TestInventoryRepository(unittest.TestCase):
    @pytest.mark.test_case(
        id='CT-013',
        requirements=('RQ-1-4', 'RQ-2-5', 'RQ-2-7', 'RQ-2-10'),
        objective='Read inventory without changing storage',
        acceptance_criteria='Return the expected vehicle record and resolved image path; the original JSON bytes remain unchanged.',
    )
    def test_inventory_data_is_read_without_modifying_storage(self):
        with TemporaryDirectory() as folder:
            storage = Path(folder)
            images = storage / "vehicle_images"
            images.mkdir()
            (images / "car.jpg").write_bytes(b"fixture for path resolution only")
            records = [{"vin": "VIN-A", "make": "Toyota", "model": "Camry",
                        "year": 2025, "arrival_date": "2026-09-18", "price": 28000,
                        "image_ref": "vehicle_images/car.jpg"}]
            path = storage / "inventory.json"
            path.write_text(json.dumps(records), encoding="utf-8")
            original = path.read_bytes()
            result = inventory_repository.get_vehicles(path)
            self.assertEqual(len(result), 1)
            self.assertEqual({key: result[0][key] for key in records[0]}, records[0])
            self.assertEqual(Path(result[0]["image_path"]), (images / "car.jpg").resolve())
            self.assertEqual(path.read_bytes(), original)


class TestActionRepository(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "actions.json"

    @pytest.mark.test_case(
        id='CT-014',
        requirements=('RQ-2-6', 'RQ-3-7'),
        objective='Handle a missing action store',
        acceptance_criteria='Return an empty action list without creating a file.',
    )
    def test_missing_action_store_returns_empty_records(self):
        self.assertEqual(action_repository.get_actions(path=self.path), [])
        self.assertFalse(self.path.exists())

    @pytest.mark.test_case(
        id='CT-015',
        requirements=('RQ-1-4', 'RQ-2-6', 'RQ-2-8'),
        objective='Create a proposed action record',
        acceptance_criteria='The returned record and the JSON file contents match the submitted record.',
    )
    def test_create_action_persists_record(self):
        record = action("VIN-A", "Promote vehicle")
        result = action_repository.upsert_action(record, path=self.path)
        self.assertEqual(result, record)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), [record])

    @pytest.mark.test_case(
        id='CT-016',
        requirements=('RQ-1-4', 'RQ-2-6', 'RQ-2-8'),
        objective='Update actions independently by VIN',
        acceptance_criteria='Updating VIN-A preserves VIN-B and leaves exactly two records with the expected values.',
    )
    def test_update_action_by_vin_preserves_other_records(self):
        original = action("VIN-A", "Promote vehicle")
        other = action("VIN-B", "Review wholesale options")
        updated = action("VIN-A", "Reduce price", "2026-12-18T01:00:00+00:00")
        for record in (original, other, updated):
            action_repository.upsert_action(record, path=self.path)
        records = action_repository.get_actions(path=self.path)
        self.assertEqual(len(records), 2)
        self.assertEqual({record["vin"]: record for record in records},
                         {"VIN-A": updated, "VIN-B": other})

    @pytest.mark.test_case(
        id='CT-017',
        requirements=('RQ-2-6', 'RQ-3-7'),
        objective='Retrieve actions by VIN filter',
        acceptance_criteria='Return only VIN-B for that filter; unknown VINs and an empty selection return no records.',
    )
    def test_action_retrieval_filters_by_vin(self):
        a = action("VIN-A", "Promote vehicle")
        b = action("VIN-B", "Reduce price")
        for record in (a, b):
            action_repository.upsert_action(record, path=self.path)
        self.assertEqual(action_repository.get_actions(["VIN-B"], path=self.path), [b])
        self.assertEqual(action_repository.get_actions(["UNKNOWN"], path=self.path), [])
        self.assertEqual(action_repository.get_actions([], path=self.path), [])


if __name__ == "__main__":
    unittest.main()
