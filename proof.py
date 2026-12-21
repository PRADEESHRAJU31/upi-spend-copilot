import pandas as pd
import streamlit as st

def evidence(df, split):
    """Each item: (label, amount, rows used, how Python worked it out)."""
    from agent import categorised
    from engine import daily_spend
    d = categorised(df)
    d["month"] = d["datetime"].dt.strftime("%B")
    items = []
    for (month, cat), rows in d.groupby(["month", "category"]):
        total = int(rows["amount"].sum())
        items.append((f"{month} {cat}", total, rows, f"Sum of {len(rows)} payments"))
    if split:
        dinner = d[d["description"].str.contains("GROUPDINNER")].tail(1)
        month = dinner["month"].iloc[0]
        food = d[(d["month"] == month) & (d["category"] == "Food")]
        others = split["Bill"] - split["Your share"]
        total = int(food["amount"].sum())
        items.append((f"{month} Food, your share only", total - others, food,
                      f"₹{total:,} paid, minus friends' share of ₹{others:,}"))
        for label in ["Bill", "Your share", "Still owed to you"]:
            items.append((f"Group dinner: {label}", split[label], dinner,
                          f"Bill ₹{split['Bill']:,}, your share ₹{split['Your share']:,}, "
                          f"friends paid ₹{split['Friends paid']:,}"))
    items.append(("Current balance", int(df["balance"].iloc[-1]), df.tail(1),
                  "Balance after the latest transaction"))
    start = df["datetime"].max().normalize() - pd.Timedelta(days=29)
    small = df[(df["datetime"] >= start) & (df["type"] == "DEBIT") & (df["amount"] < 500)
               & ~df["description"].str.contains("AUTOPAY")]
    items.append(("Usual daily spend", daily_spend(df), small,
                  f"₹{int(small['amount'].sum()):,} in small payments, divided by 30 days"))
    return items

def show_proof(df, split, text):
    from agent import amounts
    wanted = amounts(text)
    used = [item for item in evidence(df, split) if str(item[1]) in wanted]
    if used:
        st.markdown("**Show proof**")
    for label, amount, rows, working in used:
        with st.expander(f"{label}: ₹{amount:,}"):
            st.write(working)
            st.dataframe(rows[["datetime", "description", "amount", "utr"]], hide_index=True)
