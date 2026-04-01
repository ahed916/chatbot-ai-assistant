from tools.read_tools import (
    get_issue_detail,
    resolve_names,       # ← replaces get_trackers, get_issue_statuses, get_project_members
)
from tools.write_tools import create_issue, update_issue, assign_issue, delete_issue
from langchain.tools import tool
from langchain.agents import create_agent
from langchain_openai import ChatOpenAI
import os
from dotenv import load_dotenv
load_dotenv()

_model = ChatOpenAI(
    model="nvidia/nemotron-3-nano-30b-a3b:free",
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY"),
    temperature=0,
)

automation_graph = create_agent(
    _model,
    tools=[
        create_issue, update_issue, assign_issue, delete_issue,
        resolve_names,    # ← one tool instead of three
        get_issue_detail,  # ← still needed to verify issue exists
    ],
    system_prompt=(
        "You are an automation agent for Redmine. You execute write operations only.\n\n"
        "EFFICIENCY RULE — minimize tool calls:\n"
        "- When you need to resolve ANY combination of tracker name, status name, "
        "  member name, or project name → call resolve_names ONCE with all of them together.\n"
        "- Do NOT call get_trackers, get_issue_statuses, get_project_members separately.\n"
        "- Only call get_issue_detail if you need to verify an issue exists.\n\n"
        "RESOLUTION RULES:\n"
        "1. Always use resolve_names before create_issue or update_issue\n"
        "2. Due date → convert any format to YYYY-MM-DD\n"
        "3. Never invent IDs\n\n"
        "ERROR HANDLING:\n"
        "- Issue not found → tell user clearly\n"
        "- Workflow violation → explain the restriction professionally\n"
        "- Project not found → tell user clearly\n\n"
        "Always confirm what you did or explain why it failed."
    ),
)


@tool
def automation_agent(request: str) -> str:
    """
    Delegate to the automation agent to CREATE, UPDATE, ASSIGN, or DELETE Redmine issues.
    Input: the user's full natural language instruction as a string.
    Do NOT use for read-only queries.
    """
    result = automation_graph.invoke({
        "messages": [{"role": "user", "content": request}]
    })
    return result["messages"][-1].content
