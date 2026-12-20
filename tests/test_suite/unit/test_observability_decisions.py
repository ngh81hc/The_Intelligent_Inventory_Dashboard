"""Unit-level observability decisions; IO, clock and logger boundaries are mocked."""
from datetime import datetime, timezone
import logging
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch
import pytest
import observability as obs

@pytest.mark.parametrize("level,event,outcome,expected", [
    (logging.INFO, "operation.started", None, "STARTED"),
    (logging.WARNING, "message", None, "WARNING"),
    (logging.ERROR, "message", None, "FAILURE"),
    (logging.INFO, "message", None, "-"),
    (logging.ERROR, "operation.started", "skipped", "SKIPPED"),
])
def test_formatter_outcome(level, event, outcome, expected):
    # Acceptance Criteria [20-operation.started-None-STARTED]:
    #   For an INFO operation.started record without an explicit outcome, format Outcome=STARTED.
    #   Use the default SYSTEM flow and unknown.component label; escape the embedded message newline.
    # Acceptance Criteria [30-message-None-WARNING]:
    #   For a WARNING message without an explicit outcome, format Outcome=WARNING.
    #   Use the default SYSTEM flow and unknown.component label; escape the embedded message newline.
    # Acceptance Criteria [40-message-None-FAILURE]:
    #   For an ERROR message without an explicit outcome, format Outcome=FAILURE.
    #   Use the default SYSTEM flow and unknown.component label; escape the embedded message newline.
    # Acceptance Criteria [20-message-None--]:
    #   For an INFO message without an explicit outcome, format Outcome=-.
    #   Use the default SYSTEM flow and unknown.component label; escape the embedded message newline.
    # Acceptance Criteria [40-operation.started-skipped-SKIPPED]:
    #   For an ERROR operation.started record explicitly marked skipped, format Outcome=SKIPPED (explicit
    #   outcome takes precedence).
    #   Use the default SYSTEM flow and unknown.component label; escape the embedded message newline.
    rec = logging.LogRecord("unknown.component", level, "", 1, "hello\nworld", (), None)
    rec.event = event
    rec.outcome = outcome
    assert f"Outcome={expected}" in obs.StructuredFormatter().format(rec)
    assert "[SYSTEM] [unknown.component]" in obs.StructuredFormatter().format(rec)
    assert "Message=hello\\nworld" in obs.StructuredFormatter().format(rec)


@pytest.mark.parametrize("details,expected", [
    (None, None), ({"Make": "Toyota"}, {"Make": "Toyota"}),
    ({"Make": None}, {}), ({"Unknown": "sensitive"}, {}),
], ids=["none","allowed","null","unknown"])
def test_record_detail_whitelist(details, expected):
    # Acceptance Criteria [none]:
    #   If user details are absent, return no user details and preserve RecordCount=0.
    # Acceptance Criteria [allowed]:
    #   Keep the allowed Make=Toyota detail and preserve RecordCount=0.
    # Acceptance Criteria [null]:
    #   Omit the null Make detail, leaving an empty details dictionary; preserve RecordCount=0.
    # Acceptance Criteria [unknown]:
    #   Omit the unapproved Unknown detail, leaving an empty details dictionary; preserve RecordCount=0.
    rec = logging.LogRecord("test", logging.INFO, "", 1, "event", (), None)
    rec.user_details = details
    rec.record_count = 0
    fields = obs.record_fields(rec)
    assert fields.get("user_details") == expected
    assert fields["record_count"] == 0


@pytest.mark.parametrize("value,expected", [
    ([],0), ([1,2],2), ({"success":False,"record":{"vin":"A"}},0),
    ({"success":True,"record":None},0), ({"success":True,"record":{"vin":"A"}},1),
    ({"vin":"A"},1), ({"total_count":0},0), ({},None), (None,None),
], ids=["empty-list","list","fail-record","success-no-record","success-record","vin","summary","dict","none"])
def test_completed_count(value, expected):
    # Acceptance Criteria [empty-list]:
    #   An empty result list yields a completed record count of 0.
    # Acceptance Criteria [list]:
    #   A result list containing two items yields a completed record count of 2.
    # Acceptance Criteria [fail-record]:
    #   A failure response containing a record yields a completed record count of 0 (not a successful
    #   output).
    # Acceptance Criteria [success-no-record]:
    #   A success response without a record yields a completed record count of 0.
    # Acceptance Criteria [success-record]:
    #   A success response containing one record yields a completed record count of 1.
    # Acceptance Criteria [vin]:
    #   A single dictionary representing VIN A yields a completed record count of 1.
    # Acceptance Criteria [summary]:
    #   An inventory summary with total_count=0 yields a completed record count of 0.
    # Acceptance Criteria [dict]:
    #   An empty dictionary has no inferable completed record count (None).
    # Acceptance Criteria [none]:
    #   A None return value has no inferable completed record count (None).
    assert obs._completed_count(value) == expected


@pytest.mark.parametrize("result, outcome", [
    (None,"success"), ({}, "success"), ({"success":False,"record":None},"failure"),
    ({"success":True,"record":{"vin":"A"}},"success")
], ids=["scalar","dict-no-result","dict-failure","dict-success"])
def test_observe_result_decision(result, outcome):
    # Acceptance Criteria [scalar]:
    #   Return the original None value; log outcome=success, SuccessCount=0 and FailureCount=0.
    #   Restore the operation context after completion.
    # Acceptance Criteria [dict-no-result]:
    #   Return the original empty dictionary; log outcome=success, SuccessCount=0 and FailureCount=0.
    #   Restore the operation context after completion.
    # Acceptance Criteria [dict-failure]:
    #   Return the original failure response without a record; log outcome=failure, SuccessCount=0 and
    #   FailureCount=0 (no identified failed record).
    #   Restore the operation context after completion.
    # Acceptance Criteria [dict-success]:
    #   Return the original success response with VIN A; log outcome=success, SuccessCount=1 and
    #   FailureCount=0.
    #   Restore the operation context after completion.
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


def test_observe_nested_and_override_and_exception():
    # Acceptance Criteria:
    #   Propagate the nested OSError ("mock").
    #   Outer and inner operations use the same CID and DF-01 flow with depths 0 and 1; restore both
    #   operation context and correlation override.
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
    ("success",0,{"Make":"Toyota"},logging.INFO),
    ("failure",None,None,logging.ERROR),
    ("skipped",None,{},logging.WARNING),
], ids=["success","failure","skipped"])
def test_user_interaction(outcome,count,details,level):
    # Acceptance Criteria [success]:
    #   Start a user.started event with no success/failure counts; use its CID and nested render operation
    #   during the interaction.
    #   Complete at INFO, message "done", RecordCount=0, SuccessCount=0, FailureCount=0, Make=Toyota and
    #   nonnegative duration; restore contexts.
    # Acceptance Criteria [failure]:
    #   Start a user.started event with no success/failure counts; use its CID and nested render operation
    #   during the interaction.
    #   Complete at ERROR, message "done", no record count/details, SuccessCount=0, FailureCount=0 and
    #   nonnegative duration; restore contexts.
    # Acceptance Criteria [skipped]:
    #   Start a user.started event with no success/failure counts; use its CID and nested render operation
    #   during the interaction.
    #   Complete at WARNING, message "done", no record count/details, SuccessCount=0, FailureCount=0 and
    #   nonnegative duration; restore contexts.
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
    (100, 20, 20, False), (100, 98, 98, False),
    (100, 150, 30, False), (100, 150, 120, True),
])
def test_log_payload_size(max_bytes,payload_length,short_length,throws):
    # Acceptance Criteria [100-20-20-False]:
    #   A 20-byte message under the 100-byte limit produces a 22-byte payload (including separators); format
    #   once.
    # Acceptance Criteria [100-98-98-False]:
    #   A 98-byte message under the 100-byte limit produces exactly 100 bytes including separators; format
    #   once.
    # Acceptance Criteria [100-150-30-False]:
    #   A 150-byte message exceeds the 100-byte limit; format again using the 30-byte fallback, yielding 32
    #   bytes including separators.
    # Acceptance Criteria [100-150-120-True]:
    #   If both the original 150-byte message and 120-byte fallback exceed the 100-byte limit, raise
    #   ValueError containing "exceeds"; format twice.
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


def test_log_invalid_size():
    # Acceptance Criteria:
    #   Reject a zero-byte maximum log size with ValueError containing "positive".
    with pytest.raises(ValueError,match="positive"):
        obs.DailyLogHandler(Path("mock"),0)


@pytest.mark.parametrize("name,expected", [
    ("other.txt",0),("dashboard-2026-12-01-000.log",0),
    ("dashboard-2026-12-01.log",1),("dashboard-2026-12-01-001.log",1),
    ("dashboard-2026-99-99-001.log",0),
], ids=["nonmatching","zero","legacy","numbered","invalid-date"])
def test_retention_name_decision(name,expected):
    # Acceptance Criteria [nonmatching]:
    #   Ignore an unrelated file named other.txt, even if old; return zero removals and never unlink it.
    # Acceptance Criteria [zero]:
    #   Ignore a log with invalid sequence 000, even if old; return zero removals and never unlink it.
    # Acceptance Criteria [legacy]:
    #   For an expired, eligible legacy date-named log, unlink once and report one removal.
    # Acceptance Criteria [numbered]:
    #   For an expired, eligible numbered log (001), unlink once and report one removal.
    # Acceptance Criteria [invalid-date]:
    #   Ignore a filename with an invalid calendar date; report zero removals and never unlink it.
    entry = MagicMock(spec=Path)
    entry.name = name
    entry.is_symlink.return_value = False
    entry.is_file.return_value = True
    entry.stat.return_value.st_mtime = 0
    with patch.object(Path,"iterdir",return_value=iter([entry])):
        assert obs.purge_expired_logs(Path("mock"),datetime(2026,12,20,tzinfo=timezone.utc)) == expected
    assert entry.unlink.call_count == expected


@pytest.mark.parametrize("symlink,is_file,age,expected", [
    (True,True,8,0),(False,False,8,0),(False,True,7,0),(False,True,8,1),
], ids=["symlink","directory","boundary","expired"])
def test_retention_entry_decision(symlink,is_file,age,expected):
    # Acceptance Criteria [symlink]:
    #   Do not follow or delete a symbolic link, even if eight days old; report zero removals.
    # Acceptance Criteria [directory]:
    #   Do not delete a directory matching the log naming pattern, even if eight days old; report zero
    #   removals.
    # Acceptance Criteria [boundary]:
    #   Keep a regular eligible log exactly seven days old; report zero removals and never unlink it.
    # Acceptance Criteria [expired]:
    #   Delete an eligible regular log eight days old; unlink once and report one removal.
    now = datetime(2026,12,20,tzinfo=timezone.utc)
    entry = MagicMock(spec=Path)
    entry.name = "dashboard-2026-12-01-001.log"
    entry.is_symlink.return_value = symlink
    entry.is_file.return_value = is_file
    entry.stat.return_value.st_mtime = now.timestamp()-age*86400
    with patch.object(Path,"iterdir",return_value=iter([entry])):
        assert obs.purge_expired_logs(Path("mock"),now) == expected
    assert entry.unlink.call_count == expected


@pytest.mark.parametrize("error", [FileNotFoundError(), OSError()])
def test_retention_directory_error(error):
    # Acceptance Criteria [error0]:
    #   If the log directory is missing (FileNotFoundError), return zero removals without propagating the
    #   error.
    # Acceptance Criteria [error1]:
    #   If enumerating the log directory raises OSError, return zero removals without propagating the error.
    with patch.object(Path,"iterdir",side_effect=error):
        assert obs.purge_expired_logs(Path("mock")) == 0


@pytest.mark.parametrize("error", [FileNotFoundError(),OSError()])
def test_retention_file_error(error):
    # Acceptance Criteria [error0]:
    #   If a candidate file disappears before its metadata is read, return zero removals and do not unlink
    #   it.
    # Acceptance Criteria [error1]:
    #   If reading candidate file metadata raises OSError, return zero removals and do not unlink it.
    entry = MagicMock(spec=Path)
    entry.name = "dashboard-2026-12-01-001.log"
    entry.is_symlink.return_value = False
    entry.is_file.return_value = True
    entry.stat.side_effect = error
    with patch.object(Path,"iterdir",return_value=iter([entry])):
        assert obs.purge_expired_logs(Path("mock")) == 0
    entry.unlink.assert_not_called()


def test_configure_logging_once_without_real_handlers_or_threads():
    # Acceptance Criteria:
    #   Calling logging configuration twice starts only one cleanup worker and runs initial cleanup once.
    #   Obtain each application logger once; do not repeat setup.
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
    ([],{},1),
    (["other.txt"],{},1),
    (["dashboard-2026-12-19-009.log"],{},1),
    (["dashboard-2026-12-20.log"],{},1),
    (["dashboard-2026-12-20-003.log"],{3:"fits"},3),
    (["dashboard-2026-12-20-003.log"],{3:"full"},4),
    (["dashboard-2026-12-20-003.log"],{3:"directory"},4),
    (["dashboard-2026-12-20-003.log"],{3:"symlink"},4),
],ids=["empty","nonmatching","other-day","legacy","fits","full","directory","symlink"])
def test_select_log_file(names,occupied,expected):
    # Acceptance Criteria [empty]:
    #   With no existing logs, select dashboard-2026-12-20-001.log.
    # Acceptance Criteria [nonmatching]:
    #   Ignore an unrelated filename and select dashboard-2026-12-20-001.log.
    # Acceptance Criteria [other-day]:
    #   Ignore the previous day's numbered log and select dashboard-2026-12-20-001.log.
    # Acceptance Criteria [legacy]:
    #   Ignore the current day's unnumbered legacy file for selection; select dashboard-2026-12-20-001.log.
    # Acceptance Criteria [fits]:
    #   With 70 bytes already in file 003 and a 30-byte payload under a 100-byte limit, continue using file
    #   003.
    # Acceptance Criteria [full]:
    #   With 90 bytes already in file 003 and a 30-byte payload over the remaining capacity, select file
    #   004.
    # Acceptance Criteria [directory]:
    #   If file 003 is a directory, skip it and select file 004.
    # Acceptance Criteria [symlink]:
    #   If file 003 is a symbolic link, skip it and select file 004.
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


@pytest.mark.parametrize("error",[None,OSError("disk full")])
def test_emit_isolated(error):
    # Acceptance Criteria [None]:
    #   Open the selected log once in binary append mode; successful write triggers no error handler.
    # Acceptance Criteria [error1]:
    #   Open the selected log once in binary append mode; simulated disk-full failure triggers the error
    #   handler once without propagating the exception.
    handler=obs.DailyLogHandler(Path("mock"))
    rec=logging.LogRecord("test",logging.INFO,"",1,"event",(),None)
    with patch.object(Path,"mkdir"), patch.object(handler,"_payload",return_value=b"event\n\n"), \
         patch.object(handler,"_select_file",return_value=Path("mock/file.log")), \
         patch.object(Path,"open") as open_file, patch.object(handler,"handleError") as handle:
        open_file.return_value.__enter__.return_value.write.side_effect=error
        handler.emit(rec)
    open_file.assert_called_once_with("ab")
    assert handle.call_count==int(error is not None)


@pytest.mark.parametrize("removed",[0,2])
def test_run_retention_reports_only_removal(removed):
    # Acceptance Criteria [0]:
    #   When cleanup removes zero files, do not emit a cleanup info message.
    # Acceptance Criteria [2]:
    #   When cleanup removes two files, emit one cleanup info message.
    with patch.object(obs,"purge_expired_logs",return_value=removed), patch.object(obs.LOGGER,"info") as log:
        obs._run_retention(Path("mock"))
    assert log.call_count==int(bool(removed))

def test_formatter_user_details():
    # Acceptance Criteria:
    #   Escape the newline in the allowed Make detail (Toyota followed by Camry); omit the unapproved
    #   Unknown detail.
    rec=logging.LogRecord("test",logging.INFO,"",1,"event",(),None)
    rec.user_details={"Make":"Toyota\nCamry","Unknown":"sensitive"}
    actual=obs.StructuredFormatter().format(rec)
    assert "Make=Toyota\\nCamry" in actual
    assert "Unknown=" not in actual
