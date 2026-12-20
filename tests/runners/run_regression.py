"""Execute the approved risk-based Core Regression selection by canonical Test ID."""
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tests.utils._test_execution import run_regression

# A test is defined once in test_suite; this list controls regression membership.
TEST_IDS = [
    "UT-011",
    "UT-009",
    "UT-012",
    "UT-013",
    "UT-008",
    "UT-010",
    "UT-017",
    "UT-014",
    "UT-015",
    "UT-016",
    "UT-018",
    "UT-074",
    "UT-072",
    "UT-075",
    "UT-073",
    "UT-147",
    "UT-148",
    "CT-001",
    "CT-002",
    "CT-003",
    "CT-004",
    "CT-005",
    "CT-006",
    "CT-007",
    "CT-008",
    "CT-009",
    "CT-010",
    "CT-011",
    "CT-012",
    "CT-013",
    "CT-014",
    "CT-015",
    "CT-016",
    "CT-017",
    "CIT-001",
    "CIT-002",
    "CIT-003",
    "CIT-004",
    "CIT-005",
    "CIT-006",
    "CIT-007",
    "CIT-008",
    "CIT-009",
    "CIT-010",
    "CIT-011",
    "CIT-012",
    "CIT-013",
    "CIT-014",
    "CIT-015",
    "UI-001",
    "UI-002",
    "UI-003",
    "UI-004",
    "UI-005",
    "UI-006",
    "UI-007",
    "UI-008",
    "UI-009",
    "UI-010",
    "UI-011",
    "UI-012",
    "UI-013",
    "UI-014",
    "UI-015",
    "UI-016",
    "UI-017",
    "UI-018",
    "UI-019",
    "UI-020",
    "UI-021",
    "UI-022",
]


def main() -> int:
    return run_regression(TEST_IDS)


if __name__ == "__main__":
    raise SystemExit(main())
