import streamlit as st
from engine import load, true_spend, group_split, daily_spend, can_afford
from privacy_shield import mask
from agent import agent_ui
from features import what_if, dispute_ui, worth_it_ui

st.set_page_config(page_title="UPI Spend Copilot", layout="wide")
st.title("UPI Spend Copilot")
file = st.file_uploader("Upload your UPI statement (CSV)", type="csv")
if st.toggle("Use sample data"):
    file = "mock_upi_transactions.csv"

if file:
    df = load(file)
    result = true_spend(df)
    people = st.sidebar.number_input("People in the group dinner", 2, 20, 3)
    split = group_split(df, people)
    if split:
        result["True spend"] -= split["Bill"] - split["Your share"]
    overview, plan, ask, habits, privacy = st.tabs(
        ["Overview", "Forecast", "Ask", "Worth it?", "Privacy"])

    with overview:
        for col, (name, value) in zip(st.columns(4), result.items()):
            col.metric(name, f"₹{value:,}")
        if split:
            st.subheader("Group dinner split")
            for col, (name, value) in zip(st.columns(4), split.items()):
                col.metric(name, f"₹{value:,}")
        st.subheader("Duplicate watchdog")
        dispute_ui(df)
        with st.expander("All transactions"):
            st.dataframe(df)

    with plan:
        bills = st.number_input("Bills due before the 1st (₹)", 0, 100000, 0, step=100)
        skip = st.toggle("What if I skip late-night orders?")
        cancel = st.toggle("What if I cancel the AutoPay?")
        future, saved = what_if(df, bills, skip, cancel)
        st.write(f"You usually spend about ₹{daily_spend(df):,} a day. What-if recovers ₹{saved:,}.")
        for column in ["as things are", "what if"]:
            short = future[future[column] < 0]
            when = f"runs out on {short['date'].iloc[0]:%d %b}" if not short.empty else "lasts until the 1st"
            st.write(f"**{column.capitalize()}:** money {when}.")
        st.line_chart(future, x="date", y=["as things are", "what if"], color=["#d9480f", "#2b8a3e"])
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
        st.dataframe(safe)
