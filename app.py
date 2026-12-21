import os
import html as html_lib
import streamlit as st
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOGO_ICON_PATH = os.path.join(BASE_DIR, "assets", "logo_light.png")

# Page config — MUST be the first Streamlit command
st.set_page_config(
    page_title="Factify — AI Fact Verification",
    page_icon=LOGO_ICON_PATH if os.path.exists(LOGO_ICON_PATH) else "🔍",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Load custom dark obsidian & lavender-glass CSS
css_path = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "assets", "styles.css"
)
if os.path.exists(css_path):
    with open(css_path, encoding="utf-8") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

# Initialize SQLite schema & seed initial sample data
from database.db import init_db, seed_sample_data

init_db()
seed_sample_data()

# Session state defaults
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
    st.session_state.user_id = None
    st.session_state.username = None

from ui.auth_view import render_auth_page
from ui.pages import (
    render_analyze_page,
    render_history_page,
    render_explorer_page,
)
from ui.components import render_branding, render_disclaimer

if not st.session_state.authenticated:
    render_auth_page()
else:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    api_ok = len(api_key) > 5
    username_display = html_lib.escape(st.session_state.username or "Guest")
    avatar_char = username_display[0].upper() if username_display else "G"

    with st.sidebar:
        st.markdown(render_branding(), unsafe_allow_html=True)
        st.markdown("---")

        from streamlit_option_menu import option_menu

        selected = option_menu(
            menu_title=None,
            options=["Analyze Media", "Analysis History", "Database Explorer"],
            icons=["search", "clock-history", "database"],
            default_index=0,
            styles={
                "container": {
                    "padding": "0 !important",
                    "background-color": "transparent",
                },
                "icon": {"color": "#C084FC", "font-size": "15px"},
                "nav-link": {
                    "font-size": "14px",
                    "text-align": "left",
                    "margin": "4px 0",
                    "padding": "10px 14px",
                    "border-radius": "14px",
                    "color": "#9CA3AF",
                    "background-color": "transparent",
                    "--hover-color": "rgba(167, 139, 250, 0.08)",
                },
                "nav-link-selected": {
                    "background": "linear-gradient(90deg, rgba(192, 132, 252, 0.34) 0%, rgba(139, 92, 246, 0.08) 100%)",
                    "color": "#FFFFFF",
                    "font-weight": "600",
                    "border-radius": "14px",
                    "border": "1px solid rgba(192, 132, 252, 0.28)",
                },
            },
        )

        # Compact user/guest profile pill pinned at bottom
        st.markdown('<div class="sidebar-bottom-wrap">', unsafe_allow_html=True)
        st.markdown(
            f'<div class="user-pill">'
            f'<span class="user-avatar-dot">{avatar_char}</span>'
            f'<span><strong>{username_display}</strong></span>'
            f'</div>',
            unsafe_allow_html=True,
        )
        st.markdown(render_disclaimer(), unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)

    # Top Header Row: Title on left + Status Pills & Sign Out on right
    hdr_left, hdr_right, hdr_signout = st.columns([2.2, 1.5, 0.55])
    with hdr_left:
        st.markdown(
            """
            <div class="top-header-left">
                <div class="top-header-title">
                    Factify <span class="hero-accent">Claim Studio</span>
                </div>
                <div class="top-header-sub">
                    Verify claims against live web &amp; Wikipedia evidence with transparent AI reasoning
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with hdr_right:
        api_pill_cls = "status-pill-ok" if api_ok else "status-pill-err"
        api_dot_cls = "api-dot-ok" if api_ok else "api-dot-err"
        api_label = "Gemini API: Active" if api_ok else "Gemini API: Missing"
        st.markdown(
            f'<div class="top-pills-row">'
            f'<span class="status-pill {api_pill_cls}"><span class="api-dot {api_dot_cls}"></span>{api_label}</span>'
            f'<span class="status-pill status-pill-db"><span class="api-dot api-dot-ok"></span>SQLite: Connected</span>'
            f'</div>',
            unsafe_allow_html=True,
        )
    with hdr_signout:
        if st.button("Sign Out", key="top_signout_btn", use_container_width=True):
            for key in list(st.session_state.keys()):
                del st.session_state[key]
            st.rerun()

    if selected == "Analyze Media":
        render_analyze_page()
    elif selected == "Analysis History":
        render_history_page()
    elif selected == "Database Explorer":
        render_explorer_page()
