"""Unit tests for inventory KPI calculations."""

import pytest
import unittest
from business_logic.inventory_management import get_inventory_summary


class TestInventoryKPIs(unittest.TestCase):
    @pytest.mark.test_case(
        id='UT-074',
        requirements=(),
        objective='mixed inventory counts and rate',
        acceptance_criteria='For three vehicles with one aging, return total=3, aging=1, non-aging=2 and aging rate=100/3 percent.',
    )
    def test_mixed_inventory_counts_and_rate(self):
        vehicles = [{"is_aging": True}, {"is_aging": False}, {"is_aging": False}]
        summary = get_inventory_summary(vehicles)
        self.assertEqual(summary["total_count"], 3)
        self.assertEqual(summary["aging_count"], 1)
        self.assertEqual(summary["non_aging_count"], 2)
        self.assertAlmostEqual(summary["aging_rate"], 100 / 3)

    @pytest.mark.test_case(
        id='UT-072',
        requirements=(),
        objective='all aging inventory has 100 percent rate',
        acceptance_criteria='For two aging vehicles, return total=2, aging=2, non-aging=0 and aging rate=100%.',
    )
    def test_all_aging_inventory_has_100_percent_rate(self):
        self.assertEqual(
            get_inventory_summary([{"is_aging": True}] * 2),
            {"total_count": 2, "aging_count": 2, "non_aging_count": 0, "aging_rate": 100.0},
        )

    @pytest.mark.test_case(
        id='UT-075',
        requirements=(),
        objective='no aging inventory has zero percent rate',
        acceptance_criteria='For two non-aging vehicles, return total=2, aging=0, non-aging=2 and aging rate=0%.',
    )
    def test_no_aging_inventory_has_zero_percent_rate(self):
        self.assertEqual(
            get_inventory_summary([{"is_aging": False}] * 2),
            {"total_count": 2, "aging_count": 0, "non_aging_count": 2, "aging_rate": 0.0},
        )

    @pytest.mark.test_case(
        id='UT-073',
        requirements=(),
        objective='empty inventory avoids division by zero',
        acceptance_criteria='For empty inventory, return total=0, aging=0, non-aging=0 and aging rate=0%, without division by zero.',
    )
    def test_empty_inventory_avoids_division_by_zero(self):
        self.assertEqual(
            get_inventory_summary([]),
            {"total_count": 0, "aging_count": 0, "non_aging_count": 0, "aging_rate": 0.0},
        )
