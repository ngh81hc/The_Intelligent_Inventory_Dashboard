"""Streamlit smoke tests for the image-reference enhancement."""
import pytest
from pathlib import Path
import unittest
from unittest.mock import patch

try:
    from streamlit.testing.v1 import AppTest
except ImportError:
    AppTest = None


APP_PATH = Path(__file__).resolve().parents[3] / "app.py"


@unittest.skipIf(AppTest is None, "Streamlit is required for UI smoke tests")
class TestDashboardVehicleImages(unittest.TestCase):

    @pytest.mark.test_case(
        id='UI-021',
        requirements=('RQ-1-1', 'RQ-2-1', 'RQ-2-11', 'RQ-3-1', 'RQ-3-5'),
        objective='all images and make filter',
        acceptance_criteria='The dashboard renders 40 images initially and four after the selected make filter, with the correct result count and no exceptions.',
    )
    def test_all_images_and_make_filter(self):
        app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.get("image")), 40)

        app.selectbox(key="filter_make").select("Nissan").run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.get("image")), 4)
        self.assertTrue(any(
            "4 vehicle(s) found" in caption.value for caption in app.caption
        ))

    @pytest.mark.test_case(
        id='UI-022',
        requirements=('RQ-2-1', 'RQ-2-11', 'RQ-3-5'),
        objective='missing or unreadable images are nonfatal',
        acceptance_criteria='The dashboard displays 37 available images and three fallback notices for 40 stock units; inventory KPI stays 40 and no exception occurs.',
    )
    def test_missing_or_unreadable_images_are_nonfatal(self):
        from data_layer.repositories import inventory_repository
        from presentation import dashboard

        original_resolver = inventory_repository.resolve_image_reference
        original_render = dashboard.st.image

        def mock_resolver(reference, storage_dir, vin="unknown"):
            if reference == "vehicle_images/bmw_x3.jpg":
                return None
            return original_resolver(reference, storage_dir, vin)

        def mock_image(path, *args, **kwargs):
            if Path(path).name == "nissan_qashqai.jpg":
                raise OSError("simulated unreadable image")
            return original_render(path, *args, **kwargs)

        with patch.object(
            inventory_repository, "resolve_image_reference", side_effect=mock_resolver
        ), patch.object(dashboard.st, "image", side_effect=mock_image):
            app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()

        self.assertFalse(app.exception)
        self.assertEqual(len(app.get("image")), 37)
        self.assertEqual(
            len([notice for notice in app.info if notice.value == "Image unavailable"]),
            3
        )
        # The overall count is displayed once in the KPI card, not
        # repeated in the unfiltered list header.
        self.assertEqual(next(m.value for m in app.metric if m.label == "Total Inventory"), "40")
        self.assertFalse(any("40 vehicle(s) found" in c.value for c in app.caption))
        self.assertFalse(any("Vehicle images are illustrative" in c.value for c in app.caption))


if __name__ == "__main__":
    unittest.main()
