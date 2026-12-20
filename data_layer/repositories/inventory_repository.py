"""Read access to mock vehicle records and their local image references."""
from observability import observe, record_scope
import json
import logging
from pathlib import Path, PureWindowsPath


LOGGER = logging.getLogger(__name__)
STORAGE_DIR = Path(__file__).resolve().parent.parent / "storage"
INVENTORY_PATH = STORAGE_DIR / "inventory.json"
SUPPORTED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


# [RQ-1-4] [RQ-2-5] [RQ-2-10] [RQ-2-11] [RQ-5-6]
# Resolve relative image references within storage; warn and return None for missing/invalid references.
def resolve_image_reference(
    reference: str | None,
    storage_dir: Path,
    vin: str = "unknown"
) -> str | None:
    """Resolve a stored relative reference to a renderable local file.

    Images must remain inside the vehicle_images directory. Missing or
    invalid references are non-fatal; the presentation layer can display
    a placeholder. No image contents are passed through business logic.
    """
    try:
        if not isinstance(reference, str) or not reference.strip():
            raise ValueError("missing image reference")

        relative = Path(reference)

        # Keep JSON references portable and reject absolute/external paths.
        if relative.is_absolute() or PureWindowsPath(reference).drive:
            raise ValueError("image reference must be relative")
        if "\\" in reference or ".." in relative.parts:
            raise ValueError("invalid image reference")

        storage_root = storage_dir.resolve()
        image_root = (storage_root / "vehicle_images").resolve()
        image_path = (storage_root / relative).resolve()

        if not image_root.is_relative_to(storage_root):
            raise ValueError("vehicle_images resolves outside inventory storage")

        if not image_path.is_relative_to(image_root):
            raise ValueError("image reference is outside vehicle_images")
        if image_path.suffix.lower() not in SUPPORTED_IMAGE_EXTENSIONS:
            raise ValueError("unsupported image extension")
        if not image_path.is_file():
            raise FileNotFoundError("referenced image file not found")

        return str(image_path)

    except (OSError, ValueError, RuntimeError) as exc:
        LOGGER.warning("Vehicle image unavailable for VIN %s: %s", vin, exc)
        return None


# [RQ-1-4] [RQ-1-5] [RQ-1-6] [RQ-2-5] [RQ-2-7]
# [RQ-2-9] [RQ-2-10] [RQ-3-4] [RQ-5-5]
# Read inventory JSON without mutation and return vehicle fields with resolved local image paths.
@observe("DF-01", "inventory.repository.read")
def get_vehicles(path: Path = INVENTORY_PATH) -> list[dict]:
    """Retrieve inventory records with resolved local image references."""
    path = Path(path)

    with path.open("r", encoding="utf-8") as file:
        vehicles = json.load(file)

    records = []
    for vehicle in vehicles:
        with record_scope():
            records.append({
                **vehicle,
                "image_path": resolve_image_reference(
                    vehicle.get("image_ref"),
                    path.parent,
                    vehicle.get("vin", "unknown")
                )
            })
    return records
