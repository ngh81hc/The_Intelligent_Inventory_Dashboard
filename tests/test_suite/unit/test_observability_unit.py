"""Isolated tests for log formatting and retention-worker scheduling."""

import pytest
from datetime import datetime, timezone
import logging
from pathlib import Path
import unittest
from unittest.mock import Mock, patch
import observability as obs
from tests.test_suite._observability_helpers import OperationTracingCase


class TestOperationTracing(OperationTracingCase):
    @pytest.mark.test_case(
        id='UT-147',
        requirements=('RQ-5-2',),
        objective='exact approved header and started field order',
        acceptance_criteria='Match the exact approved STARTED block: UTC timestamp, INFO, DF-01, Dashboard UI, inventory.request, operation.started, message, STARTED outcome, fixed CID and depth 0, in that order.',
    )
    def test_exact_approved_header_and_started_field_order(self):
        cid = "69c68517ed5c4583ab61ec9de9d4cf06"
        token = obs._CONTEXT.set(obs.OperationContext(
            cid, "DF-01", "inventory.request", 0
        ))
        try:
            record = logging.LogRecord(
                "presentation.dashboard", logging.INFO, "", 1,
                "Request inventory started", (), None,
            )
            record.created = datetime(2026, 12, 19, 12, 41, 50, 162000,
                                      tzinfo=timezone.utc).timestamp()
            record.event = "operation.started"
            record.outcome = "started"
            actual = obs.StructuredFormatter().format(record)
        finally:
            obs._CONTEXT.reset(token)
        expected = "\n".join((
            "[2026-12-19 12:41:50.162Z] [INFO] [DF-01] [Dashboard UI]",
            "Operation=inventory.request",
            "Event=operation.started",
            "Message=Request inventory started",
            "Outcome=STARTED",
            f"CID={cid}",
            "Depth=0",
        ))
        self.assertEqual(actual, expected)


class TestLogStorage(unittest.TestCase):
    @pytest.mark.test_case(
        id='UT-148',
        requirements=('RQ-5-7',),
        objective='retention worker runs even without application activity',
        acceptance_criteria='The retention worker runs cleanup twice during the simulated idle periods and waits using the configured cleanup interval.',
    )
    def test_retention_worker_runs_even_without_application_activity(self):
        stopper = Mock()
        stopper.wait.side_effect = [False, False, True]
        with patch.object(obs, "_run_retention") as cleanup:
            obs._retention_worker(Path("logs"), stopper)
        self.assertEqual(cleanup.call_count, 2)
        stopper.wait.assert_called_with(obs.CLEANUP_INTERVAL_SECONDS)
