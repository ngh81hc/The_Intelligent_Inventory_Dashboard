"""Proposed action retrieval, validation, and persistence."""
import logging

from observability import observe
from datetime import datetime, timezone

from data_layer.repositories import action_repository

LOGGER = logging.getLogger(__name__)


# [RQ-1-3] [RQ-2-4] [RQ-3-2] [RQ-3-7] [RQ-5-5]
# Delegate VIN-based retrieval to the repository and return its records.
@observe("DF-02.1", "actions.retrieve")
def retrieve_actions(
    vins: list[str] | None = None
) -> list[dict]:
    """Retrieve existing proposed actions."""

    return action_repository.get_actions(vins)


# [RQ-1-3] [RQ-2-4] [RQ-2-8] [RQ-3-3] [RQ-5-5]
# Validate input, timestamp, and persist by VIN. Eligibility is controlled by the UI, not this API.
@observe("DF-02.2", "actions.validate_and_save", single_record=True)
def save_action(
    vin: str,
    proposed_action: str
) -> dict:
    """Validate and persist a proposed action."""

    # 1. Validate action input. An intentional empty string clears the action;
    # None (no selection) and whitespace-only input remain invalid.
    if not isinstance(vin, str) or not vin.strip():
        LOGGER.warning("Action validation rejected: missing or invalid VIN")
        return {
            "success": False,
            "message": "VIN is required.",
            "record": None
        }

    if (
        not isinstance(proposed_action, str)
        or (proposed_action != "" and not proposed_action.strip())
    ):
        LOGGER.warning("Action validation rejected: missing or invalid selection")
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

    except (OSError, ValueError) as exc:
        LOGGER.error("Action persistence failed", extra={"error_type": type(exc).__name__})
        return {
            "success": False,
            "message": "Unable to save the proposed action.",
            "record": None
        }
