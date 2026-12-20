"""Unit tests for inventory KPI calculations."""

import unittest
from business_logic.inventory_management import get_inventory_summary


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
