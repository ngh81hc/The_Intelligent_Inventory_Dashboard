from pathlib import Path
from datetime import date
from functools import partial
import json
from unittest.mock import patch
import pytest
from streamlit.testing.v1 import AppTest
from data_layer.repositories import action_repository
from presentation import dashboard
ROOT = Path(__file__).resolve().parents[3]
VIN = 'TEST0000000000001'

@pytest.fixture
def storage(tmp_path, monkeypatch):
    path = tmp_path / 'actions.json'
    path.write_text('[]')
    monkeypatch.setattr(action_repository, 'get_actions', partial(action_repository.get_actions, path=path))
    monkeypatch.setattr(action_repository, 'upsert_action', partial(action_repository.upsert_action, path=path))
    with patch.object(dashboard, 'date') as clock:
        clock.today.return_value = date(2026, 12, 18)
        yield path

def launch():
    app = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=30).run()
    assert not app.exception
    return app

@pytest.mark.test_case(
    id='ST-001',
    requirements=('RQ-1-1', 'RQ-1-6', 'RQ-2-1', 'RQ-2-9', 'RQ-2-12', 'RQ-3-1', 'RQ-3-4', 'RQ-3-6'),
    objective='inventory workflow',
    acceptance_criteria='On launch, display 40 vehicle images. Toyota + Camry filters display two vehicles; adding More than 90 days displays one vehicle with Propose. Clear Filters restores all 40 images without an app exception.',
)
def test_inventory_workflow(storage):
    app = launch()
    assert len(app.get('image')) == 40
    app.selectbox(key='filter_make').select('Toyota').run()
    app.selectbox(key='filter_model').select('Camry').run()
    assert len(app.get('image')) == 2
    app.selectbox(key='filter_age').select('More than 90 days').run()
    assert len(app.get('image')) == 1
    assert app.button(key=f'edit_{VIN}').label == 'Propose'
    app.button(key='clear_filters').click().run()
    assert len(app.get('image')) == 40
    assert not app.exception

@pytest.mark.test_case(
    id='ST-002',
    requirements=('RQ-1-3', 'RQ-1-4', 'RQ-2-1', 'RQ-2-8', 'RQ-3-2', 'RQ-3-3', 'RQ-3-8', 'RQ-3-9'),
    objective='action workflow new session',
    acceptance_criteria='Save Promote vehicle to action storage; a new app session displays Edit and preselects the saved action. Change it to Reduce price; storage contains exactly the selected VIN and new action. Inventory JSON bytes remain unchanged and no app exception occurs.',
)
def test_action_workflow_new_session(storage):
    inventory = ROOT / 'data_layer/storage/inventory.json'
    original = inventory.read_bytes()
    app = launch()
    app.button(key=f'edit_{VIN}').click().run()
    app.selectbox(key=f'draft_action_{VIN}').select('Promote vehicle').run()
    app.button(key=f'save_{VIN}').click().run()
    assert json.loads(storage.read_text())[0]['proposed_action'] == 'Promote vehicle'
    app = launch()
    assert app.button(key=f'edit_{VIN}').label == 'Edit'
    app.button(key=f'edit_{VIN}').click().run()
    assert app.selectbox(key=f'draft_action_{VIN}').value == 'Promote vehicle'
    app.selectbox(key=f'draft_action_{VIN}').select('Reduce price').run()
    app.button(key=f'save_{VIN}').click().run()
    assert [(r['vin'],r['proposed_action']) for r in json.loads(storage.read_text())] == [(VIN,'Reduce price')]
    assert inventory.read_bytes() == original
    assert not app.exception

@pytest.mark.test_case(
    id='ST-003',
    requirements=('RQ-2-1', 'RQ-3-7'),
    objective='corrupt storage recovery',
    acceptance_criteria='With malformed action JSON, display a warning and all 40 inventory images; the malformed file stays unchanged. After replacing the corrupt file with an empty action list and starting a new session, Propose is available and no warning remains.',
)
def test_corrupt_storage_recovery(storage):
    storage.write_text('invalid json')
    app = launch()
    assert app.warning
    assert len(app.get('image')) == 40
    assert storage.read_text() == 'invalid json'
    storage.write_text('[]')
    app = launch()
    assert app.button(key=f'edit_{VIN}').label == 'Propose'
    assert not app.warning
