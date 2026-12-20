"""Run the complete Component Test level with a reviewed case manifest."""
from pathlib import Path

import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tests.utils._test_reporting import TestCaseSpec, execute_suite

PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Stable CT IDs are independent of regression selection. Keep existing IDs on edits.
# Running the directory also detects tests missing from this manifest.
CT_CASES = [
    TestCaseSpec(
        "CT-001",
        'tests/test_suite/component/test_inventory_image_repository.py::TestVehicleImageReferences::test_all_mock_records_have_local_images',
        'Verify inventory dataset and image integrity',
        '40 unique VINs, 25 models/images, 15 repeated models and 12 makes with 2–4 units each; local image files exist, repeated model images match and repeated prices differ.',
    ),
    TestCaseSpec(
        "CT-002",
        'tests/test_suite/component/test_inventory_image_repository.py::TestVehicleImageReferences::test_missing_invalid_and_valid_references',
        'Handle invalid image references',
        'Preserve every input record; resolve the valid image, assign no path to invalid references and log one WARNING per invalid reference.',
    ),
    TestCaseSpec(
        "CT-003",
        'tests/test_suite/component/test_observability_component.py::TestOperationTracing::test_user_details_are_whitelisted_and_escaped_in_blocks',
        'Sanitize user interaction details',
        'Allow listed fields, escape embedded newlines and omit unknown fields; STARTED/SUCCESS and final record count of four remain correct.',
    ),
    TestCaseSpec(
        "CT-004",
        'tests/test_suite/component/test_observability_component.py::TestOperationTracing::test_readable_event_blocks_have_one_blank_line_and_trace_fields',
        'Verify readable structured log blocks',
        'Exactly two blocks separated by one blank line; shared CID, STARTED/SUCCESS, count and duration fields follow the approved format; completion has SuccessCount=4 and FailureCount=0, start has neither.',
    ),
    TestCaseSpec(
        "CT-005",
        'tests/test_suite/component/test_observability_component.py::TestLogStorage::test_daily_readable_log_and_utc_rollover',
        'Verify UTC daily log naming',
        'Each UTC date creates its corresponding numbered log with the exact expected timestamp header and message.',
    ),
    TestCaseSpec(
        "CT-006",
        'tests/test_suite/component/test_observability_component.py::TestLogStorage::test_rotation_exact_utf8_limit_and_restart',
        'Verify byte-size rotation and restart',
        'Rotate at the UTF-8 byte limit, append to the correct numbered file after restart and reset numbering on a new UTC date; no file exceeds the limit.',
    ),
    TestCaseSpec(
        "CT-007",
        'tests/test_suite/component/test_observability_component.py::TestLogStorage::test_default_one_mib_rotation',
        'Verify default 1 MiB rotation',
        'The limit is 1,048,576 bytes; writing beyond it creates a second file while each file stays within the limit.',
    ),
    TestCaseSpec(
        "CT-008",
        'tests/test_suite/component/test_observability_component.py::TestLogStorage::test_oversized_message_preserves_trace_fields',
        'Handle an oversized log message',
        'Keep the file within the configured limit, substitute the approved omission message and preserve CID and depth without changing the original log record.',
    ),
    TestCaseSpec(
        "CT-009",
        'tests/test_suite/component/test_observability_component.py::TestLogStorage::test_rotation_does_not_append_to_legacy_or_occupied_paths',
        'Protect legacy and occupied log files',
        'The legacy file is unchanged and a new non-conflicting numbered log is created.',
    ),
    TestCaseSpec(
        "CT-010",
        'tests/test_suite/component/test_observability_component.py::TestLogStorage::test_retention_deletes_only_files_older_than_seven_days',
        'Apply seven-day log retention',
        'Only eligible files last modified strictly more than seven days earlier are deleted; boundary, recent and unrelated files remain.',
    ),
    TestCaseSpec(
        "CT-011",
        'tests/test_suite/component/test_observability_component.py::TestLogStorage::test_logging_configuration_is_idempotent',
        'Avoid duplicate logging configuration',
        'Repeated setup creates one cleanup worker, one log file and the expected two handlers.',
    ),
    TestCaseSpec(
        "CT-012",
        'tests/test_suite/component/test_observability_component.py::TestLogStorage::test_write_failure_does_not_escape_handler',
        'Handle log write failures',
        'The handler reports the failure once without propagating the write exception.',
    ),
    TestCaseSpec(
        "CT-013",
        'tests/test_suite/component/test_repositories.py::TestInventoryRepository::test_inventory_data_is_read_without_modifying_storage',
        'Read inventory without changing storage',
        'Return the expected vehicle record and resolved image path; the original JSON bytes remain unchanged.',
    ),
    TestCaseSpec(
        "CT-014",
        'tests/test_suite/component/test_repositories.py::TestActionRepository::test_missing_action_store_returns_empty_records',
        'Handle a missing action store',
        'Return an empty action list without creating a file.',
    ),
    TestCaseSpec(
        "CT-015",
        'tests/test_suite/component/test_repositories.py::TestActionRepository::test_create_action_persists_record',
        'Create a proposed action record',
        'The returned record and the JSON file contents match the submitted record.',
    ),
    TestCaseSpec(
        "CT-016",
        'tests/test_suite/component/test_repositories.py::TestActionRepository::test_update_action_by_vin_preserves_other_records',
        'Update actions independently by VIN',
        'Updating VIN-A preserves VIN-B and leaves exactly two records with the expected values.',
    ),
    TestCaseSpec(
        "CT-017",
        'tests/test_suite/component/test_repositories.py::TestActionRepository::test_action_retrieval_filters_by_vin',
        'Retrieve actions by VIN filter',
        'Return only VIN-B for that filter; unknown VINs and an empty selection return no records.',
    ),
    TestCaseSpec(
        "CT-018",
        'tests/test_suite/component/test_business_logic_components.py::TestAgingComponent::test_batch_contract_preserves_input_and_vin',
        'Classify inventory as a batch',
        'Return correct ages and aging flags for 0, 89, 90 and 91 days; preserve VIN and input records; complete the trace for four records.',
    ),
    TestCaseSpec(
        "CT-019",
        'tests/test_suite/component/test_business_logic_components.py::TestAgingComponent::test_recalculation_has_independent_traces',
        'Recalculate aging on demand',
        'The same VIN becomes aging when its age changes from 90 to 91 days; each call has its own CID.',
    ),
    TestCaseSpec(
        "CT-020",
        'tests/test_suite/component/test_business_logic_components.py::TestAgingComponent::test_invalid_date_fails_without_leaking_context',
        'Handle invalid arrival date and recover',
        'Raise ValueError, log a failed operation and reset trace context; subsequent empty analysis succeeds with zero records.',
    ),
    TestCaseSpec(
        "CT-021",
        'tests/test_suite/component/test_business_logic_components.py::TestInventoryComponent::test_merge_contract_with_duplicate_model_and_reordered_ages',
        'Merge aging results by VIN',
        'Pass VIN and arrival date to aging once; preserve all source records, merge reordered results correctly and log three processed vehicles.',
    ),
    TestCaseSpec(
        "CT-022",
        'tests/test_suite/component/test_business_logic_components.py::TestInventoryComponent::test_filters_and_overall_summary_are_independent',
        'Separate filtered inventory and overall KPIs',
        'Return only the expected aging Toyota Camry; overall KPIs still describe three vehicles; operation counts and independent CIDs match.',
    ),
    TestCaseSpec(
        "CT-023",
        'tests/test_suite/component/test_business_logic_components.py::TestInventoryComponent::test_empty_and_unmatched_results_are_successful_zero_count',
        'Handle empty or unmatched inventory',
        'Both requests return an empty list and complete successfully with RecordCount=0.',
    ),
    TestCaseSpec(
        "CT-024",
        'tests/test_suite/component/test_business_logic_components.py::TestInventoryComponent::test_repository_failure_is_reported_and_can_recover',
        'Report inventory repository failure',
        'Propagate OSError, do not invoke aging, record failure; subsequent valid request returns three records.',
    ),
    TestCaseSpec(
        "CT-025",
        'tests/test_suite/component/test_business_logic_components.py::TestActionComponent::test_create_update_blank_and_retrieve_by_vin',
        'Manage action lifecycle by VIN',
        'Create and update actions, save explicit blank, preserve other VIN and retrieve exact matching records; completed operations succeed.',
    ),
    TestCaseSpec(
        "CT-026",
        'tests/test_suite/component/test_business_logic_components.py::TestActionComponent::test_normalizes_input_and_records_utc_timestamp',
        'Normalize action input and timestamp',
        'Trim VIN/action text, record a UTC timestamp within execution time, persist the exact record once and trace success.',
    ),
    TestCaseSpec(
        "CT-027",
        'tests/test_suite/component/test_business_logic_components.py::TestActionComponent::test_rejected_action_preserves_previously_saved_record',
        'Reject invalid action input without changing saved state',
        'Reject empty VIN, None and whitespace-only actions; do not call persistence, preserve previous record and report three failures with zero affected records.',
    ),
    TestCaseSpec(
        "CT-028",
        'tests/test_suite/component/test_business_logic_components.py::TestActionComponent::test_failed_persistence_preserves_state_and_recovers',
        'Handle action save failure and retry',
        'Failed write returns failure and no record, preserves previous state and logs failure; subsequent successful save updates the action.',
    ),
    TestCaseSpec(
        "CT-029",
        'tests/test_suite/component/test_business_logic_components.py::TestActionComponent::test_retrieval_failure_does_not_return_false_success',
        'Report action retrieval failure',
        'Propagate OSError and report DF-02.1 operation failure with zero returned records.',
    ),
    TestCaseSpec(
        "CT-030",
        'tests/test_suite/component/test_repository_contracts.py::TestInventoryStorageContracts::test_empty_store_is_read_only',
        'Read empty inventory storage',
        'Return an empty list without changing source file bytes.',
    ),
    TestCaseSpec(
        "CT-031",
        'tests/test_suite/component/test_repository_contracts.py::TestInventoryStorageContracts::test_missing_store_does_not_create_file',
        'Handle missing inventory storage',
        'Raise FileNotFoundError without creating the missing file.',
    ),
    TestCaseSpec(
        "CT-032",
        'tests/test_suite/component/test_repository_contracts.py::TestInventoryStorageContracts::test_malformed_store_is_not_rewritten',
        'Protect malformed inventory storage',
        'Raise JSONDecodeError and preserve original bytes.',
    ),
    TestCaseSpec(
        "CT-033",
        'tests/test_suite/component/test_repository_contracts.py::TestInventoryStorageContracts::test_portable_image_references_and_case_insensitive_formats',
        'Resolve supported local image references',
        'Preserve all VINs, resolve PNG and WebP paths, reject a backslash reference and emit one warning.',
    ),
    TestCaseSpec(
        "CT-034",
        'tests/test_suite/component/test_repository_contracts.py::TestActionStorageContracts::test_blank_update_preserves_other_vins_and_unicode',
        'Persist blank and Unicode actions independently',
        'Store the explicit blank and other VIN Unicode action; preserve JSON records and leave no temporary file.',
    ),
    TestCaseSpec(
        "CT-035",
        'tests/test_suite/component/test_repository_contracts.py::TestActionStorageContracts::test_replace_failure_preserves_existing_store',
        'Protect existing actions on replacement failure',
        'Propagate simulated OSError, preserve existing file bytes and remove temporary file.',
    ),
    TestCaseSpec(
        "CT-036",
        'tests/test_suite/component/test_repository_contracts.py::TestActionStorageContracts::test_replace_failure_does_not_create_new_store',
        'Protect absent action store on replacement failure',
        'Propagate simulated OSError and leave neither target nor temporary file.',
    ),
    TestCaseSpec(
        "CT-037",
        'tests/test_suite/component/test_repository_contracts.py::TestActionStorageContracts::test_malformed_action_store_is_not_overwritten',
        'Protect malformed action storage',
        'Read and upsert propagate JSONDecodeError; original bytes remain unchanged and no temporary file remains.',
    ),
]


def main() -> int:
    return execute_suite(PROJECT_ROOT, CT_CASES, "component", "CT",
                         "Component Test", "Component Test Summary Report",
                         selectors=["tests/test_suite/component"])


if __name__ == "__main__":
    raise SystemExit(main())
