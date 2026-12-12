#!/usr/bin/env python3
"""Guest-local demo apps: Anfrageeingang, CRM and Support Desk.

Runs inside the Linux guest on guest loopback; Chromium in the guest opens it.
Synthetic data only. Owns its own SQLite file (bind-mounted demo dir).
These pages are UI for people and for the executor's visible UI inputs; they
are not agent tools. ``/__harness/*`` is for the test harness only and needs
the harness token, which the copilot backend never sees.
"""

import html
import json
import os
import secrets
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

DATA = Path(os.environ.get("DEMO_DATA_DIR", "/data"))
DB = DATA / "demo.sqlite"
SEED = Path(os.environ.get("DEMO_SEED", "/opt/copilot/demo_data/seed.json"))
HARNESS_TOKEN = os.environ.get("DEMO_HARNESS_TOKEN", "")
CATEGORIES = ["Abrechnung", "Technik", "Vertragsänderung"]
LOCK = threading.Lock()
# One reversible save per app. A newer save, reset or restart invalidates the old form.
LAST_SAVE = {}
SUBMIT_MARKER = Path(os.environ.get("COPILOT_DISPATCH_LOG", "/run/copilot/dispatch.jsonl") + ".submit")


def db():
    con = sqlite3.connect(DB, timeout=10)
    con.row_factory = sqlite3.Row
    return con


def init(reset=False):
    DATA.mkdir(parents=True, exist_ok=True)
    with LOCK, db() as con:
        if reset:
            LAST_SAVE.clear()
            con.executescript("DROP TABLE IF EXISTS intake_messages; DROP TABLE IF EXISTS crm_drafts;"
                              "DROP TABLE IF EXISTS support_tickets;")
        con.executescript("""
        CREATE TABLE IF NOT EXISTS intake_messages(id TEXT PRIMARY KEY, sender TEXT, company TEXT,
            subject TEXT, body TEXT, received TEXT);
        CREATE TABLE IF NOT EXISTS crm_drafts(id TEXT PRIMARY KEY, name TEXT, company TEXT,
            concern TEXT, created_at TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')));
        CREATE TABLE IF NOT EXISTS support_tickets(id TEXT PRIMARY KEY, subject TEXT, body TEXT,
            category TEXT DEFAULT '', updated_at TEXT);
        """)
        if not con.execute("SELECT 1 FROM intake_messages LIMIT 1").fetchone():
            seed = json.loads(SEED.read_text(encoding="utf-8"))
            for i, m in enumerate(seed["intake_messages"]):
                con.execute("INSERT INTO intake_messages VALUES(?,?,?,?,?,?)",
                            (m["id"], m["sender"], m["company"], m["subject"], m["body"], f"12.12. {8 + i}:1{i}"))
            for t in seed["support_tickets"]:
                con.execute("INSERT INTO support_tickets(id,subject,body,category) VALUES(?,?,?,?)",
                            (t["id"], t["subject"], t["body"], t["category"]))


CSS = """
*{box-sizing:border-box}body{margin:0;font:15px/1.45 'DejaVu Sans',system-ui,sans-serif;background:#f4f5f7;color:#1d2433}
header{display:flex;align-items:center;gap:12px;padding:10px 18px;color:#fff}
header b{font-size:16px}header span{opacity:.8;font-size:13px}
main{padding:16px 18px}a{color:#1f5fbf;text-decoration:none}
.split{display:grid;grid-template-columns:240px 1fr;gap:14px}
.list a{display:block;padding:9px 10px;border-radius:6px;margin-bottom:4px;background:#fff;border:1px solid #dde1e7;color:#1d2433}
.list a.sel{border-color:#1f5fbf;box-shadow:0 0 0 1px #1f5fbf}.list small{display:block;color:#5b6577}
.card{background:#fff;border:1px solid #dde1e7;border-radius:8px;padding:16px}
.meta{color:#5b6577;font-size:13px;margin-bottom:8px}.body{white-space:pre-wrap;margin-top:10px}
label{display:block;font-weight:600;margin:10px 0 4px}input[type=text],textarea{width:100%;padding:8px;border:1px solid #9aa3b2;border-radius:6px;font:inherit}
textarea{height:90px}button{margin-top:14px;padding:9px 16px;border:0;border-radius:6px;background:#1f5fbf;color:#fff;font:inherit;font-weight:600;cursor:pointer}
.ok{background:#e5f5ea;border:1px solid #7cc595;padding:8px 10px;border-radius:6px;margin-bottom:12px}
table{width:100%;border-collapse:collapse;background:#fff}td,th{border-bottom:1px solid #e3e6eb;padding:6px 8px;text-align:left;font-size:13px}
.radio{display:flex;gap:16px;margin-top:6px}.radio label{font-weight:400;margin:0}.tag{font-size:12px;padding:2px 6px;border-radius:4px;background:#eef1f5}
"""


def page(title, color, app, content):
    return f"""<!doctype html><html lang="de"><head><meta charset="utf-8"><title>{html.escape(title)}</title>
<style>{CSS}</style></head><body><header style="background:{color}"><b>{app}</b><span>synthetische Demo-Daten</span></header>
<main>{content}</main><script src="/autocomplete.js"></script></body></html>"""


def e(v):
    return html.escape(v or "")


def inbox(q):
    with db() as con:
        msgs = con.execute("SELECT * FROM intake_messages ORDER BY id").fetchall()
    sel = q.get("id", [msgs[0]["id"] if msgs else ""])[0]
    items = "".join(
        f'<a class="{"sel" if m["id"] == sel else ""}" href="/inbox?id={m["id"]}">{e(m["subject"])}'
        f'<small>{e(m["sender"])} · {m["id"]}</small></a>' for m in msgs)
    m = next((m for m in msgs if m["id"] == sel), None)
    detail = "<p>Keine Nachricht ausgewählt.</p>" if not m else f"""
      <h2>{e(m["subject"])}</h2>
      <div class="meta">Anfrage {m["id"]} · eingegangen {e(m["received"])}</div>
      <div><b>Absender:</b> {e(m["sender"])}</div>
      <div><b>Firma:</b> {e(m["company"]) or "<i>nicht angegeben</i>"}</div>
      <div class="body">{e(m["body"])}</div>"""
    return page(f"Anfrageeingang – {m['id'] if m else ''}", "#3b4a63", "Anfrageeingang",
                f'<div class="split"><div class="list">{items}</div><div class="card">{detail}</div></div>')


# Match the browser's actual submit gesture against the recorder's independent
# X11 attribution. A client-side flag alone can never make a save reversible.
SUBMIT_SCRIPT = """
<script>
let gesture;
document.addEventListener("click", event => {
  if (!event.isTrusted || !event.target.closest("button[type=submit]")) return;
  gesture = {at: Math.round(performance.timeOrigin + event.timeStamp),
             trigger: event.detail ? event.screenX + "," + event.screenY : "keyboard"};
}, true);
document.addEventListener("formdata", event => {
  if (!gesture) return;
  event.formData.set("_at", gesture.at);
  event.formData.set("_trigger", gesture.trigger);
  gesture = null;
});
</script>"""


def agent_submit(form):
    try:
        at = int(form["_at"])
        if abs(time.time_ns() // 1_000_000 - at) > 2000:
            return False
        # The recorder may receive the raw event just after the browser.
        for _ in range(10):
            try:
                marker = json.loads(SUBMIT_MARKER.read_text(encoding="utf-8"))
            except FileNotFoundError:
                time.sleep(0.01)
                continue
            if (not marker.get("token") or marker["trigger"] != form["_trigger"]
                    or abs(marker["at"] - at) > 500):
                return False
            SUBMIT_MARKER.unlink()
            return True
    except (KeyError, OSError, ValueError, TypeError):
        pass
    return False


def remember(con, app, record_id, form, previous=None):
    LAST_SAVE.pop(app, None)
    if not agent_submit(form):
        return
    table = "crm_drafts" if app == "crm" else "support_tickets"
    row = con.execute(f"SELECT * FROM {table} WHERE id=?", (record_id,)).fetchone()
    LAST_SAVE[app] = (secrets.token_urlsafe(24), record_id, dict(row), previous)


def undo(app, token):
    with LOCK, db() as con:
        saved = LAST_SAVE.get(app)
        if not saved or not token.isascii() or not secrets.compare_digest(token, saved[0]):
            return None
        _, record_id, expected, previous = saved
        con.execute("BEGIN IMMEDIATE")
        table = "crm_drafts" if app == "crm" else "support_tickets"
        row = con.execute(f"SELECT * FROM {table} WHERE id=?", (record_id,)).fetchone()
        if not row or dict(row) != expected:
            return None
        if app == "crm":
            con.execute("DELETE FROM crm_drafts WHERE id=?", (record_id,))
        else:
            con.execute("UPDATE support_tickets SET category=?,updated_at=? WHERE id=?",
                        (previous["category"], previous["updated_at"], record_id))
        del LAST_SAVE[app]
        return record_id


def undo_shortcut(app, q):
    with LOCK:
        saved = LAST_SAVE.get(app)
    if not saved or saved[1] != q.get("saved", [""])[0]:
        return ""
    return f"""<script>
    document.addEventListener('keydown', event => {{
      if (event.repeat || !window.marbleMatches?.(event, "undo") || event.target.closest('input, textarea, [contenteditable]')) return;
      event.preventDefault();
      const form = document.createElement('form');
      form.method = 'post';
      form.action = '/{app}/undo';
      const token = document.createElement('input');
      token.type = 'hidden';
      token.name = 'token';
      token.value = '{saved[0]}';
      form.append(token);
      document.body.append(form);
      form.submit();
    }});
    </script>"""


def crm(q, notice=""):
    with db() as con:
        drafts = con.execute("SELECT * FROM crm_drafts ORDER BY created_at DESC, id DESC").fetchall()
    rows = "".join(f"<tr><td>{d['id']}</td><td>{e(d['name'])}</td><td>{e(d['company'])}</td>"
                   f"<td>{e((d['concern'] or '')[:60])}</td></tr>" for d in drafts) or \
        '<tr><td colspan="4">Noch keine Entwürfe.</td></tr>'
    ok = f'<div class="ok" role="status">{e(notice)}</div>' if notice else ""
    return page("CRM – Neuer Kontakt", "#0f6e5a", "CRM · Kontakte", f"""
      <div class="card">{ok}<h2>Neuer Kontakt (Entwurf)</h2>
      <form method="post" action="/crm/drafts">
        <label for="name">Name</label><input type="text" id="name" name="name" autocomplete="off">
        <label for="company">Firma</label><input type="text" id="company" name="company" autocomplete="off">
        <label for="concern">Anliegen</label><textarea id="concern" name="concern"></textarea>
        <button type="submit">Entwurf speichern</button>
      </form>{SUBMIT_SCRIPT}{undo_shortcut("crm", q)}</div>
      <h3>Gespeicherte Entwürfe</h3><table><tr><th>ID</th><th>Name</th><th>Firma</th><th>Anliegen</th></tr>{rows}</table>""")


def support(q, notice=""):
    with db() as con:
        ts = con.execute("SELECT * FROM support_tickets ORDER BY id").fetchall()
    sel = q.get("id", [ts[0]["id"] if ts else ""])[0]
    items = "".join(
        f'<a class="{"sel" if t["id"] == sel else ""}" href="/support?id={t["id"]}">{e(t["subject"])}'
        f'<small>{t["id"]} · {e(t["category"]) or "offen"}</small></a>' for t in ts)
    t = next((t for t in ts if t["id"] == sel), None)
    ok = f'<div class="ok" role="status">{e(notice)}</div>' if notice else ""
    detail = "<p>Kein Ticket.</p>" if not t else f"""{ok}
      <h2>{e(t["subject"])}</h2><div class="meta">Ticket {t["id"]} · Kategorie: <span class="tag">{e(t["category"]) or "offen"}</span></div>
      <div class="body">{e(t["body"])}</div>
      <form method="post" action="/support/assign"><input type="hidden" name="id" value="{t["id"]}">
        <fieldset style="border:0;padding:0;margin-top:14px"><legend><b>Kategorie zuordnen</b></legend><div class="radio">
        {"".join(f'<label><input type="radio" name="category" value="{c}" {"checked" if c == t["category"] else ""}> {c}</label>' for c in CATEGORIES)}
        </div></fieldset><button type="submit">Zuordnung speichern</button></form>{SUBMIT_SCRIPT}{undo_shortcut("support", q)}"""
    return page(f"Support Desk – {t['id'] if t else ''}", "#6b3fa0", "Support Desk",
                f'<div class="split"><div class="list">{items}</div><div class="card">{detail}</div></div>')


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, body, code=200, ctype="text/html; charset=utf-8"):
        b = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def redirect(self, to):
        self.send_response(303)
        self.send_header("Location", to)
        self.end_headers()

    def harness_ok(self):
        return bool(HARNESS_TOKEN) and self.headers.get("X-Harness-Token") == HARNESS_TOKEN

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path == "/autocomplete.js":
            return self.send(Path(__file__).with_name("autocomplete.js").read_text(encoding="utf-8"),
                             ctype="application/javascript")
        if u.path == "/autocomplete/settings":
            try:
                settings = json.loads((DATA / "autocomplete.json").read_text())
            except (OSError, KeyError, ValueError, TypeError):
                settings = {"delay_ms": 0}
            return self.send(json.dumps(settings), ctype="application/json")
        if u.path in ("/", "/inbox"):
            return self.send(inbox(q))
        if u.path == "/crm":
            n = q.get("saved", [""])[0]
            return self.send(crm(q, f"Entwurf gespeichert: {n}" if n else ("Rückgängig gemacht" if "undone" in q else "")))
        if u.path == "/support":
            n = q.get("saved", [""])[0]
            return self.send(support(q, f"Zuordnung gespeichert: {n}" if n else ("Rückgängig gemacht" if "undone" in q else "")))
        if u.path == "/__harness/state" and self.harness_ok():
            with db() as con:
                state = {t: [dict(r) for r in con.execute(f"SELECT * FROM {t}")]
                         for t in ("intake_messages", "crm_drafts", "support_tickets")}
            return self.send(json.dumps(state, ensure_ascii=False), ctype="application/json")
        self.send("Nicht gefunden", 404)

    def do_POST(self):
        u = urlparse(self.path)
        n = int(self.headers.get("Content-Length") or 0)
        form = {k: v[0] for k, v in parse_qs(self.rfile.read(n).decode("utf-8")).items()}
        if u.path in ("/crm/undo", "/support/undo"):
            app = u.path.split("/")[1]
            rid = undo(app, form.get("token", ""))
            if not rid:
                return self.send("Dieser Vorgang kann nicht mehr rückgängig gemacht werden.", 409)
            return self.redirect(f"/{app}?undone=1" + (f"&id={rid}" if app == "support" else ""))
        if u.path == "/crm/drafts":
            with LOCK, db() as con:
                k = con.execute("SELECT COUNT(*) FROM crm_drafts").fetchone()[0] + 1
                did = f"D-{k:04d}"
                con.execute("INSERT INTO crm_drafts(id,name,company,concern) VALUES(?,?,?,?)",
                            (did, form.get("name", "").strip(), form.get("company", "").strip(),
                             form.get("concern", "").strip()))
                remember(con, "crm", did, form)
            return self.redirect(f"/crm?saved={did}")
        if u.path == "/support/assign":
            tid, cat = form.get("id", ""), form.get("category", "")
            if cat in CATEGORIES:
                with LOCK, db() as con:
                    previous = con.execute("SELECT * FROM support_tickets WHERE id=?", (tid,)).fetchone()
                    if not previous:
                        return self.send("Kein Ticket.", 404)
                    con.execute("UPDATE support_tickets SET category=?, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') "
                                "WHERE id=?", (cat, tid))
                    remember(con, "support", tid, form, dict(previous))
            return self.redirect(f"/support?id={tid}&saved={tid}")
        if u.path == "/__harness/reset" and self.harness_ok():
            init(reset=True)
            return self.send('{"ok":true}', ctype="application/json")
        self.send("Nicht gefunden", 404)


def main():
    init()
    port = int(os.environ.get("DEMO_PORT", "8080"))
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
