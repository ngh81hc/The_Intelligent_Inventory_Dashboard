"""Read access to vehicle inventory data."""
import json
from pathlib import Path


INVENTORY_PATH = (
    Path(__file__).resolve().parent.parent
    / "storage"
    / "inventory.json"
)


def get_vehicles(path: Path = INVENTORY_PATH) -> list[dict]:
    """Retrieve all vehicle inventory records."""

    with path.open("r", encoding="utf-8") as file:
        vehicles = json.load(file)

    return vehicles