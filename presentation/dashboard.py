"""Dashboard UI component."""
from datetime import date

import streamlit as st

from business_logic.inventory_management import get_inventory
from business_logic.action_management import (
    retrieve_actions,
    save_action
)


# --------------------------------------------------
# UI Configuration
# --------------------------------------------------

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

def render_action_controls(
    vehicle: dict,
    current_action: dict | None,
    action_available: bool
) -> None:
    """Render action availability and editing controls."""

    vin = vehicle["vin"]

    existing_action = (
        current_action.get("proposed_action")
        if current_action
        else None
    )

    st.caption("Proposed Action")

    if existing_action:
        st.write(existing_action)
    else:
        st.write("No action proposed")

    editing_vin = st.session_state.get("editing_vin")

    # Action is only available for aging vehicles.
    can_edit = vehicle["is_aging"] and action_available

    if can_edit and editing_vin == vin:

        options = ACTION_OPTIONS.copy()

        if existing_action and existing_action not in options:
            options.append(existing_action)

        default_index = (
            options.index(existing_action)
            if existing_action in options
            else None
        )

        selected_action = st.selectbox(
            "Select proposed action",
            options,
            index=default_index,
            key=f"draft_action_{vin}",
            placeholder="Select an action"
        )

        save_col, cancel_col = st.columns(2)

        with save_col:
            save_clicked = st.button(
                "Save",
                key=f"save_{vin}",
                type="primary",
                disabled=selected_action is None
            )

        with cancel_col:
            cancel_clicked = st.button(
                "Cancel",
                key=f"cancel_{vin}"
            )

        if save_clicked:

            result = save_action(vin, selected_action)

            if result["success"]:
                st.session_state["action_message"] = (
                    result["message"]
                )
                st.session_state["editing_vin"] = None
                st.rerun()

            else:
                st.error(result["message"])

        if cancel_clicked:
            st.session_state["editing_vin"] = None
            st.rerun()

    else:

        button_label = (
            "Edit Action"
            if existing_action
            else "Propose Action"
        )

        another_vehicle_editing = (
            editing_vin is not None
            and editing_vin != vin
        )

        if st.button(
            button_label,
            key=f"edit_{vin}",
            disabled=not can_edit or another_vehicle_editing
        ):
            st.session_state.pop(
                f"draft_action_{vin}",
                None
            )
            st.session_state["editing_vin"] = vin
            st.rerun()


# --------------------------------------------------
# Vehicle Display
# --------------------------------------------------

def render_vehicle(
    vehicle: dict,
    current_action: dict | None,
    action_available: bool
) -> None:
    """Render an individual vehicle inventory record."""

    with st.container(border=True):

        info_col, price_col, age_col, action_col = st.columns(
            [3, 1.5, 1.5, 3]
        )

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

            render_action_controls(
                vehicle,
                current_action,
                action_available
            )


# --------------------------------------------------
# Main Dashboard
# --------------------------------------------------

def render_dashboard() -> None:
    """Render the dealership inventory dashboard."""

    st.title("Intelligent Inventory Dashboard")

    st.caption(
        "Monitor vehicle inventory and manage proposed actions "
        "for aging stock."
    )

    if "editing_vin" not in st.session_state:
        st.session_state["editing_vin"] = None

    action_message = st.session_state.pop(
        "action_message",
        None
    )

    if action_message:
        st.success(action_message)

    st.button(
        "Refresh Inventory",
        key="refresh_inventory"
    )

    reference_date = date.today()

    # Retrieve inventory through Business Logic.
    try:

        all_vehicles = get_inventory(
            reference_date=reference_date
        )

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

        st.warning(
            "Proposed actions could not be retrieved. "
            "Action editing is temporarily unavailable."
        )

    st.divider()
    st.subheader("Vehicle Inventory")
    st.caption(f"{len(vehicles)} vehicle(s) found")

    # Render individual vehicle records.
    for vehicle in vehicles:

        render_vehicle(
            vehicle,
            action_map.get(vehicle["vin"]),
            action_available
        )