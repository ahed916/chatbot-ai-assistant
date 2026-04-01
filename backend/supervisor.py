import os
from langchain_core.messages import HumanMessage, AIMessage
from langchain_openai import ChatOpenAI
from langchain.agents import create_agent
from tools.read_tools import (
    get_issues,
    get_issue_detail,
    list_projects,
    get_project_members,
    get_trackers,
    get_issue_statuses,
    get_overdue_issues,
    get_assigned_issues,
    resolve_names,
)
from agents.automation_agent import automation_agent
from dotenv import load_dotenv
load_dotenv()


_model = ChatOpenAI(
    model="nvidia/nemotron-3-nano-30b-a3b:free",
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY"),
    temperature=0,
)

_supervisor = create_agent(
    _model,
    tools=[
        get_issues,
        get_issue_detail,
        list_projects,
        get_project_members,
        get_trackers,
        get_issue_statuses,
        get_overdue_issues,
        get_assigned_issues,
        automation_agent,
        resolve_names,
    ],
    system_prompt=(
        "You are RedMind, the Redmine project management assistant.\n\n"
        "ROUTING:\n"
        "- READ requests → use read tools directly\n"
        "- WRITE requests (create/update/assign/delete) → delegate to automation_agent\n\n"
        "ERROR HANDLING:\n"
        "- Non-existent issue/project/user → tell the user clearly it does not exist\n"
        "- Workflow violation → explain professionally that the role does not have "
        "  permission for that transition in Redmine\n"
        "- Unrelated questions → answer helpfully from general knowledge\n\n"
        "CONFIRMATION: For delete actions, always confirm the issue ID with the user first.\n\n"
        "FORMATTING: Use markdown. Bold issue IDs. Bullet lists for multiple items.\n\n"
        "LANGUAGE: Reply in the same language the user writes in (FR or EN)."
    ),
)


def run_supervisor(user_input: str, history: list[dict]) -> str:
    prior = []
    for m in history:
        if m["role"] == "user":
            prior.append(HumanMessage(content=m["content"]))
        else:
            prior.append(AIMessage(content=m["content"]))
    messages = prior + [HumanMessage(content=user_input)]
    result = _supervisor.invoke({"messages": messages})
    return result["messages"][-1].content
