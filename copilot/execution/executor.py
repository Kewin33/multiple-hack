"""Desktop executor: runs exactly one approved, frozen plan through visible UI input.

Only this worker dispatches input (with dispatch tokens). Before each mutation it
checks cancellation, human intervention and the bound context; afterwards it
verifies the visible result. Unknown outcomes are never retried blindly.
"""

from __future__ import annotations

import threading
import time

from copilot.desktop import a11y
from copilot.storage.db import Store, dumps, now_iso, row


class Paused(Exception):
    pass


class Failed(Exception):
    pass


class Executor:
    def __init__(self, store: Store, desktop, capture, desktop_info):
        self.store = store
        self.desktop = desktop
        self.capture = capture
        self.desktop_info = desktop_info
        self.stop_flag = threading.Event()
        self.current: str | None = None
        self.cancel_requested: set[str] = set()

    def loop(self):
        while not self.stop_flag.is_set():
            claimed = None
            with self.store.tx():  # claim atomically; never two desktop runs at once
                if not self.store.one("SELECT 1 FROM runs WHERE status IN ('running','verifying')"):
                    r = self.store.one("SELECT * FROM runs WHERE status='queued' ORDER BY rowid LIMIT 1")
                    if r:
                        self.store.x("UPDATE runs SET status='running', started_at=? WHERE id=?", (now_iso(), r["id"]))
                        self.store.ui_event("run.updated", r["id"], {"status": "running"})
                        claimed = row(r)
            if claimed:
                self.run(claimed)
            time.sleep(0.3)

    def cancel(self, run_id: str) -> bool:
        r = self.store.one("SELECT status FROM runs WHERE id=?", (run_id,))
        if not r or r["status"] not in ("queued", "running", "verifying"):
            return False
        self.cancel_requested.add(run_id)
        if r["status"] == "queued":
            self._finish(run_id, "cancelled", {"reason": "vor Start abgebrochen"})
        return True

    # -- helpers
    def _step(self, run_id, idx, step, status, result=None, token=None):
        with self.store.tx():
            self.store.x("INSERT INTO run_steps(run_id,idx,dispatch_token,action,target,status,started_at,ended_at,result) "
                         "VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(run_id,idx) DO UPDATE SET status=excluded.status, "
                         "ended_at=excluded.ended_at, result=excluded.result, dispatch_token=COALESCE(excluded.dispatch_token,"
                         " run_steps.dispatch_token)",
                         (run_id, idx, token, step.get("op"), dumps(step.get("target") or step.get("window") or ""),
                          status, now_iso(), now_iso() if status not in ("pending", "dispatched") else None,
                          dumps(result or {})))
            self.store.ui_event("step.updated", run_id, {"idx": idx, "op": step.get("op"), "status": status,
                                                         "result": result or {}})

    def _finish(self, run_id, status, verification=None, error=None):
        with self.store.tx():
            self.store.x("UPDATE runs SET status=?, ended_at=?, verification=?, error=? WHERE id=?",
                         (status, now_iso(), dumps(verification or {}), error, run_id))
            self.store.ui_event("run.updated", run_id, {"status": status, "error": error, "verification": verification})

    def _guard(self, run_id, started_mono, proposal):
        if run_id in self.cancel_requested:
            raise Paused("cancelled")
        if self.capture.last_human_input > started_mono:
            raise Paused("Menschlicher Eingriff während des Laufs – angehalten vor der nächsten Eingabe")
        if self.desktop_info()["epoch"] != proposal["epoch"]:
            raise Paused("Desktop-Epoche geändert")

    def _tree_for(self, window: str):
        if window and not self.desktop.raise_window(window):
            raise Paused(f"Zielfenster '{window}' nicht gefunden")
        time.sleep(0.4)
        tree = self.desktop.a11y_tree()
        name = a11y.window_name(tree)
        if window and window.lower() not in name.lower():
            raise Paused(f"Fokus liegt auf '{name}', erwartet '{window}'")
        return tree

    def _locate(self, step):
        tgt = step.get("target") or {}
        tree = self._tree_for(step.get("window", ""))
        hits = a11y.find(tree, tgt.get("name", ""), tgt.get("role"))
        if not hits:
            hits = a11y.find(tree, tgt.get("name", ""))
        if len(hits) != 1:
            raise Paused(f"Ziel '{tgt.get('name')}' nicht eindeutig gefunden ({len(hits)} Treffer)")
        return hits[0]

    def _dispatch(self, run_id, idx, step, op, *args):
        r = self.desktop.dispatch(op, *args)
        if r.get("exit") != 0:
            self._step(run_id, idx, step, "unverified", {"dispatch": r}, token=r.get("token"))
            raise Failed(f"Eingabe nicht bestätigt ({op}): {r.get('output')}")
        return r

    # -- run
    def run(self, run: dict):
        run_id = run["id"]
        self.current = run_id
        plan = run["plan"] if isinstance(run["plan"], list) else []
        appr = self.store.one("SELECT proposal_id FROM approvals WHERE id=?", (run["approval_id"],))
        proposal = row(self.store.one("SELECT * FROM proposals WHERE id=?", (appr["proposal_id"],)))
        started = time.monotonic()
        typed = []
        try:
            # bound context: the approved record must still be the one on screen
            src = (proposal.get("target_context") or {}).get("source_title") or ""
            key = proposal.get("record_key") or ""
            self._guard(run_id, started, proposal)
            tree = self.desktop.a11y_tree() if not src else self._tree_for(src.split(" – ")[0] or src)
            if key and key not in a11y.visible_text(tree, 20000) + a11y.window_name(tree):
                raise Paused(f"Datensatz {key} ist nicht mehr geöffnet – kein Lauf auf anderem Ziel")
            for idx, step in enumerate(plan):
                op = step.get("op")
                if step.get("skip"):
                    self._step(run_id, idx, step, "skipped", {"reason": step["skip"]})
                    continue
                if op == "verify":
                    continue
                self._guard(run_id, started, proposal)
                self._step(run_id, idx, step, "pending")
                if op == "focus_window":
                    self._tree_for(step.get("window", ""))
                    self._step(run_id, idx, step, "verified", {"window": step.get("window")})
                elif op in ("click", "select_option"):
                    el = self._locate(step)
                    x, y = a11y.center(el)
                    self._guard(run_id, started, proposal)
                    r = self._dispatch(run_id, idx, step, "click", x, y)
                    self._step(run_id, idx, step, "input_sent", {"x": x, "y": y, "element": el["name"]}, token=r["token"])
                elif op == "type_text":
                    el = self._locate(step)
                    x, y = a11y.center(el)
                    self._guard(run_id, started, proposal)
                    r = self._dispatch(run_id, idx, step, "click", x, y)
                    self._dispatch(run_id, idx, step, "hotkey", "ctrl+a")
                    r = self._dispatch(run_id, idx, step, "type", step.get("text", ""))
                    typed.append(step.get("text", ""))
                    # confirm the field now holds the text (visible UI state)
                    time.sleep(0.6)
                    after = a11y.find(self.desktop.a11y_tree(), (step.get("target") or {}).get("name", ""),
                                      (step.get("target") or {}).get("role"))
                    ok = bool(after) and step.get("text", "") in (after[0].get("value") or "")
                    self._step(run_id, idx, step, "verified" if ok else "unverified",
                               {"element": el["name"], "value_seen": after[0].get("value") if after else None},
                               token=r["token"])
                    if not ok:
                        raise Failed(f"Feld '{el['name']}' enthält den Text nicht")
                elif op == "key":
                    r = self._dispatch(run_id, idx, step, "key", step.get("keys", ""))
                    self._step(run_id, idx, step, "input_sent", {}, token=r["token"])
            # verification of the business result
            with self.store.tx():
                self.store.x("UPDATE runs SET status='verifying' WHERE id=?", (run_id,))
                self.store.ui_event("run.updated", run_id, {"status": "verifying"})
            checks = [s for s in plan if s.get("op") == "verify"]
            result = self._verify(checks, typed + [s.get("target", {}).get("name", "") for s in plan
                                                   if s.get("op") == "select_option"])
            for idx, step in enumerate(plan):
                if step.get("op") == "verify":
                    self._step(run_id, idx, step, "verified" if result["ok"] else "unverified", result)
            self._finish(run_id, "succeeded" if result["ok"] else "unverified", result)
        except Paused as p:
            self._finish(run_id, "cancelled" if str(p) == "cancelled" else "paused", {"reason": str(p)}, str(p))
        except Failed as f:
            self._finish(run_id, "unverified", {"reason": str(f)}, str(f))
        except Exception as e:
            self._finish(run_id, "failed", {"reason": str(e)}, str(e)[:300])
        finally:
            self.current = None
            self.cancel_requested.discard(run_id)

    def _verify(self, checks: list, values: list[str]) -> dict:
        deadline = time.time() + 8
        missing = []
        while time.time() < deadline:
            missing = []
            for c in checks:
                tree = self._tree_for(c.get("window", "")) if c.get("window") else self.desktop.a11y_tree()
                text = a11y.visible_text(tree, 50000)
                if c.get("expect_text") and c["expect_text"].lower() not in text.lower():
                    missing.append(c["expect_text"])
                for v in values:
                    if v and v.split("\n")[0][:40].lower() not in text.lower():
                        missing.append(v[:40])
            if not missing:
                return {"ok": True, "checked": [c.get("expect_text") for c in checks], "values": values}
            time.sleep(1)
        return {"ok": False, "missing": missing}
