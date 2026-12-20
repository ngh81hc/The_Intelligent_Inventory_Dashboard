"""Integration tests for correlation and logging across the application data flows."""

from datetime import date
import json
import logging
from pathlib import Path
import tempfile
from unittest.mock import patch
from business_logic import inventory_management
from data_layer.repositories import action_repository, inventory_repository
import observability as obs
from presentation import dashboard
from tests.test_suite._observability_helpers import OperationTracingCase


class TestOperationTracing(OperationTracingCase):
    def test_df01_traces_inventory_repository_aging_and_ui(self):
        records = dashboard.request_inventory(reference_date=date(2026, 12, 19))
        self.assertEqual(len(records), 40)
        self.assert_trace("DF-01", (
            "inventory.request", "inventory.process", "inventory.repository.read",
            "aging.analyze"
        ), 40)

    def test_df02_save_and_retrieve_have_distinct_ids_and_use_temp_storage(self):
        with tempfile.TemporaryDirectory() as directory:
            action_path = Path(directory) / "actions.json"
            original_get = action_repository.get_actions
            original_upsert = action_repository.upsert_action
            with patch.object(action_repository, "get_actions",
                              side_effect=lambda vins=None, path=action_path:
                              original_get(vins, path)), \
                 patch.object(action_repository, "upsert_action",
                              side_effect=lambda record, path=action_path:
                              original_upsert(record, path)):
                saved = dashboard.request_action_save("TEST-OBS", "Promote vehicle")
                self.assertTrue(saved["success"])
                self.assert_trace("DF-02.2", (
                    "action.save_request", "actions.validate_and_save",
                    "actions.repository.upsert", "actions.repository.read"
                ), 1)
                saved_id = self.completed()[-1]["correlation_id"]
                self.capture.entries.clear()
                retrieved = dashboard.request_actions(["TEST-OBS"])
                self.assertEqual(len(retrieved), 1)
                self.assert_trace("DF-02.1", (
                    "actions.request", "actions.retrieve", "actions.repository.read"
                ), 1)
                self.assertNotEqual(saved_id, self.completed()[-1]["correlation_id"])

    def test_failed_validation_is_not_reported_as_success(self):
        result = dashboard.request_action_save("", "Promote vehicle")
        self.assertFalse(result["success"])
        self.assert_trace("DF-02.2", (
            "action.save_request", "actions.validate_and_save"
        ), 0, success=False)
        self.assertTrue(any(entry["level"] == "WARNING"
                            for entry in self.capture.entries))

    def test_inventory_io_failure_is_logged_and_context_is_reset(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing.json"
            with patch.object(inventory_management, "get_vehicles",
                              side_effect=lambda: inventory_repository.get_vehicles(missing)):
                with self.assertRaises(FileNotFoundError):
                    dashboard.request_inventory()
        self.assert_trace("DF-01", (
            "inventory.request", "inventory.process", "inventory.repository.read"
        ), 0, success=False)
        self.assertTrue(all(entry["error_type"] == "FileNotFoundError"
                            and entry["level"] == "ERROR" for entry in self.completed()))

    def test_missing_image_warning_shares_the_inventory_correlation_id(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "inventory.json"
            path.write_text(json.dumps([{
                "vin": "TEST-OBS", "arrival_date": "2026-09-01"
            }]), encoding="utf-8")
            with patch.object(inventory_management, "get_vehicles",
                              side_effect=lambda: inventory_repository.get_vehicles(path)):
                result = dashboard.request_inventory(reference_date=date(2026, 12, 19))
        self.assertIsNone(result[0]["image_path"])
        self.assert_trace("DF-01", (
            "inventory.request", "inventory.process", "inventory.repository.read",
            "aging.analyze"
        ), 1)
        warning = next(entry for entry in self.capture.entries if entry["level"] == "WARNING")
        self.assertEqual(warning["correlation_id"], self.completed()[-1]["correlation_id"])
        self.assertEqual(warning["operation"], "inventory.repository.read")

    def test_request_and_related_log_scopes_restore_context_on_error(self):
        interaction = obs.begin_user_interaction(
            "DF-01", "ui.dashboard.open", "Open", "presentation.dashboard"
        )
        with obs.interaction_scope(interaction):
            with obs.request_correlation_scope() as cid:
                self.assertEqual(cid, interaction.correlation_id)
                dashboard.request_inventory(reference_date=date(2026, 12, 19))
                self.assertEqual(self.completed()[-1]["correlation_id"], cid)
            self.assertEqual(obs._CORRELATION_OVERRIDE.get(), interaction.correlation_id)
        self.assertIsNone(obs._CORRELATION_OVERRIDE.get())
        self.assertIsNone(obs._CONTEXT.get())
        logger = logging.getLogger("presentation.dashboard")
        with self.assertRaises(RuntimeError):
            with obs.related_log_scope(cid, "DF-01", "inventory.image.render"):
                logger.warning("Image warning")
                raise RuntimeError("Rendering error")
        self.assertEqual(self.capture.entries[-1]["correlation_id"], cid)
        self.assertIsNone(obs._CONTEXT.get())
        self.assertIsNone(obs._CORRELATION_OVERRIDE.get())
        with self.assertRaises(RuntimeError):
            with obs.request_correlation_scope() as other_cid:
                self.assertNotEqual(other_cid, cid)
                raise RuntimeError("Retrieval error")
        self.assertIsNone(obs._CORRELATION_OVERRIDE.get())
        logger.warning("Unrelated warning")
        self.assertIsNone(self.capture.entries[-1]["correlation_id"])
