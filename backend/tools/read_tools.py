from langchain.tools import tool
import redmine as rm
import logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)


@tool
def get_issues(project_id: str = "", tracker_name: str = "",
               status: str = "open") -> str:
    """
    List Redmine issues with optional filters.

    - project_id  : project name, identifier, or numeric ID (empty = all projects)
    - tracker_name: filter by tracker e.g. 'bug', 'feature', 'task',
                    'support', 'improvement' (empty = all trackers)
    - status      : 'open' (default), 'closed', or '*' for all

    Use this for:
    - "list all issues"
    - "list all bugs / features / tasks / improvements"
    - "show issues in project X"
    - "show closed issues"
    """
    print("[TOOL CALLED] get_issues")
    resolved_project = rm.resolve_project_id(project_id) if project_id else None

    tracker_id = None
    if tracker_name:
        trackers = rm.list_trackers()
        match = next(
            (t for t in trackers
             if t["name"].lower() == tracker_name.lower().strip()),
            None
        )
        if not match:
            available = ", ".join(t["name"] for t in trackers)
            return f"❌ Tracker '{tracker_name}' not found. Available: {available}"
        tracker_id = match["id"]

    issues = rm.list_issues(
        project_id=resolved_project,
        status=status,
        tracker_id=tracker_id
    )

    if not issues:
        return "No issues found matching your criteria."

    lines = []
    for i in issues:
        assignee = i.get("assigned_to", {}).get("name", "unassigned")
        due = i.get("due_date", "no due date")
        tracker = i.get("tracker", {}).get("name", "?")
        project = i.get("project", {}).get("name", "?")
        lines.append(
            f"**#{i['id']}** [{tracker}] {i['subject']} "
            f"— *{i['status']['name']}* "
            f"| Assignee: {assignee} | Due: {due} | Project: {project}"
        )
    return f"Found {len(lines)} issue(s):\n" + "\n".join(lines)


@tool
def get_issue_detail(issue_id: int) -> str:
    """
    Get full details of a single Redmine issue by its numeric ID.
    Returns NOT FOUND message if the issue does not exist.
    """
    i = rm.get_issue(issue_id)
    if not i:
        return f"❌ Issue #{issue_id} does not exist in Redmine."
    assignee = i.get("assigned_to", {}).get("name", "unassigned")
    due = i.get("due_date", "not set")
    return (
        f"**#{i['id']} — {i['subject']}**\n"
        f"- Status   : {i['status']['name']}\n"
        f"- Tracker  : {i.get('tracker', {}).get('name', '?')}\n"
        f"- Priority : {i.get('priority', {}).get('name', '?')}\n"
        f"- Project  : {i.get('project', {}).get('name', '?')}\n"
        f"- Assignee : {assignee}\n"
        f"- Due date : {due}\n"
        f"- Description: {i.get('description', 'none')}"
    )


@tool
def list_projects(_: str = "") -> str:
    """List all available Redmine projects with their IDs and names."""
    print("[TOOL CALLED] list_projects")  # ← add this
    projects = rm.list_projects()
    if not projects:
        return "No projects found."
    return "\n".join(
        f"**ID {p['id']}** — {p['name']} (identifier: `{p['identifier']}`)"
        for p in projects
    )


@tool
def get_project_members(project_id: str) -> str:
    """
    Get all members of a project with their user IDs and names.
    Use this to resolve a person's name to their numeric user ID.
    project_id: project name, identifier, or numeric ID.
    """
    resolved = rm.resolve_project_id(project_id)
    members = rm.list_members(resolved)
    if not members:
        return f"❌ No members found for project '{project_id}'. The project may not exist."
    lines = []
    for m in members:
        user = m.get("user", {})
        roles = [r["name"] for r in m.get("roles", [])]
        lines.append(
            f"**ID {user.get('id')}**: {user.get('name')} "
            f"— roles: {', '.join(roles)}"
        )
    return "\n".join(lines)


@tool
def get_trackers(_: str = "") -> str:
    """Get all available Redmine trackers with their IDs and names (Bug, Feature, Task, etc.)."""
    trackers = rm.list_trackers()
    return "\n".join(f"ID {t['id']}: {t['name']}" for t in trackers)


@tool
def get_issue_statuses(_: str = "") -> str:
    """Get all available Redmine issue statuses with their IDs and names."""
    statuses = rm.list_issue_statuses()
    return "\n".join(f"ID {s['id']}: {s['name']}" for s in statuses)


@tool
def get_overdue_issues(project_id: str = "") -> str:
    """
    List all issues that are past their due date and still open.
    project_id: optional filter by project name, identifier, or numeric ID.
    """
    from datetime import date
    resolved = rm.resolve_project_id(project_id) if project_id else None
    issues = rm.list_issues(project_id=resolved, status="open", limit=100)
    today = date.today().isoformat()
    overdue = [i for i in issues if i.get("due_date") and i["due_date"] < today]
    if not overdue:
        return "✅ No overdue issues found."
    lines = []
    for i in overdue:
        assignee = i.get("assigned_to", {}).get("name", "unassigned")
        lines.append(
            f"**#{i['id']}** {i['subject']} "
            f"— due: {i['due_date']} | assignee: {assignee} "
            f"| status: {i['status']['name']}"
        )
    return f"⚠️ {len(lines)} overdue issue(s):\n" + "\n".join(lines)


@tool
def get_assigned_issues(project_id: str = "") -> str:
    """
    Show all users and the issues assigned to them.
    project_id: optional filter by project name, identifier, or numeric ID.
    """
    resolved = rm.resolve_project_id(project_id) if project_id else None
    issues = rm.list_issues(project_id=resolved, status="*", limit=100)
    assigned = [i for i in issues if i.get("assigned_to")]
    if not assigned:
        return "No assigned issues found."
    by_user: dict = {}
    for i in assigned:
        name = i["assigned_to"]["name"]
        by_user.setdefault(name, []).append(
            f"  - **#{i['id']}** {i['subject']} [{i['status']['name']}]"
        )
    lines = []
    for user, user_issues in sorted(by_user.items()):
        lines.append(f"**{user}** ({len(user_issues)} issue(s)):")
        lines.extend(user_issues)
    return "\n".join(lines)


@tool
def resolve_names(project_id: str = "", tracker_name: str = "",
                  status_name: str = "", member_name: str = "") -> str:
    """
    Resolve multiple names to IDs in one call. Use this INSTEAD of calling
    get_trackers, get_issue_statuses, and get_project_members separately.

    Returns all resolved IDs needed to create or update an issue.
    Always call this first when you have any names to resolve.
    """
    result = {}

    if project_id:
        resolved = rm.resolve_project_id(project_id)
        result["project_id"] = resolved

    if tracker_name:
        trackers = rm.list_trackers()
        match = next((t for t in trackers
                      if t["name"].lower() == tracker_name.lower().strip()), None)
        result["tracker_id"] = match["id"] if match else f"NOT FOUND: {tracker_name}"
        result["available_trackers"] = [t["name"] for t in trackers]

    if status_name:
        statuses = rm.list_issue_statuses()
        match = next((s for s in statuses
                      if s["name"].lower() == status_name.lower().strip()), None)
        result["status_id"] = match["id"] if match else f"NOT FOUND: {status_name}"
        result["available_statuses"] = [s["name"] for s in statuses]

    if member_name and project_id:
        resolved = result.get("project_id") or rm.resolve_project_id(project_id)
        members = rm.list_members(resolved)
        match = next(
            (m for m in members
             if m.get("user", {}).get("name", "").lower() == member_name.lower().strip()),
            None
        )
        result["assigned_to_id"] = (match["user"]["id"] if match
                                    else f"NOT FOUND: {member_name}")

    return str(result)
