"""Plotly charts in the purple / peach palette (smooth curves, rounded bars, transparent canvas)."""
import plotly.graph_objects as go
import streamlit as st

BRAND, INK, AMBER, ROSE, SKY, SLATE = "#2B3140", "#0E1015", "#F0A93A", "#E5484D", "#5B8DEF", "#C9CED8"
PEACH, LILAC, PURPLE_DK = "#7FA6F2", "#BFD6FF", "#12151C"
LAYOUT = dict(margin=dict(l=12, r=12, t=44, b=10), height=300, legend=dict(orientation="h", y=-0.22, font=dict(size=11)), plot_bgcolor="rgba(0,0,0,0)",
              paper_bgcolor="rgba(0,0,0,0)", font=dict(size=13, color="#374151", family="Times New Roman, Times, serif"), hoverlabel=dict(bgcolor="white", font_size=12))


def _show(fig, title=None, height=None):
    fig.update_layout(**LAYOUT, title=dict(text=f"<b>{title}</b>", font=dict(size=15, color=INK), x=0.02) if title else None)
    if height: fig.update_layout(height=height)
    fig.update_xaxes(showgrid=False, zeroline=False, linecolor="#E7E9EE"); fig.update_yaxes(gridcolor="#EEF0F4", zeroline=False)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def _bar(**kw):
    return go.Bar(marker_cornerradius=8, **kw)


def income_expense(monthly):
    x = [m["month"] for m in monthly]
    f = go.Figure([_bar(x=x, y=[m["credits"] for m in monthly], name="Income (credits)", marker_color=BRAND), _bar(x=x, y=[m["expenses"] for m in monthly], name="Expenses", marker_color=PEACH)])
    f.update_layout(barmode="group", bargap=.35); _show(f, "Monthly income vs expenses")


def balance_trend(monthly):
    x = [m["month"] for m in monthly]
    f = go.Figure([go.Scatter(x=x, y=[m["closing_balance"] for m in monthly], name="Closing balance", fill="tozeroy", line=dict(color=BRAND, width=3, shape="spline"), fillcolor="rgba(191,214,255,.45)"),
                   go.Scatter(x=x, y=[m.get("min_balance", m["closing_balance"]) for m in monthly], name="Lowest balance", line=dict(color=PEACH, dash="dot", width=3, shape="spline"))])
    _show(f, "Balance trend")


def salary_emi(monthly):
    x = [m["month"] for m in monthly]
    f = go.Figure([_bar(x=x, y=[m["salary"] for m in monthly], name="Salary credit", marker_color=LILAC), go.Scatter(x=x, y=[m["emi"] for m in monthly], name="EMI paid", mode="lines+markers",
                                                                                                                       line=dict(color=BRAND, width=3, shape="spline"), marker=dict(size=9, color="white", line=dict(color=BRAND, width=3)))])
    _show(f, "Salary credits & EMI payments")


def bars(labels, values, colors=None, title=None, height=300):
    f = go.Figure(_bar(x=labels, y=values, marker_color=colors or BRAND)); f.update_layout(bargap=.4); _show(f, title, height)


def donut(labels, values, colors, title=None):
    f = go.Figure(go.Pie(labels=labels, values=values, hole=.64, marker=dict(colors=colors, line=dict(color="white", width=3)), textinfo="percent", sort=False))
    _show(f, title, 300)


def funnel(stages, counts):
    f = go.Figure(go.Bar(y=stages[::-1], x=counts[::-1], orientation="h", marker=dict(color=counts[::-1], colorscale=[[0, PEACH], [1, BRAND]], cornerradius=8))); f.update_layout(bargap=.3)
    _show(f, "Application funnel", 520)


def amort(rows):
    x = [r["installment_no"] for r in rows]
    f = go.Figure([go.Scatter(x=x, y=[r["principal_component"] for r in rows], name="Principal", stackgroup="1", line=dict(color=BRAND, shape="spline"), fillcolor="rgba(43,49,64,.75)"),
                   go.Scatter(x=x, y=[r["interest_component"] for r in rows], name="Interest", stackgroup="1", line=dict(color=PEACH, shape="spline"), fillcolor="rgba(127,166,242,.65)")])
    _show(f, "Principal vs interest per EMI")


# ---------- extra visuals used by the redesigned dashboards ----------
def wave(labels, series, title):
    """Smooth multi-series area waves (like the 'Intensity' card). series: {name: values}."""
    cols = [BRAND, PEACH, LILAC, SKY]
    f = go.Figure([go.Scatter(x=labels, y=v, name=n, mode="lines", line=dict(color=cols[i % 4], width=3, shape="spline"), fill="tozeroy" if i == 0 else None,
                              fillcolor="rgba(191,214,255,.40)") for i, (n, v) in enumerate(series.items())])
    _show(f, title)


def gauge(value, title, maxv=100, good_high=True):
    f = go.Figure(go.Indicator(mode="gauge+number", value=value, number=dict(font=dict(size=34, color=INK)), gauge=dict(
        axis=dict(range=[0, maxv], tickcolor="#C9CED8"), bar=dict(color=BRAND, thickness=.28), bgcolor="#EEF0F4", borderwidth=0,
        steps=[dict(range=[0, maxv * .4], color="#FBE3E4" if good_high else "#E1ECFF"), dict(range=[maxv * .4, maxv * .7], color="#EEF0F4"), dict(range=[maxv * .7, maxv], color="#E1ECFF" if good_high else "#FBE3E4")])))
    _show(f, title, 250)


def radar(labels, values, title, name="Score"):
    f = go.Figure(go.Scatterpolar(r=values + values[:1], theta=labels + labels[:1], fill="toself", name=name, line=dict(color=BRAND, width=3), fillcolor="rgba(191,214,255,.5)"))
    f.update_layout(polar=dict(bgcolor="rgba(0,0,0,0)", radialaxis=dict(visible=True, range=[0, 100], gridcolor="#E7E9EE"), angularaxis=dict(gridcolor="#E7E9EE")), showlegend=False)
    _show(f, title, 320)


def heat(z, x, y, title):
    f = go.Figure(go.Heatmap(z=z, x=x, y=y, colorscale=[[0, "#EEF3FF"], [.5, LILAC], [1, BRAND]], xgap=4, ygap=4, showscale=False))
    _show(f, title, 300)


# ---------- reference-style widgets ----------
def arc_gauge(value, total, title, label="Spent", height=300):
    """Speedometer made of many thin ticks (like the 'Spending summary' card)."""
    import math
    n = 48
    frac = 0 if not total else max(0, min(1, value / total))
    on = round(n * frac)
    theta = [180 - i * (180 / (n - 1)) for i in range(n)]
    f = go.Figure(go.Barpolar(r=[1] * n, theta=theta, width=[2.2] * n, base=[.7] * n,
                              marker=dict(color=[INK if i < on else "#DDE1E9" for i in range(n)], line=dict(width=0)), hoverinfo="skip"))
    f.update_layout(polar=dict(hole=.0, bgcolor="rgba(0,0,0,0)", sector=[0, 180], radialaxis=dict(visible=False, range=[0, 1.05]), angularaxis=dict(visible=False, rotation=0, direction="clockwise" if False else "counterclockwise")),
                    showlegend=False, annotations=[dict(text=f"<span style='font-size:11px;color:#8A90A0'>{label}</span><br><b style='font-size:20px'>{value:,.0f}</b>", x=.5, y=.06, showarrow=False, xref="paper", yref="paper")])
    _show(f, title, height)


def budget_bars(labels, income, outcome, title="Budget overview", height=320):
    f = go.Figure([_bar(x=labels, y=outcome, name="Outcome", marker_color=BRAND), _bar(x=labels, y=income, name="Income", marker_color=LILAC)])
    f.update_layout(barmode="group", bargap=.35, bargroupgap=.08); _show(f, title, height)
