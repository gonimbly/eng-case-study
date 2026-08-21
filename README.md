# Go Nimbly — Case Study Mock API

A read-only mock of three systems we use in delivery: **Kantata**, **Salesforce**, and **ClickUp**. All data is fictional.

This exists so you can spend your time on the interesting problem instead of on authentication.

---

## Running it

Either use the hosted instance we sent you, or run it locally:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The virtualenv is not optional on most recent Python installs (Homebrew, Debian): a
bare `pip install` fails with `externally-managed-environment`. Tested on 3.12 and 3.14.

Interactive docs at **http://localhost:8000/docs**. There is also an unlisted
`GET /health` — it returns `{"status": "ok"}` and is exempt from both auth and
failure injection, so it is a safe liveness check.

With Docker:

```bash
docker build -t gn-case-study . && docker run -p 8000:8000 gn-case-study
```

---

## Two things to know

**1. The data is messy on purpose.** It reflects the kind of inconsistency you meet on day one of a real engagement — the same person may not look the same in all three systems, and not every record is internally consistent. Handling that, or explicitly documenting the mess you chose *not* to handle, is part of the exercise.

**2. The API is unreliable on purpose.** Requests are intermittently rate limited (`429`), and one endpoint fails harder than the others. This is not a bug in the stub. There is also a small amount of injected latency — 50–350 ms, uniformly random, on every request.

The flaky endpoint is `GET /kantata/time_entries`, which returns a `500` roughly 30% of the time. It is also the largest collection, so it is the one you most need to get right.

A `429` carries a `Retry-After` header (1–3 seconds). Honouring it is cheaper than guessing.

If you need a clean run while debugging your own code, set `CHAOS_ENABLED=false` — but your submission should assume the API is unreliable, because it is.

---

## Endpoints

### Kantata — projects, people, allocations, hours

| Endpoint | Query params |
|---|---|
| `GET /kantata/users` | `active` |
| `GET /kantata/projects` | `status` |
| `GET /kantata/projects/{project_id}` | — |
| `GET /kantata/allocations` | `project_id`, `user_id` |
| `GET /kantata/time_entries` | `project_id`, `user_id`, `since` |
| `GET /kantata/time_off` | `user_id` |

Each collection endpoint returns `{"<collection>": [...], "count": n}` — so `/kantata/users`
returns a `users` key, `/kantata/allocations` an `allocations` key, and so on. The single-project
endpoint is the exception: it returns the bare object, or a `404`. Fields are `snake_case`,
IDs are prefixed strings (`u_10024`, `p_5001`), dates are plain ISO (`2026-08-19`).

### Salesforce — pipeline

| Endpoint | Query params |
|---|---|
| `GET /salesforce/accounts` | — |
| `GET /salesforce/users` | — |
| `GET /salesforce/opportunities` | `stage`, `account_id` |

Responses use Salesforce-style envelopes (`records`, `totalSize`) and field names.

### ClickUp — in-flight tasks

| Endpoint | Query params |
|---|---|
| `GET /clickup/members` | — |
| `GET /clickup/tasks` | `page`, `list_id`, `assignee_id` |

`GET /clickup/tasks` is **paginated** — 20 per page, zero-indexed, with a `last_page` boolean in the response. Filters apply *before* paging, so `last_page` reflects the filtered set.

ClickUp keeps its own conventions, and they are not the other two systems': member `id` is an
**integer**, not a string; `status` and `list` are nested objects (`status.status`, `list.name`);
`due_date` and `date_created` are **epoch milliseconds as strings**; and `time_estimate` is
milliseconds (`14400000` = 4 hours).

---

## Auth

If we sent you a token, pass it on every request:

```
X-Candidate-Token: <your-token>
```

If we didn't, the API is open and you can ignore this.

`/`, `/health`, `/docs`, `/openapi.json` and `/redoc` are always reachable without a token.
A missing or wrong token gets a `401`, not a `403`.

---

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `CHAOS_ENABLED` | `true` | Master switch for failure injection |
| `RATE_LIMIT_PROBABILITY` | `0.125` | Chance of a `429` on any request |
| `TIME_ENTRIES_ERROR_RATE` | `0.30` | Chance of a `500` on the flaky endpoint |
| `CANDIDATE_TOKENS` | *(empty)* | Comma-separated; empty means no auth |
| `PORT` | `8000` | Listen port — read by the Dockerfile only; locally, pass `--port` to uvicorn |

---

## Questions

If something about the stub itself seems broken — as opposed to deliberately messy — email us. Asking is never held against you.
