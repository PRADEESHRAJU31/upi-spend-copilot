import uuid
from typing import TypedDict
import streamlit as st
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command, interrupt
from agent import build_facts, ask_gemini, amounts, wants_payment
from privacy_shield import mask
from proof import show_proof

class State(TypedDict, total=False):
    question: str
    facts: str
    matched: bool
    answer: str
    error: str
    verified: bool
    approved: bool
    trace: list

def build_graph(df, split, key):
    def step(state, text):
        return state.get("trace", []) + [text]

    def observe(s):
        return {"trace": step(s, f"Observe: {mask(s['question'])}")}

    def analyse(s):
        facts, matched = build_facts(df, split)
        return {"facts": facts, "matched": matched, "trace": step(s, "Analyse: Python calculated the totals")}

    def plan(s):
        choice = "stop for human approval" if wants_payment(s["question"]) else "answer from the facts"
        return {"trace": step(s, f"Plan: {choice}")}

    def approve(s):
        ok = interrupt("payment")  # the graph pauses here until a button is pressed
        return {"approved": ok, "trace": step(s, f"Human: {'approved' if ok else 'cancelled'}")}

    def execute(s):
        if not key:
            return {"trace": step(s, "Execute: no key, so showing facts only")}
        try:
            answer, model = ask_gemini(s["question"], s["facts"], key)
            return {"answer": answer, "trace": step(s, f"Execute: answered by {model}")}
        except Exception as e:
            return {"error": str(e), "trace": step(s, "Execute: Gemini call failed")}

    def verify(s):
        ok = bool(s.get("answer")) and s["matched"] and amounts(s["answer"]) <= amounts(s["facts"])
        text = "passed" if ok else "blocked" if s.get("answer") else "no AI answer to check"
        return {"verified": ok, "trace": step(s, f"Verify: {text}")}

    def update(s):
        return {"trace": step(s, "Update: saved corrections apply to the next question")}

    g = StateGraph(State)
    for node in [observe, analyse, plan, approve, execute, verify, update]:
        g.add_node(node.__name__, node)
    g.add_edge(START, "observe")
    g.add_edge("observe", "analyse")
    g.add_edge("analyse", "plan")
    g.add_conditional_edges("plan", lambda s: "approve" if wants_payment(s["question"]) else "execute",
                            ["approve", "execute"])
    g.add_edge("approve", "update")
    g.add_edge("execute", "verify")
    g.add_edge("verify", "update")
    g.add_edge("update", END)
    return g.compile(checkpointer=InMemorySaver())

def run_flow(q, df, split, key):
    signature = (q, key, build_facts(df, split)[0])
    run = st.session_state.get("run")
    if not run or run["signature"] != signature:
        graph = build_graph(df, split, key)
        config = {"configurable": {"thread_id": str(uuid.uuid4())}}
        result = graph.invoke({"question": q}, config)
        run = {"signature": signature, "graph": graph, "config": config, "result": result}
        st.session_state["run"] = run
    result = run["result"]

    if "__interrupt__" in result:
        st.warning("This looks like a payment. The agent has paused for your decision.")
        yes, no = st.columns(2)
        approved = yes.button("Approve")
        if approved or no.button("Cancel"):
            run["result"] = run["graph"].invoke(Command(resume=approved), run["config"])
            st.rerun()
    elif "approved" in result:
        st.info("Approval recorded. This prototype cannot pay, so use your UPI app."
                if result["approved"] else "Cancelled. Nothing was paid.")
    elif result["verified"]:
        st.write(result["answer"])
        st.success("Matched ✓ Totals reconcile and every amount appears in the Python facts.")
        show_proof(df, split, result["answer"])
    else:
        if result.get("error"):
            st.error(f"Gemini call failed: {result['error']}")
            st.button("Try again", on_click=st.session_state.pop, args=("run",))
        elif result.get("answer"):
            st.warning("AI answer blocked because it failed verification.")
        else:
            st.info("Add your Gemini key in the sidebar. Showing the Python facts for now.")
        st.code(result["facts"], language=None)
        show_proof(df, split, result["facts"])
    with st.expander("Agent trace (LangGraph)", expanded=True):
        for line in result["trace"]:
            st.write(line)
