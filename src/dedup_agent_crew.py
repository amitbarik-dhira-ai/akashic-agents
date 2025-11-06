# Fix for ChromaDB sqlite3 version requirement
__import__('pysqlite3')
import sys
sys.modules['sqlite3'] = sys.modules.pop('pysqlite3')

import os
from dotenv import load_dotenv
from typing import List
from langchain_openai import ChatOpenAI
from langchain_community.utilities import SQLDatabase
from langchain_community.tools.sql_database.tool import QuerySQLDataBaseTool
from crewai import Agent, Task, Crew
from crewai_tools.tools import Tool


# Load environment variables
load_dotenv()

# Initialize database
db = SQLDatabase.from_uri(
    f"postgresql+psycopg2://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}"
)

# Initialize LLM
llm = ChatOpenAI(model="gpt-4o-mini", openai_api_key=os.getenv("OPENAI_API_KEY"))

# Wrap LangChain tools with CrewAI Tool
list_tables_tool = Tool(
    name="ListTables",
    description="List all tables in the database.",
    func=QuerySQLDataBaseTool(db=db, description="List all tables").run
)

get_table_schema_tool = Tool(
    name="GetTableSchema",
    description="Get the schema of a specified table.",
    func=QuerySQLDataBaseTool(db=db, description="Get table schema").run
)

# Define agents
planner = Agent(
    role="Deduplication Planner",
    goal="Generate deduplication SQL plans for PostgreSQL tables",
    backstory="An expert in PostgreSQL schema analysis and deduplication strategies.",
    tools=[get_table_schema_tool],
    llm=llm,
    verbose=True
)

executor = Agent(
    role="SQL Executor",
    goal="Safely execute deduplication queries with human approval",
    backstory="A cautious executor who only runs queries after explicit approval.",
    tools=[list_tables_tool],
    llm=llm,
    verbose=True
)

# Define tasks
def run_dedup_agent(table_names: List[str]) -> str:
    joined_tables = ", ".join(table_names)

    plan_task = Task(
        description=f"""Analyze the schema and sample data for the following tables: {joined_tables}.
Generate deduplication SQL using ROW_NUMBER() and ctid. Assume primary keys are not part of duplication criteria.""",
        agent=planner,
        expected_output="Deduplication SQL plan for each table"
    )

    execute_task = Task(
        description=f"""Present the deduplication SQL to the user and ask for approval.
If approved, execute the queries safely using ctid. Tables: {joined_tables}""",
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