from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tests.utils._test_reporting import TestCaseSpec, execute_suite
PROJECT_ROOT = Path(__file__).resolve().parents[2]
CASES = [
    TestCaseSpec('ST-001', 'tests/test_suite/system/test_workflows.py::test_inventory_workflow', 'inventory workflow', "assert len(app.get('image')) == 40 ; assert len(app.get('image')) == 2 ; assert len(app.get('image')) == 1 ; assert app.button(key=f'edit_{VIN}').label == 'Propose' ; assert len(app.get('image')) == 40 ; assert not app.exception"),
    TestCaseSpec('ST-002', 'tests/test_suite/system/test_workflows.py::test_action_workflow_new_session', 'action workflow new session', "assert json.loads(storage.read_text())[0]['proposed_action'] == 'Promote vehicle' ; assert app.button(key=f'edit_{VIN}').label == 'Edit' ; assert app.selectbox(key=f'draft_action_{VIN}').value == 'Promote vehicle' ; assert [(r['vin'], r['proposed_action']) for r in json.loads(storage.read_text())] == [(VIN, 'Reduce price')] ; assert inventory.read_bytes() == original ; assert not app.exception"),
    TestCaseSpec('ST-003', 'tests/test_suite/system/test_workflows.py::test_corrupt_storage_recovery', 'corrupt storage recovery', "assert app.warning ; assert len(app.get('image')) == 40 ; assert storage.read_text() == 'invalid json' ; assert app.button(key=f'edit_{VIN}').label == 'Propose' ; assert not app.warning"),
]
if __name__ == "__main__":
    raise SystemExit(execute_suite(PROJECT_ROOT, CASES, 'system', 'ST', 'System Test', 'System Test Summary Report', selectors=["tests/test_suite/system"]))
