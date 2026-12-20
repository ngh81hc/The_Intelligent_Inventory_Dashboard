"""Presentation-unit tests with entirely mocked Streamlit APIs/state."""
from unittest.mock import MagicMock, patch
import pytest
from presentation import dashboard as ui

@pytest.mark.parametrize("value,draft,expected", [
    pytest.param(
        None, True, "No selection",
        id='None-True-No selection',
        marks=pytest.mark.test_case(
            id='UT-019',
            requirements=(),
            objective='action log value[None-True-No selection]',
            acceptance_criteria='With no draft selection, the action log label is "No selection".',
        ),
    ),
    pytest.param(
        None, False, "Not yet",
        id='None-False-Not yet',
        marks=pytest.mark.test_case(
            id='UT-020',
            requirements=(),
            objective='action log value[None-False-Not yet]',
            acceptance_criteria='With no saved action (None), the action log label is "Not yet".',
        ),
    ),
    pytest.param(
        "", False, "Not yet",
        id='-False-Not yet',
        marks=pytest.mark.test_case(
            id='UT-021',
            requirements=(),
            objective='action log value[-False-Not yet]',
            acceptance_criteria='With an explicitly empty saved action, the action log label is "Not yet".',
        ),
    ),
    pytest.param(
        "Promote vehicle", False, "Promote vehicle",
        id='Promote vehicle-False-Promote vehicle',
        marks=pytest.mark.test_case(
            id='UT-022',
            requirements=(),
            objective='action log value[Promote vehicle-False-Promote vehicle]',
            acceptance_criteria='For a known action, the log contains the exact label "Promote vehicle".',
        ),
    ),
    pytest.param(
        "custom <text>", False, "[Custom action omitted]",
        id='custom <text>-False-[Custom action omitted]',
        marks=pytest.mark.test_case(
            id='UT-023',
            requirements=(),
            objective='action log value[custom <text>-False-[Custom action omitted]]',
            acceptance_criteria='Replace an unrecognized/custom action with "[Custom action omitted]" in the log.',
        ),
    ),
])
def test_action_log_value(value,draft,expected):
    assert ui.action_log_value(value,draft=draft) == expected

@pytest.mark.parametrize("vin,expected", [
    pytest.param(
        "123456", "******",
        id='123456-******',
        marks=pytest.mark.test_case(
            id='UT-024',
            requirements=(),
            objective='vin mask[123456-******]',
            acceptance_criteria='For a six-character VIN, log Vehicle=Car and mask the entire VIN as ******.',
        ),
    ),
    pytest.param(
        "1234567", "******234567",
        id='1234567-******234567',
        marks=pytest.mark.test_case(
            id='UT-025',
            requirements=(),
            objective='vin mask[1234567-******234567]',
            acceptance_criteria='For a seven-character VIN, log Vehicle=Car and mask the VIN as ******234567 (last six characters visible).',
        ),
    ),
])
def test_vin_mask(vin,expected):
    assert ui.action_log_details(vin,"Car") == {"Vehicle":"Car","VIN":expected}

@pytest.mark.parametrize("available,aging,existing,editing,expected,disabled", [
    pytest.param(
        True, False, None, None, None, None,
        id='non-aging',
        marks=pytest.mark.test_case(
            id='UT-026',
            requirements=('RQ-2-1', 'RQ-3-6'),
            objective='action button state[non-aging]',
            acceptance_criteria='For a non-aging vehicle, display "No action required" and render no action button.',
        ),
    ),
    pytest.param(
        True, True, None, None, "Propose", False,
        id='pending',
        marks=pytest.mark.test_case(
            id='UT-027',
            requirements=('RQ-2-1', 'RQ-3-6'),
            objective='action button state[pending]',
            acceptance_criteria='For an eligible vehicle without an action, display highlighted "Not yet" and an enabled Propose button.',
        ),
    ),
    pytest.param(
        False, True, None, None, "Propose", True,
        id='unavailable',
        marks=pytest.mark.test_case(
            id='UT-028',
            requirements=(),
            objective='action button state[unavailable]',
            acceptance_criteria='When action retrieval is unavailable, display "Unavailable" without pending-action highlighting and disable Propose.',
        ),
    ),
    pytest.param(
        False, True, None, "A", "Propose", True,
        id='unavailable-editing',
        marks=pytest.mark.test_case(
            id='UT-029',
            requirements=(),
            objective='action button state[unavailable-editing]',
            acceptance_criteria='When action retrieval is unavailable even during editing, display "Unavailable" without highlighting and disable Propose.',
        ),
    ),
    pytest.param(
        True, True, "Reduce price", None, "Edit", False,
        id='saved',
        marks=pytest.mark.test_case(
            id='UT-030',
            requirements=('RQ-2-1', 'RQ-3-8'),
            objective='action button state[saved]',
            acceptance_criteria='For a saved Reduce price action, display the saved value without pending highlighting and an enabled Edit button.',
        ),
    ),
    pytest.param(
        True, True, None, "OTHER", "Propose", True,
        id='other-editor',
        marks=pytest.mark.test_case(
            id='UT-031',
            requirements=(),
            objective='action button state[other-editor]',
            acceptance_criteria='While another vehicle is being edited, display highlighted "Not yet" for this aging vehicle and disable Propose.',
        ),
    ),
])
def test_action_button_state(available,aging,existing,editing,expected,disabled):
    state = {"action_map":{"A":{"proposed_action":existing}} if existing else {},"editing_vin":editing}
    with patch.object(ui,"st") as st:
        st.session_state = state
        ui.render_action_controls({"vin":"A","make":"Toyota","model":"Camry","is_aging":aging},available)
    if expected is None:
        st.button.assert_not_called()
        assert "No action required" in st.html.call_args.args[0]
    else:
        assert st.button.call_args.args == (expected,)
        assert st.button.call_args.kwargs["disabled"] is disabled
        html = st.html.call_args.args[0]
        assert ("pending-action" in html) is (not existing and available)
        assert (existing or ("Not yet" if available else "Unavailable")) in html

@pytest.mark.parametrize("existing,selection,feedback,error", [
    pytest.param(
        None, None, None, None,
        id='no-selection',
        marks=pytest.mark.test_case(
            id='UT-032',
            requirements=('RQ-2-1', 'RQ-3-9'),
            objective='action edit controls[no-selection]',
            acceptance_criteria='Show the approved action options and a disabled Save button while no action is selected. Show Cancel, no toast and leave the absent feedback unchanged.',
        ),
    ),
    pytest.param(
        "legacy", ui.BLANK_ACTION_OPTION, ("A","saved"), "failed",
        id='legacy-with-toast',
        marks=pytest.mark.test_case(
            id='UT-033',
            requirements=('RQ-2-1', 'RQ-3-9'),
            objective='action edit controls[legacy-with-toast]',
            acceptance_criteria='Include the legacy saved value in the available options and enable Save for the explicit blank option. Show Cancel and two toasts (error and matching feedback); remove the consumed matching feedback.',
        ),
    ),
    pytest.param(
        "Reduce price", "Reduce price", ("B","saved"), None,
        id='known-other-feedback',
        marks=pytest.mark.test_case(
            id='UT-034',
            requirements=('RQ-2-1', 'RQ-3-9'),
            objective='action edit controls[known-other-feedback]',
            acceptance_criteria='Show approved options and enable Save for the known Reduce price action. Show Cancel; do not display or consume feedback belonging to another VIN.',
        ),
    ),
])
def test_action_edit_controls(existing,selection,feedback,error):
    state={"action_map":{"A":{"proposed_action":existing}} if existing else {},
           "editing_vin":"A","action_feedback":feedback,"action_error":error}
    with patch.object(ui,"st") as st:
        st.session_state=state
        st.columns.return_value=(MagicMock(),MagicMock())
        st.selectbox.return_value=selection
        ui.render_action_controls({"vin":"A","make":"Toyota","model":"Camry","is_aging":True},True)
    options=st.selectbox.call_args.args[1]
    assert options == ui.ACTION_OPTIONS + ([existing] if existing and existing not in ui.ACTION_OPTIONS else [])
    assert st.button.call_args_list[0].kwargs["disabled"] is (selection is None)
    assert st.button.call_args_list[1].args == ("Cancel",)
    assert st.toast.call_count == int(bool(error)) + int(bool(feedback and feedback[0] == "A"))
    if feedback and feedback[0] == "A":
        assert "action_feedback" not in state
    else:
        assert state["action_feedback"] == feedback

@pytest.mark.parametrize("path,error", [
    pytest.param(
        None, False,
        id='None-False',
        marks=pytest.mark.test_case(
            id='UT-035',
            requirements=('RQ-2-11', 'RQ-3-5'),
            objective='image placeholder[None-False]',
            acceptance_criteria='With no image path, do not attempt image rendering; display one fallback info notice.',
        ),
    ),
    pytest.param(
        "mock.png", False,
        id='mock.png-False',
        marks=pytest.mark.test_case(
            id='UT-036',
            requirements=('RQ-2-11', 'RQ-3-5'),
            objective='image placeholder[mock.png-False]',
            acceptance_criteria='With an available image path and successful rendering, render one image and no fallback notice.',
        ),
    ),
    pytest.param(
        "mock.png", True,
        id='mock.png-True',
        marks=pytest.mark.test_case(
            id='UT-037',
            requirements=('RQ-2-11', 'RQ-3-5'),
            objective='image placeholder[mock.png-True]',
            acceptance_criteria='When rendering an image raises OSError, attempt the image once and display one fallback info notice.',
        ),
    ),
])
def test_image_placeholder(path,error):
    with patch.object(ui,"st") as st:
        if error:
            st.image.side_effect=OSError("bad image")
        ui.render_vehicle_image({"vin":"A","image_path":path})
    assert st.image.call_count == int(bool(path))
    assert st.info.call_count == int(not path or error)

@pytest.mark.parametrize("selection,outcome", [
    pytest.param(
        ui.BLANK_ACTION_OPTION, "success",
        id='None (No action)-success',
        marks=pytest.mark.test_case(
            id='UT-038',
            requirements=('RQ-2-1',),
            objective='persist action callback[None (No action)-success]',
            acceptance_criteria='Convert "None (No action)" to an empty string and call save once for VIN A. On success, update the action map, close the editor and refresh action controls once.',
        ),
    ),
    pytest.param(
        "Reduce price", "failure",
        id='Reduce price-failure',
        marks=pytest.mark.test_case(
            id='UT-039',
            requirements=(),
            objective='persist action callback[Reduce price-failure]',
            acceptance_criteria='Call save for VIN A and Reduce price once. On returned failure, leave the action map unchanged, keep editor A open, record the returned error and do not refresh.',
        ),
    ),
    pytest.param(
        "Reduce price", "exception",
        id='Reduce price-exception',
        marks=pytest.mark.test_case(
            id='UT-040',
            requirements=(),
            objective='persist action callback[Reduce price-exception]',
            acceptance_criteria='Call save once with VIN A and Reduce price; propagate the simulated OSError. Do not alter the action map or refresh controls.',
        ),
    ),
    pytest.param(
        None, "inactive",
        id='None-inactive',
        marks=pytest.mark.test_case(
            id='UT-041',
            requirements=(),
            objective='persist action callback[None-inactive]',
            acceptance_criteria='If VIN A is not the active editor, do not call save or refresh and leave the action map unchanged.',
        ),
    ),
])
def test_persist_action_callback(selection,outcome):
    state={"action_map":{},"editing_vin":"B" if outcome=="inactive" else "A","draft_action_A":selection}
    record={"vin":"A","proposed_action":"" if selection==ui.BLANK_ACTION_OPTION else selection}
    with patch.object(ui,"st") as st, patch.object(ui,"request_action_save") as save, \
         patch.object(ui,"refresh_action_controls") as refresh:
        st.session_state=state
        save.return_value={"success":outcome=="success","record":record,"message":"result"}
        if outcome=="exception":
            save.side_effect=OSError("mock")
            with pytest.raises(OSError):
                ui.persist_action_edit("A","Toyota Camry")
        else:
            ui.persist_action_edit("A","Toyota Camry")
        if outcome=="inactive":
            save.assert_not_called()
        else:
            save.assert_called_once_with("A",record["proposed_action"])
        assert refresh.call_count == int(outcome=="success")
    if outcome=="success":
        assert state["action_map"]["A"]==record
        assert state["editing_vin"] is None
    else:
        assert state["action_map"]=={}
        if outcome=="failure":
            assert state["editing_vin"]=="A" and state["action_error"]=="result"

@pytest.mark.parametrize("vehicle_list,expected", [
    pytest.param(
        [], 0,
        id='vehicle_list0-0',
        marks=pytest.mark.test_case(
            id='UT-042',
            requirements=(),
            objective='banner logo assets[vehicle list0-0]',
            acceptance_criteria='An empty vehicle list renders zero embedded brand logos.',
        ),
    ),
    pytest.param(
        [{"make":None}], 0,
        id='vehicle_list1-0',
        marks=pytest.mark.test_case(
            id='UT-043',
            requirements=(),
            objective='banner logo assets[vehicle list1-0]',
            acceptance_criteria='A vehicle with no make renders zero embedded brand logos.',
        ),
    ),
    pytest.param(
        [{"make":"Toyota"},{"make":"BMW"},{"make":"Toyota"}], 2,
        id='vehicle_list2-2',
        marks=pytest.mark.test_case(
            id='UT-044',
            requirements=(),
            objective='banner logo assets[vehicle list2-2]',
            acceptance_criteria='Toyota, BMW and a repeated Toyota render exactly two embedded SVG logos.',
        ),
    ),
])
def test_banner_logo_assets(vehicle_list,expected):
    with patch.object(ui,"st") as st, patch.object(ui.Path,"read_bytes",return_value=b"<svg/>"):
        ui.render_dashboard_banner(vehicle_list)
    assert st.html.call_args.args[0].count("data:image/svg+xml;base64,")==expected

@pytest.mark.parametrize("existing,editing", [
    pytest.param(
        None, None,
        id='None-None',
        marks=pytest.mark.test_case(
            id='UT-045',
            requirements=('RQ-2-1',),
            objective='start action edit[None-None]',
            acceptance_criteria='Open editor A with no existing action and initialize its draft to None. Clear the previous error and refresh controls once.',
        ),
    ),
    pytest.param(
        "Reduce price", None,
        id='Reduce price-None',
        marks=pytest.mark.test_case(
            id='UT-046',
            requirements=('RQ-2-1',),
            objective='start action edit[Reduce price-None]',
            acceptance_criteria='Open editor A with Reduce price selected as its initial draft. Clear the previous error and refresh controls once.',
        ),
    ),
    pytest.param(
        None, "B",
        id='None-B',
        marks=pytest.mark.test_case(
            id='UT-047',
            requirements=(),
            objective='start action edit[None-B]',
            acceptance_criteria='When editor B is already active, attempting to open editor A keeps B active and does not refresh controls.',
        ),
    ),
])
def test_start_action_edit(existing,editing):
    state={"action_map":{"A":{"proposed_action":existing}},"editing_vin":editing,"action_error":"old"}
    with patch.object(ui,"st") as st, patch.object(ui,"refresh_action_controls") as refresh:
        st.session_state=state
        ui.start_action_edit("A","Car")
    if editing is None:
        assert state["editing_vin"]=="A"
        assert state["draft_action_A"]==existing
        assert "action_error" not in state
        refresh.assert_called_once()
    else:
        assert state["editing_vin"]==editing
        refresh.assert_not_called()

@pytest.mark.parametrize("editing", [
    pytest.param(
        "A",
        id='A',
        marks=pytest.mark.test_case(
            id='UT-048',
            requirements=('RQ-2-1', 'RQ-3-9'),
            objective='cancel action edit[A]',
            acceptance_criteria='Cancelling active editor A preserves its saved Reduce price action, closes the editor and refreshes controls once.',
        ),
    ),
    pytest.param(
        "B",
        id='B',
        marks=pytest.mark.test_case(
            id='UT-049',
            requirements=(),
            objective='cancel action edit[B]',
            acceptance_criteria='Cancelling A while B is active preserves the saved Reduce price action and active editor B; do not refresh.',
        ),
    ),
])
def test_cancel_action_edit(editing):
    state={"action_map":{"A":{"proposed_action":"Reduce price"}},"editing_vin":editing,"draft_action_A":"Promote vehicle"}
    with patch.object(ui,"st") as st, patch.object(ui,"refresh_action_controls") as refresh:
        st.session_state=state
        ui.cancel_action_edit("A","Car")
    assert state["action_map"]["A"]["proposed_action"]=="Reduce price"
    assert state["editing_vin"]==(None if editing=="A" else editing)
    assert refresh.call_count==int(editing=="A")

@pytest.mark.parametrize("selection,message", [
    pytest.param(
        None, "User cleared action selection",
        id='None-User cleared action selection',
        marks=pytest.mark.test_case(
            id='UT-050',
            requirements=(),
            objective='selection callback[None-User cleared action selection]',
            acceptance_criteria='Store None as the previous selection and begin a log event with "User cleared action selection".',
        ),
    ),
    pytest.param(
        ui.BLANK_ACTION_OPTION, "User selected blank action",
        id='None (No action)-User selected blank action',
        marks=pytest.mark.test_case(
            id='UT-051',
            requirements=(),
            objective='selection callback[None (No action)-User selected blank action]',
            acceptance_criteria='Store the explicit "None (No action)" selection and begin a log event with "User selected blank action".',
        ),
    ),
    pytest.param(
        "Reduce price", "User selected proposed action",
        id='Reduce price-User selected proposed action',
        marks=pytest.mark.test_case(
            id='UT-052',
            requirements=(),
            objective='selection callback[Reduce price-User selected proposed action]',
            acceptance_criteria='Store Reduce price as the previous selection and begin a log event with "User selected proposed action".',
        ),
    ),
])
def test_selection_callback(selection,message):
    state={"draft_action_A":selection,"action_log_previous_selection":"Promote vehicle"}
    with patch.object(ui,"st") as st, patch.object(ui,"begin_user_interaction") as begin, patch.object(ui,"finish_user_interaction"):
        st.session_state=state
        ui.action_selection_changed("A","Car")
    assert state["action_log_previous_selection"]==selection
    assert begin.call_args.args[2]==message

@pytest.mark.test_case(
    id='UT-053',
    requirements=(),
    objective='filter callbacks capture reset and supersede',
    acceptance_criteria='Record Toyota as the selected make and Camry as the previous model when clearing. Complete the superseded interaction as skipped; reset Make, Model and Stock Age to All.',
)
def test_filter_callbacks_capture_reset_and_supersede():
    state={"filter_make":"Toyota","filter_model":"Camry","filter_age":"More than 90 days"}
    with patch.object(ui,"st") as st, patch.object(ui,"begin_user_interaction",side_effect=["first","second"]) as begin, \
         patch.object(ui,"finish_user_interaction") as finish:
        st.session_state=state
        ui.filter_changed("filter_make","Make")
        assert begin.call_args.kwargs["details"]["SelectedValue"]=="Toyota"
        ui.clear_inventory_filters()
        assert begin.call_args.kwargs["details"]["PreviousModel"]=="Camry"
        assert finish.call_args.args[0]=="first"
        assert finish.call_args.kwargs["outcome"]=="skipped"
    assert [state[k] for k in ("filter_make","filter_model","filter_age")]==["All"]*3

@pytest.mark.parametrize("make,previous,expected", [
    pytest.param(
        "All", "Camry", ["All","Camry","Civic"],
        id='all',
        marks=pytest.mark.test_case(
            id='UT-054',
            requirements=('RQ-2-1',),
            objective='render filters[all]',
            acceptance_criteria='With Make=All, offer All, Camry and Civic; retain the previous Camry model and return All/Camry/All. Render Clear Filters once.',
        ),
    ),
    pytest.param(
        "Toyota", "Camry", ["All","Camry"],
        id='matching',
        marks=pytest.mark.test_case(
            id='UT-055',
            requirements=('RQ-2-1',),
            objective='render filters[matching]',
            acceptance_criteria='With Make=Toyota, offer All and Camry; retain Camry and return Toyota/Camry/All. Render Clear Filters once.',
        ),
    ),
    pytest.param(
        "Honda", "Camry", ["All","Civic"],
        id='incompatible',
        marks=pytest.mark.test_case(
            id='UT-056',
            requirements=('RQ-2-1',),
            objective='render filters[incompatible]',
            acceptance_criteria='With Make=Honda, offer All and Civic; reset incompatible Camry to All and return Honda/All/All. Render Clear Filters once.',
        ),
    ),
])
def test_render_filters(make,previous,expected):
    vehicles=[{"make":"Toyota","model":"Camry"},{"make":"Honda","model":"Civic"}]
    state={"filter_model":previous}
    with patch.object(ui,"st") as st:
        st.session_state=state
        st.columns.return_value=[MagicMock() for _ in range(4)]
        st.selectbox.side_effect=[make,previous if previous in expected else "All","All"]
        assert ui.render_filters(vehicles)==(make,previous if previous in expected else "All","All")
    assert st.selectbox.call_args_list[1].args[1]==expected
    assert state["filter_model"]==(previous if previous in expected else "All")
    st.button.assert_called_once()

@pytest.mark.test_case(
    id='UT-057',
    requirements=(),
    objective='request wrappers forward contract',
    acceptance_criteria='Forward Toyota to inventory retrieval, the list containing A to action retrieval, and VIN A plus an empty action to saving. Call each collaborator once and return its unchanged response.',
)
def test_request_wrappers_forward_contract():
    with patch.object(ui,"get_inventory",return_value=[1]) as inv, \
         patch.object(ui,"retrieve_actions",return_value=[2]) as retrieve, \
         patch.object(ui,"save_action",return_value={"success":True}) as save:
        assert ui.request_inventory(make="Toyota")==[1]
        assert ui.request_actions(["A"])==[2]
        assert ui.request_action_save("A","")=={"success":True}
    inv.assert_called_once_with(make="Toyota")
    retrieve.assert_called_once_with(["A"])
    save.assert_called_once_with("A","")

@pytest.mark.test_case(
    id='UT-058',
    requirements=(),
    objective='shell and kpis',
    acceptance_criteria='Render the inventory workspace once. Display Total=3, Aging=1, Non-aging=2 and Aging Rate=33.3%; refresh exactly the action_A fragment.',
)
def test_shell_and_kpis():
    with patch.object(ui,"st") as st, patch.object(ui,"render_inventory_workspace") as workspace:
        ui.render_dashboard()
        workspace.assert_called_once()
        ui.render_inventory_kpis({"total_count":3,"aging_count":1,"non_aging_count":2,"aging_rate":100/3})
        st.session_state={"action_fragment_keys":["action_A"]}
        ui.refresh_action_controls()
    assert [c.args for c in st.metric.call_args_list]==[
        ("Total Inventory",3),("Aging Stock",1),("Non-aging Stock",2),("Aging Rate","33.3%")]
    st.rerun.assert_called_once_with(scope=["action_A"])

@pytest.mark.parametrize("aging", [
    pytest.param(
        True,
        id='True',
        marks=pytest.mark.test_case(
            id='UT-059',
            requirements=('RQ-1-2', 'RQ-2-1', 'RQ-3-5'),
            objective='render vehicle[True]',
            acceptance_criteria='Call image and action rendering once with the supplied aging vehicle and enabled action availability. Display the "AGING STOCK" badge.',
        ),
    ),
    pytest.param(
        False,
        id='False',
        marks=pytest.mark.test_case(
            id='UT-060',
            requirements=('RQ-1-2', 'RQ-2-1', 'RQ-3-5'),
            objective='render vehicle[False]',
            acceptance_criteria='Call image and action rendering once with the supplied non-aging vehicle and enabled action availability. Display the "Within 90 days" badge.',
        ),
    ),
])
def test_render_vehicle(aging):
    vehicle={"vin":"A","make":"Toyota","model":"Camry","year":2025,"arrival_date":"2026-01-01","price":1000,"stock_age":91 if aging else 90,"is_aging":aging}
    with patch.object(ui,"st") as st, patch.object(ui,"render_vehicle_image") as image, \
         patch.object(ui,"render_action_controls") as action:
        st.columns.return_value=[MagicMock() for _ in range(5)]
        st.fragment.side_effect=lambda **kw:lambda f:f
        ui.render_vehicle(vehicle,True,"cid")
    image.assert_called_once_with(vehicle)
    action.assert_called_once_with(vehicle,True)
    assert st.badge.call_args.args==("AGING STOCK" if aging else "Within 90 days",)

@pytest.mark.test_case(
    id='UT-061',
    requirements=(),
    objective='application entry point',
    acceptance_criteria='The main application function configures logging, page configuration and dashboard rendering once each.',
)
def test_application_entry_point():
    import app
    with patch.object(app,"configure_logging") as configure, patch.object(app,"st") as st, \
         patch.object(app,"render_dashboard") as render:
        app.main()
    configure.assert_called_once()
    st.set_page_config.assert_called_once()
    render.assert_called_once()

@pytest.mark.test_case(
    id='UT-062',
    requirements=(),
    objective='application script entry point',
    acceptance_criteria='Executing app.py as a script configures logging, page configuration and dashboard rendering once each.',
)
def test_application_script_entry_point():
    import runpy
    from pathlib import Path
    import observability
    import streamlit
    with patch.object(observability,"configure_logging") as configure, \
         patch.object(streamlit,"set_page_config") as config, \
         patch.object(ui,"render_dashboard") as render:
        runpy.run_path(str(Path(__file__).resolve().parents[3]/"app.py"),run_name="__main__")
    configure.assert_called_once()
    config.assert_called_once()
    render.assert_called_once()
