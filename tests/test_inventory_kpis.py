"""Unit and UI-integration tests for overall inventory KPI cards."""

from datetime import date
import unittest
from unittest.mock import patch
from pathlib import Path

from streamlit.testing.v1 import AppTest

from business_logic.inventory_management import get_inventory_summary
from presentation import dashboard


APP_PATH = Path(__file__).resolve().parents[1] / "app.py"


class TestInventoryKPIs(unittest.TestCase):
    def test_mixed_inventory_counts_and_rate(self):
        vehicles = [{"is_aging": True}, {"is_aging": False}, {"is_aging": False}]
        summary = get_inventory_summary(vehicles)
        self.assertEqual(summary["total_count"], 3)
        self.assertEqual(summary["aging_count"], 1)
        self.assertEqual(summary["non_aging_count"], 2)
        self.assertAlmostEqual(summary["aging_rate"], 100 / 3)

    def test_all_aging_inventory_has_100_percent_rate(self):
        self.assertEqual(
            get_inventory_summary([{"is_aging": True}] * 2),
            {"total_count": 2, "aging_count": 2, "non_aging_count": 0, "aging_rate": 100.0},
        )

    def test_no_aging_inventory_has_zero_percent_rate(self):
        self.assertEqual(
            get_inventory_summary([{"is_aging": False}] * 2),
            {"total_count": 2, "aging_count": 0, "non_aging_count": 2, "aging_rate": 0.0},
        )

    def test_empty_inventory_avoids_division_by_zero(self):
        self.assertEqual(
            get_inventory_summary([]),
            {"total_count": 0, "aging_count": 0, "non_aging_count": 0, "aging_rate": 0.0},
        )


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

    def test_empty_inventory_shows_zero_kpis(self):
        self.repository.return_value = []
        app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
        self.assert_metrics(app, {"Total Inventory": "0", "Aging Stock": "0",
                                  "Non-aging Stock": "0", "Aging Rate": "0.0%"})
        self.assertTrue(any("No vehicles match" in info.value for info in app.info))

    def test_retrieval_failure_does_not_show_misleading_zero_kpis(self):
        self.repository.side_effect = OSError("inventory unavailable")
        app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.metric), 0)
        self.assertTrue(any("Unable to retrieve inventory data" in e.value for e in app.error))


if __name__ == "__main__":
    unittest.main()
