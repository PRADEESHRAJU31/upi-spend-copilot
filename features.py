import pandas as pd
import streamlit as st
from db import rate, ratings
from engine import daily_spend, forecast, duplicates

def late_orders(df):
    food = df["description"].str.contains("SWIGGY|ZOMATO")
    return df[food & (df["type"] == "DEBIT") & (df["datetime"].dt.hour < 5)]

def what_if(df, bills, skip_late, cancel_autopay):
    """What if the last 30 days' habits had been different, and stay that way?"""
    start = df["datetime"].max().normalize() - pd.Timedelta(days=29)
    late = late_orders(df)
    late_saved = int(late[late["datetime"] >= start]["amount"].sum()) if skip_late else 0
    auto = df[(df["datetime"] >= start) & df["description"].str.contains("AUTOPAY")]
    saved = late_saved + (int(auto["amount"].sum()) if cancel_autopay else 0)
    future = forecast(df, bills)
    per_day = daily_spend(df) - late_saved / 30
    now = int(df["balance"].iloc[-1]) - bills + saved
    future["what if"] = [round(now - per_day * (i + 1)) for i in range(len(future))]
    return future.rename(columns={"balance": "as things are"}), saved

def dispute_ui(df):
    dup = duplicates(df)
    if dup.empty:
        st.write("No duplicate payments found.")
        return
    second = dup.iloc[0]
    same = df[(df["description"] == second["description"]) & (df["amount"] == second["amount"])
              & (df["datetime"] <= second["datetime"])]
    first = same.iloc[-2]
    st.warning(f"₹{second['amount']} was charged twice to {second['description']}.")
    if st.checkbox("I checked: I only meant to pay once"):
        st.code(f"""Subject: Duplicate UPI debit of Rs {second['amount']}

I was debited twice for one purchase.
Payee: {second['description']}
Payment 1: {first['datetime']}, UTR {first['utr']}
Payment 2: {second['datetime']}, UTR {second['utr']}
Please check and reverse the second debit.""", language=None)
        st.caption("Copy this into your UPI app or bank complaint form. Nothing is sent for you.")

def worth_it_ui(df):
    st.write("Rate your last 5 late-night orders.")
    recent = late_orders(df).tail(5)
    saved = ratings()
    for _, row in recent.iterrows():
        utr = row["utr"]
        left, yes, no = st.columns([3, 1, 1])
        mark = {1: " (worth it)", 0: " (not worth it)"}.get(saved.get(utr), "")
        left.write(f"{row['datetime']:%d %b, %I:%M %p}, ₹{row['amount']}{mark}")
        yes.button("Worth it", key=f"y{utr}", on_click=rate, args=(utr, 1))
        no.button("Not worth it", key=f"n{utr}", on_click=rate, args=(utr, 0))
    mine = [saved[u] for u in recent["utr"] if u in saved]
    if len(mine) < 5:
        st.info(f"{len(mine)} of 5 rated. The alert rule adapts after 5.")
        return
    regret = round(100 * mine.count(0) / len(mine))
    if regret >= 60:
        st.error(f"You regret {regret}% of late-night orders. Strong alert is now on.")
    else:
        st.success(f"You regret {regret}% of late-night orders. The alert stays quiet.")

def impulse_cut(df, days_left):
    """Pay back last week's late-night orders over the remaining days,
    unless 5 ratings show the user usually finds them worth it."""
    late = late_orders(df)
    week_start = df["datetime"].max().normalize() - pd.Timedelta(days=6)
    spent = int(late[late["datetime"] >= week_start]["amount"].sum())
    saved = ratings()
    mine = [saved[u] for u in late.tail(5)["utr"] if u in saved]
    if len(mine) == 5 and mine.count(0) < 3:
        return 0, spent
    return spent // max(days_left, 1), spent
