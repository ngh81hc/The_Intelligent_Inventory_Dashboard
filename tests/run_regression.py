"""Execute only the explicitly selected core regression tests."""
import os
from pathlib import Path
import subprocess
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REGRESSION_TESTS = [
    # Unit (17)
    "tests/unit/test_action_management.py::TestActionManagement::test_retrieve_actions_by_vin",
    "tests/unit/test_action_management.py::TestActionManagement::test_invalid_vin_is_rejected_without_persistence",
    "tests/unit/test_action_management.py::TestActionManagement::test_unselected_or_invalid_action_is_rejected_without_persistence",
    "tests/unit/test_action_management.py::TestActionManagement::test_valid_action_is_saved_and_success_returned",
    "tests/unit/test_action_management.py::TestActionManagement::test_intentional_blank_action_is_saved",
    "tests/unit/test_action_management.py::TestActionManagement::test_persistence_error_returns_failure",
    "tests/unit/test_aging_stock_identification.py::TestAgingStockIdentification::test_stock_age_is_elapsed_calendar_days",
    "tests/unit/test_aging_stock_identification.py::TestAgingStockIdentification::test_aging_boundary_is_strictly_greater_than_90_days",
    "tests/unit/test_aging_stock_identification.py::TestAgingStockIdentification::test_aging_is_recalculated_on_demand",
    "tests/unit/test_aging_stock_identification.py::TestAgingStockIdentification::test_empty_inventory_returns_no_aging_results",
    "tests/unit/test_dashboard_banner.py::TestDashboardLayout::test_banner_falls_back_to_safe_wordmark_for_missing_logo",
    "tests/unit/test_inventory_kpis.py::TestInventoryKPIs::test_mixed_inventory_counts_and_rate",
    "tests/unit/test_inventory_kpis.py::TestInventoryKPIs::test_all_aging_inventory_has_100_percent_rate",
    "tests/unit/test_inventory_kpis.py::TestInventoryKPIs::test_no_aging_inventory_has_zero_percent_rate",
    "tests/unit/test_inventory_kpis.py::TestInventoryKPIs::test_empty_inventory_avoids_division_by_zero",
    "tests/unit/test_observability_unit.py::TestOperationTracing::test_exact_approved_header_and_started_field_order",
    "tests/unit/test_observability_unit.py::TestLogStorage::test_retention_worker_runs_even_without_application_activity",

    # Component (17)
    "tests/component/test_inventory_image_repository.py::TestVehicleImageReferences::test_all_mock_records_have_local_images",
    "tests/component/test_inventory_image_repository.py::TestVehicleImageReferences::test_missing_invalid_and_valid_references",
    "tests/component/test_observability_component.py::TestOperationTracing::test_user_details_are_whitelisted_and_escaped_in_blocks",
    "tests/component/test_observability_component.py::TestOperationTracing::test_readable_event_blocks_have_one_blank_line_and_trace_fields",
    "tests/component/test_observability_component.py::TestLogStorage::test_daily_readable_log_and_utc_rollover",
    "tests/component/test_observability_component.py::TestLogStorage::test_rotation_exact_utf8_limit_and_restart",
    "tests/component/test_observability_component.py::TestLogStorage::test_default_one_mib_rotation",
    "tests/component/test_observability_component.py::TestLogStorage::test_oversized_message_preserves_trace_fields",
    "tests/component/test_observability_component.py::TestLogStorage::test_rotation_does_not_append_to_legacy_or_occupied_paths",
    "tests/component/test_observability_component.py::TestLogStorage::test_retention_deletes_only_files_older_than_seven_days",
    "tests/component/test_observability_component.py::TestLogStorage::test_logging_configuration_is_idempotent",
    "tests/component/test_observability_component.py::TestLogStorage::test_write_failure_does_not_escape_handler",
    "tests/component/test_repositories.py::TestInventoryRepository::test_inventory_data_is_read_without_modifying_storage",
    "tests/component/test_repositories.py::TestActionRepository::test_missing_action_store_returns_empty_records",
    "tests/component/test_repositories.py::TestActionRepository::test_create_action_persists_record",
    "tests/component/test_repositories.py::TestActionRepository::test_update_action_by_vin_preserves_other_records",
    "tests/component/test_repositories.py::TestActionRepository::test_action_retrieval_filters_by_vin",

    # Component integration (15)
    "tests/component_integration/test_inventory_image_processing.py::TestVehicleImageReferences::test_image_reference_survives_aging_and_filtering",
    "tests/component_integration/test_inventory_image_processing.py::TestVehicleImageReferences::test_aging_boundary_unchanged",
    "tests/component_integration/test_inventory_image_processing.py::TestVehicleImageReferences::test_max_age_filter_preserves_references",
    "tests/component_integration/test_inventory_image_processing.py::TestVehicleImageReferences::test_missing_image_does_not_remove_vehicle",
    "tests/component_integration/test_inventory_management.py::TestInventoryManagement::test_inventory_enriches_all_records_by_vin",
    "tests/component_integration/test_inventory_management.py::TestInventoryManagement::test_make_and_model_filters_individually",
    "tests/component_integration/test_inventory_management.py::TestInventoryManagement::test_stock_age_filters_include_boundaries",
    "tests/component_integration/test_inventory_management.py::TestInventoryManagement::test_multiple_filters_are_combined",
    "tests/component_integration/test_inventory_management.py::TestInventoryManagement::test_no_match_and_empty_inventory",
    "tests/component_integration/test_observability_integration.py::TestOperationTracing::test_df01_traces_inventory_repository_aging_and_ui",
    "tests/component_integration/test_observability_integration.py::TestOperationTracing::test_df02_save_and_retrieve_have_distinct_ids_and_use_temp_storage",
    "tests/component_integration/test_observability_integration.py::TestOperationTracing::test_failed_validation_is_not_reported_as_success",
    "tests/component_integration/test_observability_integration.py::TestOperationTracing::test_inventory_io_failure_is_logged_and_context_is_reset",
    "tests/component_integration/test_observability_integration.py::TestOperationTracing::test_missing_image_warning_shares_the_inventory_correlation_id",
    "tests/component_integration/test_observability_integration.py::TestOperationTracing::test_request_and_related_log_scopes_restore_context_on_error",

    # Ui (22)
    "tests/ui/test_dashboard_actions.py::TestDashboardActions::test_action_interactions_do_not_reload_inventory_or_images",
    "tests/ui/test_dashboard_actions.py::TestDashboardActions::test_same_model_actions_are_independent_by_vin",
    "tests/ui/test_dashboard_actions.py::TestDashboardActions::test_same_model_can_have_different_action_eligibility",
    "tests/ui/test_dashboard_actions.py::TestDashboardActions::test_blank_action_changes_edit_to_propose_and_persists",
    "tests/ui/test_dashboard_actions.py::TestDashboardActions::test_action_display_for_non_aging_and_missing_actions",
    "tests/ui/test_dashboard_actions.py::TestDashboardActions::test_save_error_keeps_draft_and_does_not_persist",
    "tests/ui/test_dashboard_actions.py::TestDashboardActions::test_filtering_cancels_hidden_editor",
    "tests/ui/test_dashboard_kpis.py::TestDashboardKPIs::test_overall_kpis_stay_constant_when_vehicle_filters_change",
    "tests/ui/test_dashboard_kpis.py::TestDashboardKPIs::test_empty_inventory_shows_zero_kpis",
    "tests/ui/test_dashboard_kpis.py::TestDashboardKPIs::test_retrieval_failure_does_not_show_misleading_zero_kpis",
    "tests/ui/test_dashboard_layout.py::TestDashboardLayout::test_kpis_and_filters_are_outside_vehicle_scroll_container",
    "tests/ui/test_dashboard_layout.py::TestDashboardLayout::test_clear_filters_restores_all_vehicles_and_reset_widgets",
    "tests/ui/test_dashboard_layout.py::TestDashboardLayout::test_desktop_vehicle_list_has_positive_height_floor",
    "tests/ui/test_dashboard_layout.py::TestDashboardLayout::test_sidebar_links_target_existing_sections",
    "tests/ui/test_dashboard_layout.py::TestDashboardLayout::test_banner_uses_all_unique_makes_and_is_independent_of_filters",
    "tests/ui/test_dashboard_observability.py::TestOperationTracing::test_corrupt_image_warning_tracks_displayed_inventory_request",
    "tests/ui/test_dashboard_observability.py::TestOperationTracing::test_user_interactions_and_system_operations_share_correlation_id",
    "tests/ui/test_dashboard_observability.py::TestOperationTracing::test_failed_ui_save_logs_failure_and_retains_draft",
    "tests/ui/test_dashboard_observability.py::TestOperationTracing::test_filter_log_records_actual_model_reset",
    "tests/ui/test_dashboard_observability.py::TestOperationTracing::test_repeated_draft_selection_and_blank_save_are_logged_accurately",
    "tests/ui/test_dashboard_vehicle_images.py::TestDashboardVehicleImages::test_all_images_and_make_filter",
    "tests/ui/test_dashboard_vehicle_images.py::TestDashboardVehicleImages::test_missing_or_unreadable_images_are_nonfatal",

]


def main() -> int:
    """Run the manifest from the project root with dedicated test logs."""
    environment = os.environ.copy()
    environment["DASHBOARD_LOG_DIR"] = str(PROJECT_ROOT / "tests" / "logs")
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", *REGRESSION_TESTS],
        cwd=PROJECT_ROOT,
        env=environment,
        check=False,
    )
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
