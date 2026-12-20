"""Read and write access to proposed action records."""
from observability import observe, record_scope
import json
from pathlib import Path


ACTION_PATH = (
    Path(__file__).resolve().parent.parent
    / "storage"
    / "actions.json"
)


# [RQ-1-3] [RQ-1-5] [RQ-1-6] [RQ-2-4] [RQ-2-6]
# [RQ-2-8] [RQ-3-2] [RQ-3-7] [RQ-5-5]
# Read all or VIN-filtered records; a missing action file returns an empty list.
@observe("DF-02.1", "actions.repository.read")
def get_actions(
    vins: list[str] | None = None,
    path: Path = ACTION_PATH
) -> list[dict]:
    """Retrieve proposed actions, optionally filtered by VIN."""

    if not path.exists():
        return []

    with path.open("r", encoding="utf-8") as file:
        actions = json.load(file)

    if vins is not None:
        selected = []
        for action in actions:
            with record_scope():
                if action["vin"] in vins:
                    selected.append(action)
        actions = selected

    return actions


# [RQ-1-3] [RQ-1-4] [RQ-1-6] [RQ-2-6] [RQ-2-8]
# [RQ-3-3] [RQ-5-5]
# Insert or replace a record by VIN and persist via atomic file replacement.
@observe("DF-02.2", "actions.repository.upsert", single_record=True)
def upsert_action(
    record: dict,
    path: Path = ACTION_PATH
) -> dict:
    """Insert or update a proposed action by VIN."""

    actions = get_actions(path=path)

    for index, action in enumerate(actions):
        if action["vin"] == record["vin"]:
            actions[index] = record
            break
    else:
        actions.append(record)

    # Write to a temporary file before replacing the original.
    temp_path = path.with_suffix(".tmp")

    try:
        with temp_path.open("w", encoding="utf-8") as file:
            json.dump(actions, file, indent=4, ensure_ascii=False)

        temp_path.replace(path)

    finally:
        if temp_path.exists():
            temp_path.unlink()

    return record
