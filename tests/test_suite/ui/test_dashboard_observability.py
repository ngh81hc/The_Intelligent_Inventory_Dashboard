"""UI tests for interaction logging and correlation context."""

import pytest
from datetime import date
from functools import partial
from streamlit.testing.v1 import AppTest
import json
from pathlib import Path
import tempfile
from unittest.mock import patch
from data_layer.repositories import action_repository, inventory_repository
import observability as obs
from presentation import dashboard
from tests.test_suite._observability_helpers import OperationTracingCase


class TestOperationTracing(OperationTracingCase):
    @pytest.mark.test_case(
        id='UI-016',
        requirements=('RQ-2-1', 'RQ-2-11', 'RQ-3-5', 'RQ-5-4', 'RQ-5-6'),
        objective='corrupt image warning tracks displayed inventory request',
        acceptance_criteria='Image rendering warnings use the displayed DF-01 request CID, including filter/rerun events; show fallback notices, keep save/retrieval CIDs independent and clear warnings when repaired.',
    )
    def test_corrupt_image_warning_tracks_displayed_inventory_request(self):
        """Exercise the real Streamlit image decoder and preserve flow isolation."""
        app_path = Path(__file__).resolve().parents[3] / "app.py"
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

    @pytest.mark.test_case(
        id='UI-017',
        requirements=('RQ-5-2', 'RQ-5-3', 'RQ-5-4', 'RQ-5-6'),
        objective='user interactions and system operations share correlation id',
        acceptance_criteria='Open, filters, clear, edit, select, cancel, propose and save log the expected values, outcomes, masked VIN and start/completion CIDs, with successful persistence.',
    )
    def test_user_interactions_and_system_operations_share_correlation_id(self):
        app_path = Path(__file__).resolve().parents[3] / "app.py"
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
        self.assertTrue(all(e["success_count"] == (e.get("record_count") or 0)
                            and e["failure_count"] == 0 for e in user))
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

    @pytest.mark.test_case(
        id='UI-018',
        requirements=('RQ-2-1', 'RQ-3-3', 'RQ-5-2', 'RQ-5-3', 'RQ-5-6'),
        objective='failed ui save logs failure and retains draft',
        acceptance_criteria='A failed save logs ERROR/FAILURE with zero affected records and correct old/attempted actions; the draft remains selected without an application exception.',
    )
    def test_failed_ui_save_logs_failure_and_retains_draft(self):
        app_path = Path(__file__).resolve().parents[3] / "app.py"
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
        self.assertEqual((completed["success_count"], completed["failure_count"]), (0, 1))
        self.assertEqual(completed["user_details"]["PreviousAction"], "Not yet")
        self.assertEqual(completed["user_details"]["NewAction"], "Reduce price")
        self.assertIn("no successful save confirmed", completed["message"])

    @pytest.mark.test_case(
        id='UI-019',
        requirements=('RQ-5-2', 'RQ-5-4'),
        objective='filter log records actual model reset',
        acceptance_criteria='The Make/Model logs record the previous model and reset to All with a shared CID when the make changes.',
    )
    def test_filter_log_records_actual_model_reset(self):
        app_path = Path(__file__).resolve().parents[3] / "app.py"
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

    @pytest.mark.test_case(
        id='UI-020',
        requirements=('RQ-3-3', 'RQ-5-2', 'RQ-5-6'),
        objective='repeated draft selection and blank save are logged accurately',
        acceptance_criteria='Log both consecutive selections and the confirmed transition to Not yet; persist an empty action and display Propose.',
    )
    def test_repeated_draft_selection_and_blank_save_are_logged_accurately(self):
        app_path = Path(__file__).resolve().parents[3] / "app.py"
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
