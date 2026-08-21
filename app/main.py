"""
Mock API for the Go Nimbly staffing risk case study.

Three read-only systems on one process:
  /kantata/*      projects, users, allocations, time entries, time off
  /salesforce/*   accounts, users, opportunities
  /clickup/*      members, tasks (paginated)

All data is fictional.
"""

import json
import os
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse

from .chaos import chaos_middleware

FIXTURES = Path(__file__).parent / "fixtures"


def load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


KANTATA = load("kantata.json")
SALESFORCE = load("salesforce.json")
CLICKUP = load("clickup.json")

app = FastAPI(
    title="Go Nimbly — Case Study Mock API",
    description=(
        "Read-only mock of Kantata, Salesforce and ClickUp. "
        "Requests are intermittently rate limited; this is intentional."
    ),
    version="1.0.0",
)

app.middleware("http")(chaos_middleware)

# Optional per-candidate tokens. Set CANDIDATE_TOKENS=abc,def to require one.
TOKENS = {t.strip() for t in os.getenv("CANDIDATE_TOKENS", "").split(",") if t.strip()}


@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    if not TOKENS or request.url.path in ("/", "/health", "/docs", "/openapi.json", "/redoc"):
        return await call_next(request)
    token = request.headers.get("X-Candidate-Token")
    if token not in TOKENS:
        return JSONResponse(
            status_code=401,
            content={"error": "unauthorized", "message": "Missing or invalid X-Candidate-Token."},
        )
    return await call_next(request)


@app.get("/", include_in_schema=False)
def root():
    return {
        "service": "Go Nimbly case study mock API",
        "docs": "/docs",
        "systems": ["kantata", "salesforce", "clickup"],
    }


@app.get("/health", include_in_schema=False)
def health():
    return {"status": "ok"}


# ---------------------------------------------------------------- Kantata ---

@app.get("/kantata/users", tags=["kantata"])
def kantata_users(active: Optional[bool] = None):
    rows = KANTATA["users"]
    if active is not None:
        rows = [r for r in rows if r["active"] is active]
    return {"users": rows, "count": len(rows)}


@app.get("/kantata/projects", tags=["kantata"])
def kantata_projects(status: Optional[str] = None):
    rows = KANTATA["projects"]
    if status:
        rows = [r for r in rows if r["status"].lower() == status.lower()]
    return {"projects": rows, "count": len(rows)}


@app.get("/kantata/projects/{project_id}", tags=["kantata"])
def kantata_project(project_id: str):
    for r in KANTATA["projects"]:
        if r["id"] == project_id:
            return r
    raise HTTPException(status_code=404, detail="Project not found")


@app.get("/kantata/allocations", tags=["kantata"])
def kantata_allocations(project_id: Optional[str] = None, user_id: Optional[str] = None):
    rows = KANTATA["allocations"]
    if project_id:
        rows = [r for r in rows if r["project_id"] == project_id]
    if user_id:
        rows = [r for r in rows if r["user_id"] == user_id]
    return {"allocations": rows, "count": len(rows)}


@app.get("/kantata/time_entries", tags=["kantata"])
def kantata_time_entries(
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    since: Optional[str] = Query(None, description="ISO date, inclusive"),
):
    rows = KANTATA["time_entries"]
    if project_id:
        rows = [r for r in rows if r["project_id"] == project_id]
    if user_id:
        rows = [r for r in rows if r["user_id"] == user_id]
    if since:
        rows = [r for r in rows if r["date_performed"] >= since]
    return {"time_entries": rows, "count": len(rows)}


@app.get("/kantata/time_off", tags=["kantata"])
def kantata_time_off(user_id: Optional[str] = None):
    rows = KANTATA["time_off"]
    if user_id:
        rows = [r for r in rows if r["user_id"] == user_id]
    return {"time_off": rows, "count": len(rows)}


# ------------------------------------------------------------- Salesforce ---

@app.get("/salesforce/accounts", tags=["salesforce"])
def sf_accounts():
    return {"records": SALESFORCE["accounts"], "totalSize": len(SALESFORCE["accounts"])}


@app.get("/salesforce/users", tags=["salesforce"])
def sf_users():
    return {"records": SALESFORCE["users"], "totalSize": len(SALESFORCE["users"])}


@app.get("/salesforce/opportunities", tags=["salesforce"])
def sf_opportunities(stage: Optional[str] = None, account_id: Optional[str] = None):
    rows = SALESFORCE["opportunities"]
    if stage:
        rows = [r for r in rows if r["StageName"].lower() == stage.lower()]
    if account_id:
        rows = [r for r in rows if r["AccountId"] == account_id]
    return {"records": rows, "totalSize": len(rows), "done": True}


# ---------------------------------------------------------------- ClickUp ---

PAGE_SIZE = 20


@app.get("/clickup/members", tags=["clickup"])
def clickup_members():
    return {"members": CLICKUP["members"]}


@app.get("/clickup/tasks", tags=["clickup"])
def clickup_tasks(
    page: int = Query(0, ge=0, description="Zero-indexed. 20 tasks per page."),
    list_id: Optional[str] = None,
    assignee_id: Optional[int] = None,
):
    rows = CLICKUP["tasks"]
    if list_id:
        rows = [r for r in rows if r["list"]["id"] == list_id]
    if assignee_id:
        rows = [r for r in rows if any(a["id"] == assignee_id for a in r["assignees"])]

    start = page * PAGE_SIZE
    chunk = rows[start:start + PAGE_SIZE]
    return {"tasks": chunk, "last_page": start + PAGE_SIZE >= len(rows)}
