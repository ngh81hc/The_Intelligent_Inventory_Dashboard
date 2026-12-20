"""Regression tests for isolated vehicle Action controls."""
from datetime import date
from functools import partial
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from data_layer.repositories import action_repository
from presentation import dashboard


APP_PATH = Path(__file__).resolve().parents[3] / "app.py"
CAMRY = "TEST0000000000001"
COROLLA = "TEST0000000000002"
BMW = "TEST0000000000005"


class TestDashboardActions(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmpdir.cleanup)
        self.action_path = Path(self.tmpdir.name) / "actions.json"
        self.action_path.write_text(json.dumps([
            {
                "vin": BMW,
                "proposed_action": "Promote vehicle",
                "updated_at": "2026-12-18T00:00:00+00:00"
            }
        ]), encoding="utf-8")

        # Tests exercise real repository persistence against an isolated file.
        real_get = action_repository.get_actions
        real_upsert = action_repository.upsert_action
        for name, replacement in (
            ("get_actions", partial(real_get, path=self.action_path)),
            ("upsert_action", partial(real_upsert, path=self.action_path))
        ):
            patcher = patch.object(action_repository, name, replacement)
            patcher.start()
            self.addCleanup(patcher.stop)

        date_patch = patch.object(dashboard, "date")
        self.fixed_date = date_patch.start()
        self.fixed_date.today.return_value = date(2026, 12, 18)
        self.addCleanup(date_patch.stop)

    def get_records(self):
        return json.loads(self.action_path.read_text(encoding="utf-8"))

    def assert_healthy(self, app):
        self.assertFalse(app.exception)

    def test_action_interactions_do_not_reload_inventory_or_images(self):
        with patch.object(dashboard, "get_inventory", wraps=dashboard.get_inventory) as inventory, \
             patch.object(dashboard, "render_vehicle_image", wraps=dashboard.render_vehicle_image) as images, \
             patch.object(dashboard, "retrieve_actions", wraps=dashboard.retrieve_actions) as retrieval, \
             patch.object(dashboard, "save_action", wraps=dashboard.save_action) as save:
            app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
            self.assert_healthy(app)
            self.assertNotIn(f"edit_{COROLLA}", [button.key for button in app.button])
            counts = (inventory.call_count, images.call_count, retrieval.call_count)
            self.assertEqual(counts, (1, 40, 1))

            # Existing action is preselected; another aging vehicle is locked.
            app.button(key=f"edit_{BMW}").click().run()
            self.assert_healthy(app)
            self.assertEqual(app.selectbox(key=f"draft_action_{BMW}").value, "Promote vehicle")
            self.assertTrue(app.button(key=f"edit_{CAMRY}").disabled)

            app.selectbox(key=f"draft_action_{BMW}").select("Reduce price").run()
            self.assert_healthy(app)
            app.button(key=f"cancel_{BMW}").click().run()
            self.assert_healthy(app)
            self.assertEqual(self.get_records()[0]["proposed_action"], "Promote vehicle")
            self.assertEqual(save.call_count, 0)
            self.assertFalse(app.button(key=f"edit_{CAMRY}").disabled)

            # Cancel must not carry an unsaved draft into the next edit.
            app.button(key=f"edit_{BMW}").click().run()
            self.assertEqual(app.selectbox(key=f"draft_action_{BMW}").value, "Promote vehicle")
            app.selectbox(key=f"draft_action_{BMW}").select("Reduce price").run()
            app.button(key=f"save_{BMW}").click().run()
            self.assert_healthy(app)
            self.assertEqual(save.call_count, 1)
            self.assertEqual(self.get_records()[0]["proposed_action"], "Reduce price")
            self.assertEqual(app.session_state["action_map"][BMW]["proposed_action"], "Reduce price")
            self.assertFalse(app.success)  # No in-page banner to shift the layout.
            self.assertTrue(any("saved successfully" in toast.value for toast in app.get("toast")))
            self.assertEqual(app.button(key=f"edit_{BMW}").label, "Edit")

            # A new action starts with no selected value; Save is disabled.
            app.button(key=f"edit_{CAMRY}").click().run()
            self.assertIsNone(app.selectbox(key=f"draft_action_{CAMRY}").value)
            self.assertTrue(app.button(key=f"save_{CAMRY}").disabled)
            app.selectbox(key=f"draft_action_{CAMRY}").select("Promote vehicle").run()
            app.button(key=f"save_{CAMRY}").click().run()
            self.assert_healthy(app)
            self.assertEqual(save.call_count, 2)
            self.assertEqual(len(self.get_records()), 2)
            self.assertEqual(app.button(key=f"edit_{CAMRY}").label, "Edit")
            self.assertEqual(
                (inventory.call_count, images.call_count, retrieval.call_count), counts
            )

            # A full dashboard rerun reloads persisted data. The manual
            # refresh button was intentionally removed in the KPI update.
            app.run()
            self.assert_healthy(app)
            self.assertEqual(inventory.call_count, 2)
            self.assertEqual(retrieval.call_count, 2)
            self.assertEqual(app.session_state["action_map"][BMW]["proposed_action"], "Reduce price")

    def test_same_model_actions_are_independent_by_vin(self):
        # Two BMW 320i stock units share the model but have unique VINs.
        duplicate = "TEST0000000000034"
        app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
        app.selectbox(key="filter_make").select("BMW").run()
        app.selectbox(key="filter_model").select("320i").run()
        self.assert_healthy(app)
        self.assertEqual(len(app.get("image")), 2)
        self.assertEqual(app.button(key=f"edit_{BMW}").label, "Edit")
        self.assertEqual(app.button(key=f"edit_{duplicate}").label, "Propose")
        app.button(key=f"edit_{duplicate}").click().run()
        app.selectbox(key=f"draft_action_{duplicate}").select("Reduce price").run()
        app.button(key=f"save_{duplicate}").click().run()
        self.assert_healthy(app)
        by_vin = {record["vin"]: record["proposed_action"] for record in self.get_records()}
        self.assertEqual(by_vin, {BMW: "Promote vehicle", duplicate: "Reduce price"})

    def test_same_model_can_have_different_action_eligibility(self):
        # The second Camry arrived later and is not aging at the fixed date.
        duplicate = "TEST0000000000031"
        app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
        app.selectbox(key="filter_make").select("Toyota").run()
        app.selectbox(key="filter_model").select("Camry").run()
        self.assert_healthy(app)
        self.assertEqual(len(app.get("image")), 2)
        self.assertFalse(app.button(key=f"edit_{CAMRY}").disabled)
        self.assertNotIn(f"edit_{duplicate}", [button.key for button in app.button])
        app.selectbox(key="filter_age").select("More than 90 days").run()
        self.assert_healthy(app)
        self.assertEqual(len(app.get("image")), 1)
        self.assertFalse(app.button(key=f"edit_{CAMRY}").disabled)

    def test_blank_action_changes_edit_to_propose_and_persists(self):
        app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
        self.assert_healthy(app)
        self.assertEqual(app.button(key=f"edit_{BMW}").label, "Edit")
        app.button(key=f"edit_{BMW}").click().run()
        app.selectbox(key=f"draft_action_{BMW}").select(dashboard.BLANK_ACTION_OPTION).run()
        self.assertFalse(app.button(key=f"save_{BMW}").disabled)
        # Cancel a blank selection first: the previous action must survive.
        app.button(key=f"cancel_{BMW}").click().run()
        self.assertEqual(self.get_records()[0]["proposed_action"], "Promote vehicle")
        app.button(key=f"edit_{BMW}").click().run()
        app.selectbox(key=f"draft_action_{BMW}").select(dashboard.BLANK_ACTION_OPTION).run()
        app.button(key=f"save_{BMW}").click().run()
        self.assert_healthy(app)
        self.assertEqual(len(self.get_records()), 1)
        self.assertEqual(self.get_records()[0]["proposed_action"], "")
        self.assertEqual(app.button(key=f"edit_{BMW}").label, "Propose")
        self.assertTrue(any("Not yet" in item.proto.body and "pending-action" in item.proto.body
                            for item in app.get("html")))
        app.run()
        self.assert_healthy(app)
        self.assertEqual(app.session_state["action_map"][BMW]["proposed_action"], "")
        self.assertEqual(app.button(key=f"edit_{BMW}").label, "Propose")
        app.button(key=f"edit_{BMW}").click().run()
        self.assertIsNone(app.selectbox(key=f"draft_action_{BMW}").value)
        self.assertTrue(app.button(key=f"save_{BMW}").disabled)
        app.selectbox(key=f"draft_action_{BMW}").select("Reduce price").run()
        app.button(key=f"save_{BMW}").click().run()
        self.assert_healthy(app)
        self.assertEqual(len(self.get_records()), 1)
        self.assertEqual(self.get_records()[0]["proposed_action"], "Reduce price")
        self.assertEqual(app.button(key=f"edit_{BMW}").label, "Edit")

    def test_action_display_for_non_aging_and_missing_actions(self):
        app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
        self.assert_healthy(app)
        self.assertNotIn(f"edit_{COROLLA}", [button.key for button in app.button])
        self.assertEqual(app.button(key=f"edit_{CAMRY}").label, "Propose")
        self.assertTrue(any("No action required" in item.proto.body for item in app.get("html")))
        self.assertTrue(any("Not yet" in item.proto.body and "pending-action" in item.proto.body
                            for item in app.get("html")))

    def test_save_error_keeps_draft_and_does_not_persist(self):
        app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
        app.button(key=f"edit_{BMW}").click().run()
        app.selectbox(key=f"draft_action_{BMW}").select("Reduce price").run()
        with patch.object(dashboard, "save_action", return_value={
            "success": False, "message": "Unable to save the proposed action.", "record": None
        }):
            app.button(key=f"save_{BMW}").click().run()
        self.assert_healthy(app)
        self.assertEqual(app.selectbox(key=f"draft_action_{BMW}").value, "Reduce price")
        self.assertFalse(app.error)
        self.assertTrue(any("Unable to save" in toast.value for toast in app.get("toast")))
        self.assertEqual(self.get_records()[0]["proposed_action"], "Promote vehicle")
        app.button(key=f"cancel_{BMW}").click().run()
        self.assert_healthy(app)
        self.assertFalse(app.error)
        self.assertFalse(app.button(key=f"edit_{CAMRY}").disabled)

    def test_filtering_cancels_hidden_editor(self):
        app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
        app.button(key=f"edit_{BMW}").click().run()
        app.selectbox(key="filter_make").select("Toyota").run()
        self.assert_healthy(app)
        self.assertIsNone(app.session_state["editing_vin"])
        self.assertFalse(app.button(key=f"edit_{CAMRY}").disabled)
        self.assertEqual(self.get_records()[0]["proposed_action"], "Promote vehicle")


if __name__ == "__main__":
    unittest.main()
