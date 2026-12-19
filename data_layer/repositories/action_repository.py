"""Read and write access to proposed action records."""
from observability import observe
import json
from pathlib import Path


ACTION_PATH = (
    Path(__file__).resolve().parent.parent
    / "storage"
    / "actions.json"
)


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
        actions = [
            action for action in actions
            if action["vin"] in vins
        ]

    return actions


@observe("DF-02.2", "actions.repository.upsert")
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
