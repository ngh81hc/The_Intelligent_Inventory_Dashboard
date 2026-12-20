"""Select all dedicated test levels; Core Regression is intentionally excluded."""
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tests.utils._test_execution import run_all_levels

LEVEL_SELECTION = [
    ("UT", "unit", "unit"),
    ("CT", "component", "component"),
    ("CIT", "cit", "component_integration"),
    ("UI", "ui", "ui"),
    ("ST", "system", "system"),
]


def main() -> int:
    return run_all_levels(LEVEL_SELECTION)


if __name__ == "__main__":
    raise SystemExit(main())
