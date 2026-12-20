"""Additional component contracts against temporary JSON/image storage."""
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

    def test_empty_store_is_read_only(self):
        self.path.write_text("[]\n", encoding="utf-8")
        before = self.path.read_bytes()
        self.assertEqual(inventory_repository.get_vehicles(self.path), [])
        self.assertEqual(self.path.read_bytes(), before)

    def test_missing_store_does_not_create_file(self):
        with self.assertRaises(FileNotFoundError):
            inventory_repository.get_vehicles(self.path)
        self.assertFalse(self.path.exists())

    def test_malformed_store_is_not_rewritten(self):
        self.path.write_text("[{", encoding="utf-8")
        before = self.path.read_bytes()
        with self.assertRaises(json.JSONDecodeError):
            inventory_repository.get_vehicles(self.path)
        self.assertEqual(self.path.read_bytes(), before)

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

    def test_replace_failure_preserves_existing_store(self):
        action_repository.upsert_action(self.record("CT-A", "Promote vehicle"), path=self.path)
        before = self.path.read_bytes()
        with patch.object(Path, "replace", side_effect=OSError("simulated replacement failure")):
            with self.assertRaises(OSError):
                action_repository.upsert_action(self.record("CT-A", "Reduce price"), path=self.path)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertFalse(self.path.with_suffix(".tmp").exists())

    def test_replace_failure_does_not_create_new_store(self):
        with patch.object(Path, "replace", side_effect=OSError("simulated replacement failure")):
            with self.assertRaises(OSError):
                action_repository.upsert_action(self.record("CT-A", "Promote vehicle"), path=self.path)
        self.assertFalse(self.path.exists())
        self.assertFalse(self.path.with_suffix(".tmp").exists())

    def test_malformed_action_store_is_not_overwritten(self):
        self.path.write_text("[{", encoding="utf-8")
        before = self.path.read_bytes()
        with self.assertRaises(json.JSONDecodeError):
            action_repository.get_actions(path=self.path)
        with self.assertRaises(json.JSONDecodeError):
            action_repository.upsert_action(self.record("CT-A", "Promote vehicle"), path=self.path)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertFalse(self.path.with_suffix(".tmp").exists())
