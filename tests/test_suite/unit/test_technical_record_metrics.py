"""RQ-5-3: record-level metrics, no fabricated failure counts."""
import logging
from unittest.mock import patch
import pytest
import observability as obs


def test_record_scope_outside_observed_operation_does_not_leak():
    # Acceptance Criteria:
    #   A ValueError raised in a record scope outside an observed operation propagates to the caller; leave
    #   no record-failure context.
    with pytest.raises(ValueError):
        with obs.record_scope():
            raise ValueError("bad record")
    assert obs._RECORD_FAILURE.get() is None


def test_technical_completed_fields_are_formatted_only_on_completion():
    # Acceptance Criteria:
    #   For successful processing of two records, the formatted completion contains SuccessCount=2 and
    #   FailureCount=0.
    #   For a ValueError in an identified record scope, propagate the exception and format completion with
    #   SuccessCount=0 and FailureCount=1.
    #   Neither counter appears in STARTED blocks; restore the record-failure context.
    logger = logging.getLogger("presentation.dashboard")
    @obs.observe("DF-01", "test.records")
    def run(fail):
        if fail:
            with obs.record_scope():
                raise ValueError("bad record")
        return [{"vin":"A"}, {"vin":"B"}]
    with patch.object(logging.getLogger(run.__module__), "log") as complete, \
         patch.object(logging.getLogger(run.__module__), "info") as start:
        assert len(run(False)) == 2
        with pytest.raises(ValueError):
            run(True)
        for call, expected in zip(complete.call_args_list, [(2,0), (0,1)]):
            fields = call.kwargs["extra"]
            record = logger.makeRecord(logger.name, call.args[0], "", 1,
                                       call.args[1], (), None, extra=fields)
            block = obs.StructuredFormatter().format(record)
            assert f"SuccessCount={expected[0]}" in block
            assert f"FailureCount={expected[1]}" in block
        for call in start.call_args_list:
            record = logger.makeRecord(logger.name, logging.INFO, "", 1, call.args[0],
                                       (), None, extra=call.kwargs["extra"])
            block = obs.StructuredFormatter().format(record)
            assert "SuccessCount=" not in block and "FailureCount=" not in block
    assert obs._RECORD_FAILURE.get() is None
