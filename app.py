"""Application entry point."""
import streamlit as st

from presentation.dashboard import render_dashboard
from observability import configure_logging


# [RQ-1-5] [RQ-2-9] [RQ-2-11] [RQ-5-1]
# Single local application entry point; initializes the existing layers and observability.
def main() -> None:
    """Initialize and run the application."""

    configure_logging()
    st.set_page_config(
        page_title="Intelligent Inventory Dashboard",
        page_icon="🚗",
        layout="wide",
        initial_sidebar_state="expanded"
    )

    render_dashboard()


if __name__ == "__main__":
    main()
