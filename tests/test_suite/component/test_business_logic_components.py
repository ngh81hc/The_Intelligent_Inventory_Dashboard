"""Component contract checks for business logic with controlled collaborators.

Actual component APIs and tracing execute. Other architecture components are
replaced by controlled fakes; real cross-component integration belongs to CIT.
"""
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch

import observability as obs
from business_logic import action_management as actions
from business_logic import aging_stock_identification as aging
from business_logic import inventory_management as inventory
from tests.test_suite._observability_helpers import OperationTracingCase


class TestAgingComponent(OperationTracingCase):
    def test_batch_contract_preserves_input_and_vin(self):
        reference = date(2026, 12, 18)
        vehicles = [
            {"vin": "CT-89", "arrival_date": "2026-09-20", "make": "Toyota"},
            {"vin": "CT-90", "arrival_date": "2026-09-19", "make": "Toyota"},
            {"vin": "CT-91", "arrival_date": "2026-09-18", "make": "Toyota"},
            {"vin": "CT-0", "arrival_date": "2026-12-18", "make": "Honda"},
        ]
        original = deepcopy(vehicles)
        self.assertEqual(aging.analyze_aging(vehicles, reference), [
            {"vin": "CT-89", "stock_age": 89, "is_aging": False},
            {"vin": "CT-90", "stock_age": 90, "is_aging": False},
            {"vin": "CT-91", "stock_age": 91, "is_aging": True},
            {"vin": "CT-0", "stock_age": 0, "is_aging": False},
        ])
        self.assertEqual(vehicles, original)
        self.assert_trace("DF-01", ("aging.analyze",), 4)

    def test_recalculation_has_independent_traces(self):
        records = [{"vin": "CT-A", "arrival_date": "2026-09-19"}]
        first = aging.analyze_aging(records, date(2026, 12, 18))
        self.assert_trace("DF-01", ("aging.analyze",), 1)
        cid = self.completed()[0]["correlation_id"]
        self.capture.entries.clear()
        second = aging.analyze_aging(records, date(2026, 12, 19))
        self.assertEqual((first[0]["stock_age"], first[0]["is_aging"]), (90, False))
        self.assertEqual((second[0]["stock_age"], second[0]["is_aging"]), (91, True))
        self.assert_trace("DF-01", ("aging.analyze",), 1)
        self.assertNotEqual(cid, self.completed()[0]["correlation_id"])

    def test_invalid_date_fails_without_leaking_context(self):
        with self.assertRaises(ValueError):
            aging.analyze_aging([{"vin": "CT-A", "arrival_date": "not-a-date"}],
                                date(2026, 12, 18))
        self.assert_trace("DF-01", ("aging.analyze",), 0, success=False, failed_count=1)
        self.assertEqual(self.completed()[0]["error_type"], "ValueError")
        self.capture.entries.clear()
        self.assertEqual(aging.analyze_aging([], date(2026, 12, 18)), [])
        self.assert_trace("DF-01", ("aging.analyze",), 0)


class TestInventoryComponent(OperationTracingCase):
    def setUp(self):
        super().setUp()
        self.reference = date(2026, 12, 18)
        self.vehicles = [
            {"vin": "CT-A", "make": "Toyota", "model": "Camry", "year": 2025,
             "arrival_date": "2026-09-18", "price": 25000,
             "image_ref": "vehicle_images/camry.jpg", "image_path": "mock-camry.jpg"},
            {"vin": "CT-B", "make": "Toyota", "model": "Camry", "year": 2026,
             "arrival_date": "2026-09-19", "price": 26000,
             "image_ref": "vehicle_images/camry.jpg", "image_path": "mock-camry.jpg"},
            {"vin": "CT-C", "make": "Honda", "model": "Civic", "year": 2026,
             "arrival_date": "2026-12-18", "price": 22000,
             "image_ref": "vehicle_images/civic.jpg", "image_path": None},
        ]
        self.ages = [
            {"vin": "CT-C", "stock_age": 0, "is_aging": False},
            {"vin": "CT-B", "stock_age": 90, "is_aging": False},
            {"vin": "CT-A", "stock_age": 91, "is_aging": True},
        ]

    def test_merge_contract_with_duplicate_model_and_reordered_ages(self):
        original = deepcopy(self.vehicles)
        with patch.object(inventory, "get_vehicles", return_value=self.vehicles) as read, \
             patch.object(inventory, "analyze_aging", return_value=self.ages) as analyze:
            result = inventory.get_inventory(reference_date=self.reference)
        read.assert_called_once_with()
        analyze.assert_called_once_with(
            [{"vin": v["vin"], "arrival_date": v["arrival_date"]} for v in original],
            self.reference,
        )
        self.assertEqual(result, [{**vehicle, **age}
                                  for vehicle, age in zip(original, reversed(self.ages))])
        self.assertEqual(self.vehicles, original)
        self.assert_trace("DF-01", ("inventory.process",), 3)

    def test_filters_and_overall_summary_are_independent(self):
        with patch.object(inventory, "get_vehicles", return_value=self.vehicles) as read, \
             patch.object(inventory, "analyze_aging", return_value=self.ages) as analyze:
            all_vehicles = inventory.get_inventory(reference_date=self.reference)
            filtered = inventory.get_inventory(make="Toyota", model="Camry", min_age=91,
                                               reference_date=self.reference)
            summary = inventory.get_inventory_summary(all_vehicles)
        self.assertEqual([v["vin"] for v in filtered], ["CT-A"])
        self.assertEqual(summary, {"total_count": 3, "aging_count": 1,
                                   "non_aging_count": 2, "aging_rate": 100 / 3})
        self.assertEqual((read.call_count, analyze.call_count), (2, 2))
        completed = self.completed()
        self.assertEqual([(e["operation"], e["record_count"]) for e in completed],
                         [("inventory.process", 3), ("inventory.process", 1),
                          ("inventory.summary", 3)])
        self.assertTrue(all(e["outcome"] == "success" for e in completed))
        self.assertEqual(len({e["correlation_id"] for e in completed}), 3)

    def test_empty_and_unmatched_results_are_successful_zero_count(self):
        with patch.object(inventory, "get_vehicles", return_value=self.vehicles), \
             patch.object(inventory, "analyze_aging", return_value=self.ages):
            self.assertEqual(inventory.get_inventory(make="Unknown",
                                                     reference_date=self.reference), [])
        self.assert_trace("DF-01", ("inventory.process",), 0)
        self.capture.entries.clear()
        with patch.object(inventory, "get_vehicles", return_value=[]), \
             patch.object(inventory, "analyze_aging", return_value=[]):
            self.assertEqual(inventory.get_inventory(reference_date=self.reference), [])
        self.assert_trace("DF-01", ("inventory.process",), 0)

    def test_repository_failure_is_reported_and_can_recover(self):
        with patch.object(inventory, "get_vehicles", side_effect=OSError("unavailable")), \
             patch.object(inventory, "analyze_aging") as analyze:
            with self.assertRaises(OSError):
                inventory.get_inventory(reference_date=self.reference)
            analyze.assert_not_called()
        self.assert_trace("DF-01", ("inventory.process",), 0, success=False)
        self.assertEqual(self.completed()[0]["error_type"], "OSError")
        self.capture.entries.clear()
        with patch.object(inventory, "get_vehicles", return_value=self.vehicles), \
             patch.object(inventory, "analyze_aging", return_value=self.ages):
            self.assertEqual(len(inventory.get_inventory(reference_date=self.reference)), 3)
        self.assert_trace("DF-01", ("inventory.process",), 3)


class TestActionComponent(OperationTracingCase):
    def setUp(self):
        super().setUp()
        self.records = {}
        persist_patch = patch.object(actions.action_repository, "upsert_action",
                                     side_effect=self._fake_upsert)
        self.persist = persist_patch.start()
        self.addCleanup(persist_patch.stop)

        def retrieve(vins=None):
            return [deepcopy(record) for vin, record in self.records.items()
                    if vins is None or vin in vins]

        read_patch = patch.object(actions.action_repository, "get_actions",
                                  side_effect=retrieve)
        self.read = read_patch.start()
        self.addCleanup(read_patch.stop)

    def _fake_upsert(self, record):
        self.records[record["vin"]] = deepcopy(record)
        return deepcopy(record)

    def test_create_update_blank_and_retrieve_by_vin(self):
        first = actions.save_action("CT-A", "Promote vehicle")
        second = actions.save_action("CT-B", "Reduce price")
        updated = actions.save_action("CT-A", "Review wholesale options")
        blank = actions.save_action("CT-A", "")
        self.assertTrue(all(result["success"] for result in (first, second, updated, blank)))
        self.assertEqual(self.records["CT-A"]["proposed_action"], "")
        self.assertEqual(self.records["CT-B"]["proposed_action"], "Reduce price")
        self.assertEqual(actions.retrieve_actions(["CT-B"]), [second["record"]])
        self.assertEqual(actions.retrieve_actions(["CT-A"]), [blank["record"]])
        self.assertEqual(actions.retrieve_actions(["UNKNOWN"]), [])
        self.assertEqual(len(self.records), 2)
        self.assertTrue(all(e["outcome"] == "success" for e in self.completed()))

    def test_normalizes_input_and_records_utc_timestamp(self):
        before = datetime.now(timezone.utc).replace(microsecond=0)
        result = actions.save_action("  CT-A  ", "  Promote vehicle  ")
        after = datetime.now(timezone.utc)
        self.assertTrue(result["success"])
        record = result["record"]
        self.assertEqual(record["vin"], "CT-A")
        self.assertEqual(record["proposed_action"], "Promote vehicle")
        stamp = datetime.fromisoformat(record["updated_at"])
        self.assertEqual(stamp.utcoffset(), timedelta(0))
        self.assertLessEqual(before, stamp)
        self.assertLessEqual(stamp, after)
        self.persist.assert_called_once_with(record)
        self.assert_trace("DF-02.2", ("actions.validate_and_save",), 1)

    def test_rejected_action_preserves_previously_saved_record(self):
        self.assertTrue(actions.save_action("CT-A", "Promote vehicle")["success"])
        self.capture.entries.clear()
        self.persist.reset_mock()
        original = deepcopy(self.records)
        for vin, selection in (("", "Reduce price"), ("CT-A", None), ("CT-A", "   ")):
            with self.subTest(vin=vin, selection=selection):
                result = actions.save_action(vin, selection)
                self.assertFalse(result["success"])
                self.assertIsNone(result["record"])
        self.persist.assert_not_called()
        self.assertEqual(self.records, original)
        self.assertEqual(len(self.completed()), 3)
        self.assertTrue(all(e["outcome"] == "failure" and e["record_count"] == 0
                            and e["success_count"] == 0 and e["failure_count"] == 1
                            for e in self.completed()))
        self.assertIsNone(obs._CONTEXT.get())

    def test_failed_persistence_preserves_state_and_recovers(self):
        self.assertTrue(actions.save_action("CT-A", "Promote vehicle")["success"])
        self.capture.entries.clear()
        original = deepcopy(self.records)
        self.persist.side_effect = OSError("mock unavailable")
        result = actions.save_action("CT-A", "Reduce price")
        self.assertFalse(result["success"])
        self.assertIsNone(result["record"])
        self.assertEqual(self.records, original)
        self.assert_trace("DF-02.2", ("actions.validate_and_save",), 0, success=False, failed_count=1)
        self.capture.entries.clear()
        self.persist.side_effect = self._fake_upsert
        self.assertTrue(actions.save_action("CT-A", "Reduce price")["success"])
        self.assertEqual(self.records["CT-A"]["proposed_action"], "Reduce price")
        self.assert_trace("DF-02.2", ("actions.validate_and_save",), 1)

    def test_retrieval_failure_does_not_return_false_success(self):
        self.read.side_effect = OSError("mock unavailable")
        with self.assertRaises(OSError):
            actions.retrieve_actions(["CT-A"])
        self.assert_trace("DF-02.1", ("actions.retrieve",), 0, success=False)
        self.assertEqual(self.completed()[0]["error_type"], "OSError")
