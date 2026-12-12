"""Observer: analysis windows over the action chain -> Gemini report tools -> validated memory.

The model only has report tools here. No desktop tools are registered in this context.
"""

from __future__ import annotations

import threading
import time

from copilot.desktop import a11y
from copilot.storage.db import Store, dumps, new_id, now_iso, row

PROMPT_VERSION = "obs-v1"

SYSTEM = """Du bist der Beobachter des Workflow Copilot. Du siehst einen Linux-Desktop (Docker, Cua), auf dem ein
Mensch über einen Viewer arbeitet. Du bekommst eine normalisierte Aktionskette (Klicks mit Accessibility-Ziel,
getippte Texte, Fensterwechsel) mit Herkunft human/agent/unknown und geänderte Screenshots (Frame-IDs).

Aufgabe: wiederkehrende Abläufe mit wechselnden Eingaben erkennen ("für jeden Datensatz -> gleiche Schritte"),
Absichten vermuten und bei Unklarheit gezielt nachfragen, relevante Belege auswählen und – wenn ein bekannter,
aktiver Workflow auf einen neu sichtbaren Datensatz passt – einen konkreten Durchlauf vorschlagen.

Regeln:
- Nur beobachtete Aktionen und sichtbare Inhalte verwenden. Nichts erfinden. Hypothesen bleiben Hypothesen.
- Aktionen mit Herkunft agent oder unknown sind KEINE menschlichen Wiederholungen. Lege für sie keine
  menschlichen Episoden an.
- Eine Episode ist ein Aufgabendurchlauf: z. B. Datensatz öffnen, Werte übertragen bzw. zuordnen, speichern.
  Speichern/Bestätigung und Beginn des nächsten Datensatzes stützen Grenzen. Abgebrochene oder unvollständige
  Durchläufe als complete=false melden.
- Rufe record_episode für jede neue abgeschlossene oder abgebrochene menschliche Episode genau einmal auf (prüfe das
  Gedächtnis: keine Doppelmeldung derselben Aktionen). Nenne die Datensatz-Kennung (z. B. A-103, T-204) als record_key
  und die konkret verwendeten Werte als parameters.
- Sobald mindestens zwei ähnliche Episoden existieren, beschreibe den Workflow mit propose_workflow (bei Änderung
  neue Version mit workflow_id). Schritte nur aus dem Katalog:
  focus_window{window} | click{window,target{role,name}} | type_text{window,target{role,name},text} |
  select_option{window,target{role,name}} | key{keys} | verify{window,expect_text}
  window = eindeutiger Teil des Fenstertitels (z. B. "CRM", "Support Desk"). target.name = Accessibility-Name aus der
  Aktionskette (z. B. "Name", "Firma", "Entwurf speichern", "Technik"). Variable Werte als {parameter} schreiben; Parameternamen nur
  aus Kleinbuchstaben, Ziffern und Unterstrich (z. B. {name}, {ticket_id}, {category}).
  Parameter mit source "screen" stammen wörtlich aus der sichtbaren Quelle; source "rule" wird per Regel abgeleitet.
  Das Öffnen des Quelldatensatzes gehört NICHT zu den Schritten (der Vorschlag gilt für den gerade geöffneten
  Datensatz). Ende immer mit verify auf die sichtbare Bestätigung.
- Confidence getrennt für Wiederholung, Absicht, Ausführbarkeit: low|medium|high mit kurzer Begründung.
- Wenn die Entscheidungsregel unklar oder widersprüchlich ist (z. B. ein Ticket betrifft zwei Kategorien), stelle mit
  ask_intent eine konkrete Frage mit Antwortoptionen. Höchstens eine offene Frage pro Unklarheit.
- suggest_execution nur, wenn ein Workflow im Gedächtnis aktiv ist und der Mensch gerade einen NEUEN passenden
  Datensatz geöffnet hat, der noch nicht bearbeitet wurde und für den kein Vorschlag existiert. Werte exakt aus dem
  aktuellen Screenshot übernehmen. Fehlt ein Wert (z. B. keine Firma), Parameter leer lassen und in missing nennen.
  Bestätigte Regeln anwenden; wenn eine benötigte Regel unbestätigt ist, stattdessen ask_intent.
- retain_evidence: wähle pro Episode 1–3 Frame-IDs oder Aktions-IDs, die den Ablauf belegen.
- Jede Meldung braucht eine neue, eindeutige decision_id (z. B. "ep-A103", "wf-crm-v2").
- Wenn nichts zu melden ist, antworte mit einem kurzen Satz ohne Werkzeugaufruf.
Antworten und Begründungen auf Deutsch, knapp."""

STR = {"type": "string"}
CONF = {"type": "object", "properties": {"level": {"type": "string", "enum": ["low", "medium", "high"]},
                                         "reason": STR}, "required": ["level", "reason"]}
TARGET = {"type": "object", "properties": {"role": STR, "name": STR}}
STEP = {"type": "object", "properties": {
    "op": {"type": "string", "enum": ["focus_window", "click", "type_text", "select_option", "key", "verify"]},
    "window": STR, "target": TARGET, "text": STR, "keys": STR, "expect_text": STR, "evidence": {"type": "array", "items": STR}},
    "required": ["op"]}
KV = {"type": "array", "items": {"type": "object", "properties": {"name": STR, "value": STR}, "required": ["name", "value"]}}

TOOLS = [
    {"name": "retain_evidence", "description": "Vorhandene Belege (Frame- oder Aktions-IDs) dauerhaft behalten.",
     "parameters": {"type": "object", "properties": {"decision_id": STR, "ids": {"type": "array", "items": STR},
                                                     "reason": STR}, "required": ["decision_id", "ids", "reason"]}},
    {"name": "record_episode", "description": "Eine menschliche Episode (Aufgabendurchlauf) mit Grenzen melden.",
     "parameters": {"type": "object", "properties": {
         "decision_id": STR, "start_seq": {"type": "integer"}, "end_seq": {"type": "integer"},
         "complete": {"type": "boolean"}, "record_key": STR, "boundary_reason": STR,
         "steps": {"type": "array", "items": STR}, "parameters": KV, "workflow_id": STR, "evidence": {"type": "array", "items": STR}},
         "required": ["decision_id", "start_seq", "end_seq", "complete", "boundary_reason", "steps"]}},
    {"name": "propose_workflow", "description": "Neue Workflow-Version aus mehreren Episoden beschreiben.",
     "parameters": {"type": "object", "properties": {
         "decision_id": STR, "workflow_id": STR, "title": STR, "intent": STR,
         "episode_ids": {"type": "array", "items": STR},
         "parameters": {"type": "array", "items": {"type": "object", "properties": {
             "name": STR, "description": STR, "source": {"type": "string", "enum": ["screen", "rule"]}},
             "required": ["name", "description", "source"]}},
         "steps": {"type": "array", "items": STEP}, "expected_result": STR,
         "preconditions": {"type": "array", "items": STR}, "ambiguities": {"type": "array", "items": STR},
         "apps": {"type": "array", "items": STR},
         "confidence": {"type": "object", "properties": {"repetition": CONF, "intent": CONF, "executability": CONF},
                        "required": ["repetition", "intent", "executability"]}},
         "required": ["decision_id", "title", "intent", "episode_ids", "parameters", "steps", "expected_result", "confidence"]}},
    {"name": "ask_intent", "description": "Gezielte Rückfrage zur Absicht/Regel eines Workflows.",
     "parameters": {"type": "object", "properties": {
         "decision_id": STR, "workflow_id": STR, "question": STR, "options": {"type": "array", "items": STR},
         "evidence": {"type": "array", "items": STR}}, "required": ["decision_id", "workflow_id", "question", "options"]}},
    {"name": "suggest_execution", "description": "Konkreten nächsten Durchlauf für den gerade geöffneten Datensatz vorschlagen.",
     "parameters": {"type": "object", "properties": {
         "decision_id": STR, "workflow_id": STR, "version": {"type": "integer"}, "record_key": STR,
         "source_window": STR, "parameters": KV, "missing": {"type": "array", "items": STR}, "rationale": STR,
         "evidence": {"type": "array", "items": STR}},
         "required": ["decision_id", "workflow_id", "version", "record_key", "source_window", "parameters", "rationale"]}},
]


class Observer:
    def __init__(self, store: Store, settings, gemini, memory, approvals, desktop, capture):
        self.store = store
        self.settings = settings
        self.gemini = gemini
        self.memory = memory
        self.approvals = approvals
        self.desktop = desktop
        self.capture = capture
        self.session_id: str | None = None
        self.last_seq = 0
        self.last_call = 0.0
        self.sent_frames: set[str] = set()
        self.stop_flag = threading.Event()
        self.paused = False
        self.busy = False
        self.status_text = "wartet auf Aktionen"
        self.lock = threading.Lock()
        self._followups = 0

    def start(self, session_id: str):
        self.session_id = session_id
        threading.Thread(target=self._loop, daemon=True, name="observer").start()

    # -- trigger
    def _pending(self) -> list[dict]:
        rows = self.store.q("SELECT * FROM actions WHERE session_id=? AND seq>? ORDER BY seq", (self.session_id, self.last_seq))
        out = []
        for r in rows:
            a = row(r)
            if not a["frame_id"] and time.time() - a["t"] < 10:
                break  # wait for enrichment (frame + a11y target)
            out.append(a)
        return out

    def _should_run(self, acts: list[dict]) -> bool:
        if not acts or self.paused or not self.gemini.client:
            return False
        human = [a for a in acts if a["origin"] == "human"]
        if not human and not any(a["kind"] == "focus" for a in acts):
            return False
        since = time.time() - self.last_call
        if since < self.settings.analysis_min_interval_s:
            return False
        idle = time.time() - acts[-1]["t"]
        boundary = any((a.get("target") or {}).get("role") in ("button", "push_button", "link") or a["kind"] == "focus"
                       for a in acts)
        oldest = time.time() - acts[0]["t"]
        return (boundary and idle > 0.75) or idle > 3 or oldest > self.settings.analysis_max_wait_s

    def _unassigned_episodes(self) -> int:
        r = self.store.one("SELECT COUNT(*) c FROM episodes WHERE session_id=? AND origin='human' AND complete=1 "
                           "AND workflow_id IS NULL", (self.session_id,))
        return r["c"] if r else 0

    def _hint(self) -> str:
        n = self._unassigned_episodes()
        if n >= 2:
            return (f"HINWEIS DES BACKENDS: {n} abgeschlossene menschliche Episoden sind noch keinem Workflow "
                    "zugeordnet. Prüfe, ob sie denselben Ablauf zeigen, und beschreibe ihn dann mit propose_workflow "
                    "(episode_ids angeben).")
        return ""

    def _loop(self):
        while not self.stop_flag.is_set():
            try:
                acts = self._pending()
                if self._should_run(acts):
                    self.analyze(acts)
                elif (not acts and not self.paused and self.gemini.client and self._hint()
                      and self._followups < 2 and time.time() - self.last_call > self.settings.analysis_min_interval_s):
                    # deterministic follow-up: episodes exist but no workflow was proposed yet
                    self._followups += 1
                    self.analyze([])
            except Exception as e:
                self.status_text = f"Fehler: {e}"
            self.stop_flag.wait(0.25)

    # -- one analysis window
    def describe(self, a: dict) -> str:
        t = a.get("target") or {}
        tgt = f" target={t.get('role')} '{t.get('name')}'" if t else ""
        val = f" value='{t.get('value')[:60]}'" if t.get("value") else ""
        base = f"#{a['seq']} [{a['origin'] or 'system'}] {time.strftime('%H:%M:%S', time.localtime(a['t']))} " \
               f"window='{a['window_title'] or ''}' id={a['id']}"
        if a["kind"] == "click":
            return f"{base} click ({a['x']},{a['y']}){tgt}{val} frame={a['frame_id']}"
        if a["kind"] == "type_text":
            return f"{base} type_text '{a['text']}'{tgt} frame={a['frame_id']}"
        if a["kind"] == "focus":
            return f"{base} focus_window"
        return f"{base} {a['kind']} {a['text'] or ''} frame={a['frame_id']}"

    def analyze(self, acts: list[dict]):
        with self.lock:
            self.busy = True
            call_id = new_id("an")
            t0 = time.time()
            self.status_text = "analysiert"
            self.store.volatile("analysis.status", {"state": "running", "call_id": call_id})
            earlier = [row(r) for r in self.store.q(
                "SELECT * FROM actions WHERE session_id=? AND seq<=? ORDER BY seq DESC LIMIT 25",
                (self.session_id, self.last_seq))][::-1]
            frames = []
            for a in reversed(acts):
                f = a.get("frame_id")
                if f and f not in frames and f not in self.sent_frames:
                    frames.append(f)
                if len(frames) >= self.settings.max_images_per_call:
                    break
            frames.reverse()
            parts = [
                "GEDÄCHTNIS:\n" + self.memory.prompt_summary(),
                "FRÜHERE AKTIONEN (bereits analysiert, Kontext):\n" + ("\n".join(map(self.describe, earlier)) or "(keine)"),
                "NEUE AKTIONEN:\n" + ("\n".join(map(self.describe, acts)) or "(keine neuen Aktionen)"),
                self._hint(),
                f"Aktuelles Fenster: '{self.capture.current_title}'. Mindestzahl menschlicher Episoden für aktive "
                f"Workflows: {self.settings.min_human_episodes}.",
            ]
            images = 0
            for f in frames:
                art = self.store.one("SELECT * FROM artifacts WHERE id=?", (f,))
                if not art or art["availability"] != "present":
                    continue
                path = self.settings.data_dir / art["path"]
                if path.exists():
                    parts.append(f"Frame {f}:")
                    parts.append(path.read_bytes())
                    images += 1
            status, err, calls, text, usage = "ok", None, [], "", {}
            try:
                calls, text, usage = self.gemini.call(name="observe", session_id=self.session_id, system=SYSTEM,
                                                      parts=parts, tools=TOOLS,
                                                      metadata={"call_id": call_id, "prompt": PROMPT_VERSION})
            except Exception as e:
                status, err = "failed", str(e)[:300]
            results = []
            if status == "ok":
                if acts:
                    self.last_seq = acts[-1]["seq"]
                    self._followups = 0
                self.sent_frames.update(frames)
                for c in calls:
                    results.append(self.handle(call_id, c))
            self.last_call = time.time()
            with self.store.tx():
                self.store.x("INSERT INTO analysis_calls VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                             (call_id, self.session_id, now_iso(), round(time.time() - t0, 2), status,
                              self.settings.model_name, usage.get("input"), usage.get("output"), images, len(acts), err,
                              dumps({"text": text[:500], "results": results}), None))
                self.store.ui_event("analysis.completed", call_id, {"status": status, "error": err, "text": text[:300],
                                                                    "results": results, "images": images,
                                                                    "actions": len(acts)}, session_id=self.session_id)
            self.status_text = "wartet auf Aktionen" if status == "ok" else f"Analyse fehlgeschlagen: {err}"
            self.busy = False

    # -- report tools -> backend validation
    def handle(self, call_id: str, call: dict) -> dict:
        name, args = call["name"], call.get("args") or {}
        decision = args.get("decision_id") or ""
        payload_hash = dumps(args)
        if not decision:
            return {"tool": name, "status": "invalid_schema", "detail": "decision_id fehlt"}
        prev = self.store.one("SELECT * FROM model_decisions WHERE session_id=? AND decision_id=?",
                              (self.session_id, decision))
        if prev:
            st = "duplicate" if prev["payload_hash"] == payload_hash else "conflict"
            return {"tool": name, "decision_id": decision, "status": st}
        fn = getattr(self, "_t_" + name, None)
        try:
            res = fn(args) if fn else {"status": "unsupported_tool"}
        except Exception as e:
            res = {"status": "invalid_schema", "detail": str(e)[:200]}
        with self.store.tx():
            self.store.x("INSERT OR IGNORE INTO model_decisions VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                         (new_id("md"), self.session_id, call_id, decision, name, payload_hash, res.get("status"),
                          dumps(res), self.settings.model_name, PROMPT_VERSION, now_iso()))
        res.update(tool=name, decision_id=decision)
        return res

    def _t_retain_evidence(self, a):
        ok, bad = self.memory.retain(a["decision_id"], a.get("ids") or [])
        return {"status": "accepted" if ok and not bad else ("unknown_evidence" if bad else "accepted"),
                "retained": ok, "unknown": bad}

    def _t_record_episode(self, a):
        s, e = int(a["start_seq"]), int(a["end_seq"])
        acts = [row(r) for r in self.store.q("SELECT * FROM actions WHERE session_id=? AND seq BETWEEN ? AND ? ORDER BY seq",
                                             (self.session_id, s, e))]
        if not acts:
            return {"status": "unknown_evidence", "detail": "keine Aktionen im Bereich"}
        origins = {x["origin"] for x in acts if x["kind"] != "focus"}
        origin = "human" if origins <= {"human", None} else ("agent" if "agent" in origins else "unknown")
        overlap = self.store.one("SELECT id FROM episodes WHERE session_id=? AND origin='human' AND NOT (end_seq < ? OR start_seq > ?)",
                                 (self.session_id, s, e))
        if overlap and origin == "human":
            return {"status": "duplicate", "detail": f"überlappt {overlap['id']}"}
        params = {p["name"]: p["value"] for p in a.get("parameters") or []}
        if a.get("record_key"):
            params["_record_key"] = a["record_key"]
        wf = a.get("workflow_id") if self.store.one("SELECT 1 FROM workflows WHERE id=?", (a.get("workflow_id"),)) else None
        eid = new_id("ep")
        with self.store.tx():
            self.store.x("INSERT INTO episodes VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                         (eid, self.session_id, s, e, a.get("boundary_reason"), 1 if a.get("complete") else 0, origin,
                          dumps(a.get("steps") or []), "", wf, dumps(params), now_iso()))
            for x in acts:
                self.store.x("INSERT OR IGNORE INTO episode_events VALUES(?,?)", (eid, x["id"]))
            self.store.ui_event("episode.recorded", eid, {"origin": origin, "complete": bool(a.get("complete")),
                                                          "record_key": a.get("record_key")})
        ev = a.get("evidence") or [x["frame_id"] for x in acts if x["frame_id"]][-2:]
        self.memory.retain(a["decision_id"], ev)
        if wf:
            self.memory._update_status(wf)
        return {"status": "accepted", "episode_id": eid, "origin": origin,
                "counted_as_human": origin == "human" and bool(a.get("complete"))}

    def _t_propose_workflow(self, a):
        wid = a.get("workflow_id") or None
        if wid and not self.store.one("SELECT 1 FROM workflows WHERE id=?", (wid,)):
            wid = None
        eps = [e for e in a.get("episode_ids") or [] if self.store.one("SELECT 1 FROM episodes WHERE id=?", (e,))]
        if not eps:
            return {"status": "unknown_evidence", "detail": "keine bekannten Episoden"}
        data = dict(a)
        data["episode_ids"] = eps
        if wid:  # keep confirmed rules across model-made versions
            prev = self.memory.version(wid) or {}
            data["rules"] = prev.get("rules") or []
            data["intent_status"] = "confirmed" if prev.get("intent_status") == "confirmed" else "inferred"
        wid, ver = self.memory.create_version(wid, a.get("title", ""), data, created_by="model",
                                              model=self.settings.model_name, prompt_version=PROMPT_VERSION)
        v = self.memory.version(wid, ver)
        return {"status": "accepted", "workflow_id": wid, "version": ver, "executor_supported": bool(v["executor_supported"]),
                "unsupported_reason": v["unsupported_reason"], "human_episodes": v["human_episodes"]}

    def _t_ask_intent(self, a):
        wf = self.store.one("SELECT * FROM workflows WHERE id=?", (a.get("workflow_id"),))
        if not wf:
            return {"status": "unknown_workflow"}
        if self.store.one("SELECT 1 FROM intent_questions WHERE workflow_id=? AND status='open'", (wf["id"],)):
            return {"status": "duplicate", "detail": "bereits eine offene Frage"}
        qid = new_id("q")
        with self.store.tx():
            self.store.x("INSERT INTO intent_questions(id,workflow_id,version,question,options,evidence,status,created_at)"
                         " VALUES(?,?,?,?,?,?,?,?)", (qid, wf["id"], wf["current_version"], a["question"],
                                                       dumps(a.get("options") or []), dumps(a.get("evidence") or []),
                                                       "open", now_iso()))
            self.store.ui_event("question.created", qid, {"question": a["question"]})
        if a.get("evidence"):
            self.memory.retain(a["decision_id"], a["evidence"])
        return {"status": "accepted", "question_id": qid}

    def _t_suggest_execution(self, a):
        # read the source window without focusing it: the person may already be elsewhere,
        # in which case the gate holds the proposal instead of rejecting it
        want = (a.get("source_window") or "").strip()
        tree = self.desktop.a11y_tree_for(want) if want else {}
        if not tree:
            tree = self.desktop.a11y_tree()
        src_title = a11y.window_name(tree) or self.capture.current_title
        if want and want.lower() not in (src_title or "").lower():
            return {"status": "context_mismatch", "detail": f"Quellfenster '{want}' nicht gefunden (gesehen: '{src_title}')"}
        text = a11y.visible_text(tree, limit=20000) + " " + src_title
        if a["record_key"] not in text:
            return {"status": "context_mismatch", "detail": f"{a['record_key']} nicht sichtbar"}
        params = {p["name"]: p["value"] for p in a.get("parameters") or []}
        pid, st = self.approvals.create(self.session_id, a["workflow_id"], int(a["version"]), params, a["record_key"],
                                        src_title, text, a.get("rationale", ""), a.get("evidence") or [],
                                        a.get("missing") or [])
        if pid and a.get("evidence"):
            self.memory.retain(a["decision_id"], a["evidence"])
        return {"status": "accepted" if pid else st, "proposal_id": pid}

    def status(self):
        return {"state": self.status_text, "busy": self.busy, "last_seq": self.last_seq, "paused": self.paused}
