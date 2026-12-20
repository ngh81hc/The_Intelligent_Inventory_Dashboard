"""Integration tests for correlation and logging across the application data flows."""

import pytest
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
    @pytest.mark.test_case(
        id='CIT-010',
        requirements=('RQ-1-5', 'RQ-3-4', 'RQ-5-3', 'RQ-5-4', 'RQ-5-5', 'RQ-5-6'),
        objective='Trace the DF-01 inventory flow',
        acceptance_criteria='40 records are returned; UI, inventory processing, repository read and aging analysis share one CID and have correct completion outcome, duration and record-level counts (40/0 at each boundary).',
    )
    def test_df01_traces_inventory_repository_aging_and_ui(self):
        records = dashboard.request_inventory(reference_date=date(2026, 12, 19))
        self.assertEqual(len(records), 40)
        self.assert_trace("DF-01", (
            "inventory.request", "inventory.process", "inventory.repository.read",
            "aging.analyze"
        ), 40)
        self.assertTrue(all(e["success_count"] == 40 and e["failure_count"] == 0
                            for e in self.completed()))

    @pytest.mark.test_case(
        id='CIT-011',
        requirements=('RQ-1-5', 'RQ-2-4', 'RQ-2-6', 'RQ-3-2', 'RQ-3-3', 'RQ-3-7', 'RQ-5-3', 'RQ-5-4', 'RQ-5-5', 'RQ-5-6'),
        objective='Trace DF-02 save and retrieval independently',
        acceptance_criteria='Save and retrieve one action using temporary storage; each flow traces its expected component operations, correct record success/failure counts and a different CID.',
    )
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
                self.assertEqual({e["operation"]: e["success_count"] for e in self.completed()},
                                 {"action.save_request": 1, "actions.validate_and_save": 1,
                                  "actions.repository.upsert": 1, "actions.repository.read": 0})
                saved_id = self.completed()[-1]["correlation_id"]
                self.capture.entries.clear()
                retrieved = dashboard.request_actions(["TEST-OBS"])
                self.assertEqual(len(retrieved), 1)
                self.assert_trace("DF-02.1", (
                    "actions.request", "actions.retrieve", "actions.repository.read"
                ), 1)
                self.assertTrue(all(e["success_count"] == 1 and e["failure_count"] == 0
                                    for e in self.completed()))
                self.assertNotEqual(saved_id, self.completed()[-1]["correlation_id"])

    @pytest.mark.test_case(
        id='CIT-012',
        requirements=('RQ-2-4', 'RQ-3-3', 'RQ-5-3', 'RQ-5-4', 'RQ-5-6'),
        objective='Trace failed action validation',
        acceptance_criteria='The validation returns failure; DF-02.2 completes with zero successful records, FailureCount=1 and a failure outcome, and a WARNING is logged.',
    )
    def test_failed_validation_is_not_reported_as_success(self):
        result = dashboard.request_action_save("", "Promote vehicle")
        self.assertFalse(result["success"])
        self.assert_trace("DF-02.2", (
            "action.save_request", "actions.validate_and_save"
        ), 0, success=False, failed_count=1)
        self.assertTrue(all(e["failure_count"] == 1 for e in self.completed()))
        self.assertTrue(any(entry["level"] == "WARNING"
                            for entry in self.capture.entries))

    @pytest.mark.test_case(
        id='CIT-013',
        requirements=('RQ-5-3', 'RQ-5-4', 'RQ-5-5', 'RQ-5-6'),
        objective='Trace inventory read failures',
        acceptance_criteria='A missing file raises FileNotFoundError; all expected DF-01 completions record ERROR/failure, zero identified records (SuccessCount=0, FailureCount=0) and clear tracing context.',
    )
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
                            and entry["level"] == "ERROR"
                            and entry["success_count"] == 0 and entry["failure_count"] == 0 for entry in self.completed()))

    @pytest.mark.test_case(
        id='CIT-014',
        requirements=('RQ-2-10', 'RQ-5-3', 'RQ-5-4', 'RQ-5-6'),
        objective='Correlate missing-image warnings',
        acceptance_criteria='The vehicle remains available with no image path; the repository warning shares the successful DF-01 CID.',
    )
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

    @pytest.mark.test_case(
        id='CIT-015',
        requirements=('RQ-5-4',),
        objective='Restore tracing context after errors',
        acceptance_criteria='Nested interaction, request and related logging scopes restore their context and correlation overrides after success or exceptions.',
    )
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

    @pytest.mark.test_case(
        id='CIT-019',
        requirements=('RQ-2-2', 'RQ-3-4', 'RQ-5-3', 'RQ-5-5', 'RQ-5-6'),
        objective='Verify filtered and empty record metrics',
        acceptance_criteria='Repository and aging return 40 successful records; filtered request/processing return 4 or 0 successful records, all FailureCount=0.',
    )
    def test_filtered_and_empty_record_counts_at_each_boundary(self):
        for make, expected in (("BMW", 4), ("Unknown", 0)):
            with self.subTest(make=make):
                self.capture.entries.clear()
                result = dashboard.request_inventory(make=make, reference_date=date(2026, 12, 19))
                self.assertEqual(len(result), expected)
                self.assert_trace("DF-01", (
                    "inventory.request", "inventory.process", "inventory.repository.read", "aging.analyze"
                ), expected)
                self.assertEqual({e["operation"]: e["success_count"] for e in self.completed()},
                                 {"inventory.request": expected, "inventory.process": expected,
                                  "inventory.repository.read": 40, "aging.analyze": 40})

    @pytest.mark.test_case(
        id='CIT-020',
        requirements=('RQ-2-3', 'RQ-5-3', 'RQ-5-4', 'RQ-5-5', 'RQ-5-6'),
        objective='Verify failed record in atomic aging batch',
        acceptance_criteria='Repository reads 3 records; bad date aborts aging, processing and request with zero successful outputs and one identified failed record per boundary.',
    )
    def test_malformed_record_aborts_batch_and_propagates_failed_count(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "inventory.json"
            path.write_text(json.dumps([
                {"vin": "GOOD", "arrival_date": "2026-09-01"},
                {"vin": "BAD", "arrival_date": "not-a-date"},
                {"vin": "UNVISITED", "arrival_date": "2026-10-01"},
            ]), encoding="utf-8")
            with patch.object(inventory_management, "get_vehicles",
                              side_effect=lambda: inventory_repository.get_vehicles(path)):
                with self.assertRaises(ValueError):
                    dashboard.request_inventory(reference_date=date(2026, 12, 19))
        self.assert_trace("DF-01", (
            "inventory.request", "inventory.process", "inventory.repository.read", "aging.analyze"
        ), 0, success=False, failed_count=1)
        self.assertEqual({e["operation"]: (e["success_count"], e["failure_count"])
                          for e in self.completed()},
                         {"inventory.repository.read": (3, 0), "aging.analyze": (0, 1),
                          "inventory.process": (0, 1), "inventory.request": (0, 1)})

    @pytest.mark.test_case(
        id='CIT-021',
        requirements=('RQ-2-4', 'RQ-2-6', 'RQ-3-7', 'RQ-5-3', 'RQ-5-5', 'RQ-5-6'),
        objective='Verify action retrieval failure metrics',
        acceptance_criteria='Malformed file yields no identified failed record; identifiable malformed record yields FailureCount=1. Both fail, return no successful records and preserve file bytes.',
    )
    def test_action_retrieval_distinguishes_file_and_record_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "actions.json"
            original = action_repository.get_actions
            with patch.object(action_repository, "get_actions",
                              side_effect=lambda vins=None: original(vins, path)):
                for content, error, failed in (("invalid json", ValueError, 0),
                                               ('[{"vin":"OK"},{}]', KeyError, 1)):
                    with self.subTest(failed=failed):
                        self.capture.entries.clear()
                        path.write_text(content, encoding="utf-8")
                        with self.assertRaises(error):
                            dashboard.request_actions(["OK"])
                        self.assert_trace("DF-02.1", (
                            "actions.request", "actions.retrieve", "actions.repository.read"
                        ), 0, success=False, failed_count=failed)
                        self.assertTrue(all(e["success_count"] == 0 and e["failure_count"] == failed
                                            for e in self.completed()))
                        self.assertEqual(path.read_text(encoding="utf-8"), content)

    @pytest.mark.test_case(
        id='CIT-022',
        requirements=('RQ-2-4', 'RQ-2-6', 'RQ-2-8', 'RQ-3-3', 'RQ-5-3', 'RQ-5-5', 'RQ-5-6'),
        objective='Verify failed action persistence metrics',
        acceptance_criteria='Injected replace error preserves original JSON and removes temp file; save boundaries report SuccessCount=0, FailureCount=1, nested empty read reports 0/0 success.',
    )
    def test_failed_persistence_counts_one_record_and_preserves_storage(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "actions.json"
            path.write_text("[]", encoding="utf-8")
            old_get = action_repository.get_actions
            old_upsert = action_repository.upsert_action
            with patch.object(action_repository, "get_actions",
                              side_effect=lambda vins=None, path=path: old_get(vins, path)), \
                 patch.object(action_repository, "upsert_action",
                              side_effect=lambda record, path=path: old_upsert(record, path)), \
                 patch.object(Path, "replace", side_effect=OSError("write denied")):
                result = dashboard.request_action_save("A", "Promote vehicle")
            self.assertFalse(result["success"])
            self.assertEqual(path.read_text(encoding="utf-8"), "[]")
            self.assertFalse(path.with_suffix(".tmp").exists())
        self.assert_trace("DF-02.2", (
            "action.save_request", "actions.validate_and_save",
            "actions.repository.upsert", "actions.repository.read",
        ), 0, success=False, failed_count=1)
        self.assertEqual({e["operation"]: (e["success_count"], e["failure_count"])
                          for e in self.completed()},
                         {"actions.repository.read": (0, 0), "actions.repository.upsert": (0, 1),
                          "actions.validate_and_save": (0, 1), "action.save_request": (0, 1)})
