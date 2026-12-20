"""UI tests for dashboard KPI behavior."""

import pytest
from datetime import date
import unittest
from unittest.mock import patch
from pathlib import Path
from streamlit.testing.v1 import AppTest
from presentation import dashboard


APP_PATH = Path(__file__).resolve().parents[3] / "app.py"


class TestDashboardKPIs(unittest.TestCase):
    def setUp(self):
        date_patch = patch.object(dashboard, "date")
        date_mock = date_patch.start()
        date_mock.today.return_value = date(2026, 12, 18)
        self.addCleanup(date_patch.stop)

        # Synthetic, independent data: stock ages are 91, 100, 90 and 30 days.
        self.records = [
            {"vin": "KPI-1", "make": "Toyota", "model": "Camry", "year": 2025,
             "arrival_date": "2026-09-18", "price": 28000},
            {"vin": "KPI-2", "make": "Nissan", "model": "Altima", "year": 2025,
             "arrival_date": "2026-09-09", "price": 26000},
            {"vin": "KPI-3", "make": "Toyota", "model": "Corolla", "year": 2026,
             "arrival_date": "2026-09-19", "price": 22000},
            {"vin": "KPI-4", "make": "Honda", "model": "Civic", "year": 2026,
             "arrival_date": "2026-11-18", "price": 24000},
        ]
        repository_patch = patch(
            "business_logic.inventory_management.get_vehicles",
            return_value=self.records,
        )
        self.repository = repository_patch.start()
        self.addCleanup(repository_patch.stop)

        actions_patch = patch.object(dashboard, "retrieve_actions", return_value=[])
        actions_patch.start()
        self.addCleanup(actions_patch.stop)

    def assert_metrics(self, app, expected):
        self.assertFalse(app.exception)
        self.assertEqual({m.label: m.value for m in app.metric}, expected)

    @pytest.mark.test_case(
        id='UI-008',
        requirements=('RQ-1-1', 'RQ-2-1'),
        objective='overall kpis stay constant when vehicle filters change',
        acceptance_criteria='Overall metrics remain unchanged across make/model/age and no-match filters; the initial inventory loads once and filtered record counts match.',
    )
    def test_overall_kpis_stay_constant_when_vehicle_filters_change(self):
        expected = {"Total Inventory": "4", "Aging Stock": "2",
                    "Non-aging Stock": "2", "Aging Rate": "50.0%"}
        app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
        self.assert_metrics(app, expected)
        self.assertEqual(self.repository.call_count, 1)
        self.assertFalse(any(b.label == "Refresh Inventory" for b in app.button))
        self.assertFalse(any("Monitor vehicle inventory" in c.value for c in app.caption))

        app.selectbox(key="filter_make").select("Toyota").run()
        self.assert_metrics(app, expected)
        self.assertTrue(any("2 vehicle(s) found" in c.value for c in app.caption))

        app.selectbox(key="filter_age").select("More than 90 days").run()
        self.assert_metrics(app, expected)
        self.assertTrue(any("1 vehicle(s) found" in c.value for c in app.caption))

        app.selectbox(key="filter_model").select("Corolla").run()
        self.assert_metrics(app, expected)
        self.assertTrue(any("No vehicles match" in info.value for info in app.info))

    @pytest.mark.test_case(
        id='UI-009',
        requirements=(),
        objective='empty inventory shows zero kpis',
        acceptance_criteria='All counts are zero, aging rate is 0.0% and the empty-inventory message is displayed.',
    )
    def test_empty_inventory_shows_zero_kpis(self):
        self.repository.return_value = []
        app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
        self.assert_metrics(app, {"Total Inventory": "0", "Aging Stock": "0",
                                  "Non-aging Stock": "0", "Aging Rate": "0.0%"})
        self.assertTrue(any("No vehicles match" in info.value for info in app.info))

    @pytest.mark.test_case(
        id='UI-010',
        requirements=(),
        objective='retrieval failure does not show misleading zero kpis',
        acceptance_criteria='Display the retrieval error, render no KPI metrics and avoid an unhandled application exception.',
    )
    def test_retrieval_failure_does_not_show_misleading_zero_kpis(self):
        self.repository.side_effect = OSError("inventory unavailable")
        app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.metric), 0)
        self.assertTrue(any("Unable to retrieve inventory data" in e.value for e in app.error))
