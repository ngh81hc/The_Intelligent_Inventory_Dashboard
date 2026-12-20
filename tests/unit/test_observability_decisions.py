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
    assert obs._completed_count(value) == expected


@pytest.mark.parametrize("result, outcome", [
    (None,"success"), ({}, "success"), ({"success":False,"record":None},"failure"),
    ({"success":True,"record":{"vin":"A"}},"success")
], ids=["scalar","dict-no-result","dict-failure","dict-success"])
def test_observe_result_decision(result, outcome):
    @obs.observe("DF-01","unit.example")
    def target():
        return result
    with patch.object(logging, "getLogger", wraps=logging.getLogger):
        # Decorator has captured its logger; intercept that logger, not the function.
        logger = logging.getLogger(target.__module__)
        with patch.object(logger, "log") as log, patch.object(logger, "info"):
            assert target() == result
    assert log.call_args.kwargs["extra"]["outcome"] == outcome
    assert obs._CONTEXT.get() is None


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
    ("success",0,{"Make":"Toyota"},logging.INFO),
    ("failure",None,None,logging.ERROR),
    ("skipped",None,{},logging.WARNING),
], ids=["success","failure","skipped"])
def test_user_interaction(outcome,count,details,level):
    logger = logging.getLogger("test.interaction")
    with patch.object(logger, "log") as log:
        event = obs.begin_user_interaction("UI","unit","clicked","test.interaction")
        assert log.call_args.kwargs["extra"]["event"] == "user.started"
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
    assert obs._CONTEXT.get() is None
    with obs.interaction_scope(None):
        assert obs._CORRELATION_OVERRIDE.get() is None
    obs.finish_user_interaction(None)


@pytest.mark.parametrize("max_bytes,payload_length,short_length,throws", [
    (100, 20, 20, False), (100, 98, 98, False),
    (100, 150, 30, False), (100, 150, 120, True),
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


def test_log_invalid_size():
    with pytest.raises(ValueError,match="positive"):
        obs.DailyLogHandler(Path("mock"),0)


@pytest.mark.parametrize("name,expected", [
    ("other.txt",0),("dashboard-2026-12-01-000.log",0),
    ("dashboard-2026-12-01.log",1),("dashboard-2026-12-01-001.log",1),
    ("dashboard-2026-99-99-001.log",0),
], ids=["nonmatching","zero","legacy","numbered","invalid-date"])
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
    (True,True,8,0),(False,False,8,0),(False,True,7,0),(False,True,8,1),
], ids=["symlink","directory","boundary","expired"])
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


@pytest.mark.parametrize("error", [FileNotFoundError(), OSError()])
def test_retention_directory_error(error):
    with patch.object(Path,"iterdir",side_effect=error):
        assert obs.purge_expired_logs(Path("mock")) == 0


@pytest.mark.parametrize("error", [FileNotFoundError(),OSError()])
def test_retention_file_error(error):
    entry = MagicMock(spec=Path)
    entry.name = "dashboard-2026-12-01-001.log"
    entry.is_symlink.return_value = False
    entry.is_file.return_value = True
    entry.stat.side_effect = error
    with patch.object(Path,"iterdir",return_value=iter([entry])):
        assert obs.purge_expired_logs(Path("mock")) == 0
    entry.unlink.assert_not_called()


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
    with patch.object(obs,"purge_expired_logs",return_value=removed), patch.object(obs.LOGGER,"info") as log:
        obs._run_retention(Path("mock"))
    assert log.call_count==int(bool(removed))

def test_formatter_user_details():
    rec=logging.LogRecord("test",logging.INFO,"",1,"event",(),None)
    rec.user_details={"Make":"Toyota\nCamry","Unknown":"sensitive"}
    actual=obs.StructuredFormatter().format(rec)
    assert "Make=Toyota\\nCamry" in actual
    assert "Unknown=" not in actual
