"""Workflow memory: immutable versions, episodes as evidence, confirmed user rules, retention."""

from __future__ import annotations

import re
import shutil
import time

from copilot.storage.db import Store, dumps, new_id, now_iso, row

STEP_OPS = {"focus_window", "click", "type_text", "select_option", "key", "verify"}
PARAM_RE = re.compile(r"\{([^{}\s\"][^{}\"]{0,60})\}")  # any placeholder name, incl. "Ticket-ID"


def executor_check(steps: list, parameters: list) -> tuple[bool, str]:
    """Backend decision whether the executor can run a version (not a model guarantee)."""
    if not steps:
        return False, "keine Schritte"
    names = {p.get("name") for p in parameters or []}
    has_mutation = False
    for i, s in enumerate(steps):
        op = s.get("op")
        if op not in STEP_OPS:
            return False, f"Schritt {i + 1}: Operation '{op}' nicht unterstützt"
        if op in ("click", "type_text", "select_option") and not (s.get("target") or {}).get("name"):
            return False, f"Schritt {i + 1}: Ziel ohne Namen"
        if op in ("type_text",) and not s.get("text"):
            return False, f"Schritt {i + 1}: kein Text"
        for ref in PARAM_RE.findall(dumps(s)):
            if ref not in names:
                return False, f"Schritt {i + 1}: unbekannter Parameter {{{ref}}}"
        if op in ("click", "type_text", "select_option", "key"):
            has_mutation = True
    if not any(s.get("op") == "verify" for s in steps):
        return False, "keine Ergebnisprüfung (verify)"
    return has_mutation, "" if has_mutation else "keine Aktion"


class Memory:
    def __init__(self, store: Store, settings):
        self.store = store
        self.settings = settings

    # -- evidence
    def retain(self, decision_id: str, ids: list[str]) -> tuple[list[str], list[str]]:
        ok, bad = [], []
        for i in ids:
            art = self.store.one("SELECT * FROM artifacts WHERE id=?", (i,))
            if art:
                if art["availability"] != "present":
                    bad.append(i)
                    continue
                src = self.settings.data_dir / art["path"]
                dst = self.settings.data_dir / "artifacts" / src.name
                if art["retention"] != "retained":
                    if src.exists() and src != dst:
                        shutil.copy2(src, dst)
                    with self.store.tx():
                        self.store.x("UPDATE artifacts SET retention='retained', expires_at=NULL, path=? WHERE id=?",
                                     (str(dst.relative_to(self.settings.data_dir)), i))
                        self.store.x("INSERT INTO retention_items(decision_id, artifact_id) VALUES(?,?)", (decision_id, i))
                ok.append(i)
                continue
            act = self.store.one("SELECT * FROM actions WHERE id=?", (i,))
            if act:
                ok.append(i)
                if act["frame_id"]:
                    self.retain(decision_id, [act["frame_id"]])
                continue
            bad.append(i)
        return ok, bad

    def gc(self):
        """Drop unselected pending inputs after the buffer window. Referenced evidence is never removed silently."""
        now = time.time()
        expired = self.store.q("SELECT * FROM artifacts WHERE retention='pending' AND expires_at < ?", (now,))
        for a in expired:
            p = self.settings.data_dir / a["path"]
            try:
                p.unlink(missing_ok=True)
            except OSError:
                continue
            with self.store.tx():
                self.store.x("UPDATE artifacts SET retention='expired', availability='deleted' WHERE id=?", (a["id"],))
        with self.store.tx():
            self.store.x("UPDATE events SET payload='{}', retention='expired' WHERE retention='pending' AND expires_at < ? "
                         "AND type IN ('key_press','key_release')", (now,))
        return len(expired)

    # -- workflows
    def human_episode_count(self, workflow_id: str) -> int:
        r = self.store.one("SELECT COUNT(*) c FROM episodes WHERE workflow_id=? AND origin='human' AND complete=1",
                           (workflow_id,))
        return r["c"] if r else 0

    def create_version(self, workflow_id: str | None, title: str, data: dict, created_by: str, model: str = "",
                       prompt_version: str = "") -> tuple[str, int]:
        steps = data.get("steps") or []
        params = data.get("parameters") or []
        supported, reason = executor_check(steps, params)
        with self.store.tx():
            if not workflow_id:
                workflow_id = new_id("wf")
                self.store.x("INSERT INTO workflows(id,title,status,current_version,created_at) VALUES(?,?,?,?,?)",
                             (workflow_id, title, "candidate", 0, now_iso()))
            wf = self.store.one("SELECT * FROM workflows WHERE id=?", (workflow_id,))
            version = (wf["current_version"] or 0) + 1
            self.store.x(
                "INSERT INTO workflow_versions(workflow_id,version,schema_version,intent,intent_status,parameters,steps,"
                "preconditions,expected_result,confidence,ambiguities,rules,app_signature,model,prompt_version,"
                "executor_supported,unsupported_reason,created_at,created_by) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (workflow_id, version, 1, data.get("intent", ""), data.get("intent_status", "inferred"), dumps(params),
                 dumps(steps), dumps(data.get("preconditions") or []), data.get("expected_result", ""),
                 dumps(data.get("confidence") or {}), dumps(data.get("ambiguities") or []),
                 dumps(data.get("rules") or []), dumps(data.get("apps") or []), model, prompt_version,
                 1 if supported else 0, reason, now_iso(), created_by))
            self.store.x("UPDATE workflows SET current_version=?, title=?, revision=revision+1 WHERE id=?",
                         (version, title or wf["title"], workflow_id))
            for ep in data.get("episode_ids") or []:
                if self.store.one("SELECT 1 FROM episodes WHERE id=?", (ep,)):
                    self.store.x("INSERT OR IGNORE INTO workflow_evidence VALUES(?,?,?)", (workflow_id, version, ep))
                    self.store.x("UPDATE episodes SET workflow_id=? WHERE id=?", (workflow_id, ep))
            # older versions' open proposals no longer match the recipe
            self.store.x("UPDATE proposals SET status='stale', revision=revision+1 WHERE workflow_id=? AND version<? "
                         "AND status='pending'", (workflow_id, version))
            self.store.ui_event("workflow.created", workflow_id, {"version": version, "title": title})
        self._update_status(workflow_id)
        return workflow_id, version

    def _update_status(self, workflow_id):
        n = self.human_episode_count(workflow_id)
        status = "active" if n >= self.settings.min_human_episodes else "candidate"
        with self.store.tx():
            self.store.x("UPDATE workflows SET status=? WHERE id=? AND status!='archived'", (status, workflow_id))

    def version(self, workflow_id: str, version: int | None = None) -> dict | None:
        if version is None:
            wf = self.store.one("SELECT current_version FROM workflows WHERE id=?", (workflow_id,))
            if not wf:
                return None
            version = wf["current_version"]
        v = row(self.store.one("SELECT * FROM workflow_versions WHERE workflow_id=? AND version=?", (workflow_id, version)))
        if v:
            v["evidence_episodes"] = [r["episode_id"] for r in self.store.q(
                "SELECT episode_id FROM workflow_evidence WHERE workflow_id=? AND version=?", (workflow_id, version))]
            v["human_episodes"] = self.human_episode_count(workflow_id)
        return v

    def apply_answer(self, question_id: str, answer: str, expected_revision: int) -> dict:
        qn = self.store.one("SELECT * FROM intent_questions WHERE id=?", (question_id,))
        if not qn:
            raise KeyError("question")
        if qn["revision"] != expected_revision:
            raise ValueError("revision")
        if qn["status"] != "open":
            raise ValueError("closed")
        answer = (answer or "").strip()
        unknown = answer.lower() in ("", "weiß ich nicht", "weiss ich nicht", "keine ahnung")
        with self.store.tx():
            self.store.x("UPDATE intent_questions SET status='answered', answer=?, answered_at=?, revision=revision+1 "
                         "WHERE id=?", (answer, now_iso(), question_id))
        if unknown:  # not a confirmation
            self.store.ui_event("question.answered", question_id, {"confirmed": False})
            return {"confirmed": False}
        base = self.version(qn["workflow_id"], qn["version"]) or {}
        rules = list(base.get("rules") or [])
        rules.append({"question": qn["question"], "answer": answer, "source": "user", "question_id": question_id,
                      "confirmed_at": now_iso()})
        data = {k: base.get(k) for k in ("intent", "parameters", "steps", "preconditions", "expected_result",
                                          "confidence", "ambiguities")}
        data["rules"] = rules
        data["intent_status"] = "confirmed"
        data["apps"] = base.get("app_signature")
        data["episode_ids"] = base.get("evidence_episodes")
        data["ambiguities"] = [a for a in (base.get("ambiguities") or []) if qn["question"] not in str(a)]
        wf = self.store.one("SELECT title FROM workflows WHERE id=?", (qn["workflow_id"],))
        wid, ver = self.create_version(qn["workflow_id"], wf["title"] if wf else "", data, created_by="user_answer")
        with self.store.tx():
            self.store.x("UPDATE intent_questions SET result_version=? WHERE id=?", (ver, question_id))
            self.store.ui_event("question.answered", question_id, {"confirmed": True, "version": ver})
        return {"confirmed": True, "workflow_id": wid, "version": ver}

    def prompt_summary(self) -> str:
        """Compact memory for the observer: current versions, confirmed rules, open questions."""
        out = []
        for wf in self.store.q("SELECT * FROM workflows WHERE status!='archived' ORDER BY created_at"):
            v = self.version(wf["id"])
            if not v:
                continue
            out.append(f"- Workflow {wf['id']} v{v['version']} [{wf['status']}] „{wf['title']}“: Absicht ({v['intent_status']}): "
                       f"{v['intent']}\n  Parameter: {dumps(v['parameters'])}\n  Schritte: {dumps(v['steps'])}\n"
                       f"  Erwartetes Ergebnis: {v['expected_result']}\n  Bestätigte Regeln: {dumps(v['rules'])}\n"
                       f"  Menschliche abgeschlossene Episoden: {v['human_episodes']} (Belege: {', '.join(v['evidence_episodes'])})")
        qs = self.store.q("SELECT * FROM intent_questions WHERE status='open'")
        for q in qs:
            out.append(f"- Offene Rückfrage {q['id']} zu {q['workflow_id']}: {q['question']}")
        eps = self.store.q("SELECT * FROM episodes ORDER BY created_at DESC LIMIT 8")
        for e in eps:
            out.append(f"- Episode {e['id']} ({e['origin']}, {'vollständig' if e['complete'] else 'unvollständig'}, "
                       f"Workflow {e['workflow_id'] or '-'}): Aktionen #{e['start_seq']}–#{e['end_seq']}, "
                       f"Parameter {e['parameters']}")
        pr = self.store.q("SELECT id, record_key, status, workflow_id FROM proposals ORDER BY created_at DESC LIMIT 6")
        for p in pr:
            out.append(f"- Vorschlag {p['id']} für Datensatz {p['record_key']} ({p['status']})")
        return "\n".join(out) or "(noch kein Workflow-Gedächtnis)"
