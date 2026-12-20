"""Additional component contracts against temporary JSON/image storage."""
import pytest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from data_layer.repositories import action_repository, inventory_repository


class TestInventoryStorageContracts(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.path = self.root / "inventory.json"
        self.images = self.root / "vehicle_images"
        self.images.mkdir()

    @pytest.mark.test_case(
        id='CT-030',
        requirements=('RQ-1-4', 'RQ-2-5'),
        objective='Read empty inventory storage',
        acceptance_criteria='Return an empty list without changing source file bytes.',
    )
    def test_empty_store_is_read_only(self):
        self.path.write_text("[]\n", encoding="utf-8")
        before = self.path.read_bytes()
        self.assertEqual(inventory_repository.get_vehicles(self.path), [])
        self.assertEqual(self.path.read_bytes(), before)

    @pytest.mark.test_case(
        id='CT-031',
        requirements=('RQ-1-4', 'RQ-2-5'),
        objective='Handle missing inventory storage',
        acceptance_criteria='Raise FileNotFoundError without creating the missing file.',
    )
    def test_missing_store_does_not_create_file(self):
        with self.assertRaises(FileNotFoundError):
            inventory_repository.get_vehicles(self.path)
        self.assertFalse(self.path.exists())

    @pytest.mark.test_case(
        id='CT-032',
        requirements=('RQ-1-4', 'RQ-2-5'),
        objective='Protect malformed inventory storage',
        acceptance_criteria='Raise JSONDecodeError and preserve original bytes.',
    )
    def test_malformed_store_is_not_rewritten(self):
        self.path.write_text("[{", encoding="utf-8")
        before = self.path.read_bytes()
        with self.assertRaises(json.JSONDecodeError):
            inventory_repository.get_vehicles(self.path)
        self.assertEqual(self.path.read_bytes(), before)

    @pytest.mark.test_case(
        id='CT-033',
        requirements=('RQ-2-5', 'RQ-2-10', 'RQ-5-6'),
        objective='Resolve supported local image references',
        acceptance_criteria='Preserve all VINs, resolve PNG and WebP paths, reject a backslash reference and emit one warning.',
    )
    def test_portable_image_references_and_case_insensitive_formats(self):
        (self.images / "demo.PNG").write_bytes(b"path fixture only")
        (self.images / "demo.webp").write_bytes(b"path fixture only")
        records = [
            {"vin": "CT-PNG", "image_ref": "vehicle_images/demo.PNG"},
            {"vin": "CT-WEBP", "image_ref": "vehicle_images/demo.webp"},
            {"vin": "CT-BAD", "image_ref": r"vehicle_images\demo.PNG"},
        ]
        self.path.write_text(json.dumps(records), encoding="utf-8")
        with self.assertLogs("data_layer.repositories.inventory_repository", "WARNING") as logs:
            actual = inventory_repository.get_vehicles(self.path)
        self.assertEqual([v["vin"] for v in actual], [v["vin"] for v in records])
        self.assertEqual(actual[0]["image_path"], str((self.images / "demo.PNG").resolve()))
        self.assertEqual(actual[1]["image_path"], str((self.images / "demo.webp").resolve()))
        self.assertIsNone(actual[2]["image_path"])
        self.assertEqual(len(logs.records), 1)


class TestActionStorageContracts(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "actions.json"

    @staticmethod
    def record(vin, action):
        return {"vin": vin, "proposed_action": action,
                "updated_at": "2026-12-20T00:00:00+00:00"}

    @pytest.mark.test_case(
        id='CT-034',
        requirements=('RQ-1-4', 'RQ-2-6', 'RQ-2-8'),
        objective='Persist blank and Unicode actions independently',
        acceptance_criteria='Store the explicit blank and other VIN Unicode action; preserve JSON records and leave no temporary file.',
    )
    def test_blank_update_preserves_other_vins_and_unicode(self):
        other = self.record("CT-B", "Khuyến mại")
        first = self.record("CT-A", "Promote vehicle")
        blank = self.record("CT-A", "")
        for record in (first, other, blank):
            action_repository.upsert_action(record, path=self.path)
        self.assertEqual(action_repository.get_actions(path=self.path), [blank, other])
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), [blank, other])
        self.assertIn("Khuyến mại", self.path.read_text(encoding="utf-8"))
        self.assertFalse(self.path.with_suffix(".tmp").exists())

    @pytest.mark.test_case(
        id='CT-035',
        requirements=('RQ-2-6', 'RQ-2-8'),
        objective='Protect existing actions on replacement failure',
        acceptance_criteria='Propagate simulated OSError, preserve existing file bytes and remove temporary file.',
    )
    def test_replace_failure_preserves_existing_store(self):
        action_repository.upsert_action(self.record("CT-A", "Promote vehicle"), path=self.path)
        before = self.path.read_bytes()
        with patch.object(Path, "replace", side_effect=OSError("simulated replacement failure")):
            with self.assertRaises(OSError):
                action_repository.upsert_action(self.record("CT-A", "Reduce price"), path=self.path)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertFalse(self.path.with_suffix(".tmp").exists())

    @pytest.mark.test_case(
        id='CT-036',
        requirements=('RQ-2-6', 'RQ-2-8'),
        objective='Protect absent action store on replacement failure',
        acceptance_criteria='Propagate simulated OSError and leave neither target nor temporary file.',
    )
    def test_replace_failure_does_not_create_new_store(self):
        with patch.object(Path, "replace", side_effect=OSError("simulated replacement failure")):
            with self.assertRaises(OSError):
                action_repository.upsert_action(self.record("CT-A", "Promote vehicle"), path=self.path)
        self.assertFalse(self.path.exists())
        self.assertFalse(self.path.with_suffix(".tmp").exists())

    @pytest.mark.test_case(
        id='CT-037',
        requirements=('RQ-2-6', 'RQ-2-8'),
        objective='Protect malformed action storage',
        acceptance_criteria='Read and upsert propagate JSONDecodeError; original bytes remain unchanged and no temporary file remains.',
    )
    def test_malformed_action_store_is_not_overwritten(self):
        self.path.write_text("[{", encoding="utf-8")
        before = self.path.read_bytes()
        with self.assertRaises(json.JSONDecodeError):
            action_repository.get_actions(path=self.path)
        with self.assertRaises(json.JSONDecodeError):
            action_repository.upsert_action(self.record("CT-A", "Promote vehicle"), path=self.path)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertFalse(self.path.with_suffix(".tmp").exists())
