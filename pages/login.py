
import sys
import os

sys.path.append(
    os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..")
    )
)

import streamlit as st

from database.db import authenticate_user
from database.auth_ui import (
    auth_logo,
    back_to_home_link,
    inject_auth_css,
    render_brand_panel,
)

# ============================================================
# PAGE CONFIG
# ============================================================
st.set_page_config(
    page_title="AI-AutoInsight | Sign In",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ============================================================
# STYLING (shared with register.py - see database/auth_ui.py)
# ============================================================
inject_auth_css()

# ============================================================
# PAGE LAYOUT
# ============================================================
left, right = st.columns([1.1, 0.9], gap="large")

# ============================================================
# LEFT PANEL (photo + numbers from the real datasets)
# ============================================================
with left:
    render_brand_panel(
        headline_html=(
            "Buy smarter.<br>"
            'Know the <span class="hero-gradient">real value.</span>'
        ),
        copy_html=(
            "Turn complex vehicle data into simple, intelligent decisions. "
            "Predict <strong>fair prices</strong>, compare cars and "
            "understand what drives a vehicle's value."
        ),
    )

# ============================================================
# RIGHT PANEL - LOGIN CARD
# ============================================================
with right:
    with st.container(key="auth_card"):
        back_to_home_link()

        title = "Welcome back"
        subtitle = "Sign in to save cars, track your price estimates and more."

        st.markdown(
            '<div class="login-title">' + title + '</div>'
            '<div class="login-subtitle">' + subtitle + '</div>',
            unsafe_allow_html=True
        )

        # ----------------------------------------------------
        # LOGIN FORM
        # ----------------------------------------------------
        with st.form("login_form", clear_on_submit=False):
            email = st.text_input(
                "Email address",
                placeholder="you@example.com",
                key="login_email"
            )
            password = st.text_input(
                "Password",
                type="password",
                placeholder="Enter your password",
                key="login_password"
            )
            sign_in = st.form_submit_button(
                "Sign In  →",
                type="primary",
                use_container_width=True
            )

        # ----------------------------------------------------
        # AUTHENTICATION - AUTOMATIC ROLE DETECTION
        # ----------------------------------------------------
        if sign_in:
            if not email.strip() or not password:
                st.warning("Please enter both email and password.")
            else:
                try:
                    with st.spinner("Signing you in..."):
                        account = authenticate_user(
                            email.strip(),
                            password,
                            role=None
                        )

                    if account:
                        actual_role = account.get("role")

                        if actual_role not in ("admin", "user"):
                            st.error("Invalid account role.")
                            st.stop()

                        st.session_state["logged_in"] = True
                        st.session_state["user"] = {
                            "username": account.get("username", ""),
                            "full_name": (
                                account.get("full_name")
                                or account.get("name", "")
                            ),
                            "email": account.get("email", ""),
                            "role": actual_role,
                        }

                        st.session_state["username"] = account.get(
                            "username", ""
                        )
                        st.session_state["full_name"] = (
                            account.get("full_name")
                            or account.get("name", "")
                        )
                        st.session_state["email"] = account.get(
                            "email", ""
                        )
                        st.session_state["user_type"] = actual_role
                        st.session_state["role"] = actual_role

                        # ------------------------------------------------
                        # ROLE-BASED REDIRECTION
                        # ------------------------------------------------
                        if actual_role == "admin":
                            st.switch_page("pages/admin_dashboard.py")
                        else:
                            st.switch_page("pages/discover_cars.py")

                    else:
                        st.error("Invalid email or password.")

                except Exception as error:
                    st.error(
                        "Login failed. Please check your database "
                        "connection and authentication configuration."
                    )

        # ----------------------------------------------------
        # REGISTER (customers)
        # ----------------------------------------------------
        st.markdown(
            """
            <div class="divider">
                <div class="divider-line"></div>
                <span>NEW TO AI-AUTOINSIGHT?</span>
                <div class="divider-line"></div>
            </div>
            """,
            unsafe_allow_html=True
        )

        if st.button(
            "Create New Account",
            type="secondary",
            use_container_width=True
        ):
            st.switch_page("pages/register.py")

        # ----------------------------------------------------
        # SECURITY
        # ----------------------------------------------------
        st.markdown(
            """
            <div class="security">
                🔒 Secure authentication · AI-AutoInsight
            </div>
            """,
            unsafe_allow_html=True
        )
