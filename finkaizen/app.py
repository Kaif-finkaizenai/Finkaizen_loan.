"""FINKAIZEN – Digital Loan Management System (Streamlit prototype).
Run:  streamlit run app.py
"""
import streamlit as st
from datetime import date

st.set_page_config(page_title="Finkaizen – Digital Lending", layout="wide")

from core import models  # noqa: E402,F401
from core.database import Base, SessionLocal, engine  # noqa: E402
from core.errors import HTTPException  # noqa: E402
from core.security import ROLE_LABELS  # noqa: E402
from core.seed import run_seed  # noqa: E402
from core.catalog import ensure_catalog  # noqa: E402
from core.services import journey as j, queries as q  # noqa: E402
from ui import customer_pages as cp, staff_pages as sp  # noqa: E402
from ui.common import DEFAULT_ZOOM, banner, bar_html, db_session, flash_show  # noqa: E402
from ui.support_page import page_support  # noqa: E402
from ui.settings_page import page_settings  # noqa: E402
import streamlit.components.v1 as components  # noqa: E402
from core.config import SUPPORT_EMAIL  # noqa: E402


@st.cache_resource(show_spinner="Preparing demo database…")
def init_db():
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        run_seed(db)
        ensure_catalog(db)      # all market loan products switched on (+ Gold, LAP, Two-Wheeler)
    return True


init_db()


def set_user(u):
    st.session_state["user"] = {"id": u.id, "email": u.email, "role": u.role, "full_name": u.full_name}


def logout():
    for k in list(st.session_state.keys()):
        del st.session_state[k]
    st.rerun()


@st.dialog("Welcome to Finkaizen")
def welcome_dialog(info):
    st.write("Your account has been successfully created and your digital loan journey has started.")
    st.markdown(f"**Customer ID**  \n`{info['customer_id']}`")
    st.markdown(f"**Application ID**  \n`{info['application_id']}`")
    if st.button("Continue to verification", type="primary", width="stretch"):
        with db_session() as db:
            from sqlalchemy import select
            set_user(db.scalar(select(models.User).where(models.User.email == info["email"])))
        st.session_state.pop("welcome")
        st.session_state["_page"] = "verify"          # land straight on Verify & Consent
        st.rerun()


HERO = """
<div class="fkz-login-hero">
  <div class="logo">FINKAIZEN</div>
  <h1>Your loan journey,<br>one smart dashboard.</h1>
  <p>Sign up, get verified and see your decision in minutes - credit bureau, bank statements, eligibility and EMI tracking in one place.</p>
  <div class="fkz-stage">
    <div class="fkz-cc back"><div class="top"><span>FINKAIZEN</span><span class="wave">)))</span></div><div style="margin-top:78px;font-size:12px;color:#1B2B52;font-weight:500">Virtual card &middot; Personal Loan</div></div>
    <div class="fkz-cc main">
      <div class="top"><span>FINKAIZEN</span><span class="wave">)))</span></div>
      <div class="chip"></div>
      <div class="num">4532 &nbsp;8801 &nbsp;2764 &nbsp;0958</div>
      <div class="row"><div>CARD HOLDER<b>AARAV MEHTA</b></div><div>VALID THRU<b>09/29</b></div><div class="visa">VISA</div></div>
    </div>
  </div>
  <div class="feat">Instant eligibility check</div>
  <div class="feat">Consent-based data sharing</div>
  <div class="fkz-mini"><div><b>&#8377;22L</b>disbursed (demo)</div><div><b>82</b>avg banking score</div><div><b>3 min</b>to decision</div></div>
  <div class="glow g1"></div><div class="glow g2"></div>
</div>"""


# ---------------------------------------------------------------- validation helpers
import re
import secrets
import string

INCOME_BANDS = ["Below ₹3L", "₹3L–₹6L", "₹6L–₹12L", "₹12L–₹25L", "Above ₹25L"]
_BAND_LIMITS = {"Below ₹3L": (0, 300000), "₹3L–₹6L": (300000, 600000), "₹6L–₹12L": (600000, 1200000), "₹12L–₹25L": (1200000, 2500000), "Above ₹25L": (2500000, 10 ** 9)}
COMMON_PW = {"password", "password1", "12345678", "123456789", "qwerty123", "iloveyou", "admin123", "welcome1", "demo1234", "abcd1234", "letmein123"}
PAN_RE = re.compile(r"^[A-Z]{3}[ABCFGHLJPT][A-Z][0-9]{4}[A-Z]$")      # 5 letters (4th = holder type), 4 digits, 1 letter
MOBILE_RE = re.compile(r"^[6-9][0-9]{9}$")                              # Indian mobile: 10 digits, starts with 6-9
EMAIL_RE = re.compile(r"^[A-Za-z0-9]+(?:[._%+-][A-Za-z0-9]+)*@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,24}$")   # name123@gmail.com, 123name@mail.co.in, first.last+tag@x.com


def check_email(v):
    v = (v or "").strip()
    if not EMAIL_RE.match(v): return "Enter a valid e-mail such as name123@gmail.com (letters, digits and . _ - + are allowed)"
    return None


def check_mobile(v):
    if not v.isdigit() or len(v) != 10: return "Mobile number must be exactly 10 digits"
    if not MOBILE_RE.match(v): return "Mobile number must start with 6, 7, 8 or 9"
    if len(set(v)) == 1: return "Enter a real mobile number (all digits are the same)"
    return None


def check_pan(v):
    if len(v) != 10: return "PAN must be exactly 10 characters (e.g. ABCPA1111A)"
    if not PAN_RE.match(v): return "PAN format: 5 letters, 4 digits, 1 letter (4th letter is one of A B C F G H L J P T)"
    return None


def pw_rules(pw, ctx=()):
    low = pw.lower()
    return [("At least 8 characters (12+ recommended)", len(pw) >= 8), ("One uppercase letter", any(c.isupper() for c in pw)), ("One lowercase letter", any(c.islower() for c in pw)),
            ("One number", any(c.isdigit() for c in pw)), ("One special character (!@#$%…)", any(c in string.punctuation for c in pw)), ("No spaces", " " not in pw and bool(pw)),
            ("Not a common password and doesn't contain your name / mobile / PAN", bool(pw) and low not in COMMON_PW and not any(c and len(c) >= 4 and c.lower() in low for c in ctx))]


def pw_strength(pw, ctx=()):
    rules = pw_rules(pw, ctx); got = sum(ok for _, ok in rules)
    score = got / len(rules) * 0.8 + (0.2 if len(pw) >= 12 else 0.1 if len(pw) >= 10 else 0)
    label = "Strong" if got == len(rules) and len(pw) >= 12 else "Good" if got == len(rules) else "Fair" if got >= 5 else "Weak"
    return rules, min(score, 1.0), label


def suggest_password(n=14):
    pools = [string.ascii_uppercase, string.ascii_lowercase, string.digits, "!@#$%&*?"]
    chars = [secrets.choice(p) for p in pools] + [secrets.choice("".join(pools)) for _ in range(n - 4)]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def _fill_suggestion():
    pw = suggest_password(); st.session_state["reg_pw"] = pw; st.session_state["reg_pw2"] = pw; st.session_state["reg_show_pw"] = True


def validate_registration(f):
    errs = {}
    name = f["name"].strip()
    if not re.fullmatch(r"[A-Za-z][A-Za-z .'-]{2,59}", name): errs["name"] = "Enter your full name (letters only, at least 3 characters)"
    if (e := check_email(f["email"])): errs["email"] = e
    if (e := check_mobile(f["mobile"])): errs["mobile"] = e
    if (e := check_pan(f["pan"])): errs["pan"] = e
    age = (date.today() - f["dob"]).days / 365.25
    if age < 18: errs["dob"] = "You must be at least 18 years old"
    elif age > 80: errs["dob"] = "Maximum age for a loan is 80 years"
    lo, hi = _BAND_LIMITS[f["income_range"]]
    if f["income"] <= 0: errs["income"] = "Enter your annual income"
    elif not (lo <= f["income"] < hi): errs["income"] = f"Annual income ₹{f['income']:,.0f} is outside the range you selected ({f['income_range']})"
    if len(f["profession"].strip()) < 2: errs["profession"] = "Enter your profession"
    ctx = (name.split()[0] if name else "", f["mobile"], f["pan"], f["email"].split("@")[0])
    rules, _, label = pw_strength(f["pw"], ctx)
    if not all(ok for _, ok in rules): errs["pw"] = "Password does not meet all the rules listed below"
    elif f["pw"] != f["pw2"]: errs["pw2"] = "Passwords do not match"
    return errs


# ---------------------------------------------------------------- OTP step (shared by login + sign-up)
def otp_step(kind, title, on_success):
    from core.config import DEMO_OTP
    from ui.common import otp_boxes
    data = st.session_state[f"pending_{kind}"]; m_ = data["mobile"]; key = f"otp_{kind}_val"
    st.markdown(f"<h3 style='margin:0'>{title}</h3><div class='fkz-sub' style='margin-bottom:6px'>We sent a 6-digit code to ••••••{m_[-4:]}</div>", unsafe_allow_html=True)
    st.markdown(f'<div class="fkz-sms"><div><div class="t">SMS · FINKAIZEN · just now</div><div class="m">{DEMO_OTP} is your Finkaizen verification code. Valid for 5 minutes. Do not share it.</div></div></div>', unsafe_allow_html=True)
    st.markdown(otp_boxes(DEMO_OTP), unsafe_allow_html=True)
    st.caption("Demo mode: the OTP is auto-detected and auto-filled – no real SMS is sent.")
    if key not in st.session_state: st.session_state[key] = DEMO_OTP
    otp = st.text_input("OTP (auto-filled)", max_chars=6, key=key)
    c1, c2, c3 = st.columns([2, 1, 1])
    if c1.button("Verify OTP", type="primary", key=f"{kind}_verify", width="stretch"):
        if otp != DEMO_OTP: st.error("Incorrect OTP – try again or press Resend")
        else: on_success(data)
    if c2.button("Resend", key=f"{kind}_resend", width="stretch"):
        st.session_state[key] = DEMO_OTP; st.toast("New OTP sent (demo)"); st.rerun()
    if c3.button("Back", key=f"{kind}_back", width="stretch"):
        st.session_state.update(data.get("form", {})); st.session_state.pop(f"pending_{kind}", None); st.session_state.pop(key, None); st.rerun()


def _login_success(data):
    with db_session() as db: set_user(db.get(models.User, data["user_id"]))
    st.session_state.pop("pending_login", None); st.session_state.pop("otp_login_val", None); st.rerun()


def _register_success(data):
    from core.config import DEMO_OTP
    try:
        with db_session() as db:
            _, cust, app = j.register(db, data["payload"])
            j.send_otp(db, app, "MOBILE"); j.verify_otp(db, app, "MOBILE", DEMO_OTP)        # mobile is verified by the OTP step just completed
            st.session_state["welcome"] = {"customer_id": cust.customer_id, "application_id": app.application_id, "email": cust.email}
        for k in ("pending_reg", "otp_reg_val", "reg_pw", "reg_pw2"): st.session_state.pop(k, None)
        st.rerun()
    except HTTPException as e:
        st.session_state.pop("pending_reg", None); st.error(e.detail)


# ---------------------------------------------------------------- tabs
def tab_login_form():
    from sqlalchemy import select
    with st.form("login"):
        email = st.text_input("Email ID", placeholder="aarav@demo.in"); pw = st.text_input("Password", type="password", placeholder="demo1234")
        st.caption("After you log in, a one-time code is sent to your registered mobile number (auto-filled in demo mode).")
        if st.form_submit_button("Login", type="primary", width="stretch"):
            if (e := check_email(email)):
                st.error(e); return
            try:
                with db_session() as db:
                    u = q.authenticate(db, email, pw)
                    cust = db.scalar(select(models.Customer).where(models.Customer.user_id == u.id)) if u.role == "CUSTOMER" else None
                    if cust: st.session_state["pending_login"] = {"user_id": u.id, "mobile": cust.mobile}
                    else: set_user(u)
                st.rerun()
            except HTTPException as e:
                st.error(e.detail)


def tab_register_form():
    from sqlalchemy import select
    st.caption("Fill in every field. Tip: PAN ABCPA1111A / ABCPB2222B / ABCPC3333C give strong / medium / weak demo profiles.")
    c = st.columns(2)
    name = c[0].text_input("Full name", key="reg_name", placeholder="As per PAN card")
    email = c[1].text_input("Email ID", key="reg_email", placeholder="name@gmail.com")
    mobile = c[0].text_input("Mobile number (10 digits)", key="reg_mobile", max_chars=10, placeholder="9XXXXXXXXX")
    pan = c[1].text_input("PAN number (10 characters)", key="reg_pan", max_chars=10, placeholder="ABCPA1111A").upper().strip()
    dob = c[0].date_input("Date of birth (DD/MM/YYYY)", value=date(1992, 1, 1), min_value=date(1940, 1, 1), max_value=date.today(), format="DD/MM/YYYY", key="reg_dob")
    emp = c[1].selectbox("Employment type", ["Salaried", "Self-Employed", "Business Owner"], key="reg_emp")
    income = c[0].number_input("Annual income (₹)", min_value=0, step=10000, value=600000, key="reg_income")
    band = c[1].selectbox("Income range (choose yours)", INCOME_BANDS, index=INCOME_BANDS.index(j.income_range(600000)) if j.income_range(600000) in INCOME_BANDS else 1, key="reg_band")
    prof = c[0].text_input("Profession", key="reg_prof", placeholder="e.g. Software Engineer")
    # live hints
    hints = [h for h in (check_email(email) if email else None, check_mobile(mobile) if mobile else None, check_pan(pan) if pan else None) if h]
    for h in hints: st.markdown(f"<div style='color:#B0262B;font-size:12.5px'>• {h}</div>", unsafe_allow_html=True)
    st.markdown("**Create a strong password**")
    pc = st.columns([3, 3, 3])
    show = st.session_state.get("reg_show_pw", False)
    pw = pc[0].text_input("Password", type="default" if show else "password", key="reg_pw", placeholder="min 8 characters")
    pw2 = pc[1].text_input("Confirm password", type="default" if show else "password", key="reg_pw2")
    pc[2].markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
    pc[2].button("Suggest password", on_click=_fill_suggestion, width="stretch")
    ctx = ((name.split() or [""])[0], mobile, pan, email.split("@")[0])
    rules, score, label = pw_strength(pw, ctx)
    if pw:
        st.markdown(bar_html(score, "Password strength", 3, label), unsafe_allow_html=True)
        st.markdown("".join(f"<div style='font-size:12.5px;color:{'#14744F' if ok else '#8A90A0'}'>{'Met' if ok else 'Required'} - {t}</div>" for t, ok in rules), unsafe_allow_html=True)
    else:
        st.caption("Use 12+ characters with upper & lower case, a number and a symbol – or click “Suggest strong password”.")
    if st.button("Continue – verify mobile with OTP", type="primary", width="stretch", key="reg_submit"):
        f = dict(name=name, email=email, mobile=mobile, pan=pan, dob=dob, income=float(income), income_range=band, profession=prof, pw=pw, pw2=pw2)
        errs = validate_registration(f)
        if not errs:
            with db_session() as db:
                if db.scalar(select(models.User.id).where(models.User.email == email.strip().lower())): errs["email"] = "An account with this e-mail already exists – please log in"
                elif db.scalar(select(models.Customer.id).where(models.Customer.mobile == mobile)): errs["mobile"] = "This mobile number is already registered"
                elif db.scalar(select(models.Customer.id).where(models.Customer.pan == pan)): errs["pan"] = "This PAN is already registered"
        if errs:
            for v in errs.values(): st.error(v)
        else:
            st.session_state["pending_reg"] = {"mobile": mobile, "form": {k: st.session_state[k] for k in ("reg_name", "reg_email", "reg_mobile", "reg_pan", "reg_dob", "reg_emp", "reg_income", "reg_band", "reg_prof", "reg_pw", "reg_pw2")}, "payload": dict(full_name=name.strip(), email=email.strip(), mobile=mobile, pan=pan, dob=dob, annual_income=float(income), income_range=band,
                                                                                   employment_type=emp, profession=prof.strip(), password=pw)}
            st.rerun()


def tab_demo_logins():
    st.caption("One click signs you in (skips the OTP step). All demo passwords are `demo1234`.")
    with db_session() as db: users = q.demo_users(db)
    for title, group in (("Customers (pre-seeded scenarios)", [u for u in users if u["role"] == "CUSTOMER"]), ("Internal teams", [u for u in users if u["role"] != "CUSTOMER"])):
        st.markdown(f"**{title}**")
        cols = st.columns(3)
        for i, u in enumerate(group):
            label = f"{u['name']}\n{u['note']}" if u["role"] == "CUSTOMER" else f"{u['label']}\n{u['name']}"
            if cols[i % 3].button(label, key=f"demo_{u['email']}", width="stretch"):
                with db_session() as db: set_user(q.authenticate(db, u["email"], "demo1234"))
                st.rerun()


def login_page():
    banner(); flash_show()
    if "welcome" in st.session_state:
        welcome_dialog(st.session_state["welcome"])
    left, right = st.columns([5, 6], gap="large")
    left.markdown(HERO, unsafe_allow_html=True)
    with right:
        if "pending_login" in st.session_state:
            otp_step("login", "Verify it's you", _login_success)
        elif "pending_reg" in st.session_state:
            otp_step("reg", "Verify your mobile number", _register_success)
        else:
            st.markdown("<h2 style='margin-bottom:0'>Welcome back</h2><div class='fkz-sub' style='margin-bottom:14px'>Sign in or create an account to start your loan journey.</div>", unsafe_allow_html=True)
            t1, t2, t3 = st.tabs(["Login", "Create account", "Demo logins"])
            with t1: tab_login_form()
            with t2: tab_register_form()
            with t3: tab_demo_logins()


def _set_page(key):
    st.session_state["_page"] = key


def main_app():
    u = st.session_state["user"]
    if u["role"] == "CUSTOMER":
        menu = [("journey", "My Journey", cp.page_journey), ("verify", "Verify & Consent", cp.page_verify), ("credit", "Credit Bureau", cp.page_credit),
                ("bank", "Bank Data", cp.page_bank), ("loans", "Loans For You", cp.page_loans), ("documents", "Documents", cp.page_documents),
                ("decision", "Review & Decision", cp.page_decision), ("loan", "My Loan (NACH / EMI)", cp.page_loan)]
    else:
        menu = [("dashboard", "Dashboard", sp.page_dashboard), ("applications", "Applications", sp.page_applications)]
        menu += {"PRODUCT": [("products", "Loan Products", sp.page_products)], "NACH_OPS": [("nach", "NACH & EMI", sp.page_nach)],
                 "FINANCE": [("finance", "Finance", sp.page_finance)], "COLLECTION": [("collection", "Collections", sp.page_collection)],
                 "TECH": [("tech", "APIs & Monitoring", sp.page_tech), ("audit", "Audit Logs", sp.page_audit), ("rbac", "Roles & Access", sp.page_rbac)]}.get(u["role"], [])
    routes = {k: fn for k, _, fn in menu}
    routes["support"] = page_support
    routes["settings"] = page_settings
    current = st.session_state.get("_page")
    if current not in routes:
        current = menu[0][0]
    st.session_state["_page"] = current
    changed = st.session_state.get("_last_page") != current
    if changed:                                      # arriving on a page: reset one-time pop-ups
        for k in [k for k in st.session_state if str(k).startswith("tc_open_")]:
            del st.session_state[k]
    st.session_state["_last_page"] = current

    with st.sidebar:
        st.markdown('<div class="fkz-sidebrand">FINKAIZEN</div><div class="fkz-sidesub">Digital Lending</div><div class="fkz-sidelabel">Navigation</div>', unsafe_allow_html=True)
        for key, title, _ in menu:
            st.button(title, key=f"nav_{key}", type="primary" if key == current else "secondary", width="stretch", on_click=_set_page, args=(key,))
        st.markdown('<div class="fkz-sidelabel">Account</div>', unsafe_allow_html=True)
        ini = "".join(w[0] for w in u["full_name"].split()[:2])
        st.markdown(f'<div class="fkz-user"><div class="av">{ini}</div><div><div class="n">{u["full_name"]}</div><div class="d">{ROLE_LABELS[u["role"]]}</div></div></div>', unsafe_allow_html=True)
        st.session_state.setdefault("zoom", DEFAULT_ZOOM)
        st.button("Settings", key="nav_settings", type="primary" if current == "settings" else "secondary", width="stretch", on_click=_set_page, args=("settings",), icon=":material/settings:")
        st.button("Support", key="nav_support", type="primary" if current == "support" else "secondary", width="stretch", on_click=_set_page, args=("support",), icon=":material/mail:")
        if st.button("Sign out", key="btn_signout", width="stretch", icon=":material/logout:"): logout()
        if changed:                                  # start every page at the top
            components.html("<script>setTimeout(function(){var m=window.parent.document.querySelector('[data-testid=stMain]');if(m){m.scrollTo(0,0);}},50);</script>", height=0)

    routes[current]()


if "user" in st.session_state:
    main_app()
else:
    login_page()
