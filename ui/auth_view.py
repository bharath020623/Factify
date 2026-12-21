import sqlite3
import bcrypt
import streamlit as st

from database.db import create_user, get_user_by_username
from ui.components import get_logo_base64


def render_auth_page():
    """Render the dark-obsidian & lavender-glass login/welcome experience."""
    _, center_col, _ = st.columns([1, 1.55, 1])
    b64 = get_logo_base64(light=True)
    logo_html = (
        f'<img src="data:image/png;base64,{b64}" alt="Factify Logo" '
        'style="width:58px; height:58px; object-fit:contain; margin-bottom:10px;" />'
        if b64
        else ""
    )

    with center_col:
        st.markdown(
            f"""
            <div class="auth-hero">
                <div>{logo_html}</div>
                <div class="auth-badge">✦ AI-Assisted Fact Verification</div>
                <h1 style="font-size:2.45rem; font-weight:700; margin:0 0 6px 0; color:#FFFFFF;">
                    Factify <span class="hero-accent">Studio</span>
                </h1>
                <p style="color:#9CA3AF; font-size:0.98rem; margin:0;">
                    Media Content Claim Analysis &amp; Live Evidence Intelligence
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown('<div class="auth-card-shell">', unsafe_allow_html=True)

        tab_signin, tab_signup = st.tabs(["Sign In", "Create Account"])

        with tab_signin:
            username = st.text_input(
                "Username",
                key="signin_username",
                placeholder="Enter your username",
            )
            password = st.text_input(
                "Password",
                type="password",
                key="signin_password",
                placeholder="Enter your password",
            )
            st.markdown("<div style='height:6px;'></div>", unsafe_allow_html=True)
            if st.button(
                "Sign In",
                key="signin_btn",
                type="primary",
                use_container_width=True,
            ):
                user = get_user_by_username(username.strip())
                stored_hash = user.get("password_hash", "") if user else ""
                if (
                    user
                    and stored_hash
                    and bcrypt.checkpw(
                        password.encode("utf-8"),
                        stored_hash.encode("utf-8"),
                    )
                ):
                    st.session_state.authenticated = True
                    st.session_state.user_id = user["user_id"]
                    st.session_state.username = user["username"]
                    st.rerun()
                else:
                    st.error("Invalid username or password.")

        with tab_signup:
            new_username = st.text_input(
                "Username",
                key="signup_username",
                placeholder="Choose a username",
            )
            new_email = st.text_input(
                "Email",
                key="signup_email",
                placeholder="you@example.com",
            )
            new_password = st.text_input(
                "Password",
                type="password",
                key="signup_password",
                placeholder="Create a password",
            )
            confirm_password = st.text_input(
                "Confirm Password",
                type="password",
                key="signup_confirm_password",
                placeholder="Repeat your password",
            )
            st.markdown("<div style='height:6px;'></div>", unsafe_allow_html=True)
            if st.button(
                "Create Account",
                key="signup_btn",
                type="primary",
                use_container_width=True,
            ):
                clean_user = new_username.strip()
                if not clean_user:
                    st.error("Username cannot be empty.")
                elif not new_password:
                    st.error("Password cannot be empty.")
                elif new_password != confirm_password:
                    st.error("Passwords do not match.")
                else:
                    hashed = bcrypt.hashpw(
                        new_password.encode("utf-8"),
                        bcrypt.gensalt(),
                    ).decode("utf-8")
                    try:
                        user_id = create_user(clean_user, new_email.strip(), hashed)
                        st.session_state.authenticated = True
                        st.session_state.user_id = user_id
                        st.session_state.username = clean_user
                        st.rerun()
                    except sqlite3.IntegrityError:
                        st.error("That username is already taken.")

        st.markdown("</div>", unsafe_allow_html=True)

        # Prominent 1-click lavender-glow Guest Demo card
        st.markdown(
            """
            <div class="auth-guest-card">
                <div class="auth-guest-title">Decisions Powered by Evidence</div>
                <div class="auth-guest-sub">
                    Jump straight into the workspace with pre-seeded sample analyses and live claim verification.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
        if st.button(
            "✦ Continue as Guest (Demo Mode)",
            key="guest_demo_btn",
            type="primary",
            use_container_width=True,
        ):
            st.session_state.authenticated = True
            st.session_state.user_id = None
            st.session_state.username = "Guest"
            st.rerun()
