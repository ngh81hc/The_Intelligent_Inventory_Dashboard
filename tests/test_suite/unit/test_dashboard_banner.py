"""Unit test for the dashboard banner fallback."""

import pytest
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from presentation import dashboard


class TestDashboardLayout(unittest.TestCase):
    @pytest.mark.test_case(
        id='UT-018',
        requirements=(),
        objective='banner falls back to safe wordmark for missing logo',
        acceptance_criteria='Render two fallback wordmarks for the two unique makes (Toyota and Future <Make>). Escape angle brackets in the make name; no raw <Make> markup remains.',
    )
    def test_banner_falls_back_to_safe_wordmark_for_missing_logo(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(dashboard, "BRAND_LOGO_DIR", Path(directory)):
                with patch.object(dashboard.st, "html") as render:
                    dashboard.render_dashboard_banner([
                        {"make": "Toyota"}, {"make": "Toyota"},
                        {"make": "Future <Make>"},
                    ])
        html = render.call_args.args[0]
        self.assertEqual(html.count("brand-wordmark"), 2)
        self.assertIn("Future &lt;Make&gt;", html)
        self.assertIn("Toyota", html)
        self.assertNotIn("<Make>", html)
