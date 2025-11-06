import streamlit as st
import pandas as pd
import json
from typing import List, Dict
from dedup_agent import run_dedup_agent

# ---------- LangChain agent stub ----------
# def send_to_langchain_agent(tables: List[Dict[str, str]]) -> str:
#     payload = {"tables": tables}
#     return f"Agent received {len(tables)} tables. Payload (truncated): {json.dumps(payload)[:100]}..."

# ---------- Helpers ---------------------
def normalize_column_name(c: str) -> str:
    return c.strip().lower().replace(" ", "_")

def validate_and_parse_df(df: pd.DataFrame) -> List[Dict[str, str]]:
    """
    Validate that df has at least one column: table name.
    Return list of dict rows with key: table_name
    Raise ValueError on problems.
    """
    mapped = {col: normalize_column_name(col) for col in df.columns}
    found_table_col = None
    for orig_col, norm in mapped.items():
        if "table" in norm and "name" in norm:
            found_table_col = orig_col
            break

    if not found_table_col:
        raise ValueError("File must contain a column for 'table name' (e.g., 'table_name', 'Table Name').")

    rows = []
    for _, row in df.iterrows():
        tname = row[found_table_col]
        tname_s = "" if pd.isna(tname) else str(tname).strip()
        rows.append({"table_name": tname_s})
    if len(rows) == 0:
        raise ValueError("No rows found in uploaded file.")
    return rows

# ---------- Streamlit UI ----------
st.set_page_config(page_title="Table -> LangChain", layout="centered")

st.title("Upload table list and send to Dedup agent")

st.markdown("Upload an Excel (.xlsx/.xls) or CSV file containing one column: **table name**.")

uploaded = st.file_uploader("Choose an Excel or CSV file", type=["csv", "xlsx", "xls"])

if uploaded is not None:
    try:
        if uploaded.type == "text/csv" or str(uploaded.name).lower().endswith(".csv"):
            df = pd.read_csv(uploaded)
        else:
            df = pd.read_excel(uploaded, engine="openpyxl")
    except Exception as e:
        st.error(f"Could not read the file: {e}")
        st.stop()

    st.subheader("Preview of uploaded file")
    st.dataframe(df.head(50))

    try:
        rows = validate_and_parse_df(df)
    except ValueError as e:
        st.error(f"Validation error: {e}")
        st.stop()

    st.success(f"Parsed {len(rows)} rows with required column.")
    st.markdown("First 20 parsed rows:")
    st.table(pd.DataFrame(rows).head(20))

    # if st.button("Send to LangChain agent"):
    #     with st.spinner("Sending payload to agent..."):
    #         try:
    #             response = send_to_langchain_agent(rows)
    #             st.subheader("Agent response")
    #             st.text(response)
    #         except Exception as e:
    #             st.error(f"Error while calling agent: {e}")
else:
    st.info("Upload a CSV or Excel file to get started.")

with st.form("submit_form"):
    submitted = st.form_submit_button("Submit to LangChain Agent")
    if submitted:
        with st.spinner("Sending payload to agent..."):
            try:
                table_names = [row["table_name"] for row in rows]
                response = run_dedup_agent(table_names)
                st.subheader("Agent response")
                st.text(response)
            except Exception as e:
                st.error(f"Error while calling agent: {e}")
