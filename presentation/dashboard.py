"""Dashboard UI component."""
from base64 import b64encode
from datetime import date
from html import escape
import logging
from pathlib import Path

import streamlit as st

from observability import (
    observe, begin_user_interaction, finish_user_interaction, interaction_scope,
    request_correlation_scope, related_log_scope,
)

from business_logic.inventory_management import (
    get_inventory,
    get_inventory_summary,
)
from business_logic.action_management import (
    retrieve_actions,
    save_action
)


# --------------------------------------------------
# UI Configuration
# --------------------------------------------------

LOGGER = logging.getLogger(__name__)

ALL = "All"

# Static visual assets belong to the Presentation Layer. The actual set of
# displayed makes is derived from the unfiltered inventory response.
BRAND_LOGO_DIR = Path(__file__).with_name("assets") / "brand_logos"
BRAND_LOGO_FILES = {
    make: f"{make}.svg"
    for make in (
        "audi", "bmw", "changan", "ford", "honda", "hyundai",
        "kia", "mazda", "mitsubishi", "nissan", "renault", "toyota",
    )
}
WIDE_LOGOS = {"audi", "ford", "hyundai", "kia", "toyota"}


def render_dashboard_banner(vehicles: list[dict]) -> None:
    """Display the title and unique makes, using offline brand assets.

    A missing or unreadable logo falls back to the make's name; a visual
    asset must never block access to the dashboard.
    """
    makes = sorted(
        {vehicle["make"].strip() for vehicle in vehicles if vehicle.get("make")},
        key=str.casefold,
    )
    logos = []
    for make in makes:
        key = make.casefold()
        label = escape(make, quote=True)
        filename = BRAND_LOGO_FILES.get(key)
        if filename:
            try:
                encoded = b64encode((BRAND_LOGO_DIR / filename).read_bytes()).decode("ascii")
                size_class = " wide" if key in WIDE_LOGOS else ""
                logos.append(
                    f'<span class="brand-logo{size_class}">'
                    f'<img src="data:image/svg+xml;base64,{encoded}" alt="{label}" '
                    f'title="{label}"></span>'
                )
                continue
            except OSError:
                LOGGER.warning("Brand logo unavailable for %s", make)
        logos.append(f'<span class="brand-logo brand-wordmark" title="{label}">{label}</span>')

    brand_strip = (
        '<div class="brand-strip" aria-label="Inventory vehicle makes">'
        + "".join(logos) + '</div>'
        if logos else ""
    )
    st.html(
        '<header class="dashboard-banner" id="overview">'
        '<h1>Intelligent Inventory Dashboard</h1>'
        + brand_strip + '</header>'
    )

AGE_FILTERS = {
    "All": (None, None),
    "0 - 30 days": (0, 30),
    "31 - 60 days": (31, 60),
    "61 - 90 days": (61, 90),
    "More than 90 days": (91, None)
}

BLANK_ACTION_OPTION = "None (No action)"

ACTION_OPTIONS = [
    BLANK_ACTION_OPTION,
    "Reduce price",
    "Promote vehicle",
    "Transfer to another dealership",
    "Review wholesale options"
]


# The UI request starts the correlation ID. Business Logic and repositories
# inherit it automatically through the synchronous call chain.
# [RQ-1-1] [RQ-1-2] [RQ-1-5] [RQ-2-1] [RQ-3-1]
# [RQ-3-4] [RQ-5-4] [RQ-5-5]
# Start the observed DF-01 request across the UI/business boundary.
@observe("DF-01", "inventory.request")
def request_inventory(**criteria) -> list[dict]:
    return get_inventory(**criteria)


# [RQ-1-3] [RQ-2-1] [RQ-3-2] [RQ-3-7] [RQ-5-4]
# [RQ-5-5]
# Start the observed DF-02.1 retrieval for visible VINs.
@observe("DF-02.1", "actions.request")
def request_actions(vins: list[str]) -> list[dict]:
    return retrieve_actions(vins)


# [RQ-1-3] [RQ-2-1] [RQ-3-3] [RQ-5-4] [RQ-5-5]
# Start the observed DF-02.2 save and return the operation result.
@observe("DF-02.2", "action.save_request", single_record=True)
def request_action_save(vin: str, proposed_action: str) -> dict:
    return save_action(vin, proposed_action)



# --------------------------------------------------
# Overall Inventory KPIs
# --------------------------------------------------

def render_inventory_kpis(summary: dict) -> None:
    """Show four native KPI metrics in the fixed right-hand overview panel."""
    metrics = (
        ("kpi_total", "Total Inventory", summary["total_count"], ":material/directions_car:"),
        ("kpi_aging", "Aging Stock", summary["aging_count"], ":material/schedule:"),
        ("kpi_non_aging", "Non-aging Stock", summary["non_aging_count"], ":material/check_circle:"),
        ("kpi_rate", "Aging Rate", f'{summary["aging_rate"]:.1f}%', ":material/monitoring:"),
    )
    with st.container(key="kpi_cards", gap="xxsmall"):
        for key, label, value, icon in metrics:
            with st.container(key=key, border=True, gap=None):
                st.metric(label, value, icon=icon)


def render_sidebar() -> None:
    """Render section shortcuts and two explicitly disabled future items."""
    with st.sidebar:
        st.html("""
            <div class="inventory-brand" aria-label="Inventory dashboard">
                <span class="rail-icon" aria-hidden="true">directions_car</span>
            </div>
            <nav class="inventory-rail" aria-label="Dashboard sections">
                <a href="#overview" title="Overview">
                    <span class="rail-icon" aria-hidden="true">dashboard</span>
                    <span>Overview</span>
                </a>
                <a class="inventory-current" href="#vehicle-inventory" title="Vehicle inventory">
                    <span class="rail-icon" aria-hidden="true">directions_car</span>
                    <span>Inventory</span>
                </a>
                <button class="inventory-placeholder" type="button" disabled
                        title="Statistics (not available in this demo)">
                    <span class="rail-icon" aria-hidden="true">monitoring</span>
                    <span>Statistics</span>
                </button>
                <button class="inventory-placeholder" type="button" disabled
                        title="Settings (not available in this demo)">
                    <span class="rail-icon" aria-hidden="true">settings</span>
                    <span>Settings</span>
                </button>
            </nav>
        """)


# --------------------------------------------------
# Inventory Filters
# --------------------------------------------------

def filter_log_details() -> dict[str, str]:
    """Capture the visible filter selections without reading the repository."""
    return {
        "Make": st.session_state.get("filter_make", ALL),
        "Model": st.session_state.get("filter_model", ALL),
        "StockAge": st.session_state.get("filter_age", ALL),
    }


def queue_inventory_interaction(operation: str, message: str,
                                details: dict[str, str]) -> None:
    """Keep the callback's trace ID and requested selection for the next rerun."""
    previous = st.session_state.pop("pending_inventory_interaction", None)
    finish_user_interaction(previous, outcome="skipped",
                            message="User filter request superseded before processing")
    st.session_state["pending_inventory_interaction"] = begin_user_interaction(
        "DF-01", operation, message, __name__, details=details
    )


def filter_changed(key: str, label: str) -> None:
    queue_inventory_interaction(
        "ui.filter.apply", f"User changed {label} filter",
        {"Filter": label, "SelectedValue": st.session_state[key],
         **filter_log_details()},
    )


# [RQ-1-1] [RQ-2-1]
# Reset the three filter selections.
def clear_inventory_filters() -> None:
    """Reset all three filter widgets before Streamlit reruns the page."""
    previous = filter_log_details()
    for key in ("filter_make", "filter_model", "filter_age"):
        st.session_state[key] = ALL
    queue_inventory_interaction(
        "ui.filter.clear", "User clicked Clear Filters",
        {"PreviousMake": previous["Make"], "PreviousModel": previous["Model"],
         "PreviousStockAge": previous["StockAge"], **filter_log_details()},
    )


# [RQ-1-1] [RQ-2-1] [RQ-3-1] [RQ-3-4]
# Render make/model/age criteria and reset incompatible model selection.
def render_filters(vehicles: list[dict]) -> tuple:
    """Render inventory filtering controls."""

    makes = [ALL] + sorted({
        vehicle["make"] for vehicle in vehicles
    })

    make_col, model_col, age_col, clear_col = st.columns(
        [1, 1, 1, 0.55], vertical_alignment="bottom"
    )

    with make_col:
        selected_make = st.selectbox(
            "Make",
            makes,
            key="filter_make",
            on_change=filter_changed,
            args=("filter_make", "Make"),
        )

    available_models = sorted({
        vehicle["model"]
        for vehicle in vehicles
        if selected_make == ALL
        or vehicle["make"] == selected_make
    })

    models = [ALL] + available_models

    # Reset model selection when the make changes.
    if st.session_state.get("filter_model") not in models:
        st.session_state["filter_model"] = ALL

    with model_col:
        selected_model = st.selectbox(
            "Model",
            models,
            key="filter_model",
            on_change=filter_changed,
            args=("filter_model", "Model"),
        )

    with age_col:
        selected_age = st.selectbox(
            "Stock Age",
            list(AGE_FILTERS.keys()),
            key="filter_age",
            on_change=filter_changed,
            args=("filter_age", "Stock Age"),
        )

    with clear_col:
        st.button(
            "Clear Filters",
            key="clear_filters",
            icon=":material/filter_alt_off:",
            width="stretch",
            on_click=clear_inventory_filters,
        )

    return selected_make, selected_model, selected_age


# --------------------------------------------------
# Action Controls
# --------------------------------------------------

def action_fragment_key(vin: str) -> str:
    """Identify the isolated Action UI for a vehicle."""
    return f"action_{vin}"


def refresh_action_controls() -> None:
    """Refresh the visible aging vehicles' controls, not the inventory."""
    st.rerun(scope=st.session_state["action_fragment_keys"])


def action_log_value(value: str | None, *, draft: bool = False) -> str:
    """Distinguish an unselected draft from a deliberately blank saved action.

    Only the known dropdown choices are logged; arbitrary legacy free text is
    not exposed in a local diagnostic file.
    """
    if value is None:
        return "No selection" if draft else "Not yet"
    if value == "":
        return "Not yet"
    if value in ACTION_OPTIONS:
        return value
    return "[Custom action omitted]"


def action_log_details(vin: str, vehicle_label: str) -> dict[str, str]:
    return {
        "Vehicle": vehicle_label,
        "VIN": "******" + vin[-6:] if len(vin) > 6 else "******",
    }


# [RQ-2-1] [RQ-3-8]
# Look up the saved action in the UI snapshot by VIN.
def current_action_value(vin: str) -> str | None:
    return st.session_state["action_map"].get(vin, {}).get("proposed_action")


# [RQ-1-3] [RQ-2-1] [RQ-3-9]
# Initialize the draft when an eligible vehicle control invokes this callback.
def start_action_edit(vin: str, vehicle_label: str) -> None:
    """Open one action editor and lock the other eligible vehicle controls."""
    if st.session_state.get("editing_vin") is not None:
        return

    existing = current_action_value(vin)
    verb = "Edit" if existing else "Propose"
    interaction = begin_user_interaction(
        "UI", f"ui.action.{verb.lower()}", f"User clicked {verb}", __name__,
        details={**action_log_details(vin, vehicle_label),
                 "CurrentAction": action_log_value(existing)},
    )
    st.session_state[f"draft_action_{vin}"] = existing or None
    # The callback runs after Streamlit changes the widget value, so retain
    # the previous selection separately for accurate before/after logging.
    st.session_state["action_log_previous_selection"] = existing or None
    st.session_state["editing_vin"] = vin
    st.session_state.pop("action_error", None)
    finish_user_interaction(interaction)
    refresh_action_controls()


# [RQ-2-1] [RQ-3-9]
# Discard the draft without persisting an action.
def cancel_action_edit(vin: str, vehicle_label: str) -> None:
    """Discard the draft without modifying the persisted action."""
    if st.session_state.get("editing_vin") != vin:
        return

    interaction = begin_user_interaction(
        "UI", "ui.action.cancel", "User clicked Cancel", __name__,
        details={**action_log_details(vin, vehicle_label),
                 "CurrentAction": action_log_value(current_action_value(vin)),
                 "DraftAction": action_log_value(
                     st.session_state.get(f"draft_action_{vin}"), draft=True)},
    )
    st.session_state["editing_vin"] = None
    st.session_state.pop("action_error", None)
    st.session_state.pop("action_log_previous_selection", None)
    finish_user_interaction(
        interaction, message="User cancelled editing; saved action unchanged"
    )
    refresh_action_controls()


def action_selection_changed(vin: str, vehicle_label: str) -> None:
    selection = st.session_state.get(f"draft_action_{vin}")
    previous = st.session_state.get("action_log_previous_selection")
    label = (
        "User cleared action selection" if selection is None else
        "User selected blank action" if selection == BLANK_ACTION_OPTION else
        "User selected proposed action"
    )
    interaction = begin_user_interaction(
        "UI", "ui.action.select", label, __name__,
        details={**action_log_details(vin, vehicle_label),
                 "PreviousAction": action_log_value(previous, draft=True),
                 "NewAction": action_log_value(selection, draft=True)},
    )
    st.session_state["action_log_previous_selection"] = selection
    finish_user_interaction(interaction)


# [RQ-1-3] [RQ-2-1] [RQ-3-3] [RQ-3-9]
# Submit the selected draft, handle the outcome, and update UI state only on success.
def persist_action_edit(vin: str, vehicle_label: str) -> None:
    """Save the active draft once and update the Action UI state."""
    if st.session_state.get("editing_vin") != vin:
        return

    selected_action = st.session_state.get(f"draft_action_{vin}")
    proposed_action = "" if selected_action == BLANK_ACTION_OPTION else selected_action
    interaction = begin_user_interaction(
        "DF-02.2", "ui.action.save", "User clicked Save", __name__,
        details={**action_log_details(vin, vehicle_label),
                 "PreviousAction": action_log_value(current_action_value(vin)),
                 "NewAction": action_log_value(proposed_action, draft=True)},
    )
    try:
        with interaction_scope(interaction):
            result = request_action_save(vin, proposed_action)
    except Exception:
        finish_user_interaction(
            interaction, outcome="failure", count=0, failed_count=1,
            message="User action save failed; no successful save confirmed",
        )
        raise

    if not result["success"]:
        finish_user_interaction(
            interaction, outcome="failure", count=0, failed_count=1,
            message="User action save failed; no successful save confirmed",
        )
        st.session_state["action_error"] = result["message"]
        # Leave the draft open; its own fragment reruns automatically.
        return

    st.session_state["action_map"][vin] = result["record"]
    st.session_state["editing_vin"] = None
    st.session_state.pop("action_error", None)
    st.session_state.pop("action_log_previous_selection", None)
    st.session_state["action_feedback"] = (vin, result["message"])
    finish_user_interaction(
        interaction, count=1, message="User successfully saved proposed action",
        details={"NewAction": action_log_value(result["record"]["proposed_action"])},
    )
    refresh_action_controls()


# [RQ-1-3] [RQ-1-6] [RQ-2-1] [RQ-2-12] [RQ-3-6]
# [RQ-3-8] [RQ-3-9]
# Apply the DF-01 aging snapshot to the action controls; render the saved action and edit/select/save/cancel states.
def render_action_controls(
    vehicle: dict,
    action_available: bool
) -> None:
    """Render this vehicle's action section independently of inventory."""
    vin = vehicle["vin"]
    vehicle_label = f'{vehicle["make"]} {vehicle["model"]}'
    current_action = st.session_state["action_map"].get(vin)
    existing_action = (
        current_action.get("proposed_action")
        if current_action
        else None
    )

    if not vehicle["is_aging"]:
        st.html('<div class="action-value">No action required</div>')
        return

    editing_vin = st.session_state.get("editing_vin")
    can_edit = vehicle["is_aging"] and action_available

    if can_edit and editing_vin == vin:
        options = ACTION_OPTIONS.copy()
        if existing_action and existing_action not in options:
            options.append(existing_action)

        # The edit callback initializes the draft from the saved value.
        selected_action = st.selectbox(
            "Select proposed action",
            options,
            index=None,
            key=f"draft_action_{vin}",
            placeholder="Select an action",
            label_visibility="collapsed",
            on_change=action_selection_changed,
            args=(vin, vehicle_label),
        )

        save_col, cancel_col = st.columns(2)
        with save_col:
            st.button(
                "Save",
                key=f"save_{vin}",
                type="primary",
                width="stretch",
                disabled=selected_action is None,
                on_click=persist_action_edit,
                args=(vin, vehicle_label)
            )
        with cancel_col:
            st.button(
                "Cancel",
                key=f"cancel_{vin}",
                width="stretch",
                on_click=cancel_action_edit,
                args=(vin, vehicle_label)
            )

        # Keep the failure notification outside the fixed-height card,
        # preserving the selected draft and allowing the dealer to retry.
        if st.session_state.get("action_error"):
            st.toast(st.session_state.pop("action_error"), icon="❌")

    else:
        # A failed retrieval is not equivalent to a missing action.
        display = existing_action or ("Not yet" if action_available else "Unavailable")
        value_class = "action-value pending-action" if not existing_action and action_available else "action-value"
        with st.container(key=f"action_display_{vin}", horizontal=True,
                          wrap=False, vertical_alignment="center", gap="xxsmall"):
            st.html(f'<div class="{value_class}" title="{escape(display, quote=True)}">{escape(display)}</div>')
            st.button(
                "Edit" if existing_action else "Propose",
                key=f"edit_{vin}",
                disabled=not can_edit or editing_vin is not None,
                on_click=start_action_edit,
                args=(vin, vehicle_label),
                width=74,
            )

    feedback = st.session_state.get("action_feedback")
    if feedback and feedback[0] == vin:
        # A floating message does not insert height above the vehicle list.
        st.toast(feedback[1], icon="✅")
        st.session_state.pop("action_feedback", None)


# --------------------------------------------------
# Vehicle Display
# --------------------------------------------------


# [RQ-1-1] [RQ-2-1] [RQ-2-11] [RQ-3-1] [RQ-3-5]
# [RQ-5-4] [RQ-5-6]
# Render the local image path or display a placeholder; log rendering failures.
def render_vehicle_image(vehicle: dict) -> None:
    """Render a resolved image reference, or a non-blocking placeholder."""
    image_path = vehicle.get("image_path")

    if image_path:
        try:
            st.image(image_path, width="stretch")
            return
        except Exception as exc:
            # Image rendering is optional: a corrupt or unreadable file
            # must not prevent access to inventory and action controls.
            LOGGER.warning(
                "Vehicle image rendering failed for VIN %s: %s",
                vehicle.get("vin", "unknown"),
                exc
            )

    st.info("Image unavailable")



# [RQ-1-1] [RQ-1-2] [RQ-2-1] [RQ-3-1] [RQ-3-5]
# [RQ-5-4]
# Render record fields, stock age, aging badge, and individual action controls.
def render_vehicle(
    vehicle: dict,
    action_available: bool,
    inventory_cid: str,
) -> None:
    """Render an individual vehicle inventory record."""

    with st.container(border=True, key=f'vehicle_card_{vehicle["vin"]}', gap="xsmall"):

        image_col, info_col, price_col, age_col, action_col = st.columns(
            [1.65, 1.8, 1.12, 2.4, 2.45],
            gap="small", vertical_alignment="center"
        )

        with image_col:
            with related_log_scope(inventory_cid, "DF-01", "inventory.image.render"):
                render_vehicle_image(vehicle)

        with info_col:

            st.subheader(
                f'{vehicle["make"]} {vehicle["model"]}'
            )

            st.write(f'Year: {vehicle["year"]}')
            st.caption(f'VIN: {vehicle["vin"]}')
            st.caption(f'Arrival: {vehicle["arrival_date"]}')

        with price_col:

            st.html(f'<div class="vehicle-price">{vehicle["price"]:,.0f}</div>')

        with age_col:

            with st.container(key=f'stock_{vehicle["vin"]}', horizontal=True,
                              wrap=False, vertical_alignment="center", gap="xxsmall"):
                st.markdown(f'**{vehicle["stock_age"]} days**')
                if vehicle["is_aging"]:
                    st.badge("AGING STOCK", color="red", icon=":material/schedule:")
                else:
                    st.badge("Within 90 days", color="green", icon=":material/check_circle:")

        with action_col:

            # A named fragment rerenders only this Action column.
            render_action_fragment = st.fragment(
                key=action_fragment_key(vehicle["vin"])
            )(render_action_controls)
            render_action_fragment(vehicle, action_available)


# --------------------------------------------------
# Main Dashboard
# --------------------------------------------------

# [RQ-1-5] [RQ-2-9] [RQ-2-11]
# Render the local UI shell and workspace; no separate backend interface.
def render_dashboard() -> None:
    """Render the dashboard shell and its scrollable vehicle workspace."""
    st.html(Path(__file__).with_name("styles.css"))
    render_sidebar()

    with st.container(key="dashboard_workspace", gap="xsmall"):
        render_inventory_workspace()


# [RQ-1-1] [RQ-1-2] [RQ-1-3] [RQ-1-6] [RQ-2-1]
# [RQ-2-12] [RQ-3-1] [RQ-3-2] [RQ-3-4] [RQ-3-7]
# [RQ-3-8] [RQ-5-4]
# Orchestrate DF-01, then DF-02.1; associate actions by VIN and reset ineligible editors.
def render_inventory_workspace() -> None:
    """Keep overview and inventory controls above the scrolling list."""

    if "editing_vin" not in st.session_state:
        st.session_state["editing_vin"] = None

    interaction = st.session_state.pop("pending_inventory_interaction", None)
    if not st.session_state.get("dashboard_opened"):
        st.session_state["dashboard_opened"] = True
        if interaction is None:
            interaction = begin_user_interaction(
                "DF-01", "ui.dashboard.open", "User opened dashboard", __name__,
                details=filter_log_details()
            )
    with interaction_scope(interaction):
        reference_date = date.today()

        # Retrieve inventory through Business Logic.
        try:
            with request_correlation_scope() as inventory_cid:
                all_vehicles = request_inventory(reference_date=reference_date)
        except (OSError, ValueError, KeyError, TypeError):
            render_dashboard_banner([])
            st.error("Unable to retrieve inventory data.")
            finish_user_interaction(interaction, outcome="failure", count=0,
                                    message="Inventory request failed")
            return

        render_dashboard_banner(all_vehicles)
        try:
            # These KPIs always describe the entire inventory, not the
            # filtered vehicle list. No extra repository access is required.
            summary = get_inventory_summary(all_vehicles)
            with st.container(key="inventory_header", border=True, gap=None):
                selected_make, selected_model, selected_age = render_filters(all_vehicles)

            min_age, max_age = AGE_FILTERS[selected_age]

            if (
                selected_make == ALL
                and selected_model == ALL
                and selected_age == ALL
            ):
                vehicles = all_vehicles

            else:
                with request_correlation_scope() as inventory_cid:
                    vehicles = request_inventory(
                        make=(
                            None
                            if selected_make == ALL
                            else selected_make
                        ),
                        model=(
                            None
                            if selected_model == ALL
                            else selected_model
                        ),
                        min_age=min_age,
                        max_age=max_age,
                        reference_date=reference_date
                    )

        except (OSError, ValueError, KeyError, TypeError):
            st.error("Unable to retrieve inventory data.")
            finish_user_interaction(interaction, outcome="failure", count=0,
                                    message="Inventory request failed")
            return

    # The actual post-render criteria may differ from the requested snapshot,
    # e.g. an incompatible model is automatically reset when the make changes.
    completion_message = {
        "ui.filter.apply": "User applied inventory filters",
        "ui.filter.clear": "User cleared all inventory filters",
        "ui.dashboard.open": "User opened dashboard",
    }
    if interaction is not None:
        finish_user_interaction(
            interaction, count=len(vehicles),
            message=completion_message.get(interaction.operation),
            details={"Make": selected_make, "Model": selected_model,
                     "StockAge": selected_age},
        )

    # Cancel editing if the selected vehicle is no
    # longer visible or eligible.
    editable_vins = {
        vehicle["vin"]
        for vehicle in vehicles
        if vehicle["is_aging"]
    }

    if st.session_state["editing_vin"] not in editable_vins:
        st.session_state["editing_vin"] = None
        st.session_state.pop("action_error", None)
        st.session_state.pop("action_log_previous_selection", None)

    # Retrieve proposed actions through Business Logic.
    action_available = True

    try:

        vins = [vehicle["vin"] for vehicle in vehicles]

        actions = request_actions(vins) if vins else []

        action_map = {
            action["vin"]: action
            for action in actions
        }

    except (OSError, ValueError, KeyError, TypeError):

        action_map = {}
        action_available = False
        st.session_state["editing_vin"] = None
        st.session_state.pop("action_error", None)
        st.session_state.pop("action_log_previous_selection", None)

        st.warning(
            "Proposed actions could not be retrieved. "
            "Action editing is temporarily unavailable."
        )

    # Initialize the UI's action snapshot on each full inventory refresh.
    # Saving changes updates only this snapshot and the persistent repository.
    st.session_state["action_map"] = action_map
    st.session_state["action_fragment_keys"] = [
        action_fragment_key(vehicle["vin"])
        for vehicle in vehicles
        if vehicle["is_aging"] and action_available
    ]

    # The overall number is already visible in the KPI card. A result
    # count is useful only when the user has narrowed the vehicle list.
    filters_active = any(
        value != ALL for value in (selected_make, selected_model, selected_age)
    )
    if filters_active and vehicles:
        with st.container(key="filter_result_count", gap=None):
            st.caption(f"{len(vehicles)} vehicle(s) found")

    # The two bordered panels share a header height and a common four-row
    # layout. Only the native vehicle list scrolls; the KPI panel stays put.
    with st.container(key="inventory_content", gap=None):
        inventory_col, overview_col = st.columns([3.55, 1], gap="medium")
        with inventory_col:
            with st.container(key="inventory_panel", border=True, gap=None):
                st.html(
                    '<div class="inventory-column-header" id="vehicle-inventory">'
                    '<span class="head-vehicle">Vehicle</span>'
                    '<span class="head-price">Price</span>'
                    '<span class="head-stock">Stock Age</span>'
                    '<span class="head-action">Proposed Action</span>'
                    '</div>'
                )
                # Positive native height with responsive desktop sizing.
                with st.container(height=400, border=False, key="vehicle_list", autoscroll=False):
                    if not vehicles:
                        st.info("No vehicles match the selected filters.")
                    else:
                        for vehicle in vehicles:
                            render_vehicle(vehicle, action_available, inventory_cid)
        with overview_col:
            with st.container(key="overview_panel", border=True, gap=None):
                st.html('<div class="inventory-overview-header">Overview</div>')
                render_inventory_kpis(summary)
