"""Observability verification using temporary logs and action storage."""
from datetime import date, datetime, timedelta, timezone
from functools import partial
from streamlit.testing.v1 import AppTest
import json
import logging
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from business_logic import inventory_management
from data_layer.repositories import action_repository, inventory_repository
import observability as obs
from presentation import dashboard


class StructuredCapture(logging.Handler):
    def __init__(self):
        super().__init__()
        self.entries = []
        self.setFormatter(obs.StructuredFormatter())

    def emit(self, record):
        self.entries.append(obs.record_fields(record))


class TestOperationTracing(unittest.TestCase):
    def setUp(self):
        self.capture = StructuredCapture()
        for name in obs.APPLICATION_LOGGERS:
            logger = logging.getLogger(name)
            state = logger.handlers[:], logger.level, logger.propagate
            logger.handlers = [self.capture]
            logger.setLevel(logging.INFO)
            logger.propagate = False
            self.addCleanup(self.restore, logger, state)

    @staticmethod
    def restore(logger, state):
        logger.handlers, level, logger.propagate = state
        logger.setLevel(level)

    def completed(self):
        return [entry for entry in self.capture.entries
                if entry["event"] == "operation.completed"]

    def assert_trace(self, flow, operations, count, success=True):
        entries = self.completed()
        self.assertEqual({entry["flow"] for entry in entries}, {flow})
        self.assertEqual({entry["operation"] for entry in entries}, set(operations))
        ids = {entry["correlation_id"] for entry in entries}
        self.assertEqual(len(ids), 1)
        self.assertRegex(next(iter(ids)), r"^[a-f0-9]{32}$")
        root = [entry for entry in entries if entry["depth"] == 0]
        self.assertEqual(len(root), 1)
        self.assertEqual(root[0]["record_count"], count)
        self.assertNotIn("success_count", root[0])
        self.assertNotIn("failure_count", root[0])
        self.assertEqual(root[0]["outcome"], "success" if success else "failure")
        self.assertTrue(all(entry["duration_ms"] >= 0 for entry in entries))
        self.assertIsNone(obs._CONTEXT.get())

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


    def test_corrupt_image_warning_tracks_displayed_inventory_request(self):
        """Exercise the real Streamlit image decoder and preserve flow isolation."""
        app_path = Path(__file__).resolve().parents[1] / "app.py"
        vin = "TEST0000000000001"
        original_resolve = inventory_repository.resolve_image_reference

        def assert_image_trace(root_count, *, has_user_interaction):
            entries = self.capture.entries
            roots = [e for e in self.completed()
                     if e["operation"] == "inventory.request" and e["depth"] == 0]
            self.assertEqual(len(roots), root_count)
            warning = [e for e in entries
                       if e["level"] == "WARNING"
                       and "Vehicle image rendering failed" in e["message"]]
            self.assertEqual(len(warning), 1)
            self.assertEqual(warning[0]["flow"], "DF-01")
            self.assertEqual(warning[0]["correlation_id"], roots[-1]["correlation_id"])
            self.assertEqual(warning[0]["operation"], "inventory.image.render")
            self.assertEqual(warning[0]["event"], "message")
            self.assertEqual(warning[0]["depth"], 0)
            self.assertNotIn("duration_ms", warning[0])
            self.assertIn(vin, warning[0]["message"])
            self.assertEqual(sum(e["operation"] == "inventory.summary"
                                 for e in self.completed()), 1)
            self.assertFalse(any(e["operation"] == "inventory.image.render"
                                 for e in self.completed()))
            retrieval = [e for e in self.completed() if e["operation"] == "actions.request"]
            self.assertEqual(len(retrieval), 1)
            self.assertEqual(retrieval[0]["flow"], "DF-02.1")
            self.assertNotEqual(retrieval[0]["correlation_id"], roots[-1]["correlation_id"])
            user = [e for e in entries if e["event"] == "user.started"]
            self.assertEqual(len(user), int(has_user_interaction))
            if user:
                self.assertTrue(all(e["correlation_id"] == user[0]["correlation_id"]
                                    for e in roots))
            else:
                self.assertEqual(len({e["correlation_id"] for e in roots}), root_count)
            self.assertFalse(app.exception)
            self.assertTrue(any(info.value == "Image unavailable" for info in app.info))
            return roots[-1]["correlation_id"]

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "actions.json"
            path.write_text("[]", encoding="utf-8")
            broken = Path(directory) / "broken.jpg"
            broken.write_bytes(b"not a valid JPEG")

            def resolve(reference, storage_dir, vin="unknown"):
                if vin == "TEST0000000000001":
                    return str(broken)
                return original_resolve(reference, storage_dir, vin)

            with patch.object(inventory_repository, "resolve_image_reference",
                              side_effect=resolve), \
                 patch.object(action_repository, "get_actions",
                              partial(action_repository.get_actions, path=path)), \
                 patch.object(action_repository, "upsert_action",
                              partial(action_repository.upsert_action, path=path)), \
                 patch.object(obs, "configure_logging"), \
                 patch.object(dashboard, "date") as fixed_date:
                fixed_date.today.return_value = date(2026, 12, 19)
                app = AppTest.from_file(str(app_path), default_timeout=30).run()
                open_cid = assert_image_trace(1, has_user_interaction=True)

                self.capture.entries.clear()
                app.selectbox(key="filter_make").select("Toyota").run()
                filter_cid = assert_image_trace(2, has_user_interaction=True)
                self.assertNotEqual(open_cid, filter_cid)

                self.capture.entries.clear()
                app.run()
                rerun_cid = assert_image_trace(2, has_user_interaction=False)
                self.assertNotIn(rerun_cid, (open_cid, filter_cid))

                self.capture.entries.clear()
                app.button(key=f"edit_{vin}").click().run()
                app.selectbox(key=f"draft_action_{vin}").select("Promote vehicle").run()
                app.button(key=f"save_{vin}").click().run()
                self.assertFalse(app.exception)
                saved = [e for e in self.completed() if e["operation"] == "action.save_request"]
                self.assertEqual(len(saved), 1)
                self.assertEqual(saved[0]["flow"], "DF-02.2")
                self.assertNotIn(saved[0]["correlation_id"], (open_cid, filter_cid, rerun_cid))
                self.assertEqual(saved[0]["outcome"], "success")
                self.assertEqual(json.loads(path.read_text())[0]["proposed_action"],
                                 "Promote vehicle")

                self.capture.entries.clear()
                app.selectbox(key="filter_make").select("BMW").run()
                self.assertFalse(app.exception)
                self.assertFalse(any("Vehicle image rendering failed" in e["message"]
                                     for e in self.capture.entries))
                self.assertFalse(any(info.value == "Image unavailable" for info in app.info))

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

    def test_user_interactions_and_system_operations_share_correlation_id(self):
        app_path = Path(__file__).resolve().parents[1] / "app.py"
        camry, bmw = "TEST0000000000001", "TEST0000000000005"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "actions.json"
            path.write_text(json.dumps([{"vin": bmw, "proposed_action": "Promote vehicle"}]))
            with patch.object(action_repository, "get_actions",
                              partial(action_repository.get_actions, path=path)), \
                 patch.object(action_repository, "upsert_action",
                              partial(action_repository.upsert_action, path=path)), \
                 patch.object(obs, "configure_logging"), \
                 patch.object(dashboard, "date") as fixed_date:
                fixed_date.today.return_value = date(2026, 12, 19)
                app = AppTest.from_file(str(app_path), default_timeout=30).run()
                app.run()  # a normal rerender must not invent another open click
                app.selectbox(key="filter_make").select("BMW").run()
                app.selectbox(key="filter_model").select("320i").run()
                app.selectbox(key="filter_age").select("More than 90 days").run()
                app.button(key="clear_filters").click().run()
                app.button(key=f"edit_{bmw}").click().run()
                app.selectbox(key=f"draft_action_{bmw}").select("Reduce price").run()
                app.button(key=f"cancel_{bmw}").click().run()
                app.button(key=f"edit_{camry}").click().run()
                app.selectbox(key=f"draft_action_{camry}").select("Promote vehicle").run()
                app.button(key=f"save_{camry}").click().run()
                self.assertFalse(app.exception)
                self.assertIn(camry, [item["vin"] for item in json.loads(path.read_text())])

        user = [e for e in self.capture.entries if e["event"] == "user.completed"]
        expected = {
            "ui.dashboard.open": 1, "ui.filter.apply": 3, "ui.filter.clear": 1,
            "ui.action.edit": 1, "ui.action.propose": 1, "ui.action.select": 2,
            "ui.action.cancel": 1, "ui.action.save": 1,
        }
        self.assertEqual({op: sum(e["operation"] == op for e in user)
                          for op in expected}, expected)
        self.assertTrue(all(e["outcome"] == "success" for e in user))
        for entry in user:
            related = [r for r in self.capture.entries
                       if r["correlation_id"] == entry["correlation_id"]]
            self.assertEqual(related[0]["event"], "user.started")
            self.assertEqual(related[-1]["event"], "user.completed")
            self.assertTrue(all(r["flow"] == entry["flow"] for r in related))
            if entry["flow"] in ("DF-01", "DF-02.2"):
                self.assertTrue(any(r["component"].startswith("data_layer.")
                                    and r["event"] == "operation.completed"
                                    for r in related))
        filters = [e for e in user if e["operation"] == "ui.filter.apply"]
        self.assertEqual(filters[0]["record_count"], 4)
        self.assertEqual(filters[0]["user_details"], {
            "Filter": "Make", "SelectedValue": "BMW", "Make": "BMW",
            "Model": "All", "StockAge": "All",
        })
        self.assertEqual(filters[1]["user_details"]["Model"], "320i")
        self.assertEqual(filters[2]["user_details"]["StockAge"], "More than 90 days")
        reset = next(e for e in user if e["operation"] == "ui.filter.clear")
        self.assertEqual(reset["record_count"], 40)
        self.assertEqual(reset["user_details"], {
            "PreviousMake": "BMW", "PreviousModel": "320i",
            "PreviousStockAge": "More than 90 days",
            "Make": "All", "Model": "All", "StockAge": "All",
        })
        edit = next(e for e in user if e["operation"] == "ui.action.edit")
        self.assertEqual(edit["message"], "User clicked Edit")
        self.assertEqual(edit["user_details"], {
            "Vehicle": "BMW 320i", "VIN": "******000005",
            "CurrentAction": "Promote vehicle",
        })
        select = next(e for e in user if e["operation"] == "ui.action.select")
        self.assertEqual(select["user_details"]["PreviousAction"], "Promote vehicle")
        self.assertEqual(select["user_details"]["NewAction"], "Reduce price")
        cancel = next(e for e in user if e["operation"] == "ui.action.cancel")
        self.assertEqual(cancel["user_details"]["CurrentAction"], "Promote vehicle")
        self.assertEqual(cancel["user_details"]["DraftAction"], "Reduce price")
        self.assertIn("unchanged", cancel["message"])
        propose = next(e for e in user if e["operation"] == "ui.action.propose")
        self.assertEqual(propose["user_details"]["CurrentAction"], "Not yet")
        save = next(e for e in user if e["operation"] == "ui.action.save")
        self.assertEqual(save["user_details"], {
            "Vehicle": "Toyota Camry", "VIN": "******000001",
            "PreviousAction": "Not yet", "NewAction": "Promote vehicle",
        })
        self.assertEqual(save["message"], "User successfully saved proposed action")
        self.assertEqual(save["record_count"], 1)
        self.assertNotIn(camry, str(save["user_details"]))

    def test_failed_ui_save_logs_failure_and_retains_draft(self):
        app_path = Path(__file__).resolve().parents[1] / "app.py"
        vin = "TEST0000000000001"
        with patch.object(obs, "configure_logging"), \
             patch.object(dashboard, "date") as fixed_date, \
             patch.object(dashboard, "retrieve_actions", return_value=[]), \
             patch.object(dashboard, "save_action", return_value={
                 "success": False, "message": "Unable to save", "record": None,
             }):
            fixed_date.today.return_value = date(2026, 12, 19)
            app = AppTest.from_file(str(app_path), default_timeout=30).run()
            app.button(key=f"edit_{vin}").click().run()
            app.selectbox(key=f"draft_action_{vin}").select("Reduce price").run()
            app.button(key=f"save_{vin}").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.selectbox(key=f"draft_action_{vin}").value, "Reduce price")
        completed = next(e for e in self.capture.entries if
                         e["event"] == "user.completed" and e["operation"] == "ui.action.save")
        self.assertEqual(completed["outcome"], "failure")
        self.assertEqual(completed["level"], "ERROR")
        self.assertEqual(completed["record_count"], 0)
        self.assertEqual(completed["user_details"]["PreviousAction"], "Not yet")
        self.assertEqual(completed["user_details"]["NewAction"], "Reduce price")
        self.assertIn("no successful save confirmed", completed["message"])

    def test_filter_log_records_actual_model_reset(self):
        app_path = Path(__file__).resolve().parents[1] / "app.py"
        with patch.object(obs, "configure_logging"), \
             patch.object(dashboard, "date") as fixed_date:
            fixed_date.today.return_value = date(2026, 12, 19)
            app = AppTest.from_file(str(app_path), default_timeout=30).run()
            app.selectbox(key="filter_make").select("BMW").run()
            app.selectbox(key="filter_model").select("320i").run()
            app.selectbox(key="filter_make").select("Toyota").run()
            self.assertFalse(app.exception)
            self.assertEqual(app.selectbox(key="filter_model").value, "All")
        records = [e for e in self.capture.entries if
                   e["operation"] == "ui.filter.apply"
                   and e.get("user_details", {}).get("SelectedValue") == "Toyota"]
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0]["user_details"]["Model"], "320i")
        self.assertEqual(records[1]["user_details"]["Model"], "All")
        self.assertEqual(records[1]["outcome"], "success")
        self.assertEqual(records[0]["correlation_id"], records[1]["correlation_id"])

    def test_repeated_draft_selection_and_blank_save_are_logged_accurately(self):
        app_path = Path(__file__).resolve().parents[1] / "app.py"
        vin = "TEST0000000000005"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "actions.json"
            path.write_text(json.dumps([{"vin": vin, "proposed_action": "Promote vehicle"}]))
            with patch.object(action_repository, "get_actions",
                              partial(action_repository.get_actions, path=path)), \
                 patch.object(action_repository, "upsert_action",
                              partial(action_repository.upsert_action, path=path)), \
                 patch.object(obs, "configure_logging"), \
                 patch.object(dashboard, "date") as fixed_date:
                fixed_date.today.return_value = date(2026, 12, 19)
                app = AppTest.from_file(str(app_path), default_timeout=30).run()
                app.button(key=f"edit_{vin}").click().run()
                app.selectbox(key=f"draft_action_{vin}").select("Reduce price").run()
                app.selectbox(key=f"draft_action_{vin}").select(dashboard.BLANK_ACTION_OPTION).run()
                app.button(key=f"save_{vin}").click().run()
                self.assertFalse(app.exception)
                self.assertEqual(json.loads(path.read_text())[0]["proposed_action"], "")
                self.assertEqual(app.button(key=f"edit_{vin}").label, "Propose")
        events = [e for e in self.capture.entries if e["event"] == "user.completed"]
        selections = [e["user_details"] for e in events if e["operation"] == "ui.action.select"]
        self.assertEqual([(e["PreviousAction"], e["NewAction"]) for e in selections], [
            ("Promote vehicle", "Reduce price"), ("Reduce price", "None (No action)"),
        ])
        saved = next(e for e in events if e["operation"] == "ui.action.save")
        self.assertEqual(saved["user_details"]["PreviousAction"], "Promote vehicle")
        self.assertEqual(saved["user_details"]["NewAction"], "Not yet")
        self.assertEqual(saved["outcome"], "success")

    def test_user_details_are_whitelisted_and_escaped_in_blocks(self):
        with tempfile.TemporaryDirectory() as directory:
            handler = obs.DailyLogHandler(Path(directory))
            handler.setFormatter(obs.StructuredFormatter())
            logger = logging.getLogger("presentation.dashboard")
            previous = logger.handlers[:]
            logger.handlers = [handler]
            try:
                interaction = obs.begin_user_interaction(
                    "DF-01", "ui.filter.apply", "User changed Make filter", logger.name,
                    details={"Make": "BMW\nOutcome=FAILURE", "Injected": "ignore"},
                )
                obs.finish_user_interaction(interaction, outcome="success", count=4,
                                            details={"Make": "BMW", "Model": "All"})
            finally:
                logger.handlers = previous
            log = next(Path(directory).glob("*.log")).read_text(encoding="utf-8")
            start, complete = log.removesuffix("\n\n").split("\n\n")
            self.assertIn(r"Make=BMW\nOutcome=FAILURE", start)
            self.assertNotIn("\nOutcome=FAILURE", start)
            self.assertNotIn("Injected=", log)
            self.assertIn("Make=BMW\nModel=All\nOutcome=SUCCESS", complete)
            self.assertIn("RecordCount=4", complete)
            self.assertIn("Outcome=STARTED", start)

    def test_readable_event_blocks_have_one_blank_line_and_trace_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            handler = obs.DailyLogHandler(Path(directory))
            handler.setFormatter(obs.StructuredFormatter())
            logger = logging.getLogger("presentation.dashboard")
            previous = logger.handlers[:]
            logger.handlers = [handler]
            try:
                interaction = obs.begin_user_interaction(
                    "DF-01", "ui.filter.apply", "Filter\nBMW | test", "presentation.dashboard"
                )
                obs.finish_user_interaction(interaction, count=4)
            finally:
                logger.handlers = previous
            log = next(Path(directory).glob("*.log")).read_text(encoding="utf-8")
            self.assertTrue(log.endswith("\n\n"))
            blocks = log.removesuffix("\n\n").split("\n\n")
            self.assertEqual(len(blocks), 2)
            self.assertNotIn("\n\n\n", log)
            self.assertNotIn("SuccessCount=", log)
            self.assertNotIn("FailureCount=", log)
            self.assertIn("Outcome=STARTED", blocks[0])
            self.assertIn("Outcome=SUCCESS", blocks[1])
            self.assertNotIn("RecordCount=", blocks[0])
            self.assertNotIn("Duration=", blocks[0])
            self.assertIn("RecordCount=4", blocks[1])
            self.assertIn(f"CID={interaction.correlation_id}", blocks[0])
            self.assertIn(f"CID={interaction.correlation_id}", blocks[1])
            self.assertIn(r"Message=Filter\nBMW | test", blocks[0])

    def test_exact_approved_header_and_started_field_order(self):
        cid = "69c68517ed5c4583ab61ec9de9d4cf06"
        token = obs._CONTEXT.set(obs.OperationContext(
            cid, "DF-01", "inventory.request", 0
        ))
        try:
            record = logging.LogRecord(
                "presentation.dashboard", logging.INFO, "", 1,
                "Request inventory started", (), None,
            )
            record.created = datetime(2026, 12, 19, 12, 41, 50, 162000,
                                      tzinfo=timezone.utc).timestamp()
            record.event = "operation.started"
            record.outcome = "started"
            actual = obs.StructuredFormatter().format(record)
        finally:
            obs._CONTEXT.reset(token)
        expected = "\n".join((
            "[2026-12-19 12:41:50.162Z] [INFO] [DF-01] [Dashboard UI]",
            "Operation=inventory.request",
            "Event=operation.started",
            "Message=Request inventory started",
            "Outcome=STARTED",
            f"CID={cid}",
            "Depth=0",
        ))
        self.assertEqual(actual, expected)


class TestLogStorage(unittest.TestCase):
    def test_daily_readable_log_and_utc_rollover(self):
        with tempfile.TemporaryDirectory() as directory:
            handler = obs.DailyLogHandler(Path(directory))
            handler.setFormatter(obs.StructuredFormatter())
            for day in (18, 19):
                record = logging.LogRecord("presentation.dashboard", logging.INFO,
                                           "", 1, "demo", (), None)
                record.created = datetime(2026, 12, day, 23, 59,
                                          tzinfo=timezone.utc).timestamp()
                handler.handle(record)
            for day in (18, 19):
                path = Path(directory) / f"dashboard-2026-12-{day}-001.log"
                lines = path.read_text(encoding="utf-8").splitlines()
                self.assertEqual(lines[0],
                                 f"[2026-12-{day} 23:59:00.000Z] [INFO] [SYSTEM] [Dashboard UI]")
                self.assertIn("Message=demo", lines)
                self.assertEqual(lines[-1], "")

    @staticmethod
    def make_record(message="Vehicle đã lưu", day=19):
        record = logging.LogRecord("presentation.dashboard", logging.INFO,
                                   "", 1, message, (), None)
        record.created = datetime(2026, 12, day, 12,
                                  tzinfo=timezone.utc).timestamp()
        return record

    def test_rotation_exact_utf8_limit_and_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            record = self.make_record()
            formatter = obs.StructuredFormatter()
            payload = (formatter.format(record) + "\n\n").encode("utf-8")
            limit = len(payload) * 2
            handler = obs.DailyLogHandler(root, max_bytes=limit)
            handler.setFormatter(formatter)
            handler.handle(record)
            handler.handle(record)
            first = root / "dashboard-2026-12-19-001.log"
            self.assertEqual(first.stat().st_size, limit)
            self.assertEqual(first.read_bytes(), payload * 2)
            handler.handle(record)
            handler.close()
            second = root / "dashboard-2026-12-19-002.log"
            self.assertEqual(second.read_bytes(), payload)

            # Reopen the last numbered file even after an application restart.
            handler = obs.DailyLogHandler(root, max_bytes=limit)
            handler.setFormatter(formatter)
            handler.handle(record)
            self.assertEqual(second.read_bytes(), payload * 2)
            handler.handle(record)
            self.assertEqual((root / "dashboard-2026-12-19-003.log").read_bytes(), payload)
            handler.handle(self.make_record(day=20))
            self.assertTrue((root / "dashboard-2026-12-20-001.log").exists())
            self.assertTrue(all(path.stat().st_size <= limit for path in root.glob("*.log")))

    def test_default_one_mib_rotation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            handler = obs.DailyLogHandler(root)
            formatter = obs.StructuredFormatter()
            handler.setFormatter(formatter)
            record = self.make_record("Vehicle " + "x" * 2048)
            payload = (formatter.format(record) + "\n\n").encode("utf-8")
            self.assertEqual(handler.max_bytes, 1048576)
            n = handler.max_bytes // len(payload)
            for _ in range(n + 1):
                handler.handle(record)
            files = sorted(root.glob("*.log"))
            self.assertEqual(len(files), 2)
            self.assertEqual(files[0].stat().st_size, n * len(payload))
            self.assertEqual(files[1].read_bytes(), payload)
            self.assertTrue(all(p.stat().st_size <= 1048576 for p in files))

    def test_oversized_message_preserves_trace_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            handler = obs.DailyLogHandler(root, max_bytes=1024)
            handler.setFormatter(obs.StructuredFormatter())
            record = self.make_record("車" * 2000)
            token = obs._CONTEXT.set(obs.OperationContext("abc", "DF-01", "test", 0))
            try:
                handler.handle(record)
            finally:
                obs._CONTEXT.reset(token)
            path = next(root.glob("*.log"))
            self.assertLessEqual(path.stat().st_size, 1024)
            content = path.read_text(encoding="utf-8")
            self.assertIn("Message=[Message omitted: event exceeds log size limit]", content)
            self.assertIn("CID=abc", content)
            self.assertIn("Depth=0", content)
            self.assertEqual(record.getMessage(), "車" * 2000)

    def test_rotation_does_not_append_to_legacy_or_occupied_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            legacy = root / "dashboard-2026-12-19-block.log"
            legacy.write_bytes(b"legacy")
            occupied = root / "dashboard-2026-12-19-001.log"
            occupied.mkdir()
            handler = obs.DailyLogHandler(root)
            handler.setFormatter(obs.StructuredFormatter())
            handler.handle(self.make_record())
            self.assertEqual(legacy.read_bytes(), b"legacy")
            self.assertTrue((root / "dashboard-2026-12-19-002.log").is_file())

    def test_retention_deletes_only_files_older_than_seven_days(self):
        now = datetime(2026, 12, 19, 12, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cases = {
                "dashboard-2026-12-10.log": (9, True),
                "dashboard-2026-12-10-readable.log": (9, True),
                "dashboard-2026-12-10-block.log": (9, True),
                "dashboard-2026-12-10-001.log": (9, True),
                "dashboard-2026-12-10-002.log": (8, True),
                "dashboard-2026-12-13-001.log": (6, False),
                "dashboard-2026-12-10-000.log": (9, False),
                "dashboard-2026-12-13-block.log": (6, False),
                "dashboard-2026-12-13-readable.log": (6, False),
                "dashboard-2026-12-12.log": (7, False),
                "dashboard-2026-12-13.log": (6, False),
                "other.log": (10, False),
                "dashboard-2026-99-99.log": (10, False),
                "inventory.json": (30, False),
            }
            for name, (age, _) in cases.items():
                path = root / name
                path.write_text("fixture", encoding="utf-8")
                modified = (now - timedelta(days=age)).timestamp()
                os.utime(path, (modified, modified))
            self.assertEqual(obs.purge_expired_logs(root, now), 5)
            for name, (_, should_delete) in cases.items():
                self.assertEqual((root / name).exists(), not should_delete, name)

    def test_retention_worker_runs_even_without_application_activity(self):
        stopper = Mock()
        stopper.wait.side_effect = [False, False, True]
        with patch.object(obs, "_run_retention") as cleanup:
            obs._retention_worker(Path("logs"), stopper)
        self.assertEqual(cleanup.call_count, 2)
        stopper.wait.assert_called_with(obs.CLEANUP_INTERVAL_SECONDS)

    def test_logging_configuration_is_idempotent(self):
        # Avoid touching live AppTest configuration or starting a real thread.
        saved = []
        for name in obs.APPLICATION_LOGGERS:
            logger = logging.getLogger(name)
            saved.append((logger, logger.handlers[:], logger.level, logger.propagate))
            logger.handlers = []
        try:
            with tempfile.TemporaryDirectory() as directory:
                with patch.object(obs, "LOG_DIR", Path(directory)), \
                     patch.object(obs, "_CONFIGURED", False), \
                     patch.object(obs.threading, "Thread") as thread:
                    obs.configure_logging()
                    obs.configure_logging()
                    thread.assert_called_once()
                    thread.return_value.start.assert_called_once()
                    for logger, *_ in saved:
                        self.assertEqual(len(logger.handlers), 2)
                    self.assertEqual(len(list(Path(directory).glob("dashboard-*.log"))), 1)
        finally:
            for logger, handlers, level, propagate in saved:
                for handler in logger.handlers:
                    handler.close()
                logger.handlers = handlers
                logger.setLevel(level)
                logger.propagate = propagate

    def test_write_failure_does_not_escape_handler(self):
        with tempfile.TemporaryDirectory() as directory:
            not_a_directory = Path(directory) / "blocked"
            not_a_directory.touch()
            handler = obs.DailyLogHandler(not_a_directory)
            with patch.object(handler, "handleError") as report:
                handler.handle(logging.LogRecord("presentation", logging.INFO,
                                                "", 1, "test", (), None))
            report.assert_called_once()


if __name__ == "__main__":
    unittest.main()
