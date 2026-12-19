"""Proposed action retrieval, validation, and persistence."""
from datetime import datetime, timezone

from data_layer.repositories import action_repository


def retrieve_actions(
    vins: list[str] | None = None
) -> list[dict]:
    """Retrieve existing proposed actions."""

    return action_repository.get_actions(vins)


def save_action(
    vin: str,
    proposed_action: str
) -> dict:
    """Validate and persist a proposed action."""

    # 1. Validate action input. An intentional empty string clears the action;
    # None (no selection) and whitespace-only input remain invalid.
    if not isinstance(vin, str) or not vin.strip():
        return {
            "success": False,
            "message": "VIN is required.",
            "record": None
        }

    if (
        not isinstance(proposed_action, str)
        or (proposed_action != "" and not proposed_action.strip())
    ):
        return {
            "success": False,
            "message": "Please select a proposed action.",
            "record": None
        }

    # 2. Prepare the action record.
    record = {
        "vin": vin.strip(),
        "proposed_action": proposed_action.strip(),
        "updated_at": datetime.now(timezone.utc).isoformat(
            timespec="seconds"
        )
    }

    # 3. Persist the action record.
    try:
        saved_record = action_repository.upsert_action(record)

        return {
            "success": True,
            "message": "Proposed action saved successfully.",
            "record": saved_record
        }

    except (OSError, ValueError):
        return {
            "success": False,
            "message": "Unable to save the proposed action.",
            "record": None
        }
