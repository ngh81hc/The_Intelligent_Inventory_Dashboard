"""Execute only the explicitly selected core regression tests."""
from pathlib import Path

import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tests.utils._test_reporting import TestCaseSpec as RegressionCase, execute_suite

PROJECT_ROOT = Path(__file__).resolve().parents[2]


# Stable IDs are assigned once; preserve them when updating the selected suite.
REGRESSION_CASES = [
    # Unit
    RegressionCase(
        "REG-001",
        'tests/test_suite/unit/test_action_management.py::TestActionManagement::test_retrieve_actions_by_vin',
        'Retrieve actions by VIN',
        'Return the expected action list and call the repository once with the requested VIN.',
    ),
    RegressionCase(
        "REG-002",
        'tests/test_suite/unit/test_action_management.py::TestActionManagement::test_invalid_vin_is_rejected_without_persistence',
        'Reject invalid VIN input',
        'None, empty, whitespace-only and non-string VINs return failure with no record; persistence is not called.',
    ),
    RegressionCase(
        "REG-003",
        'tests/test_suite/unit/test_action_management.py::TestActionManagement::test_unselected_or_invalid_action_is_rejected_without_persistence',
        'Reject missing or invalid action input',
        'None, whitespace-only text and non-string actions return failure with no record; persistence is not called.',
    ),
    RegressionCase(
        "REG-004",
        'tests/test_suite/unit/test_action_management.py::TestActionManagement::test_valid_action_is_saved_and_success_returned',
        'Save a valid proposed action',
        'Return success with the correct VIN, selected action and timezone-aware timestamp; persist exactly that record once.',
    ),
    RegressionCase(
        "REG-005",
        'tests/test_suite/unit/test_action_management.py::TestActionManagement::test_intentional_blank_action_is_saved',
        'Save an explicit blank action',
        'Return success with an empty action, correct VIN and timezone-aware timestamp; persist exactly that record once.',
    ),
    RegressionCase(
        "REG-006",
        'tests/test_suite/unit/test_action_management.py::TestActionManagement::test_persistence_error_returns_failure',
        'Handle persistence errors',
        'An OSError or ValueError during persistence returns failure, no record and a non-empty message.',
    ),
    RegressionCase(
        "REG-007",
        'tests/test_suite/unit/test_aging_stock_identification.py::TestAgingStockIdentification::test_stock_age_is_elapsed_calendar_days',
        'Calculate elapsed stock age',
        'The selected arrival dates produce exactly 0, 1, 90 and 91 days.',
    ),
    RegressionCase(
        "REG-008",
        'tests/test_suite/unit/test_aging_stock_identification.py::TestAgingStockIdentification::test_aging_boundary_is_strictly_greater_than_90_days',
        'Verify aging boundary',
        'Vehicles aged 89 and 90 days are non-aging; a vehicle aged 91 days is aging.',
    ),
    RegressionCase(
        "REG-009",
        'tests/test_suite/unit/test_aging_stock_identification.py::TestAgingStockIdentification::test_aging_is_recalculated_on_demand',
        'Recalculate aging on demand',
        'For the same arrival date, age/status changes from 90 days/non-aging to 91 days/aging on the next date.',
    ),
    RegressionCase(
        "REG-010",
        'tests/test_suite/unit/test_aging_stock_identification.py::TestAgingStockIdentification::test_empty_inventory_returns_no_aging_results',
        'Handle an empty inventory',
        'Aging analysis of an empty list returns an empty list.',
    ),
    RegressionCase(
        "REG-011",
        'tests/test_suite/unit/test_dashboard_banner.py::TestDashboardLayout::test_banner_falls_back_to_safe_wordmark_for_missing_logo',
        'Provide safe wordmarks when logos are missing',
        'Two wordmarks are displayed; Toyota is present and angle brackets in the other make name are HTML-escaped.',
    ),
    RegressionCase(
        "REG-012",
        'tests/test_suite/unit/test_inventory_kpis.py::TestInventoryKPIs::test_mixed_inventory_counts_and_rate',
        'Calculate mixed-inventory KPIs',
        'Three records produce one aging, two non-aging and an aging rate of 100/3 percent.',
    ),
    RegressionCase(
        "REG-013",
        'tests/test_suite/unit/test_inventory_kpis.py::TestInventoryKPIs::test_all_aging_inventory_has_100_percent_rate',
        'Calculate all-aging KPIs',
        'Two aging records produce total 2, aging 2, non-aging 0 and rate 100%.',
    ),
    RegressionCase(
        "REG-014",
        'tests/test_suite/unit/test_inventory_kpis.py::TestInventoryKPIs::test_no_aging_inventory_has_zero_percent_rate',
        'Calculate non-aging KPIs',
        'Two non-aging records produce total 2, aging 0, non-aging 2 and rate 0%.',
    ),
    RegressionCase(
        "REG-015",
        'tests/test_suite/unit/test_inventory_kpis.py::TestInventoryKPIs::test_empty_inventory_avoids_division_by_zero',
        'Handle empty-inventory KPIs',
        'An empty list returns zero total, aging, non-aging and rate without division by zero.',
    ),
    RegressionCase(
        "REG-016",
        'tests/test_suite/unit/test_observability_unit.py::TestOperationTracing::test_exact_approved_header_and_started_field_order',
        'Verify exact log header and field order',
        'The formatted STARTED block matches the approved UTC timestamp, severity, flow, component and ordered fields exactly.',
    ),
    RegressionCase(
        "REG-017",
        'tests/test_suite/unit/test_observability_unit.py::TestLogStorage::test_retention_worker_runs_even_without_application_activity',
        'Run retention cleanup while idle',
        'The retention worker calls cleanup twice and waits using the configured cleanup interval in the simulated run.',
    ),
    # Component
    RegressionCase(
        "REG-018",
        'tests/test_suite/component/test_inventory_image_repository.py::TestVehicleImageReferences::test_all_mock_records_have_local_images',
        'Verify inventory dataset and image integrity',
        '40 unique VINs, 25 models/images, 15 repeated models and 12 makes with 2–4 units each; local image files exist, repeated model images match and repeated prices differ.',
    ),
    RegressionCase(
        "REG-019",
        'tests/test_suite/component/test_inventory_image_repository.py::TestVehicleImageReferences::test_missing_invalid_and_valid_references',
        'Handle invalid image references',
        'Preserve every input record; resolve the valid image, assign no path to invalid references and log one WARNING per invalid reference.',
    ),
    RegressionCase(
        "REG-020",
        'tests/test_suite/component/test_observability_component.py::TestOperationTracing::test_user_details_are_whitelisted_and_escaped_in_blocks',
        'Sanitize user interaction details',
        'Allow listed fields, escape embedded newlines and omit unknown fields; STARTED/SUCCESS and final record count of four remain correct.',
    ),
    RegressionCase(
        "REG-021",
        'tests/test_suite/component/test_observability_component.py::TestOperationTracing::test_readable_event_blocks_have_one_blank_line_and_trace_fields',
        'Verify readable structured log blocks',
        'Exactly two blocks separated by one blank line; shared CID, STARTED/SUCCESS, count and duration fields follow the approved format; completion has SuccessCount=4 and FailureCount=0, start has neither.',
    ),
    RegressionCase(
        "REG-022",
        'tests/test_suite/component/test_observability_component.py::TestLogStorage::test_daily_readable_log_and_utc_rollover',
        'Verify UTC daily log naming',
        'Each UTC date creates its corresponding numbered log with the exact expected timestamp header and message.',
    ),
    RegressionCase(
        "REG-023",
        'tests/test_suite/component/test_observability_component.py::TestLogStorage::test_rotation_exact_utf8_limit_and_restart',
        'Verify byte-size rotation and restart',
        'Rotate at the UTF-8 byte limit, append to the correct numbered file after restart and reset numbering on a new UTC date; no file exceeds the limit.',
    ),
    RegressionCase(
        "REG-024",
        'tests/test_suite/component/test_observability_component.py::TestLogStorage::test_default_one_mib_rotation',
        'Verify default 1 MiB rotation',
        'The limit is 1,048,576 bytes; writing beyond it creates a second file while each file stays within the limit.',
    ),
    RegressionCase(
        "REG-025",
        'tests/test_suite/component/test_observability_component.py::TestLogStorage::test_oversized_message_preserves_trace_fields',
        'Handle an oversized log message',
        'Keep the file within the configured limit, substitute the approved omission message and preserve CID and depth without changing the original log record.',
    ),
    RegressionCase(
        "REG-026",
        'tests/test_suite/component/test_observability_component.py::TestLogStorage::test_rotation_does_not_append_to_legacy_or_occupied_paths',
        'Protect legacy and occupied log files',
        'The legacy file is unchanged and a new non-conflicting numbered log is created.',
    ),
    RegressionCase(
        "REG-027",
        'tests/test_suite/component/test_observability_component.py::TestLogStorage::test_retention_deletes_only_files_older_than_seven_days',
        'Apply seven-day log retention',
        'Only eligible files last modified strictly more than seven days earlier are deleted; boundary, recent and unrelated files remain.',
    ),
    RegressionCase(
        "REG-028",
        'tests/test_suite/component/test_observability_component.py::TestLogStorage::test_logging_configuration_is_idempotent',
        'Avoid duplicate logging configuration',
        'Repeated setup creates one cleanup worker, one log file and the expected two handlers.',
    ),
    RegressionCase(
        "REG-029",
        'tests/test_suite/component/test_observability_component.py::TestLogStorage::test_write_failure_does_not_escape_handler',
        'Handle log write failures',
        'The handler reports the failure once without propagating the write exception.',
    ),
    RegressionCase(
        "REG-030",
        'tests/test_suite/component/test_repositories.py::TestInventoryRepository::test_inventory_data_is_read_without_modifying_storage',
        'Read inventory without changing storage',
        'Return the expected vehicle record and resolved image path; the original JSON bytes remain unchanged.',
    ),
    RegressionCase(
        "REG-031",
        'tests/test_suite/component/test_repositories.py::TestActionRepository::test_missing_action_store_returns_empty_records',
        'Handle a missing action store',
        'Return an empty action list without creating a file.',
    ),
    RegressionCase(
        "REG-032",
        'tests/test_suite/component/test_repositories.py::TestActionRepository::test_create_action_persists_record',
        'Create a proposed action record',
        'The returned record and the JSON file contents match the submitted record.',
    ),
    RegressionCase(
        "REG-033",
        'tests/test_suite/component/test_repositories.py::TestActionRepository::test_update_action_by_vin_preserves_other_records',
        'Update actions independently by VIN',
        'Updating VIN-A preserves VIN-B and leaves exactly two records with the expected values.',
    ),
    RegressionCase(
        "REG-034",
        'tests/test_suite/component/test_repositories.py::TestActionRepository::test_action_retrieval_filters_by_vin',
        'Retrieve actions by VIN filter',
        'Return only VIN-B for that filter; unknown VINs and an empty selection return no records.',
    ),
    # Component Integration
    RegressionCase(
        "REG-035",
        'tests/test_suite/component_integration/test_inventory_image_processing.py::TestVehicleImageReferences::test_image_reference_survives_aging_and_filtering',
        'Preserve image references through aging and filtering',
        'The selected four vehicles retain valid local images, correct elapsed stock age and the greater-than-90 aging rule.',
    ),
    RegressionCase(
        "REG-036",
        'tests/test_suite/component_integration/test_inventory_image_processing.py::TestVehicleImageReferences::test_aging_boundary_unchanged',
        'Preserve the aging threshold after integration',
        'The reference VINs aged 90 and 91 days retain the correct non-aging and aging classifications.',
    ),
    RegressionCase(
        "REG-037",
        'tests/test_suite/component_integration/test_inventory_image_processing.py::TestVehicleImageReferences::test_max_age_filter_preserves_references',
        'Preserve images when filtering by maximum stock age',
        'Return a nonempty set of non-aging vehicles, all with image paths.',
    ),
    RegressionCase(
        "REG-038",
        'tests/test_suite/component_integration/test_inventory_image_processing.py::TestVehicleImageReferences::test_missing_image_does_not_remove_vehicle',
        'Keep inventory visible when an image is missing',
        'Return the single aging vehicle even when its image path is missing.',
    ),
    RegressionCase(
        "REG-039",
        'tests/test_suite/component_integration/test_inventory_management.py::TestInventoryManagement::test_inventory_enriches_all_records_by_vin',
        'Enrich inventory records by VIN',
        'All three VINs are returned, original vehicle fields remain unchanged and stock ages/statuses are 91/aging, 90/non-aging and 0/non-aging.',
    ),
    RegressionCase(
        "REG-040",
        'tests/test_suite/component_integration/test_inventory_management.py::TestInventoryManagement::test_make_and_model_filters_individually',
        'Filter inventory by make and model separately',
        'Filtering Toyota returns VIN-A and VIN-B; filtering Qashqai returns VIN-C.',
    ),
    RegressionCase(
        "REG-041",
        'tests/test_suite/component_integration/test_inventory_management.py::TestInventoryManagement::test_stock_age_filters_include_boundaries',
        'Apply stock-age filter boundaries',
        'Inclusive minimum and maximum filters return the exact expected VIN sets, including vehicles at the 90-day boundary.',
    ),
    RegressionCase(
        "REG-042",
        'tests/test_suite/component_integration/test_inventory_management.py::TestInventoryManagement::test_multiple_filters_are_combined',
        'Combine inventory filters',
        'The combined Toyota, Corolla and maximum 90-day filters return only VIN-B.',
    ),
    RegressionCase(
        "REG-043",
        'tests/test_suite/component_integration/test_inventory_management.py::TestInventoryManagement::test_no_match_and_empty_inventory',
        'Handle empty and unmatched inventory',
        'An unknown make and empty source records both return an empty list.',
    ),
    RegressionCase(
        "REG-044",
        'tests/test_suite/component_integration/test_observability_integration.py::TestOperationTracing::test_df01_traces_inventory_repository_aging_and_ui',
        'Trace the DF-01 inventory flow',
        '40 records are returned; UI, inventory processing, repository read and aging analysis share one CID and have correct completion outcome, duration and record-level counts (40/0 at each boundary).',
    ),
    RegressionCase(
        "REG-045",
        'tests/test_suite/component_integration/test_observability_integration.py::TestOperationTracing::test_df02_save_and_retrieve_have_distinct_ids_and_use_temp_storage',
        'Trace DF-02 save and retrieval independently',
        'Save and retrieve one action using temporary storage; each flow traces its expected component operations, correct record success/failure counts and a different CID.',
    ),
    RegressionCase(
        "REG-046",
        'tests/test_suite/component_integration/test_observability_integration.py::TestOperationTracing::test_failed_validation_is_not_reported_as_success',
        'Trace failed action validation',
        'The validation returns failure; DF-02.2 completes with zero successful records, FailureCount=1 and a failure outcome, and a WARNING is logged.',
    ),
    RegressionCase(
        "REG-047",
        'tests/test_suite/component_integration/test_observability_integration.py::TestOperationTracing::test_inventory_io_failure_is_logged_and_context_is_reset',
        'Trace inventory read failures',
        'A missing file raises FileNotFoundError; all expected DF-01 completions record ERROR/failure, zero identified records (SuccessCount=0, FailureCount=0) and clear tracing context.',
    ),
    RegressionCase(
        "REG-048",
        'tests/test_suite/component_integration/test_observability_integration.py::TestOperationTracing::test_missing_image_warning_shares_the_inventory_correlation_id',
        'Correlate missing-image warnings',
        'The vehicle remains available with no image path; the repository warning shares the successful DF-01 CID.',
    ),
    RegressionCase(
        "REG-049",
        'tests/test_suite/component_integration/test_observability_integration.py::TestOperationTracing::test_request_and_related_log_scopes_restore_context_on_error',
        'Restore tracing context after errors',
        'Nested interaction, request and related logging scopes restore their context and correlation overrides after success or exceptions.',
    ),
    # Ui
    RegressionCase(
        "REG-050",
        'tests/test_suite/ui/test_dashboard_actions.py::TestDashboardActions::test_action_interactions_do_not_reload_inventory_or_images',
        'Avoid unnecessary inventory reload during action editing',
        'Edit, Cancel, Save and Propose behave correctly; save only on submission, update action state and avoid repeated inventory, image and action retrieval until a filter changes.',
    ),
    RegressionCase(
        "REG-051",
        'tests/test_suite/ui/test_dashboard_actions.py::TestDashboardActions::test_same_model_actions_are_independent_by_vin',
        'Keep same-model actions independent by VIN',
        'Two same-model vehicles show their own Edit/Propose controls and persist independent proposed actions by VIN.',
    ),
    RegressionCase(
        "REG-052",
        'tests/test_suite/ui/test_dashboard_actions.py::TestDashboardActions::test_same_model_can_have_different_action_eligibility',
        'Apply aging eligibility per stock unit',
        'Same-model aging and non-aging vehicles have different action availability; an aging filter displays only the eligible vehicle.',
    ),
    RegressionCase(
        "REG-053",
        'tests/test_suite/ui/test_dashboard_actions.py::TestDashboardActions::test_blank_action_changes_edit_to_propose_and_persists',
        'Persist blank actions and re-propose',
        'Cancel preserves the existing value; saving an explicit blank produces Not yet/Propose and persists across reruns; a new action restores Edit.',
    ),
    RegressionCase(
        "REG-054",
        'tests/test_suite/ui/test_dashboard_actions.py::TestDashboardActions::test_action_display_for_non_aging_and_missing_actions',
        'Distinguish non-aging and pending-action states',
        'Non-aging vehicles have no action button and display No action required; aging vehicles without an action show highlighted Not yet and Propose.',
    ),
    RegressionCase(
        "REG-055",
        'tests/test_suite/ui/test_dashboard_actions.py::TestDashboardActions::test_save_error_keeps_draft_and_does_not_persist',
        'Handle save failures without losing the draft',
        'A failed save displays the error toast, preserves the draft and stored action, and allows another editor to be opened after cancellation.',
    ),
    RegressionCase(
        "REG-056",
        'tests/test_suite/ui/test_dashboard_actions.py::TestDashboardActions::test_filtering_cancels_hidden_editor',
        'Cancel an editor when filtering hides the vehicle',
        'Filtering away the edited vehicle closes its editor, re-enables the eligible action control and does not change the stored action.',
    ),
    RegressionCase(
        "REG-057",
        'tests/test_suite/ui/test_dashboard_kpis.py::TestDashboardKPIs::test_overall_kpis_stay_constant_when_vehicle_filters_change',
        'Keep overall KPIs stable while filtering',
        'Overall metrics remain unchanged across make/model/age and no-match filters; the initial inventory loads once and filtered record counts match.',
    ),
    RegressionCase(
        "REG-058",
        'tests/test_suite/ui/test_dashboard_kpis.py::TestDashboardKPIs::test_empty_inventory_shows_zero_kpis',
        'Display zero KPIs for empty inventory',
        'All counts are zero, aging rate is 0.0% and the empty-inventory message is displayed.',
    ),
    RegressionCase(
        "REG-059",
        'tests/test_suite/ui/test_dashboard_kpis.py::TestDashboardKPIs::test_retrieval_failure_does_not_show_misleading_zero_kpis',
        'Do not show misleading KPIs on read failure',
        'Display the retrieval error, render no KPI metrics and avoid an unhandled application exception.',
    ),
    RegressionCase(
        "REG-060",
        'tests/test_suite/ui/test_dashboard_layout.py::TestDashboardLayout::test_kpis_and_filters_are_outside_vehicle_scroll_container',
        'Keep KPIs and filters outside the scrolling inventory',
        'The native inventory container has positive fixed height and 40 images, KPI panel has four metrics, and three filters plus Clear Filters are outside the vehicle list.',
    ),
    RegressionCase(
        "REG-061",
        'tests/test_suite/ui/test_dashboard_layout.py::TestDashboardLayout::test_clear_filters_restores_all_vehicles_and_reset_widgets',
        'Clear all inventory filters',
        'Clear Filters resets all three widgets to All, restores all 40 images and preserves overall KPI values without exceptions.',
    ),
    RegressionCase(
        "REG-062",
        'tests/test_suite/ui/test_dashboard_layout.py::TestDashboardLayout::test_desktop_vehicle_list_has_positive_height_floor',
        'Guard against zero-height desktop inventory layout',
        'The desktop stylesheet has a 260px minimum height and a positive clamp expression; no zero-height rule is present.',
    ),
    RegressionCase(
        "REG-063",
        'tests/test_suite/ui/test_dashboard_layout.py::TestDashboardLayout::test_sidebar_links_target_existing_sections',
        'Verify sidebar navigation targets',
        'Overview and Inventory links match existing section IDs; Statistics and Settings are disabled; redundant Vehicle Inventory title is absent.',
    ),
    RegressionCase(
        "REG-064",
        'tests/test_suite/ui/test_dashboard_layout.py::TestDashboardLayout::test_banner_uses_all_unique_makes_and_is_independent_of_filters',
        'Display all make logos independent of filtering',
        'The banner contains one logo per expected make in the expected order and retains the same make list after filtering.',
    ),
    RegressionCase(
        "REG-065",
        'tests/test_suite/ui/test_dashboard_observability.py::TestOperationTracing::test_corrupt_image_warning_tracks_displayed_inventory_request',
        'Trace unreadable vehicle images and reruns',
        'Image rendering warnings use the displayed DF-01 request CID, including filter/rerun events; show fallback notices, keep save/retrieval CIDs independent and clear warnings when repaired.',
    ),
    RegressionCase(
        "REG-066",
        'tests/test_suite/ui/test_dashboard_observability.py::TestOperationTracing::test_user_interactions_and_system_operations_share_correlation_id',
        'Trace actual user interactions and values',
        'Open, filters, clear, edit, select, cancel, propose and save log the expected values, outcomes, masked VIN and start/completion CIDs, with successful persistence.',
    ),
    RegressionCase(
        "REG-067",
        'tests/test_suite/ui/test_dashboard_observability.py::TestOperationTracing::test_failed_ui_save_logs_failure_and_retains_draft',
        'Trace failed Save and retained draft',
        'A failed save logs ERROR/FAILURE with zero affected records and correct old/attempted actions; the draft remains selected without an application exception.',
    ),
    RegressionCase(
        "REG-068",
        'tests/test_suite/ui/test_dashboard_observability.py::TestOperationTracing::test_filter_log_records_actual_model_reset',
        'Log dependent model reset',
        'The Make/Model logs record the previous model and reset to All with a shared CID when the make changes.',
    ),
    RegressionCase(
        "REG-069",
        'tests/test_suite/ui/test_dashboard_observability.py::TestOperationTracing::test_repeated_draft_selection_and_blank_save_are_logged_accurately',
        'Log repeated draft selections and blank Save',
        'Log both consecutive selections and the confirmed transition to Not yet; persist an empty action and display Propose.',
    ),
    RegressionCase(
        "REG-070",
        'tests/test_suite/ui/test_dashboard_vehicle_images.py::TestDashboardVehicleImages::test_all_images_and_make_filter',
        'Display vehicle images and apply make filter',
        'The dashboard renders 40 images initially and four after the selected make filter, with the correct result count and no exceptions.',
    ),
    RegressionCase(
        "REG-071",
        'tests/test_suite/ui/test_dashboard_vehicle_images.py::TestDashboardVehicleImages::test_missing_or_unreadable_images_are_nonfatal',
        'Handle unavailable vehicle images without failing',
        'The dashboard displays 37 available images and three fallback notices for 40 stock units; inventory KPI stays 40 and no exception occurs.',
    ),
]

# Only these selected node IDs are executed.
REGRESSION_TESTS = [case.node_id for case in REGRESSION_CASES]


def main() -> int:
    return execute_suite(PROJECT_ROOT, REGRESSION_CASES, "regression", "Regression",
                         "Core Regression", "Regression Test Summary Report",
                         selectors=REGRESSION_TESTS)


if __name__ == "__main__":
    raise SystemExit(main())
