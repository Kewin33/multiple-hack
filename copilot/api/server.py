"""Local HTTP API (/api/v1) + SSE + dashboard static files. Loopback only."""

from __future__ import annotations

import asyncio
import json
import secrets
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from copilot.storage.db import row

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "web" / "dist"


def build_app(core) -> FastAPI:
    app = FastAPI(title="Workflow Copilot", docs_url=None, redoc_url=None)
    store = core.store
    sessions_ok: dict[str, str] = {}  # session cookie -> csrf token
    from copilot.tasks import Tasks
    tasks = Tasks(core)

    @app.get("/api/v1/tasks")
    def history():
        return tasks.history()

    @app.post("/api/v1/tasks")
    def task(body: dict):
        try:
            if body.get("action") == "plan":
                return tasks.plan(body.get("prompt"), body.get("id"))
            return tasks.action(body.get("id"), body.get("action"))
        except ValueError as exc:
            err(400, "invalid_task", str(exc))

    def err(status, code, message="", details=None):
        raise HTTPException(status, {"error": {"code": code, "message": message or code, "details": details or {}}})

    @app.exception_handler(HTTPException)
    async def _h(request, exc):
        body = exc.detail if isinstance(exc.detail, dict) else {"error": {"code": str(exc.detail), "message": str(exc.detail)}}
        body["request_id"] = secrets.token_hex(6)
        return JSONResponse(body, status_code=exc.status_code)

    @app.middleware("http")
    async def guard(request: Request, call_next):
        host = (request.headers.get("host") or "").split(":")[0]
        if host not in ("127.0.0.1", "localhost"):
            return JSONResponse({"error": {"code": "forbidden_host"}}, status_code=403)
        path = request.url.path
        if path.startswith("/api/v1") and path != "/api/v1/auth":
            sid = request.cookies.get("copilot_session")
            if sid not in sessions_ok:
                return JSONResponse({"error": {"code": "unauthorized", "message": "Bootstrap-Link aus der CLI öffnen"}},
                                    status_code=401)
            if request.method not in ("GET", "HEAD"):
                origin = request.headers.get("origin") or ""
                if origin and not origin.startswith((f"http://127.0.0.1:{core.settings.port}",
                                                     f"http://localhost:{core.settings.port}")):
                    return JSONResponse({"error": {"code": "bad_origin"}}, status_code=403)
                if request.headers.get("x-csrf-token") != sessions_ok[sid]:
                    return JSONResponse({"error": {"code": "csrf"}}, status_code=403)
        return await call_next(request)

    @app.get("/api/v1/auth")
    def auth(code: str = ""):
        if not code or not secrets.compare_digest(code, core.bootstrap_code):
            err(401, "invalid_code")
        sid, csrf = secrets.token_urlsafe(24), secrets.token_urlsafe(16)
        sessions_ok[sid] = csrf
        resp = RedirectResponse("/", status_code=303)
        resp.set_cookie("copilot_session", sid, httponly=True, samesite="strict")
        resp.set_cookie("copilot_csrf", csrf, httponly=False, samesite="strict")
        return resp

    # -- status & sessions
    @app.get("/api/v1/status")
    def status():
        return core.status()

    @app.get("/api/v1/memory")
    def memory(q: str = "", limit: int = 200):
        return core.semantic.records(q[:200], max(1, min(limit, 1000)))

    @app.post("/api/v1/autocomplete/request")
    def request_completion():
        core.suggestions.request_completion()
        return {"ok": True}

    @app.post("/api/v1/settings/suggestions")
    async def update_suggestions(request: Request):
        try:
            return core.suggestions.update(await request.json())
        except ValueError as exc:
            err(422, "invalid_suggestion_settings", str(exc))

    @app.post("/api/v1/sessions/{sid}/pause")
    def pause(sid: str):
        core.pause(True)
        return {"status": "paused"}

    @app.post("/api/v1/sessions/{sid}/resume")
    def resume(sid: str):
        core.pause(False)
        return {"status": "observing"}

    @app.get("/api/v1/sessions/{sid}/events")
    def events(sid: str, limit: int = 200):
        rows = store.q("SELECT * FROM actions WHERE session_id=? ORDER BY seq DESC LIMIT ?", (sid, min(limit, 500)))
        gaps = store.q("SELECT * FROM events WHERE session_id=? AND type='gap' ORDER BY rowid DESC LIMIT 50", (sid,))
        return {"actions": [row(r) for r in rows][::-1], "gaps": [row(g) for g in gaps]}

    @app.get("/api/v1/artifacts/{aid}")
    def artifact(aid: str):
        a = store.one("SELECT * FROM artifacts WHERE id=?", (aid,))
        if not a:
            err(404, "unknown")
        p = core.settings.data_dir / a["path"]
        if a["availability"] != "present" or not p.exists():
            err(410, "expired")
        return FileResponse(p, media_type="image/png")

    # -- workflows & questions
    @app.get("/api/v1/workflows")
    def workflows():
        out = []
        for w in store.q("SELECT * FROM workflows ORDER BY created_at DESC"):
            d = row(w)
            d["current"] = core.memory.version(w["id"])
            out.append(d)
        return {"items": out}

    @app.get("/api/v1/workflows/{wid}/versions/{ver}")
    def wf_version(wid: str, ver: int):
        v = core.memory.version(wid, ver)
        if not v:
            err(404, "unknown")
        v["episodes"] = [row(e) for e in store.q(
            "SELECT * FROM episodes WHERE id IN (SELECT episode_id FROM workflow_evidence WHERE workflow_id=? AND version=?)",
            (wid, ver))]
        return v

    @app.post("/api/v1/workflows/{wid}/versions")
    async def correct_version(wid: str, request: Request):
        """Korrektur durch den Menschen: neue, unveränderliche Version aus einer Ausgangsversion."""
        b = await request.json()
        base = core.memory.version(wid)
        if not base:
            err(404, "unknown")
        if int(b.get("base_version", -1)) != base["version"]:
            err(409, "base_version_changed")
        data = {k: b.get(k, base.get(k)) for k in ("intent", "parameters", "steps", "preconditions",
                                                     "expected_result", "ambiguities")}
        data["rules"] = base.get("rules") or []
        data["intent_status"] = "confirmed"
        data["apps"] = base.get("app_signature")
        data["episode_ids"] = base.get("evidence_episodes")
        wf = store.one("SELECT title FROM workflows WHERE id=?", (wid,))
        _, ver = core.memory.create_version(wid, wf["title"], data, created_by="user_correction")
        return {"workflow_id": wid, "version": ver}

    @app.get("/api/v1/episodes")
    def episodes():
        return {"items": [row(e) for e in store.q("SELECT * FROM episodes ORDER BY created_at DESC LIMIT 100")]}

    @app.get("/api/v1/questions")
    def questions():
        return {"items": [row(q) for q in store.q("SELECT * FROM intent_questions ORDER BY created_at DESC LIMIT 50")]}

    @app.post("/api/v1/questions/{qid}/answer")
    async def answer(qid: str, request: Request):
        body = await request.json()
        try:
            res = core.memory.apply_answer(qid, body.get("answer", ""), int(body.get("expected_revision", -1)))
        except KeyError:
            err(404, "unknown")
        except ValueError as e:
            err(409, str(e))
        core.observer.last_call = 0  # re-evaluate soon with the confirmed rule
        return res

    # -- proposals
    @app.get("/api/v1/proposals")
    def proposals(all: int = 0):
        sql = "SELECT * FROM proposals " + ("" if all else "WHERE status='pending' ") + "ORDER BY created_at DESC LIMIT 50"
        return {"items": [row(p) for p in store.q(sql)]}

    @app.get("/api/v1/proposals/{pid}")
    def proposal(pid: str):
        p = core.approvals.get(pid)
        if not p:
            err(404, "unknown")
        return p

    @app.post("/api/v1/proposals/{pid}/approve")
    async def approve(pid: str, request: Request):
        b = await request.json()
        code, res = core.approvals.approve(pid, int(b.get("expected_revision", -1)), int(b.get("workflow_version", -1)),
                                           b.get("preview_hash", ""), b.get("idempotency_key", ""))
        if code >= 400:
            err(code, res.get("code", "error"))
        return JSONResponse(res, status_code=code)

    @app.post("/api/v1/proposals/{pid}/dismiss")
    async def dismiss(pid: str, request: Request):
        b = await request.json()
        code, res = core.approvals.dismiss(pid, b.get("kind", ""), b.get("reason", ""))
        if code >= 400:
            err(code, res.get("code", "error"))
        return res

    # -- runs
    @app.get("/api/v1/runs")
    def runs():
        return {"items": [row(r) for r in store.q("SELECT * FROM runs ORDER BY rowid DESC LIMIT 50")]}

    @app.get("/api/v1/runs/{rid}")
    def run(rid: str):
        r = row(store.one("SELECT * FROM runs WHERE id=?", (rid,)))
        if not r:
            err(404, "unknown")
        r["steps"] = [row(s) for s in store.q("SELECT * FROM run_steps WHERE run_id=? ORDER BY idx", (rid,))]
        return r

    @app.post("/api/v1/runs/{rid}/cancel")
    def cancel(rid: str):
        if not core.executor.cancel(rid):
            err(409, "not_running")
        return {"status": "cancel_requested"}

    @app.get("/api/v1/analysis")
    def analysis(all: int = 0):
        sql = "SELECT * FROM analysis_calls " + ("" if all else "WHERE session_id=? ") + "ORDER BY started_at DESC LIMIT 30"
        return {"items": [row(a) for a in store.q(sql, () if all else (core.session_id,))]}

    # -- demo control (harness side, not part of learned workflows)
    @app.post("/api/v1/demo/{action}")
    def demo(action: str):
        if action not in ("open-a", "open-b", "reset-demo", "reset-memory"):
            err(404, "unknown")
        return core.demo_control(action)

    # -- SSE
    @app.get("/api/v1/events")
    async def sse(request: Request):
        q: asyncio.Queue = asyncio.Queue(maxsize=1000)
        loop = asyncio.get_running_loop()
        last = request.headers.get("last-event-id")

        def listener(e):
            loop.call_soon_threadsafe(lambda: q.full() or q.put_nowait(e))

        store.listeners.append(listener)

        async def gen():
            try:
                if last and last.isdigit():
                    oldest = store.one("SELECT MIN(id) m FROM ui_events")
                    if oldest and oldest["m"] and int(last) < oldest["m"] - 1:
                        yield "event: resync_required\ndata: {}\n\n"
                    for r in store.q("SELECT * FROM ui_events WHERE id>? ORDER BY id LIMIT 500", (int(last),)):
                        yield f"id: {r['id']}\nevent: {r['type']}\ndata: {json.dumps(row(r), ensure_ascii=False)}\n\n"
                while True:
                    if await request.is_disconnected():
                        break
                    try:
                        e = await asyncio.wait_for(q.get(), timeout=15)
                    except asyncio.TimeoutError:
                        yield ": keepalive\n\n"
                        continue
                    idl = f"id: {e['id']}\n" if e.get("id") else ""
                    yield f"{idl}event: {e['event']}\ndata: {json.dumps(e['data'], ensure_ascii=False)}\n\n"
            finally:
                store.listeners.remove(listener)

        return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-store"})

    # -- dashboard
    if WEB.exists():
        app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        f = (WEB / path).resolve()
        if path and f.is_file() and WEB.resolve() in f.parents:
            return FileResponse(f)  # real files from web/dist (logo, fonts), not the SPA fallback
        if "." in path.rsplit("/", 1)[-1]:
            err(404, "unknown")
        idx = WEB / "index.html"
        if idx.exists():
            return FileResponse(idx)
        return JSONResponse({"error": {"code": "dashboard_not_built", "message": "cd web && npm run build"}}, 503)

    return app
