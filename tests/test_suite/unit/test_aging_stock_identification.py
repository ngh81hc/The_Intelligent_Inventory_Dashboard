"""Core unit tests for the approved stock-age and aging business rules."""

import pytest
from datetime import date
import unittest

from business_logic.aging_stock_identification import (
    analyze_aging,
    calculate_stock_age,
)


class TestAgingStockIdentification(unittest.TestCase):
    REFERENCE_DATE = date(2026, 12, 18)

    @pytest.mark.test_case(
        id='UT-017',
        requirements=('RQ-1-2', 'RQ-2-3'),
        objective='stock age is elapsed calendar days',
        acceptance_criteria='At the fixed reference date of 18 Dec 2026, the four arrival dates produce exactly 0, 1, 90 and 91 days.',
    )
    def test_stock_age_is_elapsed_calendar_days(self):
        cases = [
            ("2026-12-18", 0),
            ("2026-12-17", 1),
            ("2026-09-19", 90),
            ("2026-09-18", 91),
        ]
        for arrival_date, expected_days in cases:
            with self.subTest(arrival_date=arrival_date):
                self.assertEqual(
                    calculate_stock_age(arrival_date, self.REFERENCE_DATE),
                    expected_days,
                )

    @pytest.mark.test_case(
        id='UT-014',
        requirements=('RQ-1-2', 'RQ-2-3'),
        objective='aging boundary is strictly greater than 90 days',
        acceptance_criteria='Return ages and flags for all three VINs: 89 days = non-aging; 90 days = non-aging; 91 days = aging.',
    )
    def test_aging_boundary_is_strictly_greater_than_90_days(self):
        records = [
            {"vin": "VIN-89", "arrival_date": "2026-09-20"},
            {"vin": "VIN-90", "arrival_date": "2026-09-19"},
            {"vin": "VIN-91", "arrival_date": "2026-09-18"},
        ]
        results = analyze_aging(records, self.REFERENCE_DATE)
        self.assertEqual(
            {row["vin"]: (row["stock_age"], row["is_aging"]) for row in results},
            {"VIN-89": (89, False), "VIN-90": (90, False), "VIN-91": (91, True)},
        )

    @pytest.mark.test_case(
        id='UT-015',
        requirements=('RQ-1-2', 'RQ-2-3'),
        objective='aging is recalculated on demand',
        acceptance_criteria='Recalculate the same vehicle for consecutive reference dates: 90 days/non-aging becomes 91 days/aging.',
    )
    def test_aging_is_recalculated_on_demand(self):
        records = [{"vin": "VIN-90", "arrival_date": "2026-09-19"}]
        before = analyze_aging(records, date(2026, 12, 18))
        after = analyze_aging(records, date(2026, 12, 19))
        self.assertEqual((before[0]["stock_age"], before[0]["is_aging"]), (90, False))
        self.assertEqual((after[0]["stock_age"], after[0]["is_aging"]), (91, True))

    @pytest.mark.test_case(
        id='UT-016',
        requirements=('RQ-2-3',),
        objective='empty inventory returns no aging results',
        acceptance_criteria='Analyzing an empty inventory returns an empty list.',
    )
    def test_empty_inventory_returns_no_aging_results(self):
        self.assertEqual(analyze_aging([], self.REFERENCE_DATE), [])


if __name__ == "__main__":
    unittest.main()
