import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from model import Assumptions, Breakeven

BLUE, RED = "#00719e", "#c93a22"
DEFAULTS = dict(price=200, plan=800, nights=14, cost=90, sens=1.2,
                first=400, reach=1000, spaces=1000)


def money(v: float) -> str:
    sign, a = ("−£" if v < 0 else "£"), abs(v)
    if a >= 999_500:
        return f"{sign}{a / 1e6:.2f}m"
    return f"{sign}{a / 1e3:.0f}k" if a >= 500 else f"{sign}{a:.0f}"


def verdict(b: Breakeven, spend: float) -> tuple[str, str]:
    """Return the message type and the plain-English answer."""
    over, gain = spend - b.limit, b.left(b.limit) - b.left(spend)
    if b.guest_value <= 0:
        return "error", "The daily price doesn't cover the running cost, so every guest loses money."
    if b.limit == 0:
        return "error", "Even the first £1 of media brings back less than £1. Raise the price or find cheaper media."
    if abs(over) <= 5_000:
        return "success", "You're at the limit. This is where media leaves the most money."
    if over < 0:
        return "info", f"There's room to spend {money(-over)} more. It would add {money(gain)} after paying for itself."
    if spend < b.profit_gone_at:
        return "warning", (f"You're {money(over)} over the limit. Media still pays back overall, "
                           f"but cutting to {money(b.limit)} would leave {money(gain)} more.")
    return "error", f"Media costs more than it brings in. Cutting to {money(b.limit)} would leave {money(gain)} more."


def style(fig: go.Figure, x_title: str, height: int) -> go.Figure:
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=30, b=10),
                      hovermode="x unified", showlegend=False)
    fig.update_xaxes(title=x_title, tickprefix="£", showgrid=False)
    fig.update_yaxes(tickprefix="£", rangemode="tozero")
    return fig


def reset():
    st.session_state.update(DEFAULTS)


st.set_page_config(page_title="Media breakeven tool", page_icon="🚢", layout="wide")
for key, value in DEFAULTS.items():
    st.session_state.setdefault(key, value)

with st.sidebar:
    st.header("Assumptions")
    st.slider("Nights per cruise", 3, 30, key="nights")
    st.slider("Daily running cost per guest (£)", 20, 200, step=5, key="cost",
              help="Food, fuel, port fees and commission.")
    st.slider("Price sensitivity", 0.0, 3.0, step=0.1, key="sens",
              help="Roughly, the % of bookings lost for each 1% rise from £200 a day.")
    st.slider("Media cost of the first guest (£)", 100, 1500, step=50, key="first",
              help="Every guest after that costs more.")
    st.slider("Most guests media could bring in", 200, 3000, step=50, key="reach",
              help="At £200 a day, with unlimited spend.")
    st.slider("Spaces left to fill", 100, 3000, step=50, key="spaces",
              help="Once the ship is full, more media earns nothing.")
    st.button("Reset", on_click=reset)

s = st.session_state
a = Assumptions(s.nights, s.cost, s.sens, s.first, s.reach, s.spaces)

st.title("How much can a cruise spend on media?")
st.write("Set the daily price. The limit is the point where the next £1 of media brings back less than £1.")
st.caption("All figures are made up. They don't describe any real cruise line.")

left, right = st.columns(2)
price = left.slider("Daily price per guest (£)", 100, 400, step=5, key="price")
spend = right.slider("Media you plan to spend (£k)", 0, 3000, step=10, key="plan") * 1_000
b = Breakeven(price, a)

kind, message = verdict(b, spend)
getattr(st, kind)(message)

cols = st.columns(5)
cols[0].metric(f"Media limit at £{price} a day", money(b.limit),
               help="The ship is full at this point." if b.ship_is_full else None)
cols[1].metric("Back from the next £1", f"£{b.next_pound(spend):.2f}")
cols[2].metric("Guests from media", f"{b.guests(spend):,.0f}")
cols[3].metric("Earned before media", money(b.earned(spend)))
cols[4].metric("Left after media", money(b.left(spend)))

st.subheader("Each extra pound buys fewer guests")
x_max = max(b.profit_gone_at, spend, 200_000) * 1.15
xs = [x_max * i / 200 for i in range(201)]
fig = go.Figure()
fig.add_scatter(x=xs, y=[b.earned(x) for x in xs], name="Earned from guests",
                line=dict(color=BLUE, width=3), hovertemplate="£%{y:,.0f}")
fig.add_scatter(x=xs, y=xs, name="Spent on media",
                line=dict(color=RED, width=2), hovertemplate="£%{y:,.0f}")
fig.add_annotation(x=x_max, y=b.earned(x_max), text="Earned from guests",
                   showarrow=False, xanchor="right", yshift=-14)
fig.add_annotation(x=x_max * .95, y=x_max * .95, text="Spent on media",
                   showarrow=False, xanchor="right", xshift=-12)
fig.add_vline(x=spend, line_dash="dot", annotation_text="Your plan",
              annotation_position="top right" if spend >= b.limit else "top left")
if b.limit:
    fig.add_vline(x=b.limit, line_width=2, annotation_text=f"Limit {money(b.limit)}",
                  annotation_position="top left" if spend >= b.limit else "top right")
st.plotly_chart(style(fig, "Media spend", 420))
if b.limit:
    st.caption(f"All the profit is gone at {money(b.profit_gone_at)}.")

chart, table = st.columns([3, 2], gap="large")
with chart:
    st.subheader("The limit moves with the price")
    prices = list(range(100, 401, 5))
    fig = go.Figure(go.Scatter(x=prices, y=[Breakeven(p, a).limit for p in prices], name="Limit",
                               line=dict(color=BLUE, width=3), hovertemplate="£%{y:,.0f}"))
    fig.add_scatter(x=[price], y=[b.limit], mode="markers+text", text=[money(b.limit)],
                    textposition="top center", marker=dict(size=12, color=RED), hoverinfo="skip")
    st.plotly_chart(style(fig, "Daily price", 330))
with table:
    st.subheader("By price")
    st.caption("Left = what remains after paying for media, spending up to the limit.")
    rows = [(p, Breakeven(p, a)) for p in range(100, 401, 50)]
    st.dataframe(pd.DataFrame({
        "Daily price": [f"£{p}" for p, _ in rows],
        "Media limit": [money(r.limit) for _, r in rows],
        "Guests": [f"{r.guests(r.limit):,.0f}" for _, r in rows],
        "Left": [money(r.left(r.limit)) for _, r in rows],
    }), hide_index=True)

with st.expander("How it works"):
    st.markdown("""
**What a guest is worth:** nights × (daily price − daily running cost).

**What media brings in:** guests rise quickly at first, then level off, following a saturating curve.
A price change moves the whole curve up or down.

**What it leaves out:** repeat bookings, onboard spend, carry-over from earlier advertising, and guests
who would have booked without media. In real use, the curve and the price response should come from
econometrics or testing, not from sliders.
""")
