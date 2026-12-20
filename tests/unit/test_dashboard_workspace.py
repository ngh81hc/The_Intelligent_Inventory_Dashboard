"""Orchestration at the UI unit boundary, with no real Streamlit or repository IO."""
from contextlib import ExitStack
from unittest.mock import MagicMock, patch
import pytest
from presentation import dashboard as ui

ALL=("All","All","All")
ROWS=[{"vin":"A","is_aging":True},{"vin":"B","is_aging":False}]
SUMMARY={"total_count":2,"aging_count":1,"non_aging_count":1,"aging_rate":50.0}

@pytest.mark.parametrize("criteria,filtered,opened,pending,error", [
    (ALL,ROWS,False,False,None),
    (("Toyota","All","All"),[ROWS[0]],True,True,None),
    (("All","Camry","All"),[ROWS[0]],True,False,None),
    (("All","All","More than 90 days"),[ROWS[0]],True,False,None),
    (("Honda","All","All"),[],True,False,None),
    (ALL,ROWS,False,True,None),
    (ALL,ROWS,False,False,"inventory"),
    (("Toyota","All","All"),ROWS,True,False,"filter"),
    (ALL,ROWS,True,False,"action"),
],ids=["all","make-only","model-only","age-only","empty-filter","opening-with-pending","inventory-error","filter-error","action-error"])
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
