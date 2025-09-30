import streamlit as st
import pandas as pd
import requests
from datetime import date, timedelta
import io

# --- Page Configuration ---
st.set_page_config(layout="wide")
st.title("📊 SQL Query Runner")

# --- API & Query Configuration ---
API_URL = "http://127.0.0.1:8000/execute-query/"
QUERIES = {
    "Total Sales Per Day": "SELECT order_date, SUM(total_price) as daily_total FROM sales_data WHERE order_date BETWEEN :start_date AND :end_date GROUP BY order_date ORDER BY order_date;",
    "Top 5 Selling Products": "SELECT product_name, SUM(quantity) as total_quantity_sold FROM sales_data WHERE order_date BETWEEN :start_date AND :end_date GROUP BY product_name ORDER BY total_quantity_sold DESC LIMIT 5;",
    "All Sales Data (Detailed)": "SELECT * FROM sales_data WHERE order_date BETWEEN :start_date AND :end_date;",
    "List All Unique Products": "SELECT DISTINCT product_name FROM sales_data ORDER BY product_name;"
}

# --- State Management ---
if 'download_data' not in st.session_state:
    st.session_state.download_data = None
    st.session_state.download_filename = ""
    st.session_state.preview_df = pd.DataFrame()

# --- Data Preparation for the Table ---
query_list = []
for name in QUERIES.keys():
    query_list.append({
        "Select": False,
        "Query Name": name,
        "From Date": date.today() - timedelta(days=30),
        "To Date": date.today()
    })
query_df = pd.DataFrame(query_list)

st.info("Select a query by checking the box, adjust the dates, and click Execute.", icon="💡")

# --- Interactive Table UI ---
edited_df = st.data_editor(
    query_df,
    column_config={
        "Select": st.column_config.CheckboxColumn(required=True),
        "Query Name": st.column_config.TextColumn(disabled=True),
        "From Date": st.column_config.DateColumn(format="YYYY-MM-DD"),
        "To Date": st.column_config.DateColumn(format="YYYY-MM-DD"),
    },
    hide_index=True,
    use_container_width=True
)

# --- Execute and Download Buttons ---
col1, col2 = st.columns([0.15, 0.85])
with col1:
    execute_button = st.button("🚀 Execute", use_container_width=True)
with col2:
    st.download_button(
        label="📥 Download Results",
        data=st.session_state.download_data if st.session_state.download_data else b"",
        file_name=st.session_state.download_filename,
        mime="text/csv",
        disabled=(st.session_state.download_data is None),
        use_container_width=True
    )

# --- Execution Logic ---
if execute_button:
    selected_rows = edited_df[edited_df.Select]
    if len(selected_rows) != 1:
        st.warning("Please select exactly one query to execute.")
    else:
        st.session_state.download_data = None
        st.session_state.preview_df = pd.DataFrame()
        
        query_name = selected_rows.iloc[0]["Query Name"]
        from_date = selected_rows.iloc[0]["From Date"]
        to_date = selected_rows.iloc[0]["To Date"]
        query_sql = QUERIES[query_name]

        if ':start_date' not in query_sql or ':end_date' not in query_sql:
            st.warning("This query is not designed for date parameters.")
        else:
            payload = {
                "query_name": query_name,
                "start_date": from_date.isoformat(),
                "end_date": to_date.isoformat(),
            }
            with st.spinner("Calling API and fetching data..."):
                try:
                    response = requests.post(API_URL, json=payload)
                    if response.status_code == 200:
                        st.success("Query executed successfully!")
                        st.session_state.download_data = response.content
                        st.session_state.download_filename = f"{query_name.replace(' ', '_')}.csv"
                        st.session_state.preview_df = pd.read_csv(io.BytesIO(response.content))
                        st.rerun() # Ensures the download button updates immediately
                    else:
                        st.error(f"Error from API (Status {response.status_code}): {response.text}")
                except Exception as e:
                    st.error(f"An error occurred: {e}")

# --- Data Preview Section ---
if not st.session_state.preview_df.empty:
    st.markdown("---")
    st.subheader("Data Preview")
    st.dataframe(st.session_state.preview_df, use_container_width=True)