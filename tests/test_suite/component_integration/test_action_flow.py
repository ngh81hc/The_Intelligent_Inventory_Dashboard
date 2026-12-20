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

def test_invalid_and_blank(store):
    assert save_action('A', 'Promote')['success']
    before = store.read_bytes()
    for vin, action in [('', 'Review'), ('A', None), ('A', '  ')]:
        assert not save_action(vin, action)['success']
        assert store.read_bytes() == before
    assert save_action('A', '')['success']
    assert retrieve_actions(['A'])[0]['proposed_action'] == ''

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
