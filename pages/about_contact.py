import streamlit as st

from database.nebula import (
    inject_theme,
    top_nav,
    site_footer,
)

# =========================================================
# ABOUT & CONTACT — AI-AUTOINSIGHT
# =========================================================

st.set_page_config(
    page_title="About & Contact | AI-AutoInsight",
    page_icon="🚘",
    layout="wide",
)

inject_theme()
top_nav(active="About & Contact")

st.markdown(
    """
    <style>
    .ac-hero {
        background: linear-gradient(120deg, #064E43, #0B6B59);
        border-radius: 20px;
        padding: 42px 45px;
        color: white;
        margin: 10px 0 30px;
    }

    .ac-eyebrow {
        color: #D9BC82;
        font-size: 11px;
        font-weight: 800;
        letter-spacing: 2px;
        margin-bottom: 12px;
    }

    .ac-hero h1 {
        color: white !important;
        font-size: 36px;
        font-weight: 800;
        margin: 0 0 12px;
    }

    .ac-hero p {
        color: #E0EEE6;
        font-size: 15px;
        line-height: 1.8;
        max-width: 760px;
    }

    .ac-card {
        background: var(--nd-surface);
        border: 1px solid var(--nd-border);
        border-radius: 15px;
        padding: 23px;
        height: 100%;
        box-shadow: 0 5px 18px rgba(20, 55, 42, .035);
    }

    .ac-card h3 {
        color: var(--nd-primary);
        font-size: 17px;
        font-weight: 800;
        margin: 8px 0;
    }

    .ac-card p {
        color: #4F625A;
        font-size: 14px;
        line-height: 1.75;
    }

    .ac-icon {
        font-size: 25px;
        margin-bottom: 8px;
    }

    .ac-section-heading {
        color: var(--nd-text);
        font-size: 24px;
        font-weight: 800;
        margin: 30px 0 7px;
    }

    .ac-section-subtitle {
        color: var(--nd-muted);
        font-size: 14px;
        margin-bottom: 20px;
    }

    .ac-highlight {
        background: #EEF3EC;
        border-left: 4px solid #D9BC82;
        border-radius: 9px;
        padding: 18px 20px;
        color: #29443D;
        line-height: 1.8;
        margin-top: 22px;
    }


/* =========================================================
   CONTACT FORM - WHITE INPUT FIELDS
========================================================= */

/* Text input and message field */
div[data-testid="stTextInput"] input,
div[data-testid="stTextArea"] textarea {
    background-color: #FFFFFF !important;
    color: #18332E !important;
    -webkit-text-fill-color: #18332E !important;
    border: 1px solid #C8D9CF !important;
    border-radius: 10px !important;
}

/* Message field */
div[data-testid="stTextArea"] textarea {
    min-height: 140px !important;
    caret-color: #064E43 !important;
}

/* Placeholder text */
div[data-testid="stTextInput"] input::placeholder,
div[data-testid="stTextArea"] textarea::placeholder {
    color: #82938A !important;
    -webkit-text-fill-color: #82938A !important;
    opacity: 1 !important;
}

/* Input focus */
div[data-testid="stTextInput"] input:focus,
div[data-testid="stTextArea"] textarea:focus {
    border: 1px solid #064E43 !important;
    box-shadow: 0 0 0 2px rgba(6, 78, 67, 0.12) !important;
}

    /* Contact form labels */
    div[data-testid="stTextInput"] label,
    div[data-testid="stTextArea"] label {
        color: #18332E !important;
        font-weight: 600 !important;
    }

    /* Contact form heading */
    div[data-testid="stForm"] h4 {
        color: #064E43 !important;
    }

    /* Contact tab content */
    .stTabs [data-baseweb="tab-panel"] {
        color: #18332E !important;
    }


    /* ---------- page colours, equal-height card grids ---------- */
    .stApp { background: #E9EFEB; }

    .ac-hero {
        border-bottom: 4px solid #D9BC82;
        box-shadow: 0 14px 34px rgba(6, 78, 67, .18);
    }
    .ac-grid { display: grid; gap: 16px; margin-bottom: 8px; }
    .ac-grid.two { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .ac-grid.three { grid-template-columns: repeat(3, minmax(0, 1fr)); }
    @media (max-width: 900px) {
        .ac-grid.three { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
    @media (max-width: 600px) {
        .ac-grid.two, .ac-grid.three { grid-template-columns: 1fr; }
        .ac-hero { padding: 28px 22px; }
    }
    .ac-card {
        border-top: 4px solid #064E43;
        transition: transform .2s ease, box-shadow .2s ease;
    }
    .ac-grid .ac-card:hover {
        transform: translateY(-3px);
        box-shadow: 0 12px 28px rgba(6, 78, 67, .12);
    }
    .ac-grid .ac-card:nth-child(even) { border-top-color: #D9BC82; }
    .ac-icon {
        width: 48px; height: 48px; border-radius: 14px;
        display: flex; align-items: center; justify-content: center;
        background: #064E43; color: #D9BC82; font-size: 22px;
    }
    .ac-number {
        display: inline-block; background: #F3E8CF; color: #6B5314;
        border-radius: 8px; padding: 4px 10px;
        font-size: 13px; font-weight: 800;
    }
    .ac-highlight { background: #FFFFFF; }

    /* ---------- tabs (works with old and new Streamlit tab markup) ---------- */
    .stTabs [role="tablist"] { gap: 12px; border-bottom: 1px solid #D3DED7; }
    .stTabs [role="tab"] {
        padding: 12px 22px; background: #FFFFFF !important;
        border-radius: 10px 10px 0 0;
    }
    .stTabs [role="tab"] p { color: #064E43 !important; font-weight: 700 !important; }
    .stTabs [role="tab"][aria-selected="true"] {
        background: #064E43 !important; border-bottom: 3px solid #D9BC82 !important;
    }
    .stTabs [role="tab"][aria-selected="true"] p { color: #FFFFFF !important; }

    /* ---------- contact form card ---------- */
    div[data-testid="stForm"] {
        background: #FFFFFF; border: 1px solid #D3DED7;
        border-top: 4px solid #D9BC82; border-radius: 15px; padding: 22px 24px;
        box-shadow: 0 5px 18px rgba(20, 55, 42, .05);
    }
    div[data-testid="stForm"] [data-testid="stWidgetLabel"] p { color: #18332E !important; }
    div[data-testid="stFormSubmitButton"] button {
        background: #064E43 !important; border: 1px solid #064E43 !important;
        border-radius: 10px !important; min-height: 44px;
    }
    div[data-testid="stFormSubmitButton"] button p {
        color: #FFFFFF !important; font-weight: 700 !important;
    }
    div[data-testid="stFormSubmitButton"] button:hover {
        background: #087A65 !important; border-color: #087A65 !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

def card_grid(items, columns, badge_class="ac-icon"):
    """Render (badge, title, text) cards as one equal-height grid."""
    cards = "".join(
        f'<div class="ac-card"><div class="{badge_class}">{badge}</div>'
        f"<h3>{title}</h3><p>{text}</p></div>"
        for badge, title, text in items
    )
    st.markdown(
        f'<div class="ac-grid {columns}">{cards}</div>',
        unsafe_allow_html=True,
    )


# =========================================================
# PAGE HERO
# =========================================================

st.markdown(
    """
    <div class="ac-hero">
        <div class="ac-eyebrow">GET TO KNOW US</div>
        <h1>About AI-AutoInsight</h1>
        <p>
            Smarter car buying starts with better information.
            Discover our platform, understand what we offer,
            and get to know the ideas behind AI-AutoInsight.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

# =========================================================
# INTERNAL PAGE NAVIGATION
# =========================================================

about_tab, contact_tab = st.tabs(
    ["ⓘ  About Us", "✉  Contact Us"]
)

# =========================================================
# ABOUT US
# =========================================================

with about_tab:

    st.markdown(
        """
        <div class="ac-section-heading">Who We Are</div>
        <div class="ac-section-subtitle">
            Making used-car decisions simpler, smarter and more informed.
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class="ac-card">
            <h3>Welcome to AI-AutoInsight</h3>
            <p>
                AI-AutoInsight is an AI-powered automotive platform
                designed to help users explore used cars, understand
                estimated vehicle values and make informed decisions.
                We bring car discovery, price intelligence and useful
                vehicle insights together in one convenient platform.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="ac-section-heading">Our Mission & Vision</div>',
        unsafe_allow_html=True,
    )

    mission_vision = [
        (
            "🎯",
            "Our Mission",
            "To make used-car buying more transparent and "
            "accessible through intelligent tools, useful "
            "information and data-driven insights."
        ),
        (
            "✧",
            "Our Vision",
            "To create a smarter automotive experience where "
            "people can explore vehicles and make confident "
            "decisions with the help of technology."
        ),
    ]

    card_grid(mission_vision, "two")

    st.markdown(
        '<div class="ac-section-heading">What We Offer</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class="ac-section-subtitle">
            Explore the tools available across AI-AutoInsight.
        </div>
        """,
        unsafe_allow_html=True,
    )

    features = [
        (
            "₹",
            "AI Price Prediction",
            "Explore estimated used-car values using machine learning."
        ),
        (
            "⇄",
            "Car Comparison",
            "Compare vehicle specifications and important details."
        ),
        (
            "✦",
            "AutoInsights",
            "Explore useful patterns and insights from vehicle data."
        ),
        (
            "⚡",
            "EV Explorer",
            "Discover electric vehicles and explore their specifications."
        ),
        (
            "⚙",
            "Car Care & Resale",
            "Explore maintenance risk and resale-related insights."
        ),
        (
            "☆",
            "AI Car Advisor",
            "Explore recommendations to help with your car search."
        ),
    ]

    card_grid(features, "three")

    st.markdown(
        """
        <div class="ac-highlight">
            <strong>Our approach:</strong>
            We combine automotive information, machine learning
            and user-friendly tools to support smarter car decisions.
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="ac-section-heading">Why Choose AI-AutoInsight?</div>',
        unsafe_allow_html=True,
    )

    reasons = [
        (
            "01",
            "Intelligent Insights",
            "Explore vehicle information supported by data-driven tools."
        ),
        (
            "02",
            "One Convenient Platform",
            "Access car discovery, comparison and useful insights together."
        ),
        (
            "03",
            "Informed Decisions",
            "Understand vehicle details before making your next decision."
        ),
    ]

    card_grid(reasons, "three", badge_class="ac-number")

# =========================================================
# CONTACT US
# =========================================================

with contact_tab:

    st.markdown(
        """
        <div class="ac-section-heading">Get in Touch</div>
        <div class="ac-section-subtitle">
            Have a question, suggestion or feedback?
            We'd be happy to hear from you.
        </div>
        """,
        unsafe_allow_html=True,
    )

    left_col, right_col = st.columns([1.05, 1.5], gap="large")

    with left_col:

        st.markdown(
            """
            <div class="ac-card">
                <div class="ac-icon">✉</div>
                <h3>We'd Love to Hear From You</h3>
                <p>
                    Use the contact form to share your questions,
                    suggestions or feedback about AI-AutoInsight.
                </p>
                <hr>
                <h3>AI-AutoInsight</h3>
                <p>
                    Smarter Car Buying With AI
                </p>
                <p>
                    Ahmedabad, Gujarat, India
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with right_col:

        with st.form("about_contact_form", clear_on_submit=False):

            st.markdown("#### Send Us a Message")

            name = st.text_input(
                "Full Name *",
                placeholder="Enter your name",
            )

            email = st.text_input(
                "Email Address *",
                placeholder="Enter your email",
            )

            subject = st.text_input(
                "Subject *",
                placeholder="What is your message about?",
            )

            message = st.text_area(
                "Message *",
                placeholder="Write your message here...",
                height=140,
            )

            submitted = st.form_submit_button(
                "Submit",
                use_container_width=True,
            )

        if submitted:

            if not all([
                name.strip(),
                email.strip(),
                subject.strip(),
                message.strip(),
            ]):
                st.warning("Please fill in all required fields.")

            elif (
                "@" not in email
                or "." not in email.split("@")[-1]
            ):
                st.warning("Please enter a valid email address.")

            else:
                st.info(
                    "Your form details passed the basic validation. "
                    "This is a demonstration form; messages are not "
                    "sent or stored."
                )

# =========================================================
# FOOTER
# =========================================================

site_footer()