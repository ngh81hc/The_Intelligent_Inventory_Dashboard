"""Dashboard UI component."""
from datetime import date
import logging

import streamlit as st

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

AGE_FILTERS = {
    "All": (None, None),
    "0 - 30 days": (0, 30),
    "31 - 60 days": (31, 60),
    "61 - 90 days": (61, 90),
    "More than 90 days": (91, None)
}

ACTION_OPTIONS = [
    "Reduce price",
    "Promote vehicle",
    "Transfer to another dealership",
    "Review wholesale options"
]


# --------------------------------------------------
# Overall Inventory KPIs
# --------------------------------------------------

def render_inventory_kpis(summary: dict) -> None:
    """Display the calculated KPIs without applying the vehicle filters."""
    st.caption("Overall inventory · All vehicles")
    total_col, aging_col, non_aging_col, rate_col = st.columns(4)

    with total_col:
        st.metric("Total Inventory", summary["total_count"], border=True)
    with aging_col:
        st.metric(
            "Aging Stock",
            summary["aging_count"],
            border=True,
            help="Vehicles in stock for more than 90 days.",
        )
    with non_aging_col:
        st.metric(
            "Non-aging Stock",
            summary["non_aging_count"],
            border=True,
            help="Vehicles in stock for 90 days or less.",
        )
    with rate_col:
        st.metric(
            "Aging Rate",
            f'{summary["aging_rate"]:.1f}%',
            border=True,
            help="Percentage of all vehicles that are aging.",
        )


# --------------------------------------------------
# Inventory Filters
# --------------------------------------------------

def render_filters(vehicles: list[dict]) -> tuple:
    """Render inventory filtering controls."""

    makes = [ALL] + sorted({
        vehicle["make"] for vehicle in vehicles
    })

    make_col, model_col, age_col = st.columns(3)

    with make_col:
        selected_make = st.selectbox(
            "Make",
            makes,
            key="filter_make"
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
            key="filter_model"
        )

    with age_col:
        selected_age = st.selectbox(
            "Stock Age",
            list(AGE_FILTERS.keys()),
            key="filter_age"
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


def start_action_edit(vin: str) -> None:
    """Open one action editor and lock the other eligible vehicle controls."""
    if st.session_state.get("editing_vin") is not None:
        return

    existing = st.session_state["action_map"].get(vin, {})
    st.session_state[f"draft_action_{vin}"] = existing.get("proposed_action")
    st.session_state["editing_vin"] = vin
    st.session_state.pop("action_error", None)
    refresh_action_controls()


def cancel_action_edit(vin: str) -> None:
    """Discard the draft without modifying the persisted action."""
    if st.session_state.get("editing_vin") != vin:
        return

    st.session_state["editing_vin"] = None
    st.session_state.pop("action_error", None)
    refresh_action_controls()


def persist_action_edit(vin: str) -> None:
    """Save the active draft once and update the Action UI state."""
    if st.session_state.get("editing_vin") != vin:
        return

    selected_action = st.session_state.get(f"draft_action_{vin}")
    result = save_action(vin, selected_action)

    if not result["success"]:
        st.session_state["action_error"] = result["message"]
        # Leave the draft open; its own fragment reruns automatically.
        return

    st.session_state["action_map"][vin] = result["record"]
    st.session_state["editing_vin"] = None
    st.session_state.pop("action_error", None)
    st.session_state["action_feedback"] = (vin, result["message"])
    refresh_action_controls()


def render_action_controls(
    vehicle: dict,
    action_available: bool
) -> None:
    """Render this vehicle's action section independently of inventory."""
    vin = vehicle["vin"]
    current_action = st.session_state["action_map"].get(vin)
    existing_action = (
        current_action.get("proposed_action")
        if current_action
        else None
    )

    st.caption("Proposed Action")
    st.write(existing_action or "No action proposed")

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
            placeholder="Select an action"
        )

        save_col, cancel_col = st.columns(2)
        with save_col:
            st.button(
                "Save",
                key=f"save_{vin}",
                type="primary",
                disabled=selected_action is None,
                on_click=persist_action_edit,
                args=(vin,)
            )
        with cancel_col:
            st.button(
                "Cancel",
                key=f"cancel_{vin}",
                on_click=cancel_action_edit,
                args=(vin,)
            )

        if st.session_state.get("action_error"):
            st.error(st.session_state["action_error"])

    else:
        st.button(
            "Edit Action" if existing_action else "Propose Action",
            key=f"edit_{vin}",
            disabled=not can_edit or editing_vin is not None,
            on_click=start_action_edit,
            args=(vin,)
        )

    feedback = st.session_state.get("action_feedback")
    if feedback and feedback[0] == vin:
        # A floating message does not insert height above the vehicle list.
        st.toast(feedback[1], icon="✅")
        st.session_state.pop("action_feedback", None)


# --------------------------------------------------
# Vehicle Display
# --------------------------------------------------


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



def render_vehicle(
    vehicle: dict,
    action_available: bool
) -> None:
    """Render an individual vehicle inventory record."""

    with st.container(border=True):

        image_col, info_col, price_col, age_col, action_col = st.columns(
            [2.7, 3, 1.4, 1.7, 3]
        )

        with image_col:
            render_vehicle_image(vehicle)

        with info_col:

            st.subheader(
                f'{vehicle["make"]} {vehicle["model"]}'
            )

            st.write(f'Year: {vehicle["year"]}')
            st.caption(f'VIN: {vehicle["vin"]}')
            st.caption(f'Arrival: {vehicle["arrival_date"]}')

        with price_col:

            st.caption("Price")
            st.write(f'{vehicle["price"]:,.0f}')

        with age_col:

            st.caption("Stock Age")
            st.write(f'**{vehicle["stock_age"]} days**')

            if vehicle["is_aging"]:
                st.markdown("🔴 **AGING STOCK**")
            else:
                st.markdown("🟢 **Within 90 days**")

        with action_col:

            # A named fragment rerenders only this Action column.
            render_action_fragment = st.fragment(
                key=action_fragment_key(vehicle["vin"])
            )(render_action_controls)
            render_action_fragment(vehicle, action_available)


# --------------------------------------------------
# Main Dashboard
# --------------------------------------------------

def render_dashboard() -> None:
    """Render the dealership inventory dashboard."""

    st.title("Intelligent Inventory Dashboard")

    if "editing_vin" not in st.session_state:
        st.session_state["editing_vin"] = None

    reference_date = date.today()

    # Retrieve inventory through Business Logic.
    try:

        all_vehicles = get_inventory(
            reference_date=reference_date
        )

        # These KPIs always describe the entire inventory, not the
        # filtered vehicle list. No extra repository access is required.
        summary = get_inventory_summary(all_vehicles)
        render_inventory_kpis(summary)

        selected_make, selected_model, selected_age = (
            render_filters(all_vehicles)
        )

        min_age, max_age = AGE_FILTERS[selected_age]

        if (
            selected_make == ALL
            and selected_model == ALL
            and selected_age == ALL
        ):
            vehicles = all_vehicles

        else:
            vehicles = get_inventory(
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
        return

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

    if not vehicles:
        st.info("No vehicles match the selected filters.")
        return

    # Retrieve proposed actions through Business Logic.
    action_available = True

    try:

        vins = [vehicle["vin"] for vehicle in vehicles]

        actions = retrieve_actions(vins)

        action_map = {
            action["vin"]: action
            for action in actions
        }

    except (OSError, ValueError, KeyError, TypeError):

        action_map = {}
        action_available = False
        st.session_state["editing_vin"] = None
        st.session_state.pop("action_error", None)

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

    st.divider()
    st.subheader("Vehicle Inventory")
    st.caption(f"{len(vehicles)} vehicle(s) found · Vehicle images are illustrative.")

    # Render individual vehicle records.
    for vehicle in vehicles:

        render_vehicle(
            vehicle,
            action_available
        )
