"""Unit-level observability decisions; IO, clock and logger boundaries are mocked."""
from datetime import datetime, timezone
import logging
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch
import pytest
import observability as obs

@pytest.mark.parametrize("level,event,outcome,expected", [
    pytest.param(
        logging.INFO, "operation.started", None, "STARTED",
        id='20-operation.started-None-STARTED',
        marks=pytest.mark.test_case(
            id='UT-089',
            requirements=(),
            objective='formatter outcome[20-operation.started-None-STARTED]',
            acceptance_criteria='For an INFO operation.started record without an explicit outcome, format Outcome=STARTED. Use the default SYSTEM flow and unknown.component label; escape the embedded message newline.',
        ),
    ),
    pytest.param(
        logging.WARNING, "message", None, "WARNING",
        id='30-message-None-WARNING',
        marks=pytest.mark.test_case(
            id='UT-090',
            requirements=(),
            objective='formatter outcome[30-message-None-WARNING]',
            acceptance_criteria='For a WARNING message without an explicit outcome, format Outcome=WARNING. Use the default SYSTEM flow and unknown.component label; escape the embedded message newline.',
        ),
    ),
    pytest.param(
        logging.ERROR, "message", None, "FAILURE",
        id='40-message-None-FAILURE',
        marks=pytest.mark.test_case(
            id='UT-091',
            requirements=(),
            objective='formatter outcome[40-message-None-FAILURE]',
            acceptance_criteria='For an ERROR message without an explicit outcome, format Outcome=FAILURE. Use the default SYSTEM flow and unknown.component label; escape the embedded message newline.',
        ),
    ),
    pytest.param(
        logging.INFO, "message", None, "-",
        id='20-message-None--',
        marks=pytest.mark.test_case(
            id='UT-092',
            requirements=(),
            objective='formatter outcome[20-message-None--]',
            acceptance_criteria='For an INFO message without an explicit outcome, format Outcome=-. Use the default SYSTEM flow and unknown.component label; escape the embedded message newline.',
        ),
    ),
    pytest.param(
        logging.ERROR, "operation.started", "skipped", "SKIPPED",
        id='40-operation.started-skipped-SKIPPED',
        marks=pytest.mark.test_case(
            id='UT-093',
            requirements=(),
            objective='formatter outcome[40-operation.started-skipped-SKIPPED]',
            acceptance_criteria='For an ERROR operation.started record explicitly marked skipped, format Outcome=SKIPPED (explicit outcome takes precedence). Use the default SYSTEM flow and unknown.component label; escape the embedded message newline.',
        ),
    ),
])
def test_formatter_outcome(level, event, outcome, expected):
    rec = logging.LogRecord("unknown.component", level, "", 1, "hello\nworld", (), None)
    rec.event = event
    rec.outcome = outcome
    assert f"Outcome={expected}" in obs.StructuredFormatter().format(rec)
    assert "[SYSTEM] [unknown.component]" in obs.StructuredFormatter().format(rec)
    assert "Message=hello\\nworld" in obs.StructuredFormatter().format(rec)


@pytest.mark.parametrize("details,expected", [
    pytest.param(
        None, None,
        id='none',
        marks=pytest.mark.test_case(
            id='UT-094',
            requirements=(),
            objective='record detail whitelist[none]',
            acceptance_criteria='If user details are absent, return no user details and preserve RecordCount=0.',
        ),
    ),
    pytest.param(
        {"Make": "Toyota"}, {"Make": "Toyota"},
        id='allowed',
        marks=pytest.mark.test_case(
            id='UT-095',
            requirements=(),
            objective='record detail whitelist[allowed]',
            acceptance_criteria='Keep the allowed Make=Toyota detail and preserve RecordCount=0.',
        ),
    ),
    pytest.param(
        {"Make": None}, {},
        id='null',
        marks=pytest.mark.test_case(
            id='UT-096',
            requirements=(),
            objective='record detail whitelist[null]',
            acceptance_criteria='Omit the null Make detail, leaving an empty details dictionary; preserve RecordCount=0.',
        ),
    ),
    pytest.param(
        {"Unknown": "sensitive"}, {},
        id='unknown',
        marks=pytest.mark.test_case(
            id='UT-097',
            requirements=(),
            objective='record detail whitelist[unknown]',
            acceptance_criteria='Omit the unapproved Unknown detail, leaving an empty details dictionary; preserve RecordCount=0.',
        ),
    ),
])
def test_record_detail_whitelist(details, expected):
    rec = logging.LogRecord("test", logging.INFO, "", 1, "event", (), None)
    rec.user_details = details
    rec.record_count = 0
    fields = obs.record_fields(rec)
    assert fields.get("user_details") == expected
    assert fields["record_count"] == 0


@pytest.mark.parametrize("value,expected", [
    pytest.param(
        [], 0,
        id='empty-list',
        marks=pytest.mark.test_case(
            id='UT-098',
            requirements=('RQ-5-3',),
            objective='completed count[empty-list]',
            acceptance_criteria='An empty result list yields a completed record count of 0.',
        ),
    ),
    pytest.param(
        [1,2], 2,
        id='list',
        marks=pytest.mark.test_case(
            id='UT-099',
            requirements=('RQ-5-3',),
            objective='completed count[list]',
            acceptance_criteria='A result list containing two items yields a completed record count of 2.',
        ),
    ),
    pytest.param(
        {"success":False,"record":{"vin":"A"}}, 0,
        id='fail-record',
        marks=pytest.mark.test_case(
            id='UT-100',
            requirements=('RQ-5-3',),
            objective='completed count[fail-record]',
            acceptance_criteria='A failure response containing a record yields a completed record count of 0 (not a successful output).',
        ),
    ),
    pytest.param(
        {"success":True,"record":None}, 0,
        id='success-no-record',
        marks=pytest.mark.test_case(
            id='UT-101',
            requirements=('RQ-5-3',),
            objective='completed count[success-no-record]',
            acceptance_criteria='A success response without a record yields a completed record count of 0.',
        ),
    ),
    pytest.param(
        {"success":True,"record":{"vin":"A"}}, 1,
        id='success-record',
        marks=pytest.mark.test_case(
            id='UT-102',
            requirements=('RQ-5-3',),
            objective='completed count[success-record]',
            acceptance_criteria='A success response containing one record yields a completed record count of 1.',
        ),
    ),
    pytest.param(
        {"vin":"A"}, 1,
        id='vin',
        marks=pytest.mark.test_case(
            id='UT-103',
            requirements=('RQ-5-3',),
            objective='completed count[vin]',
            acceptance_criteria='A single dictionary representing VIN A yields a completed record count of 1.',
        ),
    ),
    pytest.param(
        {"total_count":0}, 0,
        id='summary',
        marks=pytest.mark.test_case(
            id='UT-104',
            requirements=('RQ-5-3',),
            objective='completed count[summary]',
            acceptance_criteria='An inventory summary with total_count=0 yields a completed record count of 0.',
        ),
    ),
    pytest.param(
        {}, None,
        id='dict',
        marks=pytest.mark.test_case(
            id='UT-105',
            requirements=('RQ-5-3',),
            objective='completed count[dict]',
            acceptance_criteria='An empty dictionary has no inferable completed record count (None).',
        ),
    ),
    pytest.param(
        None, None,
        id='none',
        marks=pytest.mark.test_case(
            id='UT-106',
            requirements=('RQ-5-3',),
            objective='completed count[none]',
            acceptance_criteria='A None return value has no inferable completed record count (None).',
        ),
    ),
])
def test_completed_count(value, expected):
    assert obs._completed_count(value) == expected


@pytest.mark.parametrize("result, outcome", [
    pytest.param(
        None, "success",
        id='scalar',
        marks=pytest.mark.test_case(
            id='UT-107',
            requirements=('RQ-5-3', 'RQ-5-6'),
            objective='observe result decision[scalar]',
            acceptance_criteria='Return the original None value; log outcome=success, SuccessCount=0 and FailureCount=0. Restore the operation context after completion.',
        ),
    ),
    pytest.param(
        {}, "success",
        id='dict-no-result',
        marks=pytest.mark.test_case(
            id='UT-108',
            requirements=('RQ-5-3', 'RQ-5-6'),
            objective='observe result decision[dict-no-result]',
            acceptance_criteria='Return the original empty dictionary; log outcome=success, SuccessCount=0 and FailureCount=0. Restore the operation context after completion.',
        ),
    ),
    pytest.param(
        {"success":False,"record":None}, "failure",
        id='dict-failure',
        marks=pytest.mark.test_case(
            id='UT-109',
            requirements=('RQ-5-3', 'RQ-5-6'),
            objective='observe result decision[dict-failure]',
            acceptance_criteria='Return the original failure response without a record; log outcome=failure, SuccessCount=0 and FailureCount=0 (no identified failed record). Restore the operation context after completion.',
        ),
    ),
    pytest.param(
        {"success":True,"record":{"vin":"A"}}, "success",
        id='dict-success',
        marks=pytest.mark.test_case(
            id='UT-110',
            requirements=('RQ-5-3', 'RQ-5-6'),
            objective='observe result decision[dict-success]',
            acceptance_criteria='Return the original success response with VIN A; log outcome=success, SuccessCount=1 and FailureCount=0. Restore the operation context after completion.',
        ),
    ),
])
def test_observe_result_decision(result, outcome):
    @obs.observe("DF-01","unit.example")
    def target():
        return result
    with patch.object(logging, "getLogger", wraps=logging.getLogger):
        # Decorator has captured its logger; intercept that logger, not the function.
        logger = logging.getLogger(target.__module__)
        with patch.object(logger, "log") as log, patch.object(logger, "info"):
            assert target() == result
    extra = log.call_args.kwargs["extra"]
    assert extra["outcome"] == outcome
    assert extra["success_count"] == int(result == {"success":True,"record":{"vin":"A"}})
    assert extra["failure_count"] == 0  # no specific failed record is identified
    assert obs._CONTEXT.get() is None


@pytest.mark.test_case(
    id='UT-111',
    requirements=('RQ-5-4',),
    objective='observe nested and override and exception',
    acceptance_criteria='Propagate the nested OSError ("mock"). Outer and inner operations use the same CID and DF-01 flow with depths 0 and 1; restore both operation context and correlation override.',
)
def test_observe_nested_and_override_and_exception():
    contexts = []
    @obs.observe("DF-02.2","nested")
    def inner():
        contexts.append(obs._CONTEXT.get())
        raise OSError("mock")
    @obs.observe("DF-01","root")
    def outer():
        contexts.append(obs._CONTEXT.get())
        inner()
    with obs.request_correlation_scope() as cid:
        with obs.request_correlation_scope() as nested_cid:
            assert cid == nested_cid
            with pytest.raises(OSError, match="mock"):
                outer()
        assert obs._CONTEXT.get() is None
    assert obs._CORRELATION_OVERRIDE.get() is None
    assert [(c.correlation_id,c.flow,c.depth) for c in contexts] == [(cid,"DF-01",0),(cid,"DF-01",1)]


@pytest.mark.parametrize("outcome,count,details,level", [
    pytest.param(
        "success", 0, {"Make":"Toyota"}, logging.INFO,
        id='success',
        marks=pytest.mark.test_case(
            id='UT-112',
            requirements=('RQ-5-2', 'RQ-5-3', 'RQ-5-4', 'RQ-5-6'),
            objective='user interaction[success]',
            acceptance_criteria='Start a user.started event with no success/failure counts; use its CID and nested render operation during the interaction. Complete at INFO, message "done", RecordCount=0, SuccessCount=0, FailureCount=0, Make=Toyota and nonnegative duration; restore contexts.',
        ),
    ),
    pytest.param(
        "failure", None, None, logging.ERROR,
        id='failure',
        marks=pytest.mark.test_case(
            id='UT-113',
            requirements=('RQ-5-2', 'RQ-5-3', 'RQ-5-4', 'RQ-5-6'),
            objective='user interaction[failure]',
            acceptance_criteria='Start a user.started event with no success/failure counts; use its CID and nested render operation during the interaction. Complete at ERROR, message "done", no record count/details, SuccessCount=0, FailureCount=0 and nonnegative duration; restore contexts.',
        ),
    ),
    pytest.param(
        "skipped", None, {}, logging.WARNING,
        id='skipped',
        marks=pytest.mark.test_case(
            id='UT-114',
            requirements=('RQ-5-2', 'RQ-5-3', 'RQ-5-4', 'RQ-5-6'),
            objective='user interaction[skipped]',
            acceptance_criteria='Start a user.started event with no success/failure counts; use its CID and nested render operation during the interaction. Complete at WARNING, message "done", no record count/details, SuccessCount=0, FailureCount=0 and nonnegative duration; restore contexts.',
        ),
    ),
])
def test_user_interaction(outcome,count,details,level):
    logger = logging.getLogger("test.interaction")
    with patch.object(logger, "log") as log:
        event = obs.begin_user_interaction("UI","unit","clicked","test.interaction")
        assert log.call_args.kwargs["extra"]["event"] == "user.started"
        assert "success_count" not in log.call_args.kwargs["extra"]
        assert "failure_count" not in log.call_args.kwargs["extra"]
        with obs.interaction_scope(event):
            assert obs._CORRELATION_OVERRIDE.get() == event.correlation_id
            with obs.related_log_scope(event.correlation_id,"UI","render"):
                assert obs._CONTEXT.get().operation == "render"
        obs.finish_user_interaction(event,outcome,count,message="done",details=details)
    assert log.call_args.args == (level,"done")
    extra = log.call_args.kwargs["extra"]
    assert extra["event"] == "user.completed"
    assert extra.get("record_count") == count
    assert extra.get("user_details") == (details or None)
    assert extra["duration_ms"] >= 0
    assert extra["success_count"] == ((count or 0) if outcome == "success" else 0)
    assert extra["failure_count"] == 0
    assert obs._CONTEXT.get() is None
    with obs.interaction_scope(None):
        assert obs._CORRELATION_OVERRIDE.get() is None
    obs.finish_user_interaction(None)


@pytest.mark.parametrize("max_bytes,payload_length,short_length,throws", [
    pytest.param(
        100, 20, 20, False,
        id='100-20-20-False',
        marks=pytest.mark.test_case(
            id='UT-115',
            requirements=(),
            objective='log payload size[100-20-20-False]',
            acceptance_criteria='A 20-byte message under the 100-byte limit produces a 22-byte payload (including separators); format once.',
        ),
    ),
    pytest.param(
        100, 98, 98, False,
        id='100-98-98-False',
        marks=pytest.mark.test_case(
            id='UT-116',
            requirements=(),
            objective='log payload size[100-98-98-False]',
            acceptance_criteria='A 98-byte message under the 100-byte limit produces exactly 100 bytes including separators; format once.',
        ),
    ),
    pytest.param(
        100, 150, 30, False,
        id='100-150-30-False',
        marks=pytest.mark.test_case(
            id='UT-117',
            requirements=(),
            objective='log payload size[100-150-30-False]',
            acceptance_criteria='A 150-byte message exceeds the 100-byte limit; format again using the 30-byte fallback, yielding 32 bytes including separators.',
        ),
    ),
    pytest.param(
        100, 150, 120, True,
        id='100-150-120-True',
        marks=pytest.mark.test_case(
            id='UT-118',
            requirements=(),
            objective='log payload size[100-150-120-True]',
            acceptance_criteria='If both the original 150-byte message and 120-byte fallback exceed the 100-byte limit, raise ValueError containing "exceeds"; format twice.',
        ),
    ),
])
def test_log_payload_size(max_bytes,payload_length,short_length,throws):
    handler = obs.DailyLogHandler(Path("mock"),max_bytes)
    rec = logging.LogRecord("test",logging.INFO,"",1,"long",(),None)
    with patch.object(handler,"format",side_effect=["x"*payload_length,"y"*short_length]) as fmt:
        if throws:
            with pytest.raises(ValueError,match="exceeds"):
                handler._payload(rec)
        else:
            payload = handler._payload(rec)
            assert len(payload) == (payload_length if payload_length+2 <= max_bytes else short_length)+2
        assert fmt.call_count == (1 if payload_length+2 <= max_bytes else 2)


@pytest.mark.test_case(
    id='UT-119',
    requirements=(),
    objective='log invalid size',
    acceptance_criteria='Reject a zero-byte maximum log size with ValueError containing "positive".',
)
def test_log_invalid_size():
    with pytest.raises(ValueError,match="positive"):
        obs.DailyLogHandler(Path("mock"),0)


@pytest.mark.parametrize("name,expected", [
    pytest.param(
        "other.txt", 0,
        id='nonmatching',
        marks=pytest.mark.test_case(
            id='UT-120',
            requirements=('RQ-5-7',),
            objective='retention name decision[nonmatching]',
            acceptance_criteria='Ignore an unrelated file named other.txt, even if old; return zero removals and never unlink it.',
        ),
    ),
    pytest.param(
        "dashboard-2026-12-01-000.log", 0,
        id='zero',
        marks=pytest.mark.test_case(
            id='UT-121',
            requirements=(),
            objective='retention name decision[zero]',
            acceptance_criteria='Ignore a log with invalid sequence 000, even if old; return zero removals and never unlink it.',
        ),
    ),
    pytest.param(
        "dashboard-2026-12-01.log", 1,
        id='legacy',
        marks=pytest.mark.test_case(
            id='UT-122',
            requirements=('RQ-5-7',),
            objective='retention name decision[legacy]',
            acceptance_criteria='For an expired, eligible legacy date-named log, unlink once and report one removal.',
        ),
    ),
    pytest.param(
        "dashboard-2026-12-01-001.log", 1,
        id='numbered',
        marks=pytest.mark.test_case(
            id='UT-123',
            requirements=('RQ-5-7',),
            objective='retention name decision[numbered]',
            acceptance_criteria='For an expired, eligible numbered log (001), unlink once and report one removal.',
        ),
    ),
    pytest.param(
        "dashboard-2026-99-99-001.log", 0,
        id='invalid-date',
        marks=pytest.mark.test_case(
            id='UT-124',
            requirements=(),
            objective='retention name decision[invalid-date]',
            acceptance_criteria='Ignore a filename with an invalid calendar date; report zero removals and never unlink it.',
        ),
    ),
])
def test_retention_name_decision(name,expected):
    entry = MagicMock(spec=Path)
    entry.name = name
    entry.is_symlink.return_value = False
    entry.is_file.return_value = True
    entry.stat.return_value.st_mtime = 0
    with patch.object(Path,"iterdir",return_value=iter([entry])):
        assert obs.purge_expired_logs(Path("mock"),datetime(2026,12,20,tzinfo=timezone.utc)) == expected
    assert entry.unlink.call_count == expected


@pytest.mark.parametrize("symlink,is_file,age,expected", [
    pytest.param(
        True, True, 8, 0,
        id='symlink',
        marks=pytest.mark.test_case(
            id='UT-125',
            requirements=(),
            objective='retention entry decision[symlink]',
            acceptance_criteria='Do not follow or delete a symbolic link, even if eight days old; report zero removals.',
        ),
    ),
    pytest.param(
        False, False, 8, 0,
        id='directory',
        marks=pytest.mark.test_case(
            id='UT-126',
            requirements=(),
            objective='retention entry decision[directory]',
            acceptance_criteria='Do not delete a directory matching the log naming pattern, even if eight days old; report zero removals.',
        ),
    ),
    pytest.param(
        False, True, 7, 0,
        id='boundary',
        marks=pytest.mark.test_case(
            id='UT-127',
            requirements=('RQ-5-7',),
            objective='retention entry decision[boundary]',
            acceptance_criteria='Keep a regular eligible log exactly seven days old; report zero removals and never unlink it.',
        ),
    ),
    pytest.param(
        False, True, 8, 1,
        id='expired',
        marks=pytest.mark.test_case(
            id='UT-128',
            requirements=('RQ-5-7',),
            objective='retention entry decision[expired]',
            acceptance_criteria='Delete an eligible regular log eight days old; unlink once and report one removal.',
        ),
    ),
])
def test_retention_entry_decision(symlink,is_file,age,expected):
    now = datetime(2026,12,20,tzinfo=timezone.utc)
    entry = MagicMock(spec=Path)
    entry.name = "dashboard-2026-12-01-001.log"
    entry.is_symlink.return_value = symlink
    entry.is_file.return_value = is_file
    entry.stat.return_value.st_mtime = now.timestamp()-age*86400
    with patch.object(Path,"iterdir",return_value=iter([entry])):
        assert obs.purge_expired_logs(Path("mock"),now) == expected
    assert entry.unlink.call_count == expected


@pytest.mark.parametrize("error", [
    pytest.param(
        FileNotFoundError(),
        id='error0',
        marks=pytest.mark.test_case(
            id='UT-129',
            requirements=(),
            objective='retention directory error[error0]',
            acceptance_criteria='If the log directory is missing (FileNotFoundError), return zero removals without propagating the error.',
        ),
    ),
    pytest.param(
        OSError(),
        id='error1',
        marks=pytest.mark.test_case(
            id='UT-130',
            requirements=(),
            objective='retention directory error[error1]',
            acceptance_criteria='If enumerating the log directory raises OSError, return zero removals without propagating the error.',
        ),
    ),
])
def test_retention_directory_error(error):
    with patch.object(Path,"iterdir",side_effect=error):
        assert obs.purge_expired_logs(Path("mock")) == 0


@pytest.mark.parametrize("error", [
    pytest.param(
        FileNotFoundError(),
        id='error0',
        marks=pytest.mark.test_case(
            id='UT-131',
            requirements=(),
            objective='retention file error[error0]',
            acceptance_criteria='If a candidate file disappears before its metadata is read, return zero removals and do not unlink it.',
        ),
    ),
    pytest.param(
        OSError(),
        id='error1',
        marks=pytest.mark.test_case(
            id='UT-132',
            requirements=(),
            objective='retention file error[error1]',
            acceptance_criteria='If reading candidate file metadata raises OSError, return zero removals and do not unlink it.',
        ),
    ),
])
def test_retention_file_error(error):
    entry = MagicMock(spec=Path)
    entry.name = "dashboard-2026-12-01-001.log"
    entry.is_symlink.return_value = False
    entry.is_file.return_value = True
    entry.stat.side_effect = error
    with patch.object(Path,"iterdir",return_value=iter([entry])):
        assert obs.purge_expired_logs(Path("mock")) == 0
    entry.unlink.assert_not_called()


@pytest.mark.test_case(
    id='UT-133',
    requirements=('RQ-5-7',),
    objective='configure logging once without real handlers or threads',
    acceptance_criteria='Calling logging configuration twice starts only one cleanup worker and runs initial cleanup once. Obtain each application logger once; do not repeat setup.',
)
def test_configure_logging_once_without_real_handlers_or_threads():
    with patch.object(obs,"_CONFIGURED",False), patch.object(obs,"_run_retention") as purge, \
         patch.object(obs.threading,"Thread") as thread, \
         patch.object(obs.logging,"getLogger") as get_logger, \
         patch.object(obs,"DailyLogHandler"):
        obs.configure_logging()
        obs.configure_logging()
    purge.assert_called_once_with(obs.LOG_DIR)
    thread.return_value.start.assert_called_once()
    assert get_logger.call_count == len(obs.APPLICATION_LOGGERS)

@pytest.mark.parametrize("names,occupied,expected", [
    pytest.param(
        [], {}, 1,
        id='empty',
        marks=pytest.mark.test_case(
            id='UT-134',
            requirements=(),
            objective='select log file[empty]',
            acceptance_criteria='With no existing logs, select dashboard-2026-12-20-001.log.',
        ),
    ),
    pytest.param(
        ["other.txt"], {}, 1,
        id='nonmatching',
        marks=pytest.mark.test_case(
            id='UT-135',
            requirements=(),
            objective='select log file[nonmatching]',
            acceptance_criteria='Ignore an unrelated filename and select dashboard-2026-12-20-001.log.',
        ),
    ),
    pytest.param(
        ["dashboard-2026-12-19-009.log"], {}, 1,
        id='other-day',
        marks=pytest.mark.test_case(
            id='UT-136',
            requirements=(),
            objective='select log file[other-day]',
            acceptance_criteria="Ignore the previous day's numbered log and select dashboard-2026-12-20-001.log.",
        ),
    ),
    pytest.param(
        ["dashboard-2026-12-20.log"], {}, 1,
        id='legacy',
        marks=pytest.mark.test_case(
            id='UT-137',
            requirements=(),
            objective='select log file[legacy]',
            acceptance_criteria="Ignore the current day's unnumbered legacy file for selection; select dashboard-2026-12-20-001.log.",
        ),
    ),
    pytest.param(
        ["dashboard-2026-12-20-003.log"], {3:"fits"}, 3,
        id='fits',
        marks=pytest.mark.test_case(
            id='UT-138',
            requirements=(),
            objective='select log file[fits]',
            acceptance_criteria='With 70 bytes already in file 003 and a 30-byte payload under a 100-byte limit, continue using file 003.',
        ),
    ),
    pytest.param(
        ["dashboard-2026-12-20-003.log"], {3:"full"}, 4,
        id='full',
        marks=pytest.mark.test_case(
            id='UT-139',
            requirements=(),
            objective='select log file[full]',
            acceptance_criteria='With 90 bytes already in file 003 and a 30-byte payload over the remaining capacity, select file 004.',
        ),
    ),
    pytest.param(
        ["dashboard-2026-12-20-003.log"], {3:"directory"}, 4,
        id='directory',
        marks=pytest.mark.test_case(
            id='UT-140',
            requirements=(),
            objective='select log file[directory]',
            acceptance_criteria='If file 003 is a directory, skip it and select file 004.',
        ),
    ),
    pytest.param(
        ["dashboard-2026-12-20-003.log"], {3:"symlink"}, 4,
        id='symlink',
        marks=pytest.mark.test_case(
            id='UT-141',
            requirements=(),
            objective='select log file[symlink]',
            acceptance_criteria='If file 003 is a symbolic link, skip it and select file 004.',
        ),
    ),
])
def test_select_log_file(names,occupied,expected):
    day="2026-12-20"
    handler=obs.DailyLogHandler(Path("mock"),100)
    def kind(path):
        return occupied.get(int(path.stem.split("-")[-1]))
    with patch.object(Path,"iterdir",return_value=iter([Path(n) for n in names])), \
         patch.object(Path,"is_symlink",autospec=True,side_effect=lambda p:kind(p)=="symlink"), \
         patch.object(Path,"exists",autospec=True,side_effect=lambda p:kind(p) is not None), \
         patch.object(Path,"is_file",autospec=True,side_effect=lambda p:kind(p)!="directory"), \
         patch.object(Path,"stat",autospec=True,side_effect=lambda p:Mock(st_size=70 if kind(p)=="fits" else 90)):
        assert handler._select_file(day,30).name==f"dashboard-{day}-{expected:03d}.log"


@pytest.mark.parametrize("error", [
    pytest.param(
        None,
        id='None',
        marks=pytest.mark.test_case(
            id='UT-142',
            requirements=(),
            objective='emit isolated[None]',
            acceptance_criteria='Open the selected log once in binary append mode; successful write triggers no error handler.',
        ),
    ),
    pytest.param(
        OSError("disk full"),
        id='error1',
        marks=pytest.mark.test_case(
            id='UT-143',
            requirements=(),
            objective='emit isolated[error1]',
            acceptance_criteria='Open the selected log once in binary append mode; simulated disk-full failure triggers the error handler once without propagating the exception.',
        ),
    ),
])
def test_emit_isolated(error):
    handler=obs.DailyLogHandler(Path("mock"))
    rec=logging.LogRecord("test",logging.INFO,"",1,"event",(),None)
    with patch.object(Path,"mkdir"), patch.object(handler,"_payload",return_value=b"event\n\n"), \
         patch.object(handler,"_select_file",return_value=Path("mock/file.log")), \
         patch.object(Path,"open") as open_file, patch.object(handler,"handleError") as handle:
        open_file.return_value.__enter__.return_value.write.side_effect=error
        handler.emit(rec)
    open_file.assert_called_once_with("ab")
    assert handle.call_count==int(error is not None)


@pytest.mark.parametrize("removed", [
    pytest.param(
        0,
        id='0',
        marks=pytest.mark.test_case(
            id='UT-144',
            requirements=(),
            objective='run retention reports only removal[0]',
            acceptance_criteria='When cleanup removes zero files, do not emit a cleanup info message.',
        ),
    ),
    pytest.param(
        2,
        id='2',
        marks=pytest.mark.test_case(
            id='UT-145',
            requirements=(),
            objective='run retention reports only removal[2]',
            acceptance_criteria='When cleanup removes two files, emit one cleanup info message.',
        ),
    ),
])
def test_run_retention_reports_only_removal(removed):
    with patch.object(obs,"purge_expired_logs",return_value=removed), patch.object(obs.LOGGER,"info") as log:
        obs._run_retention(Path("mock"))
    assert log.call_count==int(bool(removed))

@pytest.mark.test_case(
    id='UT-146',
    requirements=(),
    objective='formatter user details',
    acceptance_criteria='Escape the newline in the allowed Make detail (Toyota followed by Camry); omit the unapproved Unknown detail.',
)
def test_formatter_user_details():
    rec=logging.LogRecord("test",logging.INFO,"",1,"event",(),None)
    rec.user_details={"Make":"Toyota\nCamry","Unknown":"sensitive"}
    actual=obs.StructuredFormatter().format(rec)
    assert "Make=Toyota\\nCamry" in actual
    assert "Unknown=" not in actual
