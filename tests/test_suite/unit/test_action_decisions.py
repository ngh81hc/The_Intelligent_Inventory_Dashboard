"""Explicit masking MC/DC vectors for the action validation decisions."""
from datetime import datetime, timezone
from unittest.mock import patch
import pytest
from business_logic import action_management as action

@pytest.mark.parametrize("vin,selection,success,message", [
    pytest.param(
        "VIN-A", "Promote vehicle", True, "Proposed action saved successfully.",
        id='valid',
        marks=pytest.mark.test_case(
            id='UT-001',
            requirements=('RQ-2-4',),
            objective='validation decision[valid]',
            acceptance_criteria='Return success and "Proposed action saved successfully." Return VIN-A, Promote vehicle and the fixed UTC timestamp (2026-12-18 12:00:00+00:00); save that exact record once.',
        ),
    ),
    pytest.param(
        None, "Promote vehicle", False, "VIN is required.",
        id='vin-type',
        marks=pytest.mark.test_case(
            id='UT-002',
            requirements=('RQ-2-4',),
            objective='validation decision[vin-type]',
            acceptance_criteria='Reject a non-string VIN with failure and "VIN is required." Return no record and never call the repository write.',
        ),
    ),
    pytest.param(
        " ", "Promote vehicle", False, "VIN is required.",
        id='vin-empty',
        marks=pytest.mark.test_case(
            id='UT-003',
            requirements=('RQ-2-4',),
            objective='validation decision[vin-empty]',
            acceptance_criteria='Reject a VIN containing only whitespace with failure and "VIN is required." Return no record and never call the repository write.',
        ),
    ),
    pytest.param(
        "VIN-A", None, False, "Please select a proposed action.",
        id='action-type',
        marks=pytest.mark.test_case(
            id='UT-004',
            requirements=('RQ-2-4',),
            objective='validation decision[action-type]',
            acceptance_criteria='Reject a missing (None) action selection with failure and "Please select a proposed action." Return no record and never call the repository write.',
        ),
    ),
    pytest.param(
        "VIN-A", " ", False, "Please select a proposed action.",
        id='action-space',
        marks=pytest.mark.test_case(
            id='UT-005',
            requirements=('RQ-2-4',),
            objective='validation decision[action-space]',
            acceptance_criteria='Reject a whitespace-only action selection with failure and "Please select a proposed action." Return no record and never call the repository write.',
        ),
    ),
    pytest.param(
        "VIN-A", "", True, "Proposed action saved successfully.",
        id='action-blank',
        marks=pytest.mark.test_case(
            id='UT-006',
            requirements=('RQ-2-4',),
            objective='validation decision[action-blank]',
            acceptance_criteria='Accept an explicitly empty action as a successful save. Return VIN-A, an empty proposed action and the fixed UTC timestamp; persist that exact record once and show the success message.',
        ),
    ),
    pytest.param(
        " VIN-A ", " Promote vehicle ", True, "Proposed action saved successfully.",
        id='trim',
        marks=pytest.mark.test_case(
            id='UT-007',
            requirements=('RQ-2-4',),
            objective='validation decision[trim]',
            acceptance_criteria='Accept a VIN and action padded with whitespace; strip both to VIN-A and Promote vehicle. Return success, the success message and the fixed UTC timestamp; persist the trimmed record exactly once.',
        ),
    ),
])
def test_validation_decision(vin, selection, success, message):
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
