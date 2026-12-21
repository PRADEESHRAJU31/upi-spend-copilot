import altair as alt
import pandas as pd
import streamlit as st
from engine import load, true_spend, group_split, daily_spend, forecast, can_afford
from privacy_shield import mask
from agent import agent_ui, categorised
from features import what_if, dispute_ui, worth_it_ui, impulse_cut

st.set_page_config(page_title="UPI Spend Copilot", page_icon="💸", layout="wide")
st.markdown("""<style>
.block-container {max-width: 1100px; padding-top: 3rem;}
.hero {display: flex; justify-content: space-between; align-items: center; gap: 24px; flex-wrap: wrap;
  background: linear-gradient(135deg, #082d22, #0b6e4f); color: #fff; border-radius: 24px;
  padding: 28px 32px; margin-bottom: 18px; box-shadow: 0 14px 34px rgba(11,61,46,.25);}
.hero p {margin: 0; color: #d5efe4;}
.hero .big {font-size: 3.4rem; font-weight: 800; color: #fff; line-height: 1.15;}
.chip {display: inline-block; background: rgba(255,255,255,.14); border-radius: 99px;
  padding: 5px 14px; margin: 12px 8px 0 0; font-size: .9rem;}
.ring {width: 128px; height: 128px; border-radius: 50%; display: grid; place-items: center;}
.ring div {width: 100px; height: 100px; border-radius: 50%; background: #0a4a37; display: grid;
  place-content: center; text-align: center; line-height: 1.2;}
.ring b {font-size: 1.8rem;}
[data-testid="stMetric"] {background: #fff; border: 1px solid #dde7e2; border-radius: 16px;
  padding: 16px 18px; box-shadow: 0 4px 14px rgba(20,36,29,.06); transition: transform .15s;}
[data-testid="stMetric"]:hover {transform: translateY(-3px);}
[data-baseweb="tab-list"] {gap: 8px;}
button[data-baseweb="tab"] {background: #fff; border: 1px solid #dde7e2; border-radius: 99px; padding: 4px 18px;}
button[data-baseweb="tab"][aria-selected="true"] {background: #dcefe6; border-color: #0b6e4f;}
[data-baseweb="tab-highlight"], [data-baseweb="tab-border"] {display: none;}
</style>""", unsafe_allow_html=True)

st.sidebar.title("💸 UPI Spend Copilot")
file = st.sidebar.file_uploader("Your UPI statement (CSV or PDF)", type=["csv", "pdf"])
if not file and st.sidebar.toggle("Use sample data", True):
    file = "mock_upi_transactions.csv"
if not file:
    st.title("UPI Spend Copilot")
    st.info("Upload a statement or turn on sample data in the sidebar.")
    st.stop()

try:
    df = load(file)
except Exception as e:
    st.error(f"Could not read this statement. {e}")
    st.stop()
result = true_spend(df)
people = st.sidebar.number_input("People in the group dinner", 2, 20, 3)
split = group_split(df, people)
if split:
    result["True spend"] -= split["Bill"] - split["Your share"]

bills = st.sidebar.number_input("Bills due before the 1st (₹)", 0, 100000, 0, step=100)
balance = int(df["balance"].iloc[-1])
future = forecast(df, bills)
short = future[future["balance"] < 0]
status = (f"At your usual pace, money runs out on {short['date'].iloc[0]:%d %b}."
          if not short.empty else "Your money should last until the 1st.")
safe_today = max(balance - bills - 500, 0) // max(len(future), 1)
cut, late_spent = impulse_cut(df, len(future))
cut = min(cut, safe_today)
safe_today -= cut
days_left = len(future)
month_days = df["datetime"].max().days_in_month
done = round(100 * (month_days - days_left) / month_days)
st.markdown(f"""<div class="hero"><div><p>Safe to spend per day until the 1st</p>
<div class="big">₹{safe_today:,}</div><p>{status}</p>
<span class="chip">Balance ₹{balance:,}</span><span class="chip">Usual spend ₹{daily_spend(df):,}/day</span>
<span class="chip">Bills ₹{bills:,}</span></div>
<div class="ring" style="background: conic-gradient(#7ee2b8 {done}%, rgba(255,255,255,.18) 0);">
<div><b>{days_left}</b><span>days left</span></div></div></div>""", unsafe_allow_html=True)
if cut:
    st.warning(f"🌙 Impulse Shield: ₹{late_spent:,} of late-night orders in the last 7 days "
               f"lowered your daily limit by ₹{cut:,}.")

home, plan, ask, habits, privacy = st.tabs(
    ["🏠 Home", "📈 Forecast", "💬 Ask", "👍 Worth it?", "🔒 Privacy"])

with home:
    for col, (name, value) in zip(st.columns(4), result.items()):
        col.metric(name, f"₹{value:,}")
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader("Where your money went")
        d = categorised(df)
        d = d[d["category"] != "Money moved"]
        months = d["datetime"].dt.strftime("%B")
        month = st.radio("Month", list(months.unique())[::-1], horizontal=True)
        totals = d[months == month].groupby("category")["amount"].sum().reset_index()
        donut = alt.Chart(totals).mark_arc(innerRadius=75, cornerRadius=5, padAngle=0.02).encode(
            theta="amount:Q",
            color=alt.Color("category:N", scale=alt.Scale(scheme="tableau10"), title=None),
            tooltip=["category", "amount"])
        total_text = alt.Chart(pd.DataFrame({"t": [f"₹{totals['amount'].sum():,}"]})).mark_text(
            fontSize=22, fontWeight="bold").encode(text="t:N")
        st.altair_chart(donut + total_text, width="stretch")
        st.caption("Payments by category, before refunds and friends' shares.")
    with right:
        st.subheader("Upcoming bills")
        regular = df[df["description"].str.contains("AUTOPAY|CREDITCARD")]
        for desc, group in regular.groupby("description"):
            last = group.iloc[-1]
            due = last["datetime"] + pd.DateOffset(months=1)
            name = "Credit card bill" if "CREDITCARD" in desc else f"{desc.split('/')[1].title()} AutoPay"
            with st.container(border=True):
                st.write(f"**{name}**, ₹{last['amount']:,}")
                st.caption(f"Expected around {due:%d %b}, based on last month")
        if split:
            st.subheader("Group dinner")
            st.progress(min(split["Friends paid"] / max(split["Bill"] - split["Your share"], 1), 1.0))
            st.write(f"₹{split['Still owed to you']:,} still owed to you")
    st.subheader("Duplicate watchdog")
    dispute_ui(df)
    with st.expander("All transactions"):
        search = st.text_input("Search by merchant")
        st.dataframe(df[df["description"].str.contains(search, case=False, regex=False)],
                     hide_index=True)

with plan:
    skip = st.toggle("What if I skip late-night orders?")
    cancel = st.toggle("What if I cancel the AutoPay?")
    lines, saved = what_if(df, bills, skip, cancel)
    st.write(f"What-if recovers ₹{saved:,}.")
    st.line_chart(lines, x="date", y=["as things are", "what if"], color=["#d9480f", "#0b6e4f"])
    st.subheader("Can I afford this?")
    price = st.number_input("Price (₹)", 0, 1000000, 8000, step=100)
    verdict, free = can_afford(df, price, bills)
    show = {"Safe": st.success, "Tight": st.warning, "Risky": st.error}[verdict]
    show(f"{verdict}. Free money after daily spend, bills and a ₹500 buffer: ₹{free:,}")

with ask:
    agent_ui(df, split)

with habits:
    worth_it_ui(df)

with privacy:
    st.write("The AI gets only category totals and your masked question. Masking example:")
    safe = df[["datetime", "description", "amount", "type"]].copy()
    safe["description"] = safe["description"].map(mask)
    st.dataframe(safe, hide_index=True)
