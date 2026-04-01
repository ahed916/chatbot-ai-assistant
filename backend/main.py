from supervisor import run_supervisor
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from typing import List, Dict
from dotenv import load_dotenv
import time
import asyncio
import json
load_dotenv()

app = FastAPI(title="RedMind Chat API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:8080"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    messages: List[Dict[str, str]] = Field(...)


class ChatResponse(BaseModel):
    reply: str
    model: str


# ── Regular endpoint (kept as fallback) ──────────────────────────────────────
@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    start = time.time()
    try:
        history = req.messages[:-1]
        user_input = req.messages[-1]["content"]
        reply = await asyncio.get_event_loop().run_in_executor(
            None, run_supervisor, user_input, history
        )
        elapsed = round(time.time() - start, 2)
        print(f"[TIMING] Response generated in {elapsed}s")
        return ChatResponse(reply=reply, model="redmind-supervisor-v1")
    except Exception as e:
        print(f"[ERROR] {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ── Streaming endpoint (primary) ──────────────────────────────────────────────
@app.post("/chat/stream")
async def chat_stream(req: ChatRequest):
    async def generate():
        start = time.time()
        try:
            history = req.messages[:-1]
            user_input = req.messages[-1]["content"]
            loop = asyncio.get_event_loop()
            reply = await loop.run_in_executor(
                None, run_supervisor, user_input, history
            )
            elapsed = round(time.time() - start, 2)
            print(f"[TIMING] Stream response generated in {elapsed}s")

            words = reply.split(" ")
            for i, word in enumerate(words):
                chunk = word + (" " if i < len(words) - 1 else "")
                yield f"data: {json.dumps({'token': chunk})}\n\n"
                await asyncio.sleep(0.015)
            yield "data: [DONE]\n\n"

        except Exception as e:
            print(f"[ERROR] {e}")
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache",
                                      "X-Accel-Buffering": "no"})


# ── Stats endpoint for future dashboard ──────────────────────────────────────
@app.get("/stats")
async def stats():
    import redmine as rm
    try:
        all_issues = rm.list_issues(status="*", limit=100)
        projects = rm.list_projects()

        from datetime import date
        today = date.today().isoformat()

        by_status: Dict[str, int] = {}
        by_tracker: Dict[str, int] = {}
        by_project: Dict[str, int] = {}
        overdue = 0

        for i in all_issues:
            s = i["status"]["name"]
            t = i.get("tracker", {}).get("name", "Unknown")
            p = i.get("project", {}).get("name", "Unknown")
            by_status[s] = by_status.get(s, 0) + 1
            by_tracker[t] = by_tracker.get(t, 0) + 1
            by_project[p] = by_project.get(p, 0) + 1
            if (i.get("due_date") and i["due_date"] < today
                    and not i["status"].get("is_closed")):
                overdue += 1

        return {
            "total_issues": len(all_issues),
            "total_projects": len(projects),
            "overdue": overdue,
            "by_status": by_status,
            "by_tracker": by_tracker,
            "by_project": by_project,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health():
    import redmine as rm
    redis_ok = False
    redmine_ok = False
    try:
        rm._redis.ping()
        redis_ok = True
    except Exception:
        pass
    try:
        rm.list_projects()
        redmine_ok = True
    except Exception:
        pass
    return {
        "status": "ok",
        "redis": "connected" if redis_ok else "disconnected",
        "redmine": "connected" if redmine_ok else "disconnected",
    }
