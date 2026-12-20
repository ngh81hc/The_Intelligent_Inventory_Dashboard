"""UI behavior and structural layout regression checks."""

import pytest
from datetime import date
from pathlib import Path
import re
import json
import unittest
from unittest.mock import patch
from presentation import dashboard
from streamlit.testing.v1 import AppTest


APP_PATH = Path(__file__).resolve().parents[3] / "app.py"


class TestDashboardLayout(unittest.TestCase):
    @pytest.mark.test_case(
        id='UI-011',
        requirements=(),
        objective='kpis and filters are outside vehicle scroll container',
        acceptance_criteria='The native inventory container has positive fixed height and 40 images, KPI panel has four metrics, and three filters plus Clear Filters are outside the vehicle list.',
    )
    def test_kpis_and_filters_are_outside_vehicle_scroll_container(self):
        app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
        self.assertFalse(app.exception)

        def get_section(key):
            return next(block for block in app.get("flex_container")
                        if block.proto.id.endswith(f"-{key}"))

        kpis = get_section("kpi_cards")
        controls = get_section("inventory_header")
        vehicle_list = get_section("vehicle_list")

        # Use a native fixed-height scroll container in the UI, instead
        # of rendering static HTML or wrapping all dashboard content.
        self.assertGreater(vehicle_list.proto.height_config.pixel_height, 0)
        self.assertEqual(len(kpis.get("metric")), 4)
        self.assertEqual(len(kpis.get("progress")), 0)
        self.assertEqual(len(get_section("overview_panel").get("metric")), 4)
        self.assertEqual(len(get_section("inventory_panel").get("image")), 40)
        self.assertEqual(len(controls.get("selectbox")), 3)
        self.assertEqual(controls.get("button")[0].key, "clear_filters")
        self.assertEqual(len(vehicle_list.get("image")), 40)
        self.assertEqual(len(vehicle_list.get("metric")), 0)
        self.assertEqual(len(vehicle_list.get("selectbox")), 0)
        self.assertFalse(any("40 vehicle(s) found" in c.value for c in app.caption))

    @pytest.mark.test_case(
        id='UI-012',
        requirements=('RQ-1-1', 'RQ-2-1'),
        objective='clear filters restores all vehicles and reset widgets',
        acceptance_criteria='Clear Filters resets all three widgets to All, restores all 40 images and preserves overall KPI values without exceptions.',
    )
    def test_clear_filters_restores_all_vehicles_and_reset_widgets(self):
        date_patch = patch.object(dashboard, "date")
        fixed_date = date_patch.start()
        self.addCleanup(date_patch.stop)
        fixed_date.today.return_value = date(2026, 12, 18)
        app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
        original_metrics = {metric.label: metric.value for metric in app.metric}

        app.selectbox(key="filter_make").select("Toyota").run()
        app.selectbox(key="filter_model").select("Corolla").run()
        app.selectbox(key="filter_age").select("More than 90 days").run()

        self.assertFalse(app.exception)
        self.assertTrue(any("No vehicles match" in info.value for info in app.info))
        app.button(key="clear_filters").click().run()

        self.assertFalse(app.exception)
        for key in ("filter_make", "filter_model", "filter_age"):
            self.assertEqual(app.selectbox(key=key).value, "All")
        self.assertEqual(len(app.get("image")), 40)
        self.assertEqual({metric.label: metric.value for metric in app.metric}, original_metrics)

    @pytest.mark.test_case(
        id='UI-013',
        requirements=(),
        objective='desktop vehicle list has positive height floor',
        acceptance_criteria='The desktop stylesheet has a 260px minimum height and a positive clamp expression; no zero-height rule is present.',
    )
    def test_desktop_vehicle_list_has_positive_height_floor(self):
        # AppTest cannot evaluate browser layout. This targeted stylesheet
        # guard catches the exact zero-height regression from the previous
        # desktop sizing approach; it complements browser verification.
        css = (APP_PATH.parent / "presentation" / "styles.css").read_text(encoding="utf-8")
        css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
        desktop_rules = css.split("@media (min-width: 1000px) and (min-height: 650px)", 1)[1]
        desktop_rules = desktop_rules.split("@media (max-width:", 1)[0]
        self.assertRegex(desktop_rules, r"--vehicle-list-height:\s*clamp\(260px,")
        self.assertRegex(desktop_rules, r"min-height:\s*260px\s*!important")
        self.assertNotRegex(desktop_rules, r"(?<![-\w])height:\s*0(?:px)?\s*(?:!important)?;")

    @pytest.mark.test_case(
        id='UI-014',
        requirements=(),
        objective='sidebar links target existing sections',
        acceptance_criteria='Overview and Inventory links match existing section IDs; Statistics and Settings are disabled; redundant Vehicle Inventory title is absent.',
    )
    def test_sidebar_links_target_existing_sections(self):
        app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
        self.assertFalse(app.exception)
        sidebar_html = "".join(item.proto.body for item in app.sidebar.get("html"))
        self.assertIn('href="#overview"', sidebar_html)
        self.assertIn('href="#vehicle-inventory"', sidebar_html)
        for name in ("Statistics", "Settings"):
            self.assertRegex(sidebar_html, rf'<button[^>]*disabled[^>]*title="{name}[^"]*"')
        page_html = "".join(item.proto.body for item in app.get("html"))
        self.assertIn('class="dashboard-banner" id="overview"', page_html)
        self.assertIn('class="inventory-column-header" id="vehicle-inventory"', page_html)
        self.assertNotIn("Vehicle Inventory", [header.value for header in app.subheader])

    @pytest.mark.test_case(
        id='UI-015',
        requirements=(),
        objective='banner uses all unique makes and is independent of filters',
        acceptance_criteria='The banner contains one logo per expected make in the expected order and retains the same make list after filtering.',
    )
    def test_banner_uses_all_unique_makes_and_is_independent_of_filters(self):
        fixture = json.loads((APP_PATH.parent / "data_layer/storage/inventory.json").read_text())
        expected = sorted({vehicle["make"] for vehicle in fixture})
        app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()

        def banner_html():
            return next(item.proto.body for item in app.get("html")
                        if 'class="dashboard-banner"' in item.proto.body)

        self.assertEqual(re.findall(r'<img[^>]+alt="([^"]+)"', banner_html()), expected)
        self.assertEqual(banner_html().count("data:image/svg+xml;base64,"), len(expected))
        app.selectbox(key="filter_make").select("BMW").run()
        self.assertFalse(app.exception)
        self.assertEqual(re.findall(r'<img[^>]+alt="([^"]+)"', banner_html()), expected)
