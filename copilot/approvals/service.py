"""Proposals, the notification gate (Melde-Gate) and per-run approvals.

Workflow = recipe, proposal = one concrete next run, run = its frozen execution.
High confidence never replaces approval; the observer can only suggest.
"""

from __future__ import annotations

import hashlib
import threading
import time

from copilot.memory.workflows import PARAM_RE
from copilot.storage.db import Store, dumps, new_id, now_iso, row

PROPOSAL_TTL_S = 20 * 60


def sha(v) -> str:
    return hashlib.sha256(dumps(v).encode()).hexdigest()[:24]


def instantiate(steps: list, params: dict) -> list:
    def sub(v):
        if isinstance(v, str):
            return PARAM_RE.sub(lambda m: str(params.get(m.group(1), "") or ""), v)
        if isinstance(v, dict):
            return {k: sub(x) for k, x in v.items()}
        if isinstance(v, list):
            return [sub(x) for x in v]
        return v

    plan = []
    for s in steps:
        refs = PARAM_RE.findall(dumps(s))
        step = sub(s)
        if s.get("op") == "type_text" and refs and not any(params.get(r) for r in refs):
            step["skip"] = "Wert fehlt – Feld bleibt leer"
        plan.append(step)
    return plan


class Approvals:
    def __init__(self, store: Store, memory, settings, desktop_info):
        self.store = store
        self.memory = memory
        self.settings = settings
        self.desktop_info = desktop_info  # callable -> {"desktop_id", "epoch"}

    # -- proposals
    def create(self, session_id: str, workflow_id: str, version: int, params: dict, record_key: str,
               source_title: str, source_text: str, rationale: str, evidence: list, missing: list) -> tuple[str | None, str]:
        v = self.memory.version(workflow_id, version)
        wf = self.store.one("SELECT * FROM workflows WHERE id=?", (workflow_id,))
        if not v or not wf:
            return None, "unknown_workflow"
        if version != wf["current_version"]:
            return None, "outdated_version"
        if v["human_episodes"] < self.settings.min_human_episodes:
            return None, f"too_few_human_episodes ({v['human_episodes']}/{self.settings.min_human_episodes})"
        if not v["executor_supported"]:
            return None, "unsupported_step: " + (v["unsupported_reason"] or "")
        if not record_key:
            return None, "record_key_missing"
        dup = self.store.one("SELECT id,status FROM proposals WHERE workflow_id=? AND record_key=? AND status IN "
                             "('pending','consumed')", (workflow_id, record_key))
        if dup:
            return None, f"duplicate ({dup['status']})"
        if self.store.one("SELECT 1 FROM suppressions WHERE kind='reject' AND workflow_id=? AND version=? AND record_key=?",
                          (workflow_id, version, record_key)):
            return None, "rejected_before"
        declared = {p["name"]: p for p in v["parameters"] or []}
        clean, missing = {}, list(missing or [])
        src = (source_text or "").lower()
        for name, p in declared.items():
            val = (params.get(name) or "").strip() if isinstance(params.get(name), str) else params.get(name)
            if not val:
                if name not in missing:
                    missing.append(name)
                clean[name] = ""
                continue
            if p.get("source", "screen") != "rule" and src and str(val).lower() not in src:
                # taken from the source, not invented: value must be visible there
                return None, f"value_not_visible: {name}={val!r}"
            clean[name] = val
        unknown = set(params) - set(declared)
        if unknown:
            return None, f"unknown_parameters: {sorted(unknown)}"
        plan = instantiate(v["steps"], clean)
        info = self.desktop_info()
        fingerprint = sha({"epoch": info["epoch"], "record": record_key, "source": source_title})
        preview_hash = sha({"wf": workflow_id, "v": version, "params": clean, "plan": plan, "fp": fingerprint})
        pid = new_id("pr")
        with self.store.tx():
            self.store.x(
                "INSERT INTO proposals(id,workflow_id,version,session_id,desktop_id,epoch,parameters,target_context,plan,"
                "context_fingerprint,preview_hash,expires_at,status,notification,held_reason,record_key,rationale,evidence,"
                "missing,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (pid, workflow_id, version, session_id, info["desktop_id"], info["epoch"], dumps(clean),
                 dumps({"source_title": source_title, "record_key": record_key}), dumps(plan), fingerprint,
                 preview_hash, time.time() + PROPOSAL_TTL_S, "pending", "held", "new", record_key, rationale,
                 dumps(evidence or []), dumps(missing), now_iso()))
            self.store.ui_event("proposal.created", pid, {"record_key": record_key, "workflow_id": workflow_id})
        return pid, "accepted"

    def get(self, pid: str) -> dict | None:
        p = row(self.store.one("SELECT * FROM proposals WHERE id=?", (pid,)))
        if p:
            p["workflow"] = row(self.store.one("SELECT * FROM workflows WHERE id=?", (p["workflow_id"],)))
            p["workflow_version"] = self.memory.version(p["workflow_id"], p["version"])
        return p

    def expire(self):
        with self.store.tx():
            for p in self.store.q("SELECT id FROM proposals WHERE status='pending' AND expires_at < ?", (time.time(),)):
                self.store.x("UPDATE proposals SET status='stale', revision=revision+1 WHERE id=?", (p["id"],))
                self.store.ui_event("proposal.stale", p["id"], {"reason": "expired"})

    def mark_stale_for_epoch(self, epoch: str):
        with self.store.tx():
            for p in self.store.q("SELECT id FROM proposals WHERE status='pending' AND epoch!=?", (epoch,)):
                self.store.x("UPDATE proposals SET status='stale', revision=revision+1 WHERE id=?", (p["id"],))
                self.store.ui_event("proposal.stale", p["id"], {"reason": "new_desktop_epoch"})

    def approve(self, pid: str, expected_revision: int, workflow_version: int, preview_hash: str,
                idempotency_key: str) -> tuple[int, dict]:
        req_hash = sha({"pid": pid, "rev": expected_revision, "v": workflow_version, "h": preview_hash})
        with self.store.tx():
            prev = self.store.one("SELECT * FROM approvals WHERE idempotency_key=?", (idempotency_key,))
            if prev:
                if prev["request_hash"] != req_hash:
                    return 409, {"code": "idempotency_conflict"}
                run = self.store.one("SELECT id,status FROM runs WHERE approval_id=?", (prev["id"],))
                return 202, {"approval_id": prev["id"], "run_id": run["id"], "status": run["status"], "replayed": True}
            p = self.store.one("SELECT * FROM proposals WHERE id=?", (pid,))
            if not p:
                return 404, {"code": "unknown"}
            if p["status"] == "consumed":
                return 409, {"code": "already_approved"}
            if p["status"] != "pending":
                return 409, {"code": f"proposal_{p['status']}"}
            if p["expires_at"] < time.time():
                return 410, {"code": "expired"}
            if p["revision"] != expected_revision or p["preview_hash"] != preview_hash or p["version"] != workflow_version:
                return 409, {"code": "stale_preview"}
            wf = self.store.one("SELECT current_version FROM workflows WHERE id=?", (p["workflow_id"],))
            if wf["current_version"] != p["version"]:
                return 409, {"code": "workflow_changed"}
            info = self.desktop_info()
            if info["epoch"] != p["epoch"]:
                return 409, {"code": "desktop_epoch_changed"}
            aid, rid = new_id("ap"), new_id("run")
            self.store.x("INSERT INTO approvals VALUES(?,?,?,?,?,?,?)",
                         (aid, pid, preview_hash, now_iso(), idempotency_key, req_hash, now_iso()))
            self.store.x("UPDATE proposals SET status='consumed', revision=revision+1 WHERE id=?", (pid,))
            self.store.x("INSERT INTO runs(id,approval_id,session_id,plan,status,started_at) VALUES(?,?,?,?,?,?)",
                         (rid, aid, p["session_id"], p["plan"], "queued", None))
            self.store.ui_event("run.updated", rid, {"status": "queued", "proposal_id": pid})
        return 202, {"approval_id": aid, "run_id": rid, "status": "queued"}

    def dismiss(self, pid: str, kind: str, reason: str = "") -> tuple[int, dict]:
        if kind not in ("later", "reject"):
            return 422, {"code": "invalid_kind"}
        with self.store.tx():
            p = self.store.one("SELECT * FROM proposals WHERE id=?", (pid,))
            if not p:
                return 404, {"code": "unknown"}
            if p["status"] != "pending":
                return 409, {"code": f"proposal_{p['status']}"}
            self.store.x("UPDATE proposals SET status='dismissed', dismiss_reason=?, notification=?, revision=revision+1 "
                         "WHERE id=?", (f"{kind}: {reason}".strip(": "), "snoozed" if kind == "later" else "suppressed", pid))
            self.store.x("INSERT INTO suppressions VALUES(?,?,?,?,?,?)",
                         (kind, p["workflow_id"], p["version"], p["session_id"], p["record_key"], now_iso()))
            self.store.ui_event("proposal.dismissed", pid, {"kind": kind})
        return 200, {"status": "dismissed", "kind": kind}

    def suppressed(self, workflow_id, version, session_id, record_key) -> str | None:
        if self.store.one("SELECT 1 FROM suppressions WHERE kind='later' AND workflow_id=? AND version=? AND session_id=?",
                          (workflow_id, version, session_id)):
            return "snoozed"
        if self.store.one("SELECT 1 FROM suppressions WHERE kind='reject' AND workflow_id=? AND version=? AND record_key=?",
                          (workflow_id, version, record_key)):
            return "rejected"
        return None


class Gate:
    """Deterministic notification gate: help between tasks, stay quiet within one."""

    def __init__(self, store: Store, capture, approvals: Approvals, settings, notifier=None, suggestions=None):
        self.suggestions = suggestions
        self.store = store
        self.capture = capture
        self.approvals = approvals
        self.settings = settings
        self.notifier = notifier
        self.stop_flag = threading.Event()

    def reason(self, kind: str, item) -> str | None:
        now = time.monotonic()
        if self.store.one("SELECT 1 FROM runs WHERE status IN ('queued','running','verifying')"):
            return "run_active"
        if kind == "proposal":
            s = self.approvals.suppressed(item["workflow_id"], item["version"], item["session_id"], item["record_key"])
            if s:
                return s
            other = self.store.one("SELECT 1 FROM proposals WHERE status='pending' AND notification='notified' AND id!=?",
                                   (item["id"],))
            if other:
                return "other_hint_visible"
        else:
            if self.store.one("SELECT 1 FROM proposals WHERE status='pending' AND notification='notified'"):
                return "other_hint_visible"
        idle = self.suggestions.values["workflow_idle_s"] if self.suggestions else self.settings.quiet_input_s
        if self.capture.last_human_input and now - self.capture.last_human_input < idle:
            return "user_active"
        if self.capture.last_unknown_input and now - self.capture.last_unknown_input < 10:
            return "uncertain_boundary"
        recent_gap = self.store.one("SELECT 1 FROM events WHERE type='gap' AND received_at > ?",
                                    (time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - 10)),))
        if recent_gap:
            return "uncertain_boundary"
        last = self.store.q("SELECT kind, target, origin FROM actions WHERE session_id=? AND origin='human' AND kind IN "
                            "('click','type_text','key') ORDER BY seq DESC LIMIT 1",
                            (getattr(self.capture, "session_id", None),))
        if last:
            a = row(last[0])
            tgt = a.get("target") or {}
            if a["kind"] == "type_text" or (a["kind"] == "click" and tgt.get("role") in ("text_field", "entry", "text")):
                return "mid_episode"
        return None

    def tick(self):
        if getattr(self.capture, "paused", False):
            return
        for p in self.store.q("SELECT * FROM proposals WHERE status='pending' AND notification='held'"):
            r = self.reason("proposal", p)
            if r is None:
                with self.store.tx():
                    self.store.x("UPDATE proposals SET notification='notified', held_reason=NULL WHERE id=?", (p["id"],))
                    self.store.ui_event("proposal.notified", p["id"], {"record_key": p["record_key"]})
                if self.notifier:
                    self.notifier("Wiederkehrender Ablauf erkannt — Vorschlag im Copilot-Dashboard ansehen "
                                  f"({p['record_key']})")
            elif r != p["held_reason"]:
                with self.store.tx():
                    self.store.x("UPDATE proposals SET held_reason=? WHERE id=?", (r, p["id"]))
                    self.store.ui_event("proposal.held", p["id"], {"reason": r, "record_key": p["record_key"]})
        for q in self.store.q("SELECT * FROM intent_questions WHERE status='open' AND notified=0"):
            r = self.reason("question", q)
            if r is None:
                with self.store.tx():
                    self.store.x("UPDATE intent_questions SET notified=1, held_reason=NULL WHERE id=?", (q["id"],))
                    self.store.ui_event("question.notified", q["id"], {})
                if self.notifier:
                    self.notifier("Rückfrage zu einem erkannten Ablauf — im Copilot-Dashboard beantworten")
            elif r != q["held_reason"]:
                with self.store.tx():
                    self.store.x("UPDATE intent_questions SET held_reason=? WHERE id=?", (r, q["id"]))
                    self.store.ui_event("question.held", q["id"], {"reason": r})

    def loop(self):
        while not self.stop_flag.is_set():
            try:
                self.approvals.expire()
                self.tick()
            except Exception:
                pass
            time.sleep(0.5)
