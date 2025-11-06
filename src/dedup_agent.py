from langchain_community.utilities import SQLDatabase
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from typing import List

# Connect to PostgreSQL database
import os
from dotenv import load_dotenv

load_dotenv()


db_user = os.getenv("DB_USER")
db_password = os.getenv("DB_PASSWORD")
db_host = os.getenv("DB_HOST")
db_port = os.getenv("DB_PORT")
db_name = os.getenv("DB_NAME")


db = SQLDatabase.from_uri(
    f"postgresql+psycopg2://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
)

# Define your tools (get_deduplication_plan, execute_deduplication_query, etc.)
# ...
def run_dedup_agent(table_names: List[str]) -> str:
    user_command = f"Remove duplicates from the following PostgreSQL tables: {', '.join(table_names)}. Require human approval for deletions."

    tools = [get_deduplication_plan, execute_deduplication_query,
             QuerySQLDataBaseTool(db=db, description="List all tables in the database."),
             QuerySQLDataBaseTool(db=db, description="Get the schema of a specified table.")]

    system_prompt = """Your full system prompt here..."""

    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        ("placeholder", "{chat_history}"),
        ("human", "{input}"),
        ("placeholder", "{agent_scratchpad}"),
    ])

    agent = create_tool_calling_agent(llm, tools, prompt)
    agent_executor = AgentExecutor(agent=agent, tools=tools, verbose=True)

    result = agent_executor.invoke({"input": user_command})
    return result['output']


# Initialize the GPT-4o mini model
llm = ChatOpenAI(model='OPENAI_API_MODEL', openai_api_key='OPENAI_API_KEY')


# Define the tools
@tool
def get_deduplication_plan(table_names: List[str]) -> str:
    """
    Analyzes schema and sample data to generate SQL deduplication plans for each table.
    """
    plans = []
    for table_name in table_names:
        schema = db.get_table_info(table_name)
        sample_query = f"SELECT * FROM {table_name} LIMIT 100;"
        try:
            sample_data = db.run(sample_query)
        except Exception as e:
            sample_data = f"Error fetching sample data: {e}"

        prompt = f"""
You are a PostgreSQL expert. Analyze the schema and sample data below and generate a deduplication plan.

Table: {table_name}

Schema:
{schema}

Sample Data (first 100 rows):
{sample_data}

Instructions:
- Identify which columns are likely to define duplicates (e.g., name, email, phone).
- Use ROW_NUMBER() OVER(PARTITION BY ...) to find duplicates.
- Use ctid to delete duplicates safely.
- Assume the primary key is not part of the duplication criteria.

Output format:
Table: {table_name}
Columns to partition by: ...
SQL to find duplicates: ...
SQL to delete duplicates: ...
"""
        response = llm.invoke(prompt)
        plans.append(response.content)

    return "\n\n".join(plans)

@tool
def execute_deduplication_query(query: str) -> str:
    """
    Executes a potentially destructive SQL query after receiving explicit human approval.
    """
    print(f"Agent generated the following query:\n{query}")
    approval = input("Do you approve this query for execution? (yes/no): ")
    if approval.lower() == 'yes':
        try:
            db.run(query)
            return "Query executed successfully."
        except Exception as e:
            return f"Query failed with error: {e}"
    else:
        return "Query execution declined by user. Action aborted."

 # Create the agents
from langchain.agents import create_tool_calling_agent
from langchain_core.prompts import ChatPromptTemplate
from langchain_community.tools.sql_database.tool import QuerySQLDataBaseTool

# Additional tools for introspection
list_tables_tool = QuerySQLDataBaseTool(db=db, description="List all tables in the database.")
get_table_schema_tool = QuerySQLDataBaseTool(db=db, description="Get the schema of a specified table.")

tools = [
    get_deduplication_plan,
    execute_deduplication_query,
    list_tables_tool,
    get_table_schema_tool
]

# Define the system prompt
system_prompt = """
You are an expert PostgreSQL database management AI agent. Your task is to identify and remove duplicate rows from specified tables.
You can use the following tools:
1. `get_deduplication_plan`: To formulate a plan and generate the necessary SQL.
2. `execute_deduplication_query`: To execute SQL queries, but this requires explicit human approval for destructive actions.
3. `list_tables_tool`: To list the available tables.
4. `get_table_schema_tool`: To get the schema of a specific table.

For each table provided, you must:
1. **List the tables** using `list_tables_tool` to confirm their existence.
2. **Get the schemas** for the target tables using `get_table_schema_tool`.
3. **Generate a deduplication plan** using `get_deduplication_plan`.
4. **Present the generated queries** to the user for approval via `execute_deduplication_query`.
5. **Execute the approved queries**.
6. **Provide a summary** of the actions taken.

Be very cautious and methodical. Double-check all steps before proceeding with any destructive actions.
"""

# Create the prompt template
prompt = ChatPromptTemplate.from_messages(
    [
        ("system", system_prompt),
        ("placeholder", "{chat_history}"),
        ("human", "{input}"),
        ("placeholder", "{agent_scratchpad}"),
    ]
)

# Build the agent
agent = create_tool_calling_agent(llm, tools, prompt)
agent_executor = AgentExecutor(agent=agent, tools=tools, verbose=True)


# # Run the agents
# tables_to_deduplicate = ['table_a', 'table_b', 'table_c'] # Replace with your 10 table names
# user_command = f"Remove duplicates from the following PostgreSQL tables: {', '.join(tables_to_deduplicate)}. Require human approval for deletions."

# result = agent_executor.invoke({"input": user_command})

# # The `result` variable will contain the final output from the agent
# print(result['output'])