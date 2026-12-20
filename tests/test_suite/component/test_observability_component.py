"""Component tests for log storage, formatting, retention and failure handling."""

from datetime import datetime, timedelta, timezone
import logging
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import observability as obs
from tests.test_suite._observability_helpers import OperationTracingCase


class TestOperationTracing(OperationTracingCase):
    def test_user_details_are_whitelisted_and_escaped_in_blocks(self):
        with tempfile.TemporaryDirectory() as directory:
            handler = obs.DailyLogHandler(Path(directory))
            handler.setFormatter(obs.StructuredFormatter())
            logger = logging.getLogger("presentation.dashboard")
            previous = logger.handlers[:]
            logger.handlers = [handler]
            try:
                interaction = obs.begin_user_interaction(
                    "DF-01", "ui.filter.apply", "User changed Make filter", logger.name,
                    details={"Make": "BMW\nOutcome=FAILURE", "Injected": "ignore"},
                )
                obs.finish_user_interaction(interaction, outcome="success", count=4,
                                            details={"Make": "BMW", "Model": "All"})
            finally:
                logger.handlers = previous
            log = next(Path(directory).glob("*.log")).read_text(encoding="utf-8")
            start, complete = log.removesuffix("\n\n").split("\n\n")
            self.assertIn(r"Make=BMW\nOutcome=FAILURE", start)
            self.assertNotIn("\nOutcome=FAILURE", start)
            self.assertNotIn("Injected=", log)
            self.assertIn("Make=BMW\nModel=All\nOutcome=SUCCESS", complete)
            self.assertIn("RecordCount=4", complete)
            self.assertIn("Outcome=STARTED", start)

    def test_readable_event_blocks_have_one_blank_line_and_trace_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            handler = obs.DailyLogHandler(Path(directory))
            handler.setFormatter(obs.StructuredFormatter())
            logger = logging.getLogger("presentation.dashboard")
            previous = logger.handlers[:]
            logger.handlers = [handler]
            try:
                interaction = obs.begin_user_interaction(
                    "DF-01", "ui.filter.apply", "Filter\nBMW | test", "presentation.dashboard"
                )
                obs.finish_user_interaction(interaction, count=4)
            finally:
                logger.handlers = previous
            log = next(Path(directory).glob("*.log")).read_text(encoding="utf-8")
            self.assertTrue(log.endswith("\n\n"))
            blocks = log.removesuffix("\n\n").split("\n\n")
            self.assertEqual(len(blocks), 2)
            self.assertNotIn("\n\n\n", log)
            self.assertNotIn("SuccessCount=", blocks[0])
            self.assertNotIn("FailureCount=", blocks[0])
            self.assertIn("SuccessCount=4", blocks[1])
            self.assertIn("FailureCount=0", blocks[1])
            self.assertIn("Outcome=STARTED", blocks[0])
            self.assertIn("Outcome=SUCCESS", blocks[1])
            self.assertNotIn("RecordCount=", blocks[0])
            self.assertNotIn("Duration=", blocks[0])
            self.assertIn("RecordCount=4", blocks[1])
            self.assertIn(f"CID={interaction.correlation_id}", blocks[0])
            self.assertIn(f"CID={interaction.correlation_id}", blocks[1])
            self.assertIn(r"Message=Filter\nBMW | test", blocks[0])


class TestLogStorage(unittest.TestCase):
    def test_daily_readable_log_and_utc_rollover(self):
        with tempfile.TemporaryDirectory() as directory:
            handler = obs.DailyLogHandler(Path(directory))
            handler.setFormatter(obs.StructuredFormatter())
            for day in (18, 19):
                record = logging.LogRecord("presentation.dashboard", logging.INFO,
                                           "", 1, "demo", (), None)
                record.created = datetime(2026, 12, day, 23, 59,
                                          tzinfo=timezone.utc).timestamp()
                handler.handle(record)
            for day in (18, 19):
                path = Path(directory) / f"dashboard-2026-12-{day}-001.log"
                lines = path.read_text(encoding="utf-8").splitlines()
                self.assertEqual(lines[0],
                                 f"[2026-12-{day} 23:59:00.000Z] [INFO] [SYSTEM] [Dashboard UI]")
                self.assertIn("Message=demo", lines)
                self.assertEqual(lines[-1], "")

    @staticmethod
    def make_record(message="Vehicle đã lưu", day=19):
        record = logging.LogRecord("presentation.dashboard", logging.INFO,
                                   "", 1, message, (), None)
        record.created = datetime(2026, 12, day, 12,
                                  tzinfo=timezone.utc).timestamp()
        return record

    def test_rotation_exact_utf8_limit_and_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            record = self.make_record()
            formatter = obs.StructuredFormatter()
            payload = (formatter.format(record) + "\n\n").encode("utf-8")
            limit = len(payload) * 2
            handler = obs.DailyLogHandler(root, max_bytes=limit)
            handler.setFormatter(formatter)
            handler.handle(record)
            handler.handle(record)
            first = root / "dashboard-2026-12-19-001.log"
            self.assertEqual(first.stat().st_size, limit)
            self.assertEqual(first.read_bytes(), payload * 2)
            handler.handle(record)
            handler.close()
            second = root / "dashboard-2026-12-19-002.log"
            self.assertEqual(second.read_bytes(), payload)

            # Reopen the last numbered file even after an application restart.
            handler = obs.DailyLogHandler(root, max_bytes=limit)
            handler.setFormatter(formatter)
            handler.handle(record)
            self.assertEqual(second.read_bytes(), payload * 2)
            handler.handle(record)
            self.assertEqual((root / "dashboard-2026-12-19-003.log").read_bytes(), payload)
            handler.handle(self.make_record(day=20))
            self.assertTrue((root / "dashboard-2026-12-20-001.log").exists())
            self.assertTrue(all(path.stat().st_size <= limit for path in root.glob("*.log")))

    def test_default_one_mib_rotation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            handler = obs.DailyLogHandler(root)
            formatter = obs.StructuredFormatter()
            handler.setFormatter(formatter)
            record = self.make_record("Vehicle " + "x" * 2048)
            payload = (formatter.format(record) + "\n\n").encode("utf-8")
            self.assertEqual(handler.max_bytes, 1048576)
            n = handler.max_bytes // len(payload)
            for _ in range(n + 1):
                handler.handle(record)
            files = sorted(root.glob("*.log"))
            self.assertEqual(len(files), 2)
            self.assertEqual(files[0].stat().st_size, n * len(payload))
            self.assertEqual(files[1].read_bytes(), payload)
            self.assertTrue(all(p.stat().st_size <= 1048576 for p in files))

    def test_oversized_message_preserves_trace_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            handler = obs.DailyLogHandler(root, max_bytes=1024)
            handler.setFormatter(obs.StructuredFormatter())
            record = self.make_record("車" * 2000)
            token = obs._CONTEXT.set(obs.OperationContext("abc", "DF-01", "test", 0))
            try:
                handler.handle(record)
            finally:
                obs._CONTEXT.reset(token)
            path = next(root.glob("*.log"))
            self.assertLessEqual(path.stat().st_size, 1024)
            content = path.read_text(encoding="utf-8")
            self.assertIn("Message=[Message omitted: event exceeds log size limit]", content)
            self.assertIn("CID=abc", content)
            self.assertIn("Depth=0", content)
            self.assertEqual(record.getMessage(), "車" * 2000)

    def test_rotation_does_not_append_to_legacy_or_occupied_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            legacy = root / "dashboard-2026-12-19-block.log"
            legacy.write_bytes(b"legacy")
            occupied = root / "dashboard-2026-12-19-001.log"
            occupied.mkdir()
            handler = obs.DailyLogHandler(root)
            handler.setFormatter(obs.StructuredFormatter())
            handler.handle(self.make_record())
            self.assertEqual(legacy.read_bytes(), b"legacy")
            self.assertTrue((root / "dashboard-2026-12-19-002.log").is_file())

    def test_retention_deletes_only_files_older_than_seven_days(self):
        now = datetime(2026, 12, 19, 12, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cases = {
                "dashboard-2026-12-10.log": (9, True),
                "dashboard-2026-12-10-readable.log": (9, True),
                "dashboard-2026-12-10-block.log": (9, True),
                "dashboard-2026-12-10-001.log": (9, True),
                "dashboard-2026-12-10-002.log": (8, True),
                "dashboard-2026-12-13-001.log": (6, False),
                "dashboard-2026-12-10-000.log": (9, False),
                "dashboard-2026-12-13-block.log": (6, False),
                "dashboard-2026-12-13-readable.log": (6, False),
                "dashboard-2026-12-12.log": (7, False),
                "dashboard-2026-12-13.log": (6, False),
                "other.log": (10, False),
                "dashboard-2026-99-99.log": (10, False),
                "inventory.json": (30, False),
            }
            for name, (age, _) in cases.items():
                path = root / name
                path.write_text("fixture", encoding="utf-8")
                modified = (now - timedelta(days=age)).timestamp()
                os.utime(path, (modified, modified))
            self.assertEqual(obs.purge_expired_logs(root, now), 5)
            for name, (_, should_delete) in cases.items():
                self.assertEqual((root / name).exists(), not should_delete, name)

    def test_logging_configuration_is_idempotent(self):
        # Avoid touching live AppTest configuration or starting a real thread.
        saved = []
        for name in obs.APPLICATION_LOGGERS:
            logger = logging.getLogger(name)
            saved.append((logger, logger.handlers[:], logger.level, logger.propagate))
            logger.handlers = []
        try:
            with tempfile.TemporaryDirectory() as directory:
                with patch.object(obs, "LOG_DIR", Path(directory)), \
                     patch.object(obs, "_CONFIGURED", False), \
                     patch.object(obs.threading, "Thread") as thread:
                    obs.configure_logging()
                    obs.configure_logging()
                    thread.assert_called_once()
                    thread.return_value.start.assert_called_once()
                    for logger, *_ in saved:
                        self.assertEqual(len(logger.handlers), 2)
                    self.assertEqual(len(list(Path(directory).glob("dashboard-*.log"))), 1)
        finally:
            for logger, handlers, level, propagate in saved:
                for handler in logger.handlers:
                    handler.close()
                logger.handlers = handlers
                logger.setLevel(level)
                logger.propagate = propagate

    def test_write_failure_does_not_escape_handler(self):
        with tempfile.TemporaryDirectory() as directory:
            not_a_directory = Path(directory) / "blocked"
            not_a_directory.touch()
            handler = obs.DailyLogHandler(not_a_directory)
            with patch.object(handler, "handleError") as report:
                handler.handle(logging.LogRecord("presentation", logging.INFO,
                                                "", 1, "test", (), None))
            report.assert_called_once()
