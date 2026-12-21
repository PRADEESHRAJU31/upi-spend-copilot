import re
import streamlit as st
from db import rules, remember
from engine import daily_spend, forecast
from privacy_shield import mask
from proof import show_proof

MODELS = ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
CATEGORIES = {"ZOMATO": "Food", "SWIGGY": "Food", "TEASTALL": "Food", "CANTEEN": "Food",
              "ZEPTO": "Groceries", "RAPIDO": "Travel", "METRO CMRL": "Travel",
              "INDIANOIL": "Fuel", "MYNTRA": "Shopping", "STREAMBOX": "Subscriptions",
              "SELF TRANSFER": "Money moved", "CREDITCARD": "Money moved", "PAYTM": "Money moved"}

def merchant(description):
    return next((m for m in [*CATEGORIES, "P2P", "STIPEND"] if m in description), "OTHER")

def categorised(df):
    d = df[df["type"] == "DEBIT"].copy()
    d["merchant"] = d["description"].map(merchant)
    d["category"] = d["merchant"].map({**CATEGORIES, **rules()}).fillna("Other")
    return d

def build_facts(df, split):
    d = categorised(df)
    d["month"] = d["datetime"].dt.strftime("%B")
    totals = d.groupby(["month", "category"])["amount"].sum()
    lines = [f"{m} {c}: ₹{v}" for (m, c), v in totals.items()]
    if split:
        lines.append(f"December Food includes a group dinner of ₹{split['Bill']}; your share is ₹{split['Your share']}")
        food = int(totals.get(("December", "Food"), 0)) - split["Bill"] + split["Your share"]
        lines.append(f"December Food, your own share only: ₹{food}")
        lines.append(f"Friends still owe you: ₹{split['Still owed to you']}")
    lines.append(f"Current balance: ₹{int(df['balance'].iloc[-1])}")
    lines.append(f"Usual daily spend: ₹{daily_spend(df)}")
    short = forecast(df).query("balance < 0")
    if not short.empty:
        lines.append(f"Money runs out on {short['date'].iloc[0]:%d %B}")
    matched = int(totals.sum()) == int(df.loc[df["type"] == "DEBIT", "amount"].sum())
    return "\n".join(lines), matched

def amounts(text):
    return {a.replace(",", "") for a in re.findall(r"(?:₹|Rs\.?)\s?([\d,]*\d)", text)}

def wants_payment(q):
    q = q.lower().strip()
    return bool(re.search(r"\b(pay|send|transfer)\b", q)) and not q.startswith(("how", "what", "did", "when"))

def ask_gemini(question, facts, key):
    from google import genai
    prompt = ("Answer in 2 short sentences using only these facts. Copy amounts exactly, "
              "write them with ₹, and never calculate.\n"
              f"FACTS:\n{facts}\nQUESTION: {mask(question)}")
    client = genai.Client(api_key=key)  # keep a reference so it stays open
    for model in MODELS:
        try:
            return client.models.generate_content(model=model, contents=prompt).text, model
        except Exception as e:
            error = e  # busy or out of quota: try the next model
    raise error

def agent_ui(df, split):
    st.subheader("Fix a category")
    d = categorised(df)
    name = st.selectbox("Merchant", sorted(d["merchant"].unique()))
    cat = st.selectbox("Correct category", sorted(set(CATEGORIES.values()) | {"Other"}))
    if st.button("Save correction"):
        remember(name, cat)
        st.success(f"Saved. {name} is now {cat}.")

    st.subheader("Ask your copilot")
    key = st.sidebar.text_input("Gemini API key", type="password")
    q = st.text_input("Question", placeholder="How much did I spend on food in December?")
    if not q:
        return
    trace = [f"Observe: {mask(q)}"]
    if wants_payment(q):
        trace.append("Plan: payment request, so stop for human approval")
        st.warning("This looks like a payment. I cannot move money without you.")
        yes, no = st.columns(2)
        if yes.button("Approve"):
            st.info("Approval recorded. This prototype has no payment access, so pay in your UPI app.")
        if no.button("Cancel"):
            st.info("Cancelled. Nothing was paid.")
    else:
        facts, matched = build_facts(df, split)
        trace += ["Analyse: Python calculated the totals", "Plan: answer from those facts only"]
        answer = None
        if key:
            try:
                answer, model = ask_gemini(q, facts, key)
                trace.append(f"Execute: answered by {model}")
            except Exception as e:
                st.error(f"Gemini call failed: {e}")
        else:
            st.info("Add your Gemini key in the sidebar. Showing the Python facts for now.")
        if answer and matched and amounts(answer) <= amounts(facts):
            st.write(answer)
            st.success("Matched ✓ Totals reconcile and every amount appears in the Python facts.")
            show_proof(df, split, answer)
            trace.append("Verify: passed")
        else:
            if answer:
                st.warning("AI answer blocked because it failed verification.")
            st.code(facts, language=None)
            show_proof(df, split, facts)
        trace.append("Update: saved corrections apply to the next question")
    with st.expander("Agent trace", expanded=True):
        for step in trace:
            st.write(step)
