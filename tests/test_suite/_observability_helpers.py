"""Shared capture fixture for observability tests."""

import logging
import unittest
import observability as obs


class StructuredCapture(logging.Handler):
    def __init__(self):
        super().__init__()
        self.entries = []
        self.setFormatter(obs.StructuredFormatter())

    def emit(self, record):
        self.entries.append(obs.record_fields(record))


class OperationTracingCase(unittest.TestCase):
    def setUp(self):
        self.capture = StructuredCapture()
        for name in obs.APPLICATION_LOGGERS:
            logger = logging.getLogger(name)
            state = logger.handlers[:], logger.level, logger.propagate
            logger.handlers = [self.capture]
            logger.setLevel(logging.INFO)
            logger.propagate = False
            self.addCleanup(self.restore, logger, state)

    @staticmethod
    def restore(logger, state):
        logger.handlers, level, logger.propagate = state
        logger.setLevel(level)

    def completed(self):
        return [entry for entry in self.capture.entries
                if entry["event"] == "operation.completed"]

    def assert_trace(self, flow, operations, count, success=True, failed_count=0):
        entries = self.completed()
        self.assertEqual({entry["flow"] for entry in entries}, {flow})
        self.assertEqual({entry["operation"] for entry in entries}, set(operations))
        ids = {entry["correlation_id"] for entry in entries}
        self.assertEqual(len(ids), 1)
        self.assertRegex(next(iter(ids)), r"^[a-f0-9]{32}$")
        root = [entry for entry in entries if entry["depth"] == 0]
        self.assertEqual(len(root), 1)
        self.assertEqual(root[0]["record_count"], count)
        self.assertEqual(root[0]["success_count"], count if success else 0)
        self.assertEqual(root[0]["failure_count"], failed_count)
        self.assertEqual(root[0]["outcome"], "success" if success else "failure")
        for entry in entries:
            self.assertGreaterEqual(entry["duration_ms"], 0)
            if entry["outcome"] == "success":
                self.assertEqual(entry["success_count"], entry["record_count"] or 0)
                self.assertEqual(entry["failure_count"], 0)
            else:
                self.assertEqual(entry["success_count"], 0)
                self.assertIn(entry["failure_count"], (0, 1))
        self.assertIsNone(obs._CONTEXT.get())
        self.assertIsNone(obs._RECORD_FAILURE.get())
