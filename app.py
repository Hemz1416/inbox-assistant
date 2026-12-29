from functools import partial

import pandas as pd
import streamlit as st

from inbox_assistant import ask_ollama, process

st.set_page_config(page_title="Inbox Assistant", layout="wide")
st.title("Inbox Assistant")
st.write("Turn customer emails into a table. Anything uncertain is flagged for a person.")

mode = st.radio("Reader", ["Simple rules (no AI)", "Local AI model (needs Ollama)"])
model_name = st.text_input("Model", "llama3.2") if mode.startswith("Local") else None
files = st.file_uploader("Emails as .txt files", type="txt", accept_multiple_files=True)

if files:
    model = partial(ask_ollama, model=model_name) if model_name else None
    rows = []
    for file in files:
        ticket = process(file.getvalue().decode("utf-8", errors="replace"), model)
        rows.append({
            "file": file.name, "name": ticket.name, "request": ticket.request,
            "urgency": ticket.urgency, "read by": ticket.source,
            "needs review": ticket.needs_review, "why": "; ".join(ticket.problems),
        })
    table = pd.DataFrame(rows)
    a, b = st.columns(2)
    a.metric("Emails", len(table))
    b.metric("Needs your review", int(table["needs review"].sum()))
    st.dataframe(table, hide_index=True)
    st.download_button("Download table", table.to_csv(index=False).encode("utf-8-sig"), "tickets.csv")
