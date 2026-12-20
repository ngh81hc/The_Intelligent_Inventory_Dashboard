"""Unit tests for inventory KPI calculations."""

import unittest
from business_logic.inventory_management import get_inventory_summary


class TestInventoryKPIs(unittest.TestCase):
    def test_mixed_inventory_counts_and_rate(self):
        # Acceptance Criteria:
        #   For three vehicles with one aging, return total=3, aging=1, non-aging=2 and aging rate=100/3
        #   percent.
        vehicles = [{"is_aging": True}, {"is_aging": False}, {"is_aging": False}]
        summary = get_inventory_summary(vehicles)
        self.assertEqual(summary["total_count"], 3)
        self.assertEqual(summary["aging_count"], 1)
        self.assertEqual(summary["non_aging_count"], 2)
        self.assertAlmostEqual(summary["aging_rate"], 100 / 3)

    def test_all_aging_inventory_has_100_percent_rate(self):
        # Acceptance Criteria:
        #   For two aging vehicles, return total=2, aging=2, non-aging=0 and aging rate=100%.
        self.assertEqual(
            get_inventory_summary([{"is_aging": True}] * 2),
            {"total_count": 2, "aging_count": 2, "non_aging_count": 0, "aging_rate": 100.0},
        )

    def test_no_aging_inventory_has_zero_percent_rate(self):
        # Acceptance Criteria:
        #   For two non-aging vehicles, return total=2, aging=0, non-aging=2 and aging rate=0%.
        self.assertEqual(
            get_inventory_summary([{"is_aging": False}] * 2),
            {"total_count": 2, "aging_count": 0, "non_aging_count": 2, "aging_rate": 0.0},
        )

    def test_empty_inventory_avoids_division_by_zero(self):
        # Acceptance Criteria:
        #   For empty inventory, return total=0, aging=0, non-aging=0 and aging rate=0%, without division by
        #   zero.
        self.assertEqual(
            get_inventory_summary([]),
            {"total_count": 0, "aging_count": 0, "non_aging_count": 0, "aging_rate": 0.0},
        )
