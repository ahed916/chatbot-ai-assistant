import httpx
import os
import json
import redis
import time
from dotenv import load_dotenv
load_dotenv()

BASE = os.getenv("REDMINE_URL", "").rstrip("/")
HEADERS = {
    "X-Redmine-API-Key": os.getenv("REDMINE_API_KEY", ""),
    "Content-Type": "application/json",
}

if not BASE:
    raise RuntimeError("REDMINE_URL is not set.")
if not HEADERS["X-Redmine-API-Key"]:
    raise RuntimeError("REDMINE_API_KEY is not set.")

# ── Redis cache ───────────────────────────────────────────────────────────────
try:
    _redis = redis.Redis(
        host="redis",
        port=6379,
        db=0,
        decode_responses=True,
        socket_connect_timeout=2,
        socket_timeout=2,
    )
    _redis.ping()
    print("[REDIS] Connected successfully")
except Exception as e:
    print(f"[REDIS] Connection failed: {e} — running without cache")
    _redis = None

CACHE_TTL = {
    "projects": 300,   # 5 min — projects rarely change
    "trackers": 600,   # 10 min — trackers almost never change
    "statuses": 600,   # 10 min — statuses almost never change
    "members": 120,   # 2 min — members change occasionally
    "issues": 30,   # 30 sec — issues change frequently
    "issue": 30,   # 30 sec — single issue
}


def _cache_set(key: str, data, ttl: int):
    if not _redis:
        print(f"[CACHE SKIP] No Redis connection")
        return
    try:
        _redis.setex(key, ttl, json.dumps(data))
        print(f"[CACHE SET]  {key} (TTL: {ttl}s) → {_redis.get(key)[:50]}...")
    except Exception as e:
        print(f"[CACHE SET ERROR] {key} → {e}")


def _cache_get(key: str):
    if not _redis:
        return None
    try:
        val = _redis.get(key)
        if val:
            print(f"[CACHE HIT]  {key}")
            return json.loads(val)
        print(f"[CACHE MISS] {key}")
        return None
    except Exception as e:
        print(f"[CACHE ERROR] {key} → {e}")
        return None


def _cache_invalidate(*keys: str):
    if not _redis:        # ← add this guard
        return
    try:
        for key in keys:
            if key:       # ← guard against empty string keys
                _redis.delete(key)
        for k in _redis.scan_iter("issues:*"):
            _redis.delete(k)
        for k in _redis.scan_iter("resolve:*"):
            _redis.delete(k)
        print(f"[CACHE INVALIDATED] {keys or 'all issues'}")
    except Exception as e:
        print(f"[CACHE INVALIDATE ERROR] {e}")

# ── HTTP helpers ──────────────────────────────────────────────────────────────


def _get(path, params={}):
    start = time.time()
    r = httpx.get(f"{BASE}{path}", headers=HEADERS, params=params, timeout=10)
    r.raise_for_status()
    print(f"[REDMINE] GET {path} → {round(time.time()-start, 2)}s")
    return r.json()


def _post(path, body):
    start = time.time()
    r = httpx.post(f"{BASE}{path}", headers=HEADERS, json=body, timeout=10)
    r.raise_for_status()
    print(f"[REDMINE] POST {path} → {round(time.time()-start, 2)}s")
    return r.json()


def _put(path, body):
    start = time.time()
    r = httpx.put(f"{BASE}{path}", headers=HEADERS, json=body, timeout=10)
    r.raise_for_status()
    print(f"[REDMINE] PUT {path} → {round(time.time()-start, 2)}s")
    return r


def _delete(path):
    start = time.time()
    r = httpx.delete(f"{BASE}{path}", headers=HEADERS, timeout=10)
    r.raise_for_status()
    print(f"[REDMINE] DELETE {path} → {round(time.time()-start, 2)}s")

# ── READ functions (all cached) ───────────────────────────────────────────────


def list_projects():
    cached = _cache_get("projects")
    if cached:
        return cached
    result = _get("/projects.json", {"limit": 100}).get("projects", [])
    _cache_set("projects", result, CACHE_TTL["projects"])
    return result


def list_trackers():
    cached = _cache_get("trackers")
    if cached:
        return cached
    result = _get("/trackers.json").get("trackers", [])
    _cache_set("trackers", result, CACHE_TTL["trackers"])
    return result


def list_issue_statuses():
    cached = _cache_get("statuses")
    if cached:
        return cached
    result = _get("/issue_statuses.json").get("issue_statuses", [])
    _cache_set("statuses", result, CACHE_TTL["statuses"])
    return result


def list_members(project_id: str):
    key = f"members:{project_id}"
    cached = _cache_get(key)
    if cached:
        return cached
    try:
        result = _get(
            f"/projects/{project_id}/memberships.json",
            {"limit": 100}
        ).get("memberships", [])
        _cache_set(key, result, CACHE_TTL["members"])
        return result
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            return []
        raise


def list_issues(project_id=None, status="open", limit=100,
                tracker_id=None, assigned_to_id=None):
    # Build a cache key from all params
    key = f"issues:{project_id}:{status}:{limit}:{tracker_id}:{assigned_to_id}"
    cached = _cache_get(key)
    if cached:
        return cached
    params = {"status_id": status, "limit": limit}
    if project_id:
        params["project_id"] = project_id
    if tracker_id:
        params["tracker_id"] = tracker_id
    if assigned_to_id:
        params["assigned_to_id"] = assigned_to_id
    result = _get("/issues.json", params).get("issues", [])
    _cache_set(key, result, CACHE_TTL["issues"])
    return result


def get_issue(issue_id: int):
    key = f"issue:{issue_id}"
    cached = _cache_get(key)
    if cached:
        return cached
    try:
        result = _get(f"/issues/{issue_id}.json").get("issue", {})
        if result:
            _cache_set(key, result, CACHE_TTL["issue"])
        return result
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            return {}
        raise


def get_allowed_transitions(issue_id: int) -> dict:
    try:
        data = _get(f"/issues/{issue_id}.json", {"include": "allowed_statuses"})
        issue = data.get("issue", {})
        allowed = issue.get("allowed_statuses", [])
        current = issue.get("status", {})
        return {
            "current_status_id": current.get("id"),
            "current_status_name": current.get("name"),
            "allowed": allowed
        }
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            return {}
        raise


def list_users():
    cached = _cache_get("users")
    if cached:
        return cached
    try:
        result = _get("/users.json", {"limit": 100}).get("users", [])
        _cache_set("users", result, CACHE_TTL["members"])
        return result
    except httpx.HTTPStatusError:
        return []

# ── Resolver ──────────────────────────────────────────────────────────────────


def normalize(s):
    return s.lower().strip().replace("-", " ").replace("_", " ")


def resolve_project_id(name_or_id: str) -> str:
    cache_key = f"resolve:{normalize(name_or_id)}"
    cached = _cache_get(cache_key)
    if cached:
        return cached

    projects = list_projects()
    n = normalize(name_or_id)
    for p in projects:
        if (str(p["id"]) == name_or_id or
                normalize(p["identifier"]) == n or
                normalize(p["name"]) == n):
            result = str(p["id"])
            _cache_set(cache_key, result, CACHE_TTL["projects"])
            print(f"[RESOLVE] '{name_or_id}' → ID {result}")
            return result
    print(f"[RESOLVE] '{name_or_id}' not found, using as-is")
    return name_or_id

# ── WRITE functions (all invalidate cache) ────────────────────────────────────


def create_issue(project_id, subject, description="", assigned_to_id=None,
                 priority_id=2, tracker_id=1, status_id=1, due_date=None):
    body = {
        "issue": {
            "project_id": project_id,
            "subject": subject,
            "description": description,
            "priority_id": priority_id,
            "tracker_id": tracker_id,
            "status_id": status_id,
        }
    }
    if assigned_to_id:
        body["issue"]["assigned_to_id"] = assigned_to_id
    if due_date:
        body["issue"]["due_date"] = due_date
    result = _post("/issues.json", body).get("issue", {})
    _cache_invalidate()  # new issue → clear all issue list caches
    return result


def update_issue(issue_id, status_id=None, assigned_to_id=None,
                 tracker_id=None, priority_id=None, notes="", due_date=None):
    body = {"issue": {"notes": notes}}
    if status_id is not None:
        body["issue"]["status_id"] = status_id
    if assigned_to_id is not None:
        body["issue"]["assigned_to_id"] = assigned_to_id
    if tracker_id is not None:
        body["issue"]["tracker_id"] = tracker_id
    if priority_id is not None:
        body["issue"]["priority_id"] = priority_id
    if due_date is not None:
        body["issue"]["due_date"] = due_date
    try:
        _put(f"/issues/{issue_id}.json", body)
        # Invalidate this specific issue + all issue lists
        _cache_invalidate(f"issue:{issue_id}")
        return None
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            return "NOT_FOUND"
        if e.response.status_code == 422:
            errors = e.response.json().get("errors", [])
            return f"WORKFLOW_ERROR: {', '.join(errors)}"
        raise


def delete_issue(issue_id: int):
    try:
        _delete(f"/issues/{issue_id}.json")
        _cache_invalidate(f"issue:{issue_id}")
        return None
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            return "NOT_FOUND"
        raise
