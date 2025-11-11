# Fix for ChromaDB sqlite3 version requirement
__import__('pysqlite3')
import sys
sys.modules['sqlite3'] = sys.modules.pop('pysqlite3')

import os
from dotenv import load_dotenv
from typing import List

from langchain_openai import ChatOpenAI
from langchain_community.utilities import SQLDatabase
from langchain_community.tools.sql_database.tool import (
    QuerySQLDataBaseTool,
    InfoSQLDatabaseTool,
    ListSQLDatabaseTool,
)

from crewai import Agent, Task, Crew
from crewai.tools import tool  # ✅ correct import for decorator

# Load environment variables
load_dotenv()

# Initialize database
db = SQLDatabase.from_uri(
    f"postgresql+psycopg2://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}@"
    f"{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}"
)

# Initialize LLM
llm = ChatOpenAI(
    model="gpt-4o-mini",
    openai_api_key=os.getenv("OPENAI_API_KEY")
)

# ---------------------------
# CrewAI tools (wrapping LangChain SQL tools)
# ---------------------------

@tool("ListTables")
def list_tables(_: str = "") -> str:
    """Return a comma-separated list of all tables in the database."""
    # ListSQLDatabaseTool ignores the input; pass empty string
    return ListSQLDatabaseTool(db=db).run("")

@tool("GetTableSchema")
def get_table_schema(table_names: str) -> str:
    """
    Get schema for the specified table(s).
    Args:
        table_names: Comma-separated table names, e.g. "public.users, public.orders"
    """
    return InfoSQLDatabaseTool(db=db).run(table_names)

@tool("ExecuteSQL")
def execute_sql(query: str) -> str:
    """
    Execute a SQL query (SELECT or DML). Use with caution.
    Args:
        query: The SQL to run.
    """
    return QuerySQLDataBaseTool(db=db).run(query)

# ---------------------------
# Agents
# ---------------------------

planner = Agent(
    role="Deduplication Planner",
    goal="Generate deduplication SQL plans for PostgreSQL tables",
    backstory="An expert in PostgreSQL schema analysis and deduplication strategies.",
    tools=[get_table_schema, list_tables],
    llm=llm,
    verbose=True
)

executor = Agent(
    role="SQL Executor",
    goal="Safely execute deduplication queries with human approval",
    backstory="A cautious executor who only runs queries after explicit approval.",
    tools=[list_tables, execute_sql],
    llm=llm,
    verbose=True
)

# ---------------------------
# Orchestration
# ---------------------------

def run_dedup_agent(table_names: List[str]) -> str:
    joined_tables = ", ".join(table_names)

    plan_task = Task(
        description=(
            f"Analyze the schema and sample data for the following tables: {joined_tables}. "
            "Generate deduplication SQL using ROW_NUMBER() and ctid. "
            "Assume primary keys are not part of duplication criteria. "
            "Use GetTableSchema to retrieve definitions as needed."
        ),
        agent=planner,
        expected_output="Deduplication SQL plan for each table"
    )

    execute_task = Task(
        description=(
            "Present the deduplication SQL to the user and ask for explicit approval. "
            "Only after approval, run ExecuteSQL with the provided queries (use ctid-based deletes). "
            f"Tables: {joined_tables}"
        ),
        agent=executor,
        expected_output="Execution result or user-declined message"
    )

    crew = Crew(
        agents=[planner, executor],
        tasks=[plan_task, execute_task],
        verbose=True
    )

    result = crew.kickoff()
    return result