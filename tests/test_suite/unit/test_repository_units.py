"""Repository logic with mocked IO; real persistence remains Component Testing."""
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest
from data_layer.repositories import action_repository as ar, inventory_repository as ir

RECORDS = [{"vin": "A", "proposed_action": "Promote vehicle"}, {"vin": "B", "proposed_action": ""}]

@pytest.mark.parametrize("exists,vins,expected", [
    pytest.param(
        False, None, [],
        id='False-None-expected0',
        marks=pytest.mark.test_case(
            id='UT-149',
            requirements=('RQ-2-6',),
            objective='get actions[False-None-expected0]',
            acceptance_criteria='If the action file does not exist, return an empty list; do not open or parse it.',
        ),
    ),
    pytest.param(
        True, None, RECORDS,
        id='True-None-expected1',
        marks=pytest.mark.test_case(
            id='UT-150',
            requirements=('RQ-2-6',),
            objective='get actions[True-None-expected1]',
            acceptance_criteria='With an existing action file and no VIN filter, return both stored records (A and B). Open once in UTF-8 read mode and parse JSON once.',
        ),
    ),
    pytest.param(
        True, [], [],
        id='True-vins2-expected2',
        marks=pytest.mark.test_case(
            id='UT-151',
            requirements=('RQ-2-6',),
            objective='get actions[True-vins2-expected2]',
            acceptance_criteria='With an existing action file and an explicitly empty VIN list, return no records. Open once in UTF-8 read mode and parse JSON once.',
        ),
    ),
    pytest.param(
        True, ["B"], [RECORDS[1]],
        id='True-vins3-expected3',
        marks=pytest.mark.test_case(
            id='UT-152',
            requirements=('RQ-2-6',),
            objective='get actions[True-vins3-expected3]',
            acceptance_criteria='With a VIN B filter, return only its stored empty action. Open once in UTF-8 read mode and parse JSON once.',
        ),
    ),
    pytest.param(
        True, ["Z"], [],
        id='True-vins4-expected4',
        marks=pytest.mark.test_case(
            id='UT-153',
            requirements=('RQ-2-6',),
            objective='get actions[True-vins4-expected4]',
            acceptance_criteria='With unknown VIN Z, return no records. Open once in UTF-8 read mode and parse JSON once.',
        ),
    ),
])
def test_get_actions(exists, vins, expected):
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
    pytest.param(
        "B", False, None,
        id='update',
        marks=pytest.mark.test_case(
            id='UT-154',
            requirements=('RQ-2-6',),
            objective='upsert actions[update]',
            acceptance_criteria='Update VIN B to Reduce price while preserving VIN A; return the submitted record. Read once, serialize the expected records with UTF-8-safe JSON formatting, replace the target once and do not unlink a nonexistent temp file.',
        ),
    ),
    pytest.param(
        "C", False, None,
        id='insert',
        marks=pytest.mark.test_case(
            id='UT-155',
            requirements=('RQ-2-6',),
            objective='upsert actions[insert]',
            acceptance_criteria='Insert VIN C with Reduce price while preserving A and B; return the submitted record. Read once, serialize the expected records, replace the target once and do not unlink a nonexistent temp file.',
        ),
    ),
    pytest.param(
        "C", True, OSError("replace failed"),
        id='failure-cleanup',
        marks=pytest.mark.test_case(
            id='UT-156',
            requirements=(),
            objective='upsert actions[failure-cleanup]',
            acceptance_criteria='Attempt to insert C while preserving A and B; serialize the expected records and attempt replacement once. Propagate OSError ("replace failed") and unlink the existing temporary file once.',
        ),
    ),
    pytest.param(
        "A", True, None,
        id='success-cleanup',
        marks=pytest.mark.test_case(
            id='UT-157',
            requirements=('RQ-2-6',),
            objective='upsert actions[success-cleanup]',
            acceptance_criteria='Update VIN A to Reduce price while preserving VIN B; return the submitted record. Read and serialize once, replace the target once and unlink the existing temporary file once.',
        ),
    ),
])
def test_upsert_actions(vin, cleanup, error):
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


@pytest.mark.test_case(
    id='UT-158',
    requirements=('RQ-2-5', 'RQ-2-10'),
    objective='get vehicles delegates resolution and preserves fields',
    acceptance_criteria='Return both vehicle records with original fields preserved; assign resolved path /a.png to A and no image path to the second record. Read UTF-8 JSON once and call image resolution with each expected reference, storage directory and VIN (unknown if absent).',
)
def test_get_vehicles_delegates_resolution_and_preserves_fields():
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
    pytest.param(
        None, "type",
        id='type',
        marks=pytest.mark.test_case(
            id='UT-159',
            requirements=('RQ-2-10', 'RQ-5-6'),
            objective='image reference decisions[type]',
            acceptance_criteria='Reject a non-string/missing image reference, return no image path and log "missing image reference". Do not check file existence.',
        ),
    ),
    pytest.param(
        " ", "empty",
        id='empty',
        marks=pytest.mark.test_case(
            id='UT-160',
            requirements=('RQ-2-10', 'RQ-5-6'),
            objective='image reference decisions[empty]',
            acceptance_criteria='Reject a whitespace-only reference, return no image path and log "missing image reference". Do not check file existence.',
        ),
    ),
    pytest.param(
        "ABS", "absolute",
        id='absolute',
        marks=pytest.mark.test_case(
            id='UT-161',
            requirements=('RQ-2-10', 'RQ-5-6'),
            objective='image reference decisions[absolute]',
            acceptance_criteria='Reject an absolute image path, return no image path and log "image reference must be relative". Do not check file existence.',
        ),
    ),
    pytest.param(
        "C:vehicle_images/a.png", "drive",
        id='drive',
        marks=pytest.mark.test_case(
            id='UT-162',
            requirements=('RQ-2-10', 'RQ-5-6'),
            objective='image reference decisions[drive]',
            acceptance_criteria='Reject a drive-qualified image path, return no image path and log "image reference must be relative". Do not check file existence.',
        ),
    ),
    pytest.param(
        "vehicle_images/../a.png", "parent",
        id='parent',
        marks=pytest.mark.test_case(
            id='UT-163',
            requirements=('RQ-2-10', 'RQ-5-6'),
            objective='image reference decisions[parent]',
            acceptance_criteria='Reject a parent-directory traversal reference, return no image path and log "invalid image reference". Do not check file existence.',
        ),
    ),
    pytest.param(
        "vehicle_images\\a.png", "backslash",
        id='backslash',
        marks=pytest.mark.test_case(
            id='UT-164',
            requirements=('RQ-2-10', 'RQ-5-6'),
            objective='image reference decisions[backslash]',
            acceptance_criteria='Reject a backslash-separated reference, return no image path and log "invalid image reference". Do not check file existence.',
        ),
    ),
    pytest.param(
        "other/a.png", "outside",
        id='outside',
        marks=pytest.mark.test_case(
            id='UT-165',
            requirements=('RQ-2-10', 'RQ-5-6'),
            objective='image reference decisions[outside]',
            acceptance_criteria='Reject a reference outside vehicle_images, return no image path and log "image reference is outside vehicle_images". Do not check file existence.',
        ),
    ),
    pytest.param(
        "vehicle_images/a.gif", "extension",
        id='extension',
        marks=pytest.mark.test_case(
            id='UT-166',
            requirements=('RQ-2-10', 'RQ-5-6'),
            objective='image reference decisions[extension]',
            acceptance_criteria='Reject an unsupported GIF extension, return no image path and log "unsupported image extension". Do not check file existence.',
        ),
    ),
    pytest.param(
        "vehicle_images/missing.png", "missing",
        id='missing',
        marks=pytest.mark.test_case(
            id='UT-167',
            requirements=('RQ-2-10', 'RQ-5-6'),
            objective='image reference decisions[missing]',
            acceptance_criteria='For a valid PNG path whose file is missing, check file existence once, return no image path and log "referenced image file not found".',
        ),
    ),
    pytest.param(
        "vehicle_images/a.PNG", "valid",
        id='valid',
        marks=pytest.mark.test_case(
            id='UT-168',
            requirements=('RQ-2-10',),
            objective='image reference decisions[valid]',
            acceptance_criteria='Accept an existing relative PNG reference with an uppercase extension; check file existence once and return the full resolved path.',
        ),
    ),
])
def test_image_reference_decisions(reference, case, tmp_path):
    # Paths are synthetic; no image or JSON is written. Stub the filesystem inquiry.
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


@pytest.mark.test_case(
    id='UT-169',
    requirements=('RQ-2-10', 'RQ-5-6'),
    objective='image root escape',
    acceptance_criteria='If vehicle_images resolves outside the inventory storage root, return no image path and log "vehicle_images resolves outside inventory storage".',
)
def test_image_root_escape(tmp_path):
    root = tmp_path / "storage"
    fake_outside = tmp_path / "outside"
    # Avoid symlink privilege requirements on Windows.
    with patch.object(Path, "resolve", autospec=True, side_effect=lambda p: fake_outside if p == root / "vehicle_images" else p):
        with patch.object(ir.LOGGER, "warning") as warn:
            assert ir.resolve_image_reference("vehicle_images/a.png", root) is None
        assert str(warn.call_args.args[2]) == "vehicle_images resolves outside inventory storage"


@pytest.mark.parametrize("error", [
    pytest.param(
        OSError("unavailable"),
        id='error0',
        marks=pytest.mark.test_case(
            id='UT-170',
            requirements=('RQ-2-10',),
            objective='image resolution exception[error0]',
            acceptance_criteria='If resolving a path raises OSError, return no image path without propagating the error.',
        ),
    ),
    pytest.param(
        RuntimeError("symlink loop"),
        id='error1',
        marks=pytest.mark.test_case(
            id='UT-171',
            requirements=('RQ-2-10',),
            objective='image resolution exception[error1]',
            acceptance_criteria='If resolving a path raises RuntimeError (symlink loop), return no image path without propagating the error.',
        ),
    ),
])
def test_image_resolution_exception(error, tmp_path):
    with patch.object(Path, "resolve", side_effect=error):
        assert ir.resolve_image_reference("vehicle_images/a.png", tmp_path) is None
