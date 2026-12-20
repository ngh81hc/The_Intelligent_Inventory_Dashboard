"""Validate canonical test metadata during real pytest collection."""
import json
from pathlib import Path
import re

import pytest

from tests.utils._test_reporting import LEVELS


def pytest_addoption(parser):
    parser.addoption(
        "--test-case-metadata",
        action="store",
        default=None,
        help="Write collected, validated test case metadata to a temporary JSON result.",
    )


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "test_case(id, requirements, objective, acceptance_criteria): canonical metadata for one test case",
    )


def pytest_collection_finish(session):
    """Validate selected cases and optionally return their metadata to a runner."""
    entries = []
    seen = set()
    errors = []
    for item in session.items:
        node_id = item.nodeid
        path = node_id.split("::", 1)[0].split("/")
        level = LEVELS.get(path[2]) if len(path) > 3 and path[:2] == ["tests", "test_suite"] else None
        # Only the application test suite is governed by the case-ID contract.
        if level is None:
            continue
        marks = list(item.iter_markers(name="test_case"))
        if len(marks) != 1:
            errors.append(f"{node_id}: expected exactly one test_case marker, found {len(marks)}")
            continue
        mark = marks[0]
        if mark.args or set(mark.kwargs) != {"id", "requirements", "objective", "acceptance_criteria"}:
            errors.append(f"{node_id}: specify id, requirements, objective and acceptance_criteria as keyword arguments")
            continue
        case_id, objective, criteria = (mark.kwargs[k] for k in ("id", "objective", "acceptance_criteria"))
        if not isinstance(case_id, str) or not re.fullmatch(rf"{level}-[0-9]{{3,}}", case_id) or int(case_id.split("-")[1]) == 0:
            errors.append(f"{node_id}: invalid test ID {case_id!r}; expected {level}-NNN")
            continue
        if case_id in seen:
            errors.append(f"{node_id}: duplicate Test ID {case_id}")
            continue
        seen.add(case_id)
        if not all(isinstance(value, str) and value.strip() for value in (objective, criteria)):
            errors.append(f"{node_id}: objective and acceptance criteria must be nonempty strings")
            continue
        requirements = mark.kwargs["requirements"]
        if (not isinstance(requirements, (tuple, list))
                or any(not isinstance(rq, str) or not re.fullmatch(r"RQ-[1-9][0-9]*-[1-9][0-9]*", rq) for rq in requirements)
                or len(set(requirements)) != len(requirements)):
            errors.append(f"{node_id}: requirements must be a tuple/list of unique RQ IDs in RQ-N-N format (or empty if not applicable)")
            continue
        entries.append({
            "test_id": case_id,
            "requirements": list(requirements),
            "node_id": node_id,
            "objective": objective,
            "acceptance_criteria": criteria,
        })
    if errors:
        pytest.exit("Invalid test metadata:\n" + "\n".join(errors), returncode=4)
    output = session.config.getoption("--test-case-metadata", default=None)
    if output:
        Path(output).write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8")
