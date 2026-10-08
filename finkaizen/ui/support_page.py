"""Support page: compose an e-mail to the Finkaizen help desk (opens the user's mail app or Gmail with the message filled in)."""
from urllib.parse import quote

import streamlit as st

from core.config import SUPPORT_EMAIL
from core.services import queries as q
from .common import db_session, page_title, user

TOPICS = ["General enquiry", "Application status", "Documents and verification", "Loan offer and EMI", "NACH mandate", "Technical problem", "Other"]


def page_support():
    page_title("Support", f"Write to the Finkaizen help desk at {SUPPORT_EMAIL}.")
    u, ref = user(), ""
    if u["role"] == "CUSTOMER":
        try:
            with db_session() as db:
                ref = q.customer_app(db, u["id"]).application_id
        except Exception:
            ref = ""
    with st.container(border=True):
        st.markdown(f"**To:** {SUPPORT_EMAIL}")
        topic = st.selectbox("Topic", TOPICS, key="sup_topic")
        subject = st.text_input("Subject", value=f"{topic}" + (f" - {ref}" if ref else ""), key=f"sup_subject_{topic}")
        message = st.text_area("Message", height=220, key="sup_message", placeholder="Describe your question or problem. Include any error message you saw.")
        signature = f"\n\nName: {u['full_name']}\nRegistered e-mail: {u['email']}" + (f"\nApplication ID: {ref}" if ref else "")
        body = (message.strip() or "Hello Finkaizen support team,") + signature
        mailto = f"mailto:{SUPPORT_EMAIL}?subject={quote(subject)}&body={quote(body)}"
        gmail = f"https://mail.google.com/mail/?view=cm&fs=1&to={quote(SUPPORT_EMAIL)}&su={quote(subject)}&body={quote(body)}"
        c1, c2, _ = st.columns([1.3, 1.3, 2])
        c1.link_button("Open in e-mail app", mailto, type="primary", width="stretch")
        c2.link_button("Compose in Gmail", gmail, width="stretch")
        st.caption("This opens a ready-to-send message in your own mail program or Gmail. Finkaizen does not send the e-mail itself.")
    with st.expander("Copy the message text"):
        st.code(f"To: {SUPPORT_EMAIL}\nSubject: {subject}\n\n{body}", language=None)
