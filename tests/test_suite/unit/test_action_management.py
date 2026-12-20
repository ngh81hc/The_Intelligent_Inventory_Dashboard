"""Unit tests for Action Management (DF-02.1 and DF-02.2).

Repository calls are replaced at the boundary; these tests never modify
a real action data file.
"""

import pytest
from datetime import datetime
import unittest
from unittest.mock import patch

from business_logic.action_management import retrieve_actions, save_action


REPOSITORY = "business_logic.action_management.action_repository"


class TestActionManagement(unittest.TestCase):
    @pytest.mark.test_case(
        id='UT-011',
        requirements=('RQ-2-4',),
        objective='retrieve actions by vin',
        acceptance_criteria='Return the action for VIN-A (Promote vehicle). Call repository retrieval once with VIN-A.',
    )
    def test_retrieve_actions_by_vin(self):
        expected = [{"vin": "VIN-A", "proposed_action": "Promote vehicle"}]
        with patch(f"{REPOSITORY}.get_actions", return_value=expected) as get_actions:
            self.assertEqual(retrieve_actions(["VIN-A"]), expected)
            get_actions.assert_called_once_with(["VIN-A"])

    @pytest.mark.test_case(
        id='UT-009',
        requirements=('RQ-2-4',),
        objective='invalid vin is rejected without persistence',
        acceptance_criteria='Reject None, empty, whitespace-only and numeric VINs. All return failure with no record; never call persistence.',
    )
    def test_invalid_vin_is_rejected_without_persistence(self):
        with patch(f"{REPOSITORY}.upsert_action") as persist:
            for vin in (None, "", "   ", 123):
                with self.subTest(vin=vin):
                    result = save_action(vin, "Promote vehicle")
                    self.assertFalse(result["success"])
                    self.assertIsNone(result["record"])
            persist.assert_not_called()

    @pytest.mark.test_case(
        id='UT-012',
        requirements=('RQ-2-4',),
        objective='unselected or invalid action is rejected without persistence',
        acceptance_criteria='Reject None, whitespace-only and numeric action values. Return failure and no record for each; never call persistence.',
    )
    def test_unselected_or_invalid_action_is_rejected_without_persistence(self):
        with patch(f"{REPOSITORY}.upsert_action") as persist:
            for action in (None, "   ", 123):
                with self.subTest(action=action):
                    result = save_action("VIN-A", action)
                    self.assertFalse(result["success"])
                    self.assertIsNone(result["record"])
            persist.assert_not_called()

    @pytest.mark.test_case(
        id='UT-013',
        requirements=('RQ-2-4',),
        objective='valid action is saved and success returned',
        acceptance_criteria='Save Promote vehicle for VIN-A and return success. Return a timezone-aware timestamp; persist the exact returned record once.',
    )
    def test_valid_action_is_saved_and_success_returned(self):
        with patch(f"{REPOSITORY}.upsert_action", side_effect=lambda record: record) as persist:
            result = save_action("VIN-A", "Promote vehicle")
            self.assertTrue(result["success"])
            self.assertEqual(result["record"]["vin"], "VIN-A")
            self.assertEqual(result["record"]["proposed_action"], "Promote vehicle")
            self.assertIsNotNone(datetime.fromisoformat(result["record"]["updated_at"]).tzinfo)
            persist.assert_called_once_with(result["record"])

    @pytest.mark.test_case(
        id='UT-008',
        requirements=('RQ-2-4',),
        objective='intentional blank action is saved',
        acceptance_criteria='Save an intentional empty action for VIN-A and return success. Return a timezone-aware timestamp and persist the returned record exactly once.',
    )
    def test_intentional_blank_action_is_saved(self):
        with patch(f"{REPOSITORY}.upsert_action", side_effect=lambda record: record) as persist:
            result = save_action("VIN-A", "")
            self.assertTrue(result["success"])
            self.assertEqual(result["record"]["proposed_action"], "")
            self.assertEqual(result["record"]["vin"], "VIN-A")
            self.assertIsNotNone(datetime.fromisoformat(result["record"]["updated_at"]).tzinfo)
            persist.assert_called_once_with(result["record"])

    @pytest.mark.test_case(
        id='UT-010',
        requirements=('RQ-2-4',),
        objective='persistence error returns failure',
        acceptance_criteria='For either an unavailable disk (OSError) or invalid stored data (ValueError), return failure, no record and a nonempty message.',
    )
    def test_persistence_error_returns_failure(self):
        for error in (OSError("disk unavailable"), ValueError("invalid stored data")):
            with self.subTest(error=type(error).__name__):
                with patch(f"{REPOSITORY}.upsert_action", side_effect=error):
                    result = save_action("VIN-A", "Reduce price")
                self.assertFalse(result["success"])
                self.assertIsNone(result["record"])
                self.assertTrue(result["message"])


if __name__ == "__main__":
    unittest.main()
