
import os
import re
import sys
import time

sys.path.append(
    os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..")
    )
)

import streamlit as st

from database.auth_ui import (
    back_to_home_link,
    inject_auth_css,
    render_brand_panel,
)

from database.db import (
    admins_collection,
    create_user,
    users_collection
)


# ============================================================
# PAGE CONFIG
# ============================================================

st.set_page_config(
    page_title="AI-AutoInsight | Create Account",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="collapsed",
)


# ============================================================
# AUTHENTICATION STYLING
# ============================================================

inject_auth_css()


# ============================================================
# VALIDATION CONFIGURATION
# ============================================================

EMAIL_REGEX = (
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+"
    r"@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*"
    r"\.[A-Za-z]{2,}$"
)

NAME_REGEX = r"[^\W\d_]+(?:[ '-][^\W\d_]+)*"

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128


# ============================================================
# VALIDATION FUNCTION
# ============================================================

def validate(full_name, email, password, confirm_password):

    full_name = full_name.strip()
    email = email.strip().lower()

    if not all([full_name, email, password, confirm_password]):
        return "Please complete all required fields."

    # Full name validation
    if len(full_name) < 2:
        return "Full name must contain at least 2 characters."

    if not re.fullmatch(NAME_REGEX, full_name):
        return "Please enter a valid name without numbers or invalid symbols."

    # Email validation
    if len(email) > 254 or not re.fullmatch(EMAIL_REGEX, email):
        return "Please enter a valid email address."

    # Password length
    if len(password) < MIN_PASSWORD_LENGTH:
        return "Password must contain at least 8 characters."

    if len(password) > MAX_PASSWORD_LENGTH:
        return "Password cannot exceed 128 characters."

    # Password complexity
    if not re.search(r"[A-Z]", password):
        return "Password must contain at least one uppercase letter."

    if not re.search(r"[a-z]", password):
        return "Password must contain at least one lowercase letter."

    if not re.search(r"\d", password):
        return "Password must contain at least one number."

    if not re.search(r"[^A-Za-z0-9]", password):
        return "Password must contain at least one special character."

    # Password confirmation
    if password != confirm_password:
        return "Passwords do not match. Please try again."

    return None


# ============================================================
# PAGE LAYOUT
# ============================================================

left, right = st.columns(
    [1, 1],
    gap="large"
)


# ============================================================
# LEFT BRAND PANEL
# ============================================================

with left:

    render_brand_panel(
        headline_html=(
            "Shop smarter with<br>"
            '<span class="hero-gradient">AI on your side.</span>'
        ),

        copy_html=(
            "Create your AI-AutoInsight account to unlock "
            "intelligent price predictions, personalised "
            "recommendations and automotive market insights "
            "powered by real vehicle data."
        ),
    )


# ============================================================
# RIGHT REGISTRATION PANEL
# ============================================================

with right:

    with st.container(key="auth_card"):

        back_to_home_link()

        st.markdown(
            """
            <div class="login-title">
                Create your account
            </div>

            <div class="login-subtitle">
                Your smarter car-buying journey starts here.
            </div>
            """,
            unsafe_allow_html=True,
        )

        # ====================================================
        # REGISTRATION SUCCESS SCREEN
        # ====================================================

        
        if st.session_state.get("registration_success", False):

            st.markdown(
                "<h2 style='text-align:center;'>✓ Account Created Successfully!</h2>",
                unsafe_allow_html=True
            )

            st.markdown(
                "Welcome to AI-AutoInsight. Your account is ready. "
                "You can now sign in and explore your personalised "
                "automotive experience."
            )

            st.success(
                f"Your account has been registered with "
                f"{st.session_state.get('registered_email', '')}"
            )

            time.sleep(5)

            st.session_state["registration_success"] = False
            st.switch_page("pages/login.py")

        else:

            # =================================================
            # REGISTRATION FORM
            # =================================================

            st.markdown(
                """
                <div style="
                    font-size:12px;
                    font-weight:600;
                    letter-spacing:1px;
                    margin-bottom:12px;
                    opacity:0.7;
                ">
                    PERSONAL INFORMATION
                </div>
                """,
                unsafe_allow_html=True,
            )

            with st.form(
                "register_form",
                clear_on_submit=False
            ):

                full_name = st.text_input(
                    "Full Name",
                    placeholder="Enter your full name",
                    max_chars=100,
                    key="reg_name",
                )

                email = st.text_input(
                    "Email Address",
                    placeholder="you@example.com",
                    max_chars=254,
                    key="reg_email",
                )

                st.markdown(
                    """
                    <div style="
                        font-size:12px;
                        font-weight:600;
                        letter-spacing:1px;
                        margin:12px 0 8px;
                        opacity:0.7;
                    ">
                        ACCOUNT SECURITY
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                password = st.text_input(
                    "Password",
                    type="password",
                    placeholder="Create a strong password",
                    max_chars=128,
                    key="reg_pw",
                )

                confirm_password = st.text_input(
                    "Confirm Password",
                    type="password",
                    placeholder="Re-enter your password",
                    max_chars=128,
                    key="reg_pw2",
                )

                create_clicked = st.form_submit_button(
                    "Create Account  →",
                    type="primary",
                    use_container_width=True,
                )

            # =================================================
            # FORM SUBMISSION
            # =================================================

            if create_clicked:

                full_name = full_name.strip()
                email = email.strip().lower()

                problem = validate(
                    full_name,
                    email,
                    password,
                    confirm_password,
                )

                if problem:

                    st.error(problem)

                else:

                    username = email.split("@")[0]

                    duplicate_query = {
                        "$or": [
                            {"username": username},
                            {"email": email},
                        ]
                    }

                    try:

                        already_user = users_collection.find_one(
                            duplicate_query
                        )

                        already_admin = admins_collection.find_one(
                            duplicate_query
                        )

                        if already_user or already_admin:

                            st.error(
                                "This email or username is already registered. "
                                "Please sign in or use another email."
                            )

                        else:

                            with st.spinner(
                                "Creating your secure account..."
                            ):

                                created = create_user(
                                    full_name=full_name,
                                    username=username,
                                    email=email,
                                    password=password,
                                    role="user",
                                )

                            
                            if created:

                                st.session_state["registration_success"] = True

                                st.session_state["registered_email"] = email

                                st.rerun()

                            else:

                                st.error(
                                    "Account creation failed. "
                                    "Please try again."
                                )

                    except Exception as error:

                        st.error(
                            "Unable to create your account. "
                            "Please check your database connection "
                            "and try again."
                        )

                        print(
                            f"Registration error: {error}"
                        )

            # =================================================
            # EXISTING USER LOGIN OPTION
            # =================================================

            st.markdown(
                """
                <div class="divider">
                    <div class="divider-line"></div>
                    <span>ALREADY A MEMBER?</span>
                    <div class="divider-line"></div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            if st.button(
                "Sign In Instead",
                type="secondary",
                use_container_width=True,
                key="reg_existing_login",
            ):

                st.switch_page("pages/login.py")

            st.markdown(
                """
                <div class="security">
                    🔒 Secure authentication · AI-AutoInsight
                </div>
                """,
                unsafe_allow_html=True,
            )
