"""Shared Streamlit helpers: DB sessions, safe actions, formatting, badges, banner, theme CSS."""
import time
from contextlib import contextmanager
import streamlit as st
from core.config import DEMO_BANNER
from core.database import SessionLocal
from core.errors import HTTPException

from .theme import CSS, DARK_CSS

TONE = {"APPROVED": "green", "DISBURSED": "green", "VERIFIED": "green", "ELIGIBLE": "green", "ACTIVE": "green", "PAID": "green", "LOW": "green", "GOOD": "green", "SUCCESS": "green",
        "CURRENT": "green", "RESOLVED": "green", "GIVEN": "green", "MANUAL_REVIEW": "amber", "CONDITIONALLY_ELIGIBLE": "amber", "MEDIUM": "amber", "FAIR": "amber", "PENDING": "amber",
        "OPEN": "amber", "PROCESSING": "blue", "SUBMITTED": "blue", "IN_PROGRESS": "blue", "UPLOADED": "blue", "PTP": "violet", "REJECTED": "red", "NOT_ELIGIBLE": "red", "HIGH": "red",
        "POOR": "red", "FAILED": "red", "BOUNCE": "red", "BOUNCED": "red", "MISSING": "red", "DOWN": "red", "DEGRADED": "amber", "1-30": "amber", "31-60": "red", "60+": "red",
        "1-30 DPD": "amber", "31-60 DPD": "red", "60+ DPD": "red", "CANCELLED": "slate", "OFFER_ACCEPTED": "blue", "NOT_REGISTERED": "slate", "NOT_STARTED": "slate"}


def inr(v, d=0):
    return "—" if v is None else "₹" + f"{float(v):,.{d}f}"


def lakh(v):
    v = float(v or 0)
    return f"₹{v/1e7:.2f}Cr" if v >= 1e7 else f"₹{v/1e5:.2f}L" if v >= 1e5 else f"₹{v:,.0f}"


def dt(v, fmt="%d %b %Y"):
    return "—" if not v else (v if isinstance(v, str) else v.strftime(fmt))


def pill(text, tone=None):
    t = tone or TONE.get(str(text), "slate")
    return f'<span class="fkz-pill fkz-{t}">{str(text).replace("_", " ")}</span>'


def show_pill(text, tone=None):
    st.markdown(pill(text, tone), unsafe_allow_html=True)


@contextmanager
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


ZOOM_STEPS = [70, 80, 90, 100, 110, 125, 150, 175, 200]
DEFAULT_ZOOM = 90


SIDEBAR_WIDTHS = {"Compact": "16.5rem", "Standard": "18.5rem"}


def banner():
    """Injects the stylesheet plus the user's Settings (theme, zoom, sidebar width, demo banner)."""
    ss = st.session_state
    st.markdown(CSS, unsafe_allow_html=True)
    z = ss.get("zoom", DEFAULT_ZOOM)
    w = SIDEBAR_WIDTHS.get(ss.get("sidebar_w", "Compact"), "16.5rem")
    extra = f'html body section[data-testid="stSidebar"]{{width:{w} !important;min-width:{w} !important;max-width:{w} !important}}'
    if z != 100:
        extra += f".block-container,[data-testid='stMainBlockContainer']{{zoom:{z / 100}}} div[role='dialog']{{zoom:{z / 100}}}"
    st.markdown(f"<style>{extra}</style>", unsafe_allow_html=True)
    if ss.get("theme") == "Dark":
        st.markdown(DARK_CSS, unsafe_allow_html=True)
    if ss.get("show_banner", True):
        st.markdown(f'<div class="fkz-banner">{DEMO_BANNER}</div>', unsafe_allow_html=True)


def page_title(title, sub=None):
    banner()
    flash_show()
    st.title(title)
    if sub:
        st.caption(sub)


def flash(msg, kind="success"):
    st.session_state["_flash"] = (kind, msg)


def flash_show():
    f = st.session_state.pop("_flash", None)
    if f:
        {"success": st.success, "error": st.error, "warning": st.warning, "info": st.info}[f[0]](f[1])


def goto(key):
    """Open another page of the app (the sidebar menu and every button use the same session value)."""
    st.session_state["_page"] = key
    st.rerun(scope="app")


def act(fn, *args, ok=None, rerun=True, go=None, **kw):
    """Run a business action; show a friendly error on rule violations. Returns (success, result).
    go="<page key>" jumps to that page after success."""
    try:
        with db_session() as db:
            res = fn(db, *args, **kw)
        if ok:
            flash(ok)
        if go:
            goto(go)          # restarts the script and lands on the target page
        if rerun:
            st.rerun()
        return True, res
    except HTTPException as e:
        st.error(e.detail)
        return False, None


def kv(pairs, cols=2):
    cs = st.columns(cols)
    for i, (k, v) in enumerate(pairs):
        cs[i % cols].markdown(f"<span style='color:#7A7699;font-size:12.5px;font-weight:600'>{k}</span><br><b style='color:#1E1A3C'>{v}</b>", unsafe_allow_html=True)


def user():
    return st.session_state["user"]


def kpi(label, value, sub="", icon="", style=""):
    """KPI tile (HTML). style: '', 'grad', 'peach'. The icon argument is ignored (kept for compatibility)."""
    return (f'<div class="fkz-kpi {style}"><div class="lb">{label}</div><div class="vl">{value}</div><div class="sb">{sub}</div></div>')


def kpi_row(items):
    """items: list of (label, value, sub, icon, style)."""
    cols = st.columns(len(items))
    for c, it in zip(cols, items):
        c.markdown(kpi(*it), unsafe_allow_html=True)


def steps_html(steps, fmt_time):
    out = ['<div class="fkz-steps">']
    for i, s in enumerate(steps):
        mark = str(i + 1)
        tm = f'<span class="tm">{fmt_time(s["at"])}</span>' if s.get("at") and s["state"] == "done" else ""
        out.append(f'<div class="fkz-step {s["state"]}" style="animation-delay:{i*0.03:.2f}s"><div class="fkz-dot">{mark}</div><div class="tx">{s["label"]}{tm}</div></div>')
    return "".join(out) + "</div>"


def otp_boxes(code, ok=False):
    return f'<div class="fkz-otp {"ok" if ok else ""}">' + "".join(f'<span style="animation-delay:{i*0.12:.2f}s">{d}</span>' for i, d in enumerate(code)) + "</div>"


# ---------- dashboard building blocks (reference-style) ----------
def dash_header(title, welcome, chips=(), on="", right=""):
    banner(); flash_show()
    st.markdown(f'<div class="fkz-dh"><div><h1>{title}</h1><div class="w">{welcome}</div></div></div>', unsafe_allow_html=True)


def balance_panel(title, amount, sub, trend, b1="", b2=None):
    return (f'<div class="fkz-panel fkz-bal"><div class="ph">{title}</div><div class="cur">{sub}</div><div class="big">{amount}</div>'
            f'<div class="trend">{trend}</div></div>')


def bank_card(number, holder, ident, amount, status="", visa=True):
    return (f'<div class="fkz-card"><div style="display:flex;justify-content:space-between;font-weight:600;font-size:13px">FINKAIZEN<span style="font-size:11px;color:#9AA0AE;font-weight:500">{status.replace("_", " ")}</span></div>'
            f'<div class="chip"></div><div class="num">{number}</div>'
            f'<div class="meta"><div>HOLDER<b>{holder}</b></div><div>ID<b>{ident}</b></div><div>AMOUNT<b>{amount}</b></div></div>' + ('<div class="visa">VISA</div>' if visa else "") + '</div>')


def tx_list(items, title="Recent transactions", note="Last week"):
    """items: (icon, bg, name, sub, amount, amount_sub, sign) sign in {'pos','neg',''}. Icon and background are ignored."""
    rows = "".join(f'<div class="fkz-tx"><div><div class="n">{n}</div><div class="d">{sb}</div></div><div class="a {sg}">{am}<small>{asb}</small></div></div>' for ic, bg, n, sb, am, asb, sg in items)
    return f'<div class="fkz-panel"><div class="ph">{title}<small>{note}</small></div>{rows}</div>'


# ---------- blue progress bars (plain HTML, so the colour never depends on the Streamlit version) ----------
SHADES = ["#60A5FA", "#3B82F6", "#38BDF8", "#2563EB", "#0EA5E9", "#1D4ED8", "#818CF8"]


def bar_html(frac, text="", shade=0, right=""):
    pct = int(max(0.0, min(float(frac), 1.0)) * 100)
    a, b = SHADES[shade % len(SHADES)], SHADES[(shade + 3) % len(SHADES)]
    return (f'<div class="fkz-bar"><div class="bt"><span>{text}</span><span>{right}</span></div>'
            f'<div class="bk"><div class="bf" style="width:{max(pct, 4)}%;background:linear-gradient(90deg,{a},{b})"></div></div></div>')


def show_bar(frac, text="", shade=0, right=""):
    st.markdown(bar_html(frac, text, shade, right), unsafe_allow_html=True)


# ---------- progress panel shown while a real call runs (credit bureau / bank fetch) ----------
def _loader_html(title, steps, i, sub="", finished=False, done_text="Completed"):
    pct = 100 if finished else int(i / len(steps) * 100)
    ring = (f'<div class="fkz-ringwrap"><div class="arc" style="background:conic-gradient(#2563EB {pct}%,#DBEAFE 0)"></div>'
            f'<div class="hole">{pct}%</div>' + ('' if finished else '<div class="sp"></div>') + '</div>')
    if finished:
        return f'<div class="fkz-loader">{ring}<div class="fkz-lt">{done_text}</div></div>'
    rows = []
    for k, s_ in enumerate(steps):
        cls = "done" if k < i else "cur" if k == i else ""
        state = "Completed" if k < i else "In progress" if k == i else "Waiting"
        rows.append(f'<div class="fkz-ls {cls}"><span>{s_}</span><span class="st">{state}</span></div>')
    return f'<div class="fkz-loader">{ring}<div class="fkz-lt">{title}</div><div class="fkz-lsub">{sub}</div>{"".join(rows)}</div>'


def run_with_loader(title, steps, work, delay=0.7, sub="Please wait while we complete this step.", done_text="Completed", icon=None):
    """Animated step-by-step loader; runs `work()` (the real call) midway and returns its result. Re-raises what work() raises. `icon` is accepted for compatibility and ignored."""
    ph = st.empty()
    res, mid = None, len(steps) // 2
    try:
        for i in range(len(steps)):
            ph.markdown(_loader_html(title, steps, i, sub), unsafe_allow_html=True)
            if i == mid:
                res = work()
            time.sleep(delay)
        ph.markdown(_loader_html(title, steps, len(steps), sub, finished=True, done_text=done_text), unsafe_allow_html=True)
        time.sleep(0.6)
    finally:
        ph.empty()
    return res
