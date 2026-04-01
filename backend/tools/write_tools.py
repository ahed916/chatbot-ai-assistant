from langchain.tools import tool
import redmine as rm


@tool
def create_issue(project_id: str, subject: str, description: str = "",
                 assigned_to_id: int = None, priority_id: int = 2,
                 tracker_id: int = 1, due_date: str = "") -> str:
    """
    Create a new Redmine issue.

    - project_id    : project name, identifier, or numeric ID
    - subject       : issue title
    - description   : optional details
    - assigned_to_id: numeric user ID (use get_project_members to resolve names)
    - due_date      : format YYYY-MM-DD
    - tracker_id    : use get_trackers to resolve names to IDs
    - priority_id   : 1=Low 2=Normal 3=High 4=Urgent 5=Immediate
    """
    resolved = rm.resolve_project_id(project_id)
    issue = rm.create_issue(
        resolved, subject, description,
        assigned_to_id=assigned_to_id,
        priority_id=priority_id,
        tracker_id=tracker_id,
        due_date=due_date if due_date else None
    )
    if not issue:
        return f"❌ Failed to create issue. Check that project '{project_id}' exists."
    return (
        f"✅ Created issue **#{issue['id']}**: \"{issue['subject']}\" "
        f"in project '{project_id}'"
        + (f" — due {due_date}" if due_date else "")
    )


@tool
def update_issue(issue_id: int, status_id: int = None, assigned_to_id: int = None,
                 tracker_id: int = None, priority_id: int = None,
                 notes: str = "", due_date: str = "") -> str:
    """
    Update an existing Redmine issue.

    - issue_id      : numeric issue ID
    - status_id     : use get_issue_statuses to resolve status names to IDs
    - assigned_to_id: use get_project_members to resolve names to IDs
    - tracker_id    : use get_trackers to resolve tracker names to IDs
    - priority_id   : 1=Low 2=Normal 3=High 4=Urgent 5=Immediate
    - notes         : optional comment
    - due_date      : format YYYY-MM-DD

    IMPORTANT: Always validate status transitions before applying them.
    """
    # Step 1: verify issue exists
    issue = rm.get_issue(issue_id)
    if not issue:
        return f"❌ Issue #{issue_id} does not exist in Redmine."

    # Step 2: validate workflow transition BEFORE calling API
    if status_id is not None:
        transitions = rm.get_allowed_transitions(issue_id)
        current_name = transitions.get("current_status_name", "?")
        allowed = transitions.get("allowed", [])
        allowed_ids = [s["id"] for s in allowed]
        allowed_names = [s["name"] for s in allowed]

        if status_id not in allowed_ids:
            target_name = next(
                (s["name"] for s in rm.list_issue_statuses() if s["id"] == status_id),
                f"ID {status_id}"
            )
            return (
                f"❌ Workflow restriction: cannot move issue #{issue_id} "
                f"from **{current_name}** to **{target_name}**.\n"
                f"The Manager role is not permitted to make this transition "
                f"for this tracker.\n"
                f"Allowed transitions from **{current_name}**: "
                f"{', '.join(allowed_names) if allowed_names else 'none'}."
            )

    # Step 3: apply the update
    error = rm.update_issue(
        issue_id,
        status_id=status_id,
        assigned_to_id=assigned_to_id,
        tracker_id=tracker_id,
        priority_id=priority_id,
        notes=notes,
        due_date=due_date if due_date else None
    )

    if error and error.startswith("WORKFLOW_ERROR"):
        details = error.replace("WORKFLOW_ERROR: ", "")
        return (
            f"❌ Redmine rejected this update due to workflow rules.\n"
            f"Details: {details}"
        )

    return f"✅ Issue #{issue_id} updated successfully."


@tool
def assign_issue(issue_id: int, user_id: int) -> str:
    """
    Assign a Redmine issue to a user by their numeric user ID.
    Use get_project_members to resolve a name to a user ID first.
    """
    error = rm.update_issue(issue_id, assigned_to_id=user_id)
    if error == "NOT_FOUND":
        return f"❌ Issue #{issue_id} does not exist in Redmine."
    return f"✅ Issue #{issue_id} assigned to user #{user_id}."


@tool
def delete_issue(issue_id: int) -> str:
    """
    Permanently delete a Redmine issue. Cannot be undone.
    Only call this after the user has explicitly confirmed the issue ID.
    """
    error = rm.delete_issue(issue_id)
    if error == "NOT_FOUND":
        return f"❌ Issue #{issue_id} does not exist and cannot be deleted."
    return f"🗑️ Issue #{issue_id} permanently deleted."
