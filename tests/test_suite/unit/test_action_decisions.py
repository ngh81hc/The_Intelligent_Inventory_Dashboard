"""Explicit masking MC/DC vectors for the action validation decisions."""
from datetime import datetime, timezone
from unittest.mock import patch
import pytest
from business_logic import action_management as action

@pytest.mark.parametrize("vin,selection,success,message", [
    ("VIN-A", "Promote vehicle", True, "Proposed action saved successfully."),
    (None, "Promote vehicle", False, "VIN is required."),
    (" ", "Promote vehicle", False, "VIN is required."),
    ("VIN-A", None, False, "Please select a proposed action."),
    ("VIN-A", " ", False, "Please select a proposed action."),
    ("VIN-A", "", True, "Proposed action saved successfully."),
    (" VIN-A ", " Promote vehicle ", True, "Proposed action saved successfully."),
], ids=["valid","vin-type","vin-empty","action-type","action-space","action-blank","trim"])
def test_validation_decision(vin, selection, success, message):
    # Acceptance Criteria [valid]:
    #   Return success and "Proposed action saved successfully."
    #   Return VIN-A, Promote vehicle and the fixed UTC timestamp (2026-12-18 12:00:00+00:00); save that
    #   exact record once.
    # Acceptance Criteria [vin-type]:
    #   Reject a non-string VIN with failure and "VIN is required."
    #   Return no record and never call the repository write.
    # Acceptance Criteria [vin-empty]:
    #   Reject a VIN containing only whitespace with failure and "VIN is required."
    #   Return no record and never call the repository write.
    # Acceptance Criteria [action-type]:
    #   Reject a missing (None) action selection with failure and "Please select a proposed action."
    #   Return no record and never call the repository write.
    # Acceptance Criteria [action-space]:
    #   Reject a whitespace-only action selection with failure and "Please select a proposed action."
    #   Return no record and never call the repository write.
    # Acceptance Criteria [action-blank]:
    #   Accept an explicitly empty action as a successful save.
    #   Return VIN-A, an empty proposed action and the fixed UTC timestamp; persist that exact record once
    #   and show the success message.
    # Acceptance Criteria [trim]:
    #   Accept a VIN and action padded with whitespace; strip both to VIN-A and Promote vehicle.
    #   Return success, the success message and the fixed UTC timestamp; persist the trimmed record exactly
    #   once.
    fixed = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)
    with patch.object(action, "datetime") as clock, \
         patch.object(action.action_repository, "upsert_action", side_effect=lambda x: x) as write:
        clock.now.return_value = fixed
        result = action.save_action(vin, selection)
    assert result["success"] is success
    assert result["message"] == message
    if success:
        expected = {"vin": vin.strip(), "proposed_action": selection.strip(), "updated_at": fixed.isoformat(timespec="seconds")}
        assert result["record"] == expected
        write.assert_called_once_with(expected)
    else:
        assert result["record"] is None
        write.assert_not_called()
