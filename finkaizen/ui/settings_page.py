"""Settings page: appearance (light / dark theme), page zoom, sidebar width, demo banner."""
import streamlit as st

from core.security import ROLE_LABELS
from .common import DEFAULT_ZOOM, ZOOM_STEPS, page_title, user


def _set(name, widget_key):
    """on_change callback: copy the widget value into the setting used by banner()."""
    st.session_state[name] = st.session_state[widget_key]


def _reset():
    st.session_state.update(theme="Light", zoom=DEFAULT_ZOOM, sidebar_w="Compact", show_banner=True,
                            w_theme="Light", w_zoom=DEFAULT_ZOOM, w_sidebar="Compact", w_banner=True)


def page_settings():
    page_title("Settings", "Personalise how Finkaizen looks. Changes apply immediately and last for this session.")
    ss = st.session_state
    with st.container(border=True):
        st.subheader("Appearance")
        st.radio("Theme", ["Light", "Dark"], index=0 if ss.get("theme", "Light") == "Light" else 1, horizontal=True, key="w_theme",
                 on_change=_set, args=("theme", "w_theme"), help="Dark mode changes the page colours. Some tables and charts are adapted automatically.")
        st.select_slider("Page zoom (%)", options=ZOOM_STEPS, value=ss.get("zoom", DEFAULT_ZOOM), key="w_zoom", on_change=_set, args=("zoom", "w_zoom"),
                         help="100% is the normal size. The default is 90%.")
    with st.container(border=True):
        st.subheader("Layout")
        st.radio("Sidebar width", ["Compact", "Standard"], index=0 if ss.get("sidebar_w", "Compact") == "Compact" else 1, horizontal=True, key="w_sidebar",
                 on_change=_set, args=("sidebar_w", "w_sidebar"))
        st.toggle("Show the demo-environment banner", value=ss.get("show_banner", True), key="w_banner", on_change=_set, args=("show_banner", "w_banner"))
    with st.container(border=True):
        st.subheader("Account")
        u = user()
        st.markdown(f"**Name:** {u['full_name']}  \n**E-mail:** {u['email']}  \n**Role:** {ROLE_LABELS[u['role']]}")
    st.button("Reset all settings", on_click=_reset)
