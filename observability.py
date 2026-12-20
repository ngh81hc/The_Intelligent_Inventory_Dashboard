"""Lightweight, local application logging, metrics and operation tracing.

Only application namespaces are configured. No extra services or dependencies.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from copy import copy
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import wraps
import logging
import os
from pathlib import Path
import re
import threading
from time import perf_counter
from uuid import uuid4


# Runtime keeps logs/; the regression runner can override this before import.
LOG_DIR = Path(
    os.environ.get("DASHBOARD_LOG_DIR") or (Path(__file__).resolve().parent / "logs")
).resolve()
RETENTION_DAYS = 7
MAX_LOG_BYTES = 1024 * 1024  # 1 MiB per file
CLEANUP_INTERVAL_SECONDS = 3600
LOG_NAME = re.compile(r"dashboard-(\d{4}-\d{2}-\d{2})(?:-(?:readable|block|([0-9]{3,})))?\.log")
APPLICATION_LOGGERS = ("presentation", "business_logic", "data_layer", __name__)
LOGGER = logging.getLogger(__name__)
_CONFIG_LOCK = threading.Lock()
_CONFIGURED = False


@dataclass(frozen=True)
class OperationContext:
    correlation_id: str
    flow: str
    operation: str
    depth: int


_CONTEXT: ContextVar[OperationContext | None] = ContextVar(
    "inventory_operation_context", default=None
)

# A batch returns atomically. If a specific record causes it to fail, retain
# the exception identity across nested boundaries until the root exits.
_RECORD_FAILURE: ContextVar[Exception | None] = ContextVar(
    "inventory_record_failure", default=None
)


@contextmanager
def record_scope():
    """Identify a failed record without swallowing errors or changing results."""
    try:
        yield
    except Exception as exc:
        if _CONTEXT.get() is not None:
            _RECORD_FAILURE.set(exc)
        raise


# The interaction ID survives a Streamlit callback/rerun via session state.
# The override is scoped to one flow and never changes nested flow names.
_CORRELATION_OVERRIDE: ContextVar[str | None] = ContextVar(
    "inventory_user_correlation", default=None
)

COMPONENT_LABELS = {
    "presentation.dashboard": "Dashboard UI",
    "business_logic.inventory_management": "Inventory Management",
    "business_logic.aging_stock_identification": "Aging Identification",
    "business_logic.action_management": "Action Management",
    "data_layer.repositories.inventory_repository": "Inventory Repository",
    "data_layer.repositories.action_repository": "Action Repository",
    "observability": "Observability",
}

# Only named, user-facing context fields can appear in an interaction block.
# Technical component events retain their previous format.
USER_DETAIL_FIELDS = (
    "Filter", "SelectedValue", "PreviousMake", "PreviousModel", "PreviousStockAge",
    "Make", "Model", "StockAge", "Vehicle", "VIN",
    "CurrentAction", "PreviousAction", "NewAction", "DraftAction",
)


OPERATION_LABELS = {
    "inventory.request": "Request inventory",
    "inventory.process": "Process inventory",
    "inventory.repository.read": "Retrieve inventory records",
    "aging.analyze": "Calculate stock age and aging status",
    "inventory.summary": "Calculate inventory KPIs",
    "actions.request": "Request proposed actions",
    "actions.retrieve": "Retrieve proposed actions",
    "actions.repository.read": "Read action records",
    "action.save_request": "Request action save",
    "actions.validate_and_save": "Validate and persist proposed action",
    "actions.repository.upsert": "Persist action record",
}


# [RQ-5-2] [RQ-5-3] [RQ-5-4] [RQ-5-6]
# Extract event fields and active correlation context for log formatting.
def record_fields(record: logging.LogRecord) -> dict:
    """Capture structured fields while the operation context is active."""
    context = _CONTEXT.get()
    event = getattr(record, "event", "message")
    payload = {
        "timestamp": datetime.fromtimestamp(record.created, timezone.utc)
        .isoformat(timespec="milliseconds"),
        "level": record.levelname,
        "component": record.name,
        "flow": context.flow if context else None,
        "correlation_id": context.correlation_id if context else None,
        "operation": context.operation if context else None,
        "depth": context.depth if context else None,
        "event": event,
        "message": record.getMessage(),
    }
    for field in ("outcome", "duration_ms", "record_count",
                  "success_count", "failure_count", "error_type"):
        if hasattr(record, field):
            payload[field] = getattr(record, field)
    details = getattr(record, "user_details", None)
    if details:
        payload["user_details"] = {
            key: details[key] for key in USER_DETAIL_FIELDS
            if key in details and details[key] is not None
        }
    return payload


def _single_line(value: object) -> str:
    """Prevent embedded control characters from creating forged log lines."""
    return "".join(
        char if char.isprintable() else repr(char)[1:-1]
        for char in str(value)
    )


class StructuredFormatter(logging.Formatter):
    """One readable, unpadded, multi-line block per chronological event."""

    # [RQ-5-2] [RQ-5-3] [RQ-5-4] [RQ-5-6]
    # Write structured timestamp, level, component, operation, outcome, CID, and applicable metrics.
    def format(self, record: logging.LogRecord) -> str:
        fields = record_fields(record)
        timestamp = fields["timestamp"].replace("T", " ").replace("+00:00", "Z")
        component = COMPONENT_LABELS.get(fields["component"], fields["component"])
        flow = fields["flow"] or "SYSTEM"
        operation = fields["operation"] or fields["event"]
        correlation = fields["correlation_id"] or "-"
        message = _single_line(fields["message"])
        outcome = fields.get("outcome")
        if outcome is None:
            if fields["event"].endswith(".started"):
                outcome = "started"
            elif fields["level"] == "WARNING":
                outcome = "warning"
            elif fields["level"] == "ERROR":
                outcome = "failure"
        parts = [
            f"[{timestamp}] [{fields['level']}] [{flow}] [{component}]",
            f"Operation={operation}",
            f"Event={fields['event']}",
            f"Message={message}",
        ]
        for key, value in fields.get("user_details", {}).items():
            parts.append(f"{key}={_single_line(value)}")
        parts.extend((
            f"Outcome={outcome.upper() if outcome else '-'}",
            f"CID={correlation}",
        ))
        # Retain CID and depth in each block; an interleaved trace can
        # always be identified without relying on the previous event.
        for key, label, suffix in (
            ("depth", "Depth", ""),
            ("duration_ms", "Duration", "ms"),
            ("record_count", "RecordCount", ""),
            ("success_count", "SuccessCount", ""),
            ("failure_count", "FailureCount", ""),
            ("error_type", "Error", ""),
        ):
            if fields.get(key) is not None:
                parts.append(f"{label}={fields[key]}{suffix}")
        return "\n".join(parts)


@dataclass(frozen=True)
class UserInteraction:
    correlation_id: str
    flow: str
    operation: str
    message: str
    component: str
    started: float
    details: tuple[tuple[str, str], ...] = ()


def _interaction_event(
    interaction: UserInteraction, event: str, outcome: str,
    message: str, count: int | None = None,
    details: dict[str, str] | None = None,
    failed_count: int = 0,
) -> None:
    token = _CONTEXT.set(OperationContext(
        interaction.correlation_id, interaction.flow, interaction.operation, 0
    ))
    try:
        extra = {"event": event, "outcome": outcome}
        user_details = dict(interaction.details)
        if details is not None:
            user_details.update(details)
        if user_details:
            extra["user_details"] = user_details
        if event == "user.completed":
            extra["duration_ms"] = round((perf_counter() - interaction.started) * 1000, 3)
            if count is not None:
                extra["record_count"] = count
            extra["success_count"] = (count or 0) if outcome == "success" else 0
            extra["failure_count"] = failed_count if outcome == "failure" else 0
        level = (logging.ERROR if outcome == "failure" else
                 logging.WARNING if outcome == "skipped" else logging.INFO)
        logging.getLogger(interaction.component).log(level, message, extra=extra)
    finally:
        _CONTEXT.reset(token)


# [RQ-5-2] [RQ-5-4]
# Establish the correlation ID for a user interaction.
def begin_user_interaction(flow: str, operation: str, message: str,
                           component: str, *,
                           details: dict[str, str] | None = None) -> UserInteraction:
    interaction = UserInteraction(uuid4().hex, flow, operation, message,
                                  component, perf_counter(),
                                  tuple((details or {}).items()))
    _interaction_event(interaction, "user.started", "started", message)
    return interaction


def finish_user_interaction(interaction: UserInteraction | None,
                            outcome: str = "success", count: int | None = None, *,
                            message: str | None = None,
                            details: dict[str, str] | None = None,
                            failed_count: int = 0) -> None:
    if interaction is not None:
        _interaction_event(interaction, "user.completed", outcome,
                           message if message is not None else interaction.message,
                           count, details, failed_count)


# [RQ-5-4]
# Propagate the UI interaction ID into the associated operation.
@contextmanager
def interaction_scope(interaction: UserInteraction | None):
    """Share a UI event's ID with only the associated system operation(s)."""
    token = _CORRELATION_OVERRIDE.set(interaction.correlation_id if interaction else None)
    try:
        yield
    finally:
        _CORRELATION_OVERRIDE.reset(token)


# [RQ-5-4]
@contextmanager
def request_correlation_scope():
    """Reserve the CID for a root request, including requests without a UI click."""
    correlation_id = _CORRELATION_OVERRIDE.get() or uuid4().hex
    token = _CORRELATION_OVERRIDE.set(correlation_id)
    try:
        yield correlation_id
    finally:
        _CORRELATION_OVERRIDE.reset(token)


# [RQ-5-4]
@contextmanager
def related_log_scope(correlation_id: str, flow: str, operation: str):
    """Correlate later diagnostics without creating another measured operation.

    Rendering takes place after the retrieval returns, so its diagnostics
    are not nested calls of the completed request.
    """
    token = _CONTEXT.set(OperationContext(correlation_id, flow, operation, 0))
    try:
        yield
    finally:
        _CONTEXT.reset(token)


class DailyLogHandler(logging.Handler):
    """Rotate at the UTC date boundary or configured per-file byte limit.

    The handler lock serializes writes within this local application process.
    Files are closed after each event to support Windows file operations.
    """

    def __init__(self, directory: Path, max_bytes: int = MAX_LOG_BYTES):
        super().__init__()
        if max_bytes <= 0:
            raise ValueError("max_bytes must be positive")
        self.directory = Path(directory)
        self.max_bytes = max_bytes

    def _payload(self, record: logging.LogRecord) -> bytes:
        payload = (self.format(record) + "\n\n").encode("utf-8")
        if len(payload) <= self.max_bytes:
            return payload

        # Preserve trace fields and do not split a block across files.
        # Bound unusually large messages rather than exceed the file limit.
        bounded = copy(record)
        bounded.msg = "[Message omitted: event exceeds log size limit]"
        bounded.args = ()
        payload = (self.format(bounded) + "\n\n").encode("utf-8")
        if len(payload) > self.max_bytes:
            raise ValueError("Structured event exceeds log size limit")
        return payload

    def _select_file(self, day: str, payload_size: int) -> Path:
        # Resume the last numbered file after restart; legacy files remain
        # separate. Include occupied sequences even if they are not files.
        sequence = 1
        for path in self.directory.iterdir():
            match = LOG_NAME.fullmatch(path.name)
            if match and match.group(1) == day and match.group(2):
                sequence = max(sequence, int(match.group(2)))

        while True:
            path = self.directory / f"dashboard-{day}-{sequence:03d}.log"
            if not path.is_symlink():
                if not path.exists():
                    return path
                if path.is_file() and path.stat().st_size + payload_size <= self.max_bytes:
                    return path
            sequence += 1

    # [RQ-5-1] [RQ-5-2] [RQ-5-7]
    # Persist structured events in local, UTC-dated and size-limited files.
    def emit(self, record: logging.LogRecord) -> None:
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            day = datetime.fromtimestamp(record.created, timezone.utc).date().isoformat()
            payload = self._payload(record)
            path = self._select_file(day, len(payload))
            # Binary append makes the size calculation exact for UTF-8,
            # including on Windows, where text mode may expand line endings.
            with path.open("ab") as file:
                file.write(payload)
        except Exception:
            # A failure of observability must not prevent inventory usage.
            self.handleError(record)


# [RQ-5-7]
# Delete eligible log files whose last modification time is over seven days.
def purge_expired_logs(
    directory: Path = LOG_DIR,
    now: datetime | None = None,
) -> int:
    """Remove only our regular daily log files whose last write is >7 days old.

    A daily file is retained until its newest entry has aged out. Unrelated
    files, directories and symlinks are left untouched.
    """
    cutoff = (now or datetime.now(timezone.utc)) - timedelta(days=RETENTION_DAYS)
    removed = 0
    try:
        entries = list(Path(directory).iterdir())
    except FileNotFoundError:
        return 0
    except OSError:
        LOGGER.warning("Unable to inspect log directory for retention")
        return 0

    for path in entries:
        match = LOG_NAME.fullmatch(path.name)
        if not match or (match.group(2) and int(match.group(2)) == 0):
            continue
        try:
            if path.is_symlink() or not path.is_file():
                continue
            # Validate the date as well as the filename shape.
            datetime.strptime(match.group(1), "%Y-%m-%d")
            if path.stat().st_mtime < cutoff.timestamp():
                path.unlink()
                removed += 1
        except FileNotFoundError:
            continue
        except ValueError:
            continue
        except OSError:
            LOGGER.warning("Unable to remove expired log file: %s", path.name)
    return removed


def _run_retention(directory: Path) -> None:
    removed = purge_expired_logs(directory)
    if removed:
        LOGGER.info(
            "Expired log files removed",
            extra={"event": "retention.cleanup", "record_count": removed}
        )


# [RQ-5-7]
# Perform hourly local cleanup while the application process is running.
def _retention_worker(directory: Path, stop: threading.Event) -> None:
    """Housekeeping continues even without Streamlit interactions."""
    while not stop.wait(CLEANUP_INTERVAL_SECONDS):
        _run_retention(directory)


# [RQ-5-1] [RQ-5-2] [RQ-5-7]
# Configure standard-library logging, local output, and startup/hourly retention.
def configure_logging() -> None:
    """Start application logging once per process, despite Streamlit reruns."""
    global _CONFIGURED
    with _CONFIG_LOCK:
        if _CONFIGURED:
            return

        formatter = StructuredFormatter()
        console = logging.StreamHandler()
        console.terminator = "\n\n"
        console.setFormatter(formatter)
        file_handler = DailyLogHandler(LOG_DIR)
        file_handler.setFormatter(formatter)

        for name in APPLICATION_LOGGERS:
            logger = logging.getLogger(name)
            logger.setLevel(logging.INFO)
            logger.addHandler(console)
            logger.addHandler(file_handler)
            # Do not duplicate records in Streamlit/root logging.
            logger.propagate = False

        _run_retention(LOG_DIR)
        # A single daemon is sufficient for this local application. It
        # will exit automatically when the Streamlit process stops.
        threading.Thread(
            target=_retention_worker,
            args=(LOG_DIR, threading.Event()),
            name="dashboard-log-retention",
            daemon=True,
        ).start()
        _CONFIGURED = True
        LOGGER.info(
            "Application observability initialized; max file size is 1 MiB; retention is 7 days",
            extra={"event": "observability.initialized"}
        )


# [RQ-5-3] [RQ-5-6]
# Determine the applicable returned or persisted record count.
def _completed_count(result: object) -> int | None:
    if isinstance(result, list):
        return len(result)
    if isinstance(result, dict):
        if "success" in result:
            return int(bool(result["success"] and result.get("record")))
        # Repository upsert returns one persisted record.
        if "vin" in result:
            return 1
        if "total_count" in result:
            return result["total_count"]
    return None


# [RQ-5-1] [RQ-5-2] [RQ-5-3] [RQ-5-4] [RQ-5-5]
# [RQ-5-6]
# Observe component boundaries, propagate CID, and record completion duration/count/outcome.
def observe(flow: str, operation: str, *, single_record: bool = False):
    """Instrument a synchronous component boundary without changing its API.

    A root call creates a UUID; nested calls inherit it and the root flow.
    Depth 0 identifies flow-level completions for aggregate record metrics.
    Successful counts are returned/affected records, not operation totals.
    A known failing record counts once; an unknown file/batch failure counts
    zero identified records, with Outcome=FAILURE. Atomic batches produce no
    successful output on failure. The ContextVars are reset on every root exit.
    """
    def decorate(function):
        logger = logging.getLogger(function.__module__)

        @wraps(function)
        def wrapped(*args, **kwargs):
            parent = _CONTEXT.get()
            context = OperationContext(
                correlation_id=(parent.correlation_id if parent else
                                (_CORRELATION_OVERRIDE.get() or uuid4().hex)),
                flow=parent.flow if parent else flow,
                operation=operation,
                depth=parent.depth + 1 if parent else 0,
            )
            token = _CONTEXT.set(context)
            failure_token = _RECORD_FAILURE.set(None) if parent is None else None
            started = perf_counter()

            def complete(success, count, error_type=None, failed_count=0):
                fields = {
                    "event": "operation.completed",
                    "outcome": "success" if success else "failure",
                    "duration_ms": round((perf_counter() - started) * 1000, 3),
                    "record_count": count,
                    "success_count": (count or 0) if success else 0,
                    "failure_count": failed_count if not success else 0,
                }
                if error_type:
                    fields["error_type"] = error_type
                logger.log(
                    logging.INFO if success else logging.ERROR,
                    f"{OPERATION_LABELS.get(operation, operation)} "
                    f"{'completed' if success else 'failed'}",
                    extra=fields,
                )

            try:
                logger.info(
                    f"{OPERATION_LABELS.get(operation, operation)} started",
                    extra={"event": "operation.started", "outcome": "started"}
                )
                try:
                    result = function(*args, **kwargs)
                except Exception as exc:
                    failed_count = int(single_record or _RECORD_FAILURE.get() is exc)
                    complete(False, 0, type(exc).__name__, failed_count)
                    raise

                # Action Management returns failure results rather than
                # raising for validation and handled persistence errors.
                success = not (
                    isinstance(result, dict) and result.get("success") is False
                )
                complete(success, _completed_count(result),
                         failed_count=int(single_record and not success))
                return result
            finally:
                if failure_token is not None:
                    _RECORD_FAILURE.reset(failure_token)
                _CONTEXT.reset(token)

        return wrapped
    return decorate
