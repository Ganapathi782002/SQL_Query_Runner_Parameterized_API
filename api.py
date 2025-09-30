import io
import pandas as pd
import sqlalchemy
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from datetime import date
from urllib.parse import quote_plus
from sqlalchemy import text # <-- Required for the fix

# --- API Setup ---
app = FastAPI()

# --- LOCAL DATABASE CREDENTIALS ---
LOCAL_DB_USER = "root"
LOCAL_DB_PASSWORD = ""#add ur password
LOCAL_DB_HOST = "localhost"
LOCAL_DB_PORT = 3306
LOCAL_DB_NAME = "local_query_db"

# --- Database Connection Function ---
def get_database_engine():
    try:
        encoded_password = quote_plus(LOCAL_DB_PASSWORD)
        connection_string = (
            f"mysql+pymysql://{LOCAL_DB_USER}:{encoded_password}"
            f"@{LOCAL_DB_HOST}:{LOCAL_DB_PORT}/{LOCAL_DB_NAME}"
        )
        engine = sqlalchemy.create_engine(connection_string)
        # Test the connection to catch errors early
        connection = engine.connect()
        connection.close()
        print("✅ Successfully connected to local MySQL database.")
        return engine
    except Exception as e:
        print(f"DATABASE CONNECTION ERROR: {e}")
        return None

# --- Pydantic Model for API Request ---
class QueryRequest(BaseModel):
    query_name: str
    start_date: date
    end_date: date

# --- Dictionary of SQL Queries ---
QUERIES = {
    "Total Sales Per Day": "SELECT order_date, SUM(total_price) as daily_total FROM sales_data WHERE order_date BETWEEN :start_date AND :end_date GROUP BY order_date ORDER BY order_date;",
    "Top 5 Selling Products": "SELECT product_name, SUM(quantity) as total_quantity_sold FROM sales_data WHERE order_date BETWEEN :start_date AND :end_date GROUP BY product_name ORDER BY total_quantity_sold DESC LIMIT 5;",
    "All Sales Data (Detailed)": "SELECT * FROM sales_data WHERE order_date BETWEEN :start_date AND :end_date;",
    "List All Unique Products": "SELECT DISTINCT product_name FROM sales_data ORDER BY product_name;"
}

# --- API Endpoint to Execute Queries ---
@app.post("/execute-query/")
def execute_query(request: QueryRequest):
    engine = get_database_engine()
    if engine is None:
        raise HTTPException(status_code=503, detail="Could not connect to the database. Check API logs for details.")
    
    query = QUERIES.get(request.query_name)
    if not query:
        raise HTTPException(status_code=404, detail="Query not found.")
    
    params = {'start_date': request.start_date, 'end_date': request.end_date}
    
    try:
        # Get a connection from the engine
        with engine.connect() as connection:
            # Prepare the SQL query using SQLAlchemy's text() for parameter safety
            sql_query = text(query)
            
            # Execute the query directly
            result = connection.execute(sql_query, params)
            
            # Fetch all rows and create a DataFrame manually
            df = pd.DataFrame(result.fetchall(), columns=result.keys())
        
        stream = io.StringIO()
        df.to_csv(stream, index=False)
        filename = f"{request.query_name.replace(' ', '_')}.csv"
        response = StreamingResponse(iter([stream.getvalue()]), media_type="text/csv")
        response.headers["Content-Disposition"] = f"attachment; filename={filename}"
        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"An error occurred during query execution: {e}")