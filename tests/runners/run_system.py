from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tests.utils._test_reporting import TestCaseSpec, execute_suite
PROJECT_ROOT = Path(__file__).resolve().parents[2]
CASES = [
    TestCaseSpec('ST-001', 'tests/test_suite/system/test_workflows.py::test_inventory_workflow', 'inventory workflow', 'On launch, display 40 vehicle images. Toyota + Camry filters display two vehicles; adding More than 90 days displays one vehicle with Propose. Clear Filters restores all 40 images without an app exception.'),
    TestCaseSpec('ST-002', 'tests/test_suite/system/test_workflows.py::test_action_workflow_new_session', 'action workflow new session', 'Save Promote vehicle to action storage; a new app session displays Edit and preselects the saved action. Change it to Reduce price; storage contains exactly the selected VIN and new action. Inventory JSON bytes remain unchanged and no app exception occurs.'),
    TestCaseSpec('ST-003', 'tests/test_suite/system/test_workflows.py::test_corrupt_storage_recovery', 'corrupt storage recovery', 'With malformed action JSON, display a warning and all 40 inventory images; the malformed file stays unchanged. After replacing the corrupt file with an empty action list and starting a new session, Propose is available and no warning remains.'),
]
if __name__ == "__main__":
    raise SystemExit(execute_suite(PROJECT_ROOT, CASES, 'system', 'ST', 'System Test', 'System Test Summary Report', selectors=["tests/test_suite/system"]))
