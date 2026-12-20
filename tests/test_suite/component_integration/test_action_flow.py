"""DF-02.1/02.2: real management and repository with isolated storage."""
import json
from datetime import datetime, timedelta
from unittest.mock import patch
import pytest
from business_logic.action_management import save_action, retrieve_actions
from data_layer.repositories import action_repository as repo

@pytest.fixture
def store(tmp_path):
    path = tmp_path / 'actions.json'
    read, write = repo.get_actions, repo.upsert_action
    with patch.object(repo, 'get_actions', side_effect=lambda vins=None, path=path: read(vins, path)), patch.object(repo, 'upsert_action', side_effect=lambda record: write(record, path)):
        yield path

@pytest.mark.test_case(
    id='CIT-016',
    requirements=('RQ-1-4', 'RQ-2-4', 'RQ-2-6', 'RQ-2-8', 'RQ-3-3', 'RQ-3-7'),
    objective='Create and update persisted actions',
    acceptance_criteria='Two VINs persist independently; update replaces only the selected VIN and timestamps are UTC.',
)
def test_create_update_retrieve(store):
    assert retrieve_actions() == []
    assert save_action('A', 'Promote')['success']
    assert save_action('B', 'Discount')['success']
    assert save_action('A', 'Review')['success']
    records = {r['vin']: r for r in retrieve_actions()}
    assert len(json.loads(store.read_text())) == 2
    assert records['A']['proposed_action'] == 'Review'
    assert records['B']['proposed_action'] == 'Discount'
    assert retrieve_actions(['A']) == [records['A']]
    assert all(datetime.fromisoformat(r['updated_at']).utcoffset() == timedelta(0) for r in records.values())

@pytest.mark.test_case(
    id='CIT-017',
    requirements=('RQ-2-4', 'RQ-2-6', 'RQ-2-8', 'RQ-3-3'),
    objective='Reject invalid input and persist explicit blank',
    acceptance_criteria='Invalid input leaves storage unchanged; explicit blank persists.',
)
def test_invalid_and_blank(store):
    assert save_action('A', 'Promote')['success']
    before = store.read_bytes()
    for vin, action in [('', 'Review'), ('A', None), ('A', '  ')]:
        assert not save_action(vin, action)['success']
        assert store.read_bytes() == before
    assert save_action('A', '')['success']
    assert retrieve_actions(['A'])[0]['proposed_action'] == ''

@pytest.mark.test_case(
    id='CIT-018',
    requirements=('RQ-2-4', 'RQ-2-6', 'RQ-2-8', 'RQ-3-3'),
    objective='Handle malformed storage and recover',
    acceptance_criteria='Save fails without overwriting malformed bytes; retrieval raises; repaired storage accepts save.',
)
def test_failure_recovery(store):
    store.write_text('{broken', encoding='utf-8')
    before = store.read_bytes()
    assert not save_action('A', 'Review')['success']
    assert store.read_bytes() == before
    with pytest.raises(json.JSONDecodeError):
        retrieve_actions()
    store.write_text('[]', encoding='utf-8')
    assert save_action('A', 'Review')['success']
    assert retrieve_actions(['A'])[0]['proposed_action'] == 'Review'
