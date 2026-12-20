"""Orchestration at the UI unit boundary, with no real Streamlit or repository IO."""
from contextlib import ExitStack
from unittest.mock import MagicMock, patch
import pytest
from presentation import dashboard as ui

ALL=("All","All","All")
ROWS=[{"vin":"A","is_aging":True},{"vin":"B","is_aging":False}]
SUMMARY={"total_count":2,"aging_count":1,"non_aging_count":1,"aging_rate":50.0}

@pytest.mark.parametrize("criteria,filtered,opened,pending,error", [
    pytest.param(
        ALL, ROWS, False, False, None,
        id='all',
        marks=pytest.mark.test_case(
            id='UT-063',
            requirements=('RQ-2-1',),
            objective='workspace orchestration[all]',
            acceptance_criteria='With all filters at All on initial opening, request inventory once, render two vehicles and retrieve actions for A and B. Render the overall KPI summary once, no filtered-count caption; retain action fragment action_A.',
        ),
    ),
    pytest.param(
        ("Toyota","All","All"), [ROWS[0]], True, True, None,
        id='make-only',
        marks=pytest.mark.test_case(
            id='UT-064',
            requirements=('RQ-2-1',),
            objective='workspace orchestration[make-only]',
            acceptance_criteria='With Make=Toyota, request inventory twice and render the one matching vehicle A. Retrieve actions only for A, render overall KPIs once, show one result caption and retain action_A.',
        ),
    ),
    pytest.param(
        ("All","Camry","All"), [ROWS[0]], True, False, None,
        id='model-only',
        marks=pytest.mark.test_case(
            id='UT-065',
            requirements=('RQ-2-1',),
            objective='workspace orchestration[model-only]',
            acceptance_criteria='With Model=Camry, request inventory twice and render the one matching vehicle A. Retrieve actions only for A, render overall KPIs once, show one result caption and retain action_A.',
        ),
    ),
    pytest.param(
        ("All","All","More than 90 days"), [ROWS[0]], True, False, None,
        id='age-only',
        marks=pytest.mark.test_case(
            id='UT-066',
            requirements=('RQ-2-1',),
            objective='workspace orchestration[age-only]',
            acceptance_criteria='With Stock Age=More than 90 days, request inventory twice and render only A. Retrieve actions only for A, render overall KPIs once, show one result caption and retain action_A.',
        ),
    ),
    pytest.param(
        ("Honda","All","All"), [], True, False, None,
        id='empty-filter',
        marks=pytest.mark.test_case(
            id='UT-067',
            requirements=('RQ-2-1',),
            objective='workspace orchestration[empty-filter]',
            acceptance_criteria='For a filter matching no vehicles, request inventory twice and render no vehicle or filtered-count caption. Render overall KPIs, show an info notice, skip action retrieval and leave no action fragments.',
        ),
    ),
    pytest.param(
        ALL, ROWS, False, True, None,
        id='opening-with-pending',
        marks=pytest.mark.test_case(
            id='UT-068',
            requirements=('RQ-2-1',),
            objective='workspace orchestration[opening-with-pending]',
            acceptance_criteria='When opening with a pending interaction and all filters at All, request inventory once, render both vehicles and retrieve actions for A and B. Render overall KPIs once, no filtered-count caption; retain action_A.',
        ),
    ),
    pytest.param(
        ALL, ROWS, False, False, "inventory",
        id='inventory-error',
        marks=pytest.mark.test_case(
            id='UT-069',
            requirements=(),
            objective='workspace orchestration[inventory-error]',
            acceptance_criteria='If initial inventory retrieval fails, display one error, render no vehicles and do not render KPIs.',
        ),
    ),
    pytest.param(
        ("Toyota","All","All"), ROWS, True, False, "filter",
        id='filter-error',
        marks=pytest.mark.test_case(
            id='UT-070',
            requirements=(),
            objective='workspace orchestration[filter-error]',
            acceptance_criteria='If filtered inventory retrieval fails, display one error, render no vehicles and do not render KPIs.',
        ),
    ),
    pytest.param(
        ALL, ROWS, True, False, "action",
        id='action-error',
        marks=pytest.mark.test_case(
            id='UT-071',
            requirements=(),
            objective='workspace orchestration[action-error]',
            acceptance_criteria='If action retrieval fails, still render two vehicles and overall KPIs; request inventory once and attempt action retrieval for A and B. Show one warning, clear the action map and action fragments; show no filtered-count caption.',
        ),
    ),
])
def test_workspace_orchestration(criteria,filtered,opened,pending,error):
    state={"dashboard_opened":opened}
    if opened:
        state["editing_vin"]="A"
    if pending:
        state["pending_inventory_interaction"]=ui.begin_user_interaction("DF-01","ui.filter.apply","filter","unit")
    with ExitStack() as stack:
        st=stack.enter_context(patch.object(ui,"st"))
        st.columns.return_value=[MagicMock(),MagicMock()]
        st.session_state=state
        inv=stack.enter_context(patch.object(ui,"request_inventory",side_effect=[ROWS,filtered]))
        if error=="inventory":
            inv.side_effect=OSError("inventory")
        elif error=="filter":
            inv.side_effect=[ROWS,OSError("filter")]
        filters=stack.enter_context(patch.object(ui,"render_filters",return_value=criteria))
        actions=stack.enter_context(patch.object(ui,"request_actions",return_value=[{"vin":"A","proposed_action":"Reduce price"}]))
        if error=="action":
            actions.side_effect=OSError("action")
        kpi=stack.enter_context(patch.object(ui,"render_inventory_kpis"))
        stack.enter_context(patch.object(ui,"get_inventory_summary",return_value=SUMMARY))
        stack.enter_context(patch.object(ui,"render_dashboard_banner"))
        vehicle=stack.enter_context(patch.object(ui,"render_vehicle"))
        ui.render_inventory_workspace()
    if error in {"inventory","filter"}:
        st.error.assert_called_once()
        vehicle.assert_not_called()
        kpi.assert_not_called()
        return
    expected=ROWS if criteria==ALL else filtered
    assert vehicle.call_count==len(expected)
    kpi.assert_called_once_with(SUMMARY)
    assert inv.call_count==(1 if criteria==ALL else 2)
    assert st.caption.call_count == int(criteria != ALL and bool(expected))
    if expected:
        actions.assert_called_once_with([r["vin"] for r in expected])
    else:
        actions.assert_not_called()
        st.info.assert_called_once()
    if error=="action":
        st.warning.assert_called_once()
        assert state["action_map"]=={}
        assert state["action_fragment_keys"]==[]
    else:
        assert state["action_fragment_keys"] == (["action_A"] if any(r["is_aging"] for r in expected) else [])
