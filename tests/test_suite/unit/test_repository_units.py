"""Repository logic with mocked IO; real persistence remains Component Testing."""
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest
from data_layer.repositories import action_repository as ar, inventory_repository as ir

RECORDS = [{"vin": "A", "proposed_action": "Promote vehicle"}, {"vin": "B", "proposed_action": ""}]

@pytest.mark.parametrize("exists,vins,expected", [
    (False, None, []), (True, None, RECORDS), (True, [], []),
    (True, ["B"], [RECORDS[1]]), (True, ["Z"], []),
])
def test_get_actions(exists, vins, expected):
    # Acceptance Criteria [False-None-expected0]:
    #   If the action file does not exist, return an empty list; do not open or parse it.
    # Acceptance Criteria [True-None-expected1]:
    #   With an existing action file and no VIN filter, return both stored records (A and B).
    #   Open once in UTF-8 read mode and parse JSON once.
    # Acceptance Criteria [True-vins2-expected2]:
    #   With an existing action file and an explicitly empty VIN list, return no records.
    #   Open once in UTF-8 read mode and parse JSON once.
    # Acceptance Criteria [True-vins3-expected3]:
    #   With a VIN B filter, return only its stored empty action.
    #   Open once in UTF-8 read mode and parse JSON once.
    # Acceptance Criteria [True-vins4-expected4]:
    #   With unknown VIN Z, return no records.
    #   Open once in UTF-8 read mode and parse JSON once.
    path = MagicMock(spec=Path)
    path.exists.return_value = exists
    with patch.object(ar.json, "load", return_value=RECORDS) as load:
        assert ar.get_actions(vins, path) == expected
    if exists:
        path.open.assert_called_once_with("r", encoding="utf-8")
        load.assert_called_once()
    else:
        path.open.assert_not_called()
        load.assert_not_called()


@pytest.mark.parametrize("vin,cleanup,error", [
    ("B", False, None), ("C", False, None), ("C", True, OSError("replace failed")),
    ("A", True, None),
], ids=["update","insert","failure-cleanup","success-cleanup"])
def test_upsert_actions(vin, cleanup, error):
    # Acceptance Criteria [update]:
    #   Update VIN B to Reduce price while preserving VIN A; return the submitted record.
    #   Read once, serialize the expected records with UTF-8-safe JSON formatting, replace the target once
    #   and do not unlink a nonexistent temp file.
    # Acceptance Criteria [insert]:
    #   Insert VIN C with Reduce price while preserving A and B; return the submitted record.
    #   Read once, serialize the expected records, replace the target once and do not unlink a nonexistent
    #   temp file.
    # Acceptance Criteria [failure-cleanup]:
    #   Attempt to insert C while preserving A and B; serialize the expected records and attempt replacement
    #   once.
    #   Propagate OSError ("replace failed") and unlink the existing temporary file once.
    # Acceptance Criteria [success-cleanup]:
    #   Update VIN A to Reduce price while preserving VIN B; return the submitted record.
    #   Read and serialize once, replace the target once and unlink the existing temporary file once.
    path = MagicMock(spec=Path)
    temp = path.with_suffix.return_value
    temp.exists.return_value = cleanup
    temp.replace.side_effect = error
    record = {"vin": vin, "proposed_action": "Reduce price"}
    original = [row.copy() for row in RECORDS]
    expected = [record if r["vin"] == vin else r for r in original]
    if vin not in {"A", "B"}:
        expected.append(record)
    with patch.object(ar, "get_actions", return_value=original) as read, \
         patch.object(ar.json, "dump") as dump:
        if error:
            with pytest.raises(OSError, match="replace failed"):
                ar.upsert_action(record, path)
        else:
            assert ar.upsert_action(record, path) == record
        read.assert_called_once_with(path=path)
        dump.assert_called_once_with(expected, temp.open.return_value.__enter__.return_value,
                                     indent=4, ensure_ascii=False)
    temp.replace.assert_called_once_with(path)
    assert temp.unlink.call_count == int(cleanup)


def test_get_vehicles_delegates_resolution_and_preserves_fields():
    # Acceptance Criteria:
    #   Return both vehicle records with original fields preserved; assign resolved path /a.png to A and no
    #   image path to the second record.
    #   Read UTF-8 JSON once and call image resolution with each expected reference, storage directory and
    #   VIN (unknown if absent).
    rows = [{"vin": "A", "image_ref": "vehicle_images/a.png", "price": 10}, {"make": "Toyota"}]
    path = Path("mock/storage/inventory.json")
    fake_path = MagicMock(spec=Path)
    fake_path.parent = path.parent
    with patch.object(ir, "Path", return_value=fake_path), \
         patch.object(ir.json, "load", return_value=rows), \
         patch.object(ir, "resolve_image_reference", side_effect=["/a.png", None]) as resolve:
        assert ir.get_vehicles(path) == [{**rows[0], "image_path": "/a.png"}, {**rows[1], "image_path": None}]
    fake_path.open.assert_called_once_with("r", encoding="utf-8")
    assert [call.args for call in resolve.call_args_list] == [
        ("vehicle_images/a.png", path.parent, "A"), (None, path.parent, "unknown")]


@pytest.mark.parametrize("reference,case", [
    (None,"type"), (" ","empty"), ("ABS","absolute"),
    ("C:vehicle_images/a.png","drive"), ("vehicle_images/../a.png","parent"),
    ("vehicle_images\\a.png","backslash"), ("other/a.png","outside"),
    ("vehicle_images/a.gif","extension"), ("vehicle_images/missing.png","missing"),
    ("vehicle_images/a.PNG","valid"),
], ids=["type","empty","absolute","drive","parent","backslash","outside","extension","missing","valid"])
def test_image_reference_decisions(reference, case, tmp_path):
    # Paths are synthetic; no image or JSON is written. Stub the filesystem inquiry.
    # Acceptance Criteria [type]:
    #   Reject a non-string/missing image reference, return no image path and log "missing image reference".
    #   Do not check file existence.
    # Acceptance Criteria [empty]:
    #   Reject a whitespace-only reference, return no image path and log "missing image reference".
    #   Do not check file existence.
    # Acceptance Criteria [absolute]:
    #   Reject an absolute image path, return no image path and log "image reference must be relative".
    #   Do not check file existence.
    # Acceptance Criteria [drive]:
    #   Reject a drive-qualified image path, return no image path and log "image reference must be
    #   relative".
    #   Do not check file existence.
    # Acceptance Criteria [parent]:
    #   Reject a parent-directory traversal reference, return no image path and log "invalid image
    #   reference".
    #   Do not check file existence.
    # Acceptance Criteria [backslash]:
    #   Reject a backslash-separated reference, return no image path and log "invalid image reference".
    #   Do not check file existence.
    # Acceptance Criteria [outside]:
    #   Reject a reference outside vehicle_images, return no image path and log "image reference is outside
    #   vehicle_images".
    #   Do not check file existence.
    # Acceptance Criteria [extension]:
    #   Reject an unsupported GIF extension, return no image path and log "unsupported image extension".
    #   Do not check file existence.
    # Acceptance Criteria [missing]:
    #   For a valid PNG path whose file is missing, check file existence once, return no image path and log
    #   "referenced image file not found".
    # Acceptance Criteria [valid]:
    #   Accept an existing relative PNG reference with an uppercase extension; check file existence once and
    #   return the full resolved path.
    root = tmp_path.resolve()
    if case == "absolute":
        reference = str(root / "vehicle_images" / "a.png")
    with patch.object(Path, "is_file", return_value=case == "valid") as is_file, \
         patch.object(ir.LOGGER, "warning") as warn:
        result = ir.resolve_image_reference(reference, root, "TEST-VIN")
    if case == "valid":
        assert result == str(root / reference)
    else:
        assert result is None
        expected = {
            "type": "missing image reference", "empty": "missing image reference",
            "absolute": "image reference must be relative", "drive": "image reference must be relative",
            "parent": "invalid image reference", "backslash": "invalid image reference",
            "outside": "image reference is outside vehicle_images",
            "extension": "unsupported image extension", "missing": "referenced image file not found",
        }[case]
        assert str(warn.call_args.args[2]) == expected
    assert is_file.call_count == int(case in {"valid", "missing"})


def test_image_root_escape(tmp_path):
    # Acceptance Criteria:
    #   If vehicle_images resolves outside the inventory storage root, return no image path and log
    #   "vehicle_images resolves outside inventory storage".
    root = tmp_path / "storage"
    fake_outside = tmp_path / "outside"
    # Avoid symlink privilege requirements on Windows.
    with patch.object(Path, "resolve", autospec=True, side_effect=lambda p: fake_outside if p == root / "vehicle_images" else p):
        with patch.object(ir.LOGGER, "warning") as warn:
            assert ir.resolve_image_reference("vehicle_images/a.png", root) is None
        assert str(warn.call_args.args[2]) == "vehicle_images resolves outside inventory storage"


@pytest.mark.parametrize("error", [OSError("unavailable"), RuntimeError("symlink loop")])
def test_image_resolution_exception(error, tmp_path):
    # Acceptance Criteria [error0]:
    #   If resolving a path raises OSError, return no image path without propagating the error.
    # Acceptance Criteria [error1]:
    #   If resolving a path raises RuntimeError (symlink loop), return no image path without propagating the
    #   error.
    with patch.object(Path, "resolve", side_effect=error):
        assert ir.resolve_image_reference("vehicle_images/a.png", tmp_path) is None
