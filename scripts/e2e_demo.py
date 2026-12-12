"""End-to-end check of both demos on the real Cua Linux desktop.

Human demonstrations are SIMULATED here: xdotool in the guest without dispatch markers,
i.e. the same XTEST path the viewer uses. This is a development test, not the
acceptance of real human runs (AC-01 needs a person in the viewer).
The harness reads demo state through the guarded harness endpoint; the copilot never does.
"""

from __future__ import annotations

import argparse
import http.cookiejar
import json
from dataclasses import replace
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import uvicorn  # noqa: E402

from copilot.api.server import build_app  # noqa: E402
from copilot.config import Settings  # noqa: E402
from copilot.core import Core  # noqa: E402
from copilot.desktop import a11y  # noqa: E402

EXPECTED = json.loads((Path(__file__).resolve().parents[1] / "tests/fixtures/expected.json").read_text(encoding="utf-8"))
SEED = json.loads((Path(__file__).resolve().parents[1] / "demo_data/seed.json").read_text(encoding="utf-8"))
LOG = []


def log(*a):
    msg = " ".join(str(x) for x in a)
    LOG.append(f"{time.strftime('%H:%M:%S')} {msg}")
    print(LOG[-1], flush=True)


class Human:
    """Simulated person at the viewer (xdotool via XTEST, no dispatch token)."""

    def __init__(self, desktop):
        self.d = desktop

    def _x(self, cmd):
        self.d.guest("sh", "-c", f"DISPLAY=:1 xdotool {cmd}")

    def focus(self, title):
        self.d.raise_window(title)
        time.sleep(0.5)

    def click_el(self, window, name, role=None):
        self.focus(window)
        hits = a11y.find(self.d.a11y_tree(), name, role)
        assert hits, f"human: '{name}' nicht gefunden in {window}"
        x, y = a11y.center(hits[0])
        self._x(f"mousemove {x} {y} sleep 0.15 click 1")
        time.sleep(0.8)

    def type(self, text):
        safe = text.replace("'", "'\"'\"'")
        self._x(f"type --delay 60 '{safe}'")
        time.sleep(0.6)

    def pause(self, s):
        time.sleep(s)


class Api:
    def __init__(self, core):
        self.base = f"http://127.0.0.1:{core.settings.port}"
        self.jar = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        try:
            self.op.open(f"{self.base}/api/v1/auth?code={core.bootstrap_code}")
        except urllib.error.HTTPError:
            pass  # redirect target is the dashboard; cookies are already set
        self.csrf = next(c.value for c in self.jar if c.name == "copilot_csrf")

    def get(self, path):
        return json.loads(self.op.open(self.base + path).read())

    def post(self, path, body):
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "X-CSRF-Token": self.csrf,
                                              "Origin": self.base})
        try:
            r = self.op.open(req)
            return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")


def wait(pred, timeout, what, step=2.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        v = pred()
        if v:
            return v
        time.sleep(step)
    raise TimeoutError(what)


def transfer(h: Human, msg_id: str):
    m = next(x for x in SEED["intake_messages"] if x["id"] == msg_id)
    h.click_el("Anfrageeingang", m["subject"], "link")
    h.pause(2.5)  # read
    h.click_el("CRM", "Name", "text")
    h.type(m["sender"])
    if m["company"]:
        h.click_el("CRM", "Firma", "text")
        h.type(m["company"])
    h.click_el("CRM", "Anliegen", "text")
    h.type(m["subject"])
    h.click_el("CRM", "Entwurf speichern", "button")
    h.pause(2.0)


def demo_a(core, api, h, results):
    log("Demo A: drei simulierte menschliche Übertragungen")
    for mid in ("A-101", "A-102", "A-103"):
        transfer(h, mid)
        log("  übertragen", mid)
        h.pause(8)
    wait(lambda: core.store.one("SELECT 1 FROM workflows WHERE status='active'"), 240, "aktiver Workflow")
    wf = core.store.one("SELECT * FROM workflows WHERE status='active'")
    v = core.memory.version(wf["id"])
    log("  Workflow", wf["id"], "v", v["version"], "Episoden", v["human_episodes"], "ausführbar", v["executor_supported"],
        v["unsupported_reason"])
    results["A_workflow"] = {"steps": v["steps"], "params": v["parameters"], "human_episodes": v["human_episodes"]}
    # AC-14: open a new record while the gate is watching
    m = next(x for x in SEED["intake_messages"] if x["id"] == "A-104")
    h.click_el("Anfrageeingang", m["subject"], "link")
    log("  A-104 geöffnet, warte auf Vorschlag")
    p = wait(lambda: core.store.one("SELECT * FROM proposals WHERE record_key='A-104'"), 240, "Vorschlag A-104")
    held = core.store.q("SELECT payload FROM ui_events WHERE type='proposal.held' AND resource_id=?", (p["id"],))
    p = wait(lambda: core.store.one("SELECT * FROM proposals WHERE id=? AND notification='notified'", (p["id"],)),
             60, "Hinweis A-104")
    prop = api.get(f"/api/v1/proposals/{p['id']}")
    log("  Vorschlag", prop["parameters"], "missing", prop["missing"], "held-Gründe", [json.loads(x["payload"]) for x in held])
    results["A_proposal"] = {"params": prop["parameters"], "missing": prop["missing"]}
    # no mutation before approval
    before = core.desktop.harness("/__harness/state")
    assert core.store.one("SELECT COUNT(*) c FROM runs")["c"] == 0
    key = uuid.uuid4().hex
    body = {"expected_revision": prop["revision"], "workflow_version": prop["version"],
            "preview_hash": prop["preview_hash"], "idempotency_key": key}
    s1, r1 = api.post(f"/api/v1/proposals/{p['id']}/approve", body)
    s2, r2 = api.post(f"/api/v1/proposals/{p['id']}/approve", body)  # double click / retry
    s3, r3 = api.post(f"/api/v1/proposals/{p['id']}/approve", {**body, "idempotency_key": uuid.uuid4().hex})
    log("  Freigabe", s1, r1.get("status"), "| Wiederholung", s2, r2.get("run_id") == r1.get("run_id"), "| neue Freigabe", s3)
    results["A_idempotency"] = {"first": s1, "repeat_same_run": r2.get("run_id") == r1.get("run_id"), "second_new": s3}
    run = wait(lambda: (lambda r: r if r["status"] not in ("queued", "running", "verifying") else None)(
        api.get(f"/api/v1/runs/{r1['run_id']}")), 180, "Lauf A-104", step=1.5)
    log("  Lauf", run["status"], run.get("verification"))
    after = core.desktop.harness("/__harness/state")
    new = [d for d in after["crm_drafts"] if d["id"] not in {x["id"] for x in before["crm_drafts"]}]
    exp = EXPECTED["crm"]["A-104"]
    ok = len(new) == 1 and new[0]["name"] == exp["name"] and new[0]["company"] == exp["company"]
    src_same = after["intake_messages"] == before["intake_messages"]
    log("  Prüfer: neue Entwürfe", new, "korrekt", ok, "Quelle unverändert", src_same)
    results["A_run"] = {"status": run["status"], "new_drafts": new, "correct": ok, "source_unchanged": src_same}
    agent_human = core.store.one("SELECT COUNT(*) c FROM episodes WHERE origin='human' AND id IN (SELECT episode_id FROM "
                                 "episode_events WHERE action_id IN (SELECT id FROM actions WHERE origin='agent'))")["c"]
    results["A_agent_not_counted"] = agent_human == 0


def demo_edges(core, api, h, results):
    """AC-02/05/14 on top of an active Demo-A workflow."""
    log("Randfälle Demo A")
    approve = lambda prop, key=None: api.post(f"/api/v1/proposals/{prop['id']}/approve", {
        "expected_revision": prop["revision"], "workflow_version": prop["version"],
        "preview_hash": prop["preview_hash"], "idempotency_key": key or uuid.uuid4().hex})
    # AC-14: open A-105, then start typing in the CRM right away -> the hint must wait
    m = next(x for x in SEED["intake_messages"] if x["id"] == "A-105")
    h.click_el("Anfrageeingang", m["subject"], "link")
    h.pause(1)
    h.click_el("CRM", "Name", "text")
    for ch in m["sender"]:
        h.type(ch)  # slow typing keeps the person active
    p = wait(lambda: core.store.one("SELECT * FROM proposals WHERE record_key='A-105'"), 120, "Vorschlag A-105")
    st = core.store.one("SELECT notification, held_reason FROM proposals WHERE id=?", (p["id"],))
    held_while_typing = st["notification"] == "held"
    log("  A-105 während des Tippens:", dict(st))
    # the person clears the field and returns to the inbox: task boundary
    h._x("key ctrl+a BackSpace")
    h.click_el("Anfrageeingang", m["subject"], "link")
    p = wait(lambda: core.store.one("SELECT * FROM proposals WHERE id=? AND notification='notified'", (p["id"],)), 60,
             "Hinweis A-105")
    time.sleep(3)
    n = core.store.one("SELECT COUNT(*) c FROM ui_events WHERE type='proposal.notified' AND resource_id=?", (p["id"],))["c"]
    reasons = [json.loads(r["payload"])["reason"] for r in core.store.q(
        "SELECT payload FROM ui_events WHERE type='proposal.held' AND resource_id=?", (p["id"],))]
    results["AC14"] = {"held_while_typing": held_while_typing, "held_reasons": reasons, "notified_count": n}
    log("  AC-14:", results["AC14"])
    # reject -> no run, no second proposal for A-105
    s, r = api.post(f"/api/v1/proposals/{p['id']}/dismiss", {"kind": "reject", "reason": "Test"})
    h.pause(12)
    again = core.store.one("SELECT COUNT(*) c FROM proposals WHERE record_key='A-105' AND status='pending'")["c"]
    runs = core.store.one("SELECT COUNT(*) c FROM runs r JOIN approvals a ON a.id=r.approval_id WHERE a.proposal_id=?",
                          (p["id"],))["c"]
    results["reject"] = {"status": s, "new_pending": again, "runs": runs}
    log("  Ablehnung:", results["reject"])
    # A-106 without company -> explicitly incomplete preview, field stays empty
    m = next(x for x in SEED["intake_messages"] if x["id"] == "A-106")
    h.click_el("Anfrageeingang", m["subject"], "link")
    p = wait(lambda: core.store.one("SELECT * FROM proposals WHERE record_key='A-106' AND notification='notified'"), 180,
             "Vorschlag A-106")
    prop = api.get(f"/api/v1/proposals/{p['id']}")
    results["A106"] = {"params": prop["parameters"], "missing": prop["missing"]}
    log("  A-106:", results["A106"])
    # human intervention during the run -> paused, no blind continuation
    before = core.desktop.harness("/__harness/state")
    s1, r1 = approve(prop)
    for _ in range(40):
        if core.store.one("SELECT 1 FROM run_steps WHERE run_id=? AND status='input_sent'", (r1["run_id"],)):
            break
        time.sleep(0.25)
    h._x("mousemove 300 600 click 1")  # the person clicks elsewhere mid-run
    run = wait(lambda: (lambda r: r if r["status"] not in ("queued", "running", "verifying") else None)(
        api.get(f"/api/v1/runs/{r1['run_id']}")), 120, "Lauf A-106", step=1)
    after = core.desktop.harness("/__harness/state")
    results["intervention"] = {"status": run["status"], "error": run.get("error"),
                               "drafts_added": len(after["crm_drafts"]) - len(before["crm_drafts"])}
    log("  Eingriff:", results["intervention"])


def demo_b(core, api, h, results):
    log("Demo B: Support Desk")
    core.open_scenario("b")
    time.sleep(2)
    plain = [("T-201", "Abrechnung"), ("T-202", "Technik"), ("T-203", "Vertragsänderung")]
    for tid, cat in plain:
        t = next(x for x in SEED["support_tickets"] if x["id"] == tid)
        h.click_el("Support Desk", t["subject"], "link")
        h.pause(2.5)
        h.click_el("Support Desk", cat, "radio")
        h.click_el("Support Desk", "Zuordnung speichern", "button")
        log("  zugeordnet", tid, cat)
        h.pause(8)
    # ambiguous: billing + login -> person hesitates; the copilot should ask
    t = next(x for x in SEED["support_tickets"] if x["id"] == "T-205")
    h.click_el("Support Desk", t["subject"], "link")
    h.pause(3)
    h.click_el("Support Desk", "Technik", "radio")
    h.click_el("Support Desk", "Zuordnung speichern", "button")
    log("  T-205 (mehrdeutig) als Technik zugeordnet")
    h.pause(6)
    wf = wait(lambda: core.store.one("SELECT * FROM workflows WHERE title LIKE '%upport%' OR id IN (SELECT workflow_id "
                                     "FROM episodes WHERE parameters LIKE '%T-20%')"), 240, "Support-Workflow")
    q = wait(lambda: core.store.one("SELECT * FROM intent_questions WHERE workflow_id=? AND status='open'", (wf["id"],)),
             240, "Rückfrage")
    log("  Rückfrage:", q["question"], q["options"])
    s, r = api.post(f"/api/v1/questions/{q['id']}/answer",
                    {"answer": EXPECTED["support_rule_billing_vs_tech"]["rule_answer"], "expected_revision": q["revision"]})
    log("  Antwort gespeichert", s, r)
    results["B_question"] = {"question": q["question"], "answer_status": s, "result": r}
    t = next(x for x in SEED["support_tickets"] if x["id"] == "T-208")
    h.click_el("Support Desk", t["subject"], "link")
    log("  T-208 geöffnet, warte auf Vorschlag")
    p = wait(lambda: core.store.one("SELECT * FROM proposals WHERE record_key='T-208' AND status='pending'"), 300,
             "Vorschlag T-208")
    p = wait(lambda: core.store.one("SELECT * FROM proposals WHERE id=? AND notification='notified'", (p["id"],)), 60,
             "Hinweis T-208")
    prop = api.get(f"/api/v1/proposals/{p['id']}")
    log("  Vorschlag", prop["parameters"], prop["rationale"])
    s1, r1 = api.post(f"/api/v1/proposals/{p['id']}/approve",
                      {"expected_revision": prop["revision"], "workflow_version": prop["version"],
                       "preview_hash": prop["preview_hash"], "idempotency_key": uuid.uuid4().hex})
    run = wait(lambda: (lambda r: r if r["status"] not in ("queued", "running", "verifying") else None)(
        api.get(f"/api/v1/runs/{r1['run_id']}")), 180, "Lauf T-208", step=1.5)
    state = core.desktop.harness("/__harness/state")
    cat = next(x["category"] for x in state["support_tickets"] if x["id"] == "T-208")
    ok = cat == EXPECTED["support_rule_billing_vs_tech"]["T-208"]
    log("  Lauf", run["status"], "Kategorie", cat, "korrekt", ok)
    results["B_run"] = {"status": run["status"], "category": cat, "correct": ok, "params": prop["parameters"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["a", "b", "edges"])
    a = ap.parse_args()
    core = Core(replace(Settings.load(), desktop_kind="docker"))
    results = {}
    try:
        core.start(open_viewer=False)
        server = uvicorn.Server(uvicorn.Config(build_app(core), host="127.0.0.1", port=core.settings.port,
                                               log_level="warning"))
        threading.Thread(target=server.run, daemon=True).start()
        time.sleep(1.5)
        core.desktop.harness("/__harness/reset", "POST")
        core.demo_control("reset-memory")
        core.desktop.guest("sh", "-c", "pkill -f '[c]opilot-profile' || true")
        time.sleep(1.5)
        core.open_scenario("a")
        time.sleep(3)
        api = Api(core)
        h = Human(core.desktop)
        if a.only in (None, "a", "edges"):
            demo_a(core, api, h, results)
        if a.only in (None, "edges"):
            demo_edges(core, api, h, results)
        if a.only in (None, "b"):
            demo_b(core, api, h, results)
    except Exception as e:
        results["error"] = f"{type(e).__name__}: {e}"
        log("FEHLER", results["error"])
    finally:
        results["analysis_calls"] = [dict(r) for r in core.store.q(
            "SELECT status,duration_s,input_tokens,output_tokens,images,actions,error FROM analysis_calls")]
        results["frames"] = core.capture.status() if core.capture else {}
        out = core.settings.data_dir / "e2e"
        out.mkdir(exist_ok=True)
        (out / "result.json").write_text(json.dumps(results, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        (out / "log.txt").write_text("\n".join(LOG), encoding="utf-8")
        core.stop()


if __name__ == "__main__":
    main()
