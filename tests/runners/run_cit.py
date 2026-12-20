"""Select and run the complete CIT test level."""
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tests.utils._test_execution import run_level

TEST_PATH = "tests/test_suite/component_integration"


def main() -> int:
    return run_level("CIT", TEST_PATH)


if __name__ == "__main__":
    raise SystemExit(main())
