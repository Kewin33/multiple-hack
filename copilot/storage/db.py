"""Host SQLite: the only writer of the copilot memory (docs/04-datenbankstrukturen.md)."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS desktop_instances(id TEXT PRIMARY KEY, container_id TEXT, image_digest TEXT,
  epoch TEXT, display TEXT, width INT, height INT, started_at TEXT, ended_at TEXT, status TEXT);
CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, desktop_id TEXT REFERENCES desktop_instances(id),
  started_at TEXT, ended_at TEXT, status TEXT, platform TEXT DEFAULT 'linux-container', model TEXT,
  config TEXT, revision INT DEFAULT 1);
CREATE TABLE IF NOT EXISTS artifacts(id TEXT PRIMARY KEY, sha256 TEXT UNIQUE, kind TEXT, width INT, height INT,
  bytes INT, path TEXT, retention TEXT DEFAULT 'pending', expires_at REAL, availability TEXT DEFAULT 'present',
  created_at TEXT);
CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, session_id TEXT REFERENCES sessions(id), recorder_id TEXT,
  seq INT, captured_at TEXT, monotonic_ms REAL, received_at TEXT, origin TEXT, input_source TEXT,
  dispatch_token TEXT, context TEXT DEFAULT 'work', type TEXT, window_title TEXT, payload TEXT,
  artifact_id TEXT REFERENCES artifacts(id), retention TEXT DEFAULT 'pending', expires_at REAL,
  UNIQUE(session_id, recorder_id, seq));
CREATE TABLE IF NOT EXISTS actions(id TEXT PRIMARY KEY, session_id TEXT, seq INT, t REAL, origin TEXT, kind TEXT,
  window_title TEXT, target TEXT, text TEXT, x INT, y INT, event_ids TEXT, frame_id TEXT, dispatch_token TEXT);
CREATE TABLE IF NOT EXISTS model_decisions(id TEXT PRIMARY KEY, session_id TEXT, analysis_call_id TEXT,
  decision_id TEXT, tool TEXT, payload_hash TEXT, status TEXT, result TEXT, model TEXT, prompt_version TEXT,
  created_at TEXT, UNIQUE(session_id, analysis_call_id, decision_id));
CREATE TABLE IF NOT EXISTS analysis_calls(id TEXT PRIMARY KEY, session_id TEXT, started_at TEXT, duration_s REAL,
  status TEXT, model TEXT, input_tokens INT, output_tokens INT, images INT, actions INT, error TEXT, summary TEXT,
  trace_id TEXT);
CREATE TABLE IF NOT EXISTS retention_items(decision_id TEXT, event_id TEXT, artifact_id TEXT,
  CHECK ((event_id IS NULL) <> (artifact_id IS NULL)));
CREATE TABLE IF NOT EXISTS episodes(id TEXT PRIMARY KEY, session_id TEXT, start_seq INT, end_seq INT,
  boundary_reason TEXT, complete INT, origin TEXT, steps TEXT, result TEXT, workflow_id TEXT, parameters TEXT,
  created_at TEXT);
CREATE TABLE IF NOT EXISTS episode_events(episode_id TEXT, action_id TEXT, PRIMARY KEY(episode_id, action_id));
CREATE TABLE IF NOT EXISTS workflows(id TEXT PRIMARY KEY, title TEXT, status TEXT DEFAULT 'candidate',
  current_version INT DEFAULT 0, revision INT DEFAULT 1, created_at TEXT);
CREATE TABLE IF NOT EXISTS workflow_versions(workflow_id TEXT, version INT, schema_version INT, intent TEXT,
  intent_status TEXT, parameters TEXT, steps TEXT, preconditions TEXT, expected_result TEXT, confidence TEXT,
  ambiguities TEXT, rules TEXT, app_signature TEXT, model TEXT, prompt_version TEXT, executor_supported INT,
  unsupported_reason TEXT, created_at TEXT, created_by TEXT, PRIMARY KEY(workflow_id, version));
CREATE TABLE IF NOT EXISTS workflow_evidence(workflow_id TEXT, version INT, episode_id TEXT,
  PRIMARY KEY(workflow_id, version, episode_id));
CREATE TABLE IF NOT EXISTS intent_questions(id TEXT PRIMARY KEY, workflow_id TEXT, version INT, question TEXT,
  options TEXT, evidence TEXT, status TEXT DEFAULT 'open', answer TEXT, answered_at TEXT, result_version INT,
  revision INT DEFAULT 1, created_at TEXT, held_reason TEXT, notified INT DEFAULT 0);
CREATE TABLE IF NOT EXISTS proposals(id TEXT PRIMARY KEY, workflow_id TEXT, version INT, session_id TEXT,
  desktop_id TEXT, epoch TEXT, parameters TEXT, target_context TEXT, plan TEXT, context_fingerprint TEXT,
  preview_hash TEXT, expires_at REAL, status TEXT DEFAULT 'pending', dismiss_reason TEXT, revision INT DEFAULT 1,
  notification TEXT DEFAULT 'held', held_reason TEXT, record_key TEXT, rationale TEXT, evidence TEXT,
  missing TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS approvals(id TEXT PRIMARY KEY, proposal_id TEXT UNIQUE, preview_hash TEXT,
  approved_at TEXT, idempotency_key TEXT UNIQUE, request_hash TEXT, consumed_at TEXT);
CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, approval_id TEXT UNIQUE, session_id TEXT, plan TEXT,
  status TEXT, started_at TEXT, ended_at TEXT, verification TEXT, trace_id TEXT, previous_run TEXT, error TEXT);
CREATE TABLE IF NOT EXISTS run_steps(run_id TEXT, idx INT, dispatch_token TEXT UNIQUE, action TEXT, target TEXT,
  status TEXT, started_at TEXT, ended_at TEXT, result TEXT, PRIMARY KEY(run_id, idx));
CREATE TABLE IF NOT EXISTS suppressions(kind TEXT, workflow_id TEXT, version INT, session_id TEXT, record_key TEXT,
  created_at TEXT);
CREATE TABLE IF NOT EXISTS ui_events(id INTEGER PRIMARY KEY AUTOINCREMENT, type TEXT, t TEXT, session_id TEXT,
  resource_id TEXT, revision INT, payload TEXT);
CREATE INDEX IF NOT EXISTS ix_events_session ON events(session_id, seq);
CREATE INDEX IF NOT EXISTS ix_actions_session ON actions(session_id, seq);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def dumps(v) -> str:
    return json.dumps(v, ensure_ascii=False, sort_keys=True)


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.lock = threading.RLock()
        self.con = sqlite3.connect(path, check_same_thread=False, timeout=30, isolation_level=None)
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA journal_mode=WAL")
        self.con.execute("PRAGMA foreign_keys=ON")
        self.con.executescript(SCHEMA)
        self.con.execute("INSERT OR IGNORE INTO meta VALUES('schema_version', ?)", (str(SCHEMA_VERSION),))
        self.listeners: list = []

    # -- generic helpers
    def q(self, sql: str, args=()) -> list[sqlite3.Row]:
        with self.lock:
            return self.con.execute(sql, args).fetchall()

    def one(self, sql: str, args=()):
        r = self.q(sql, args)
        return r[0] if r else None

    def x(self, sql: str, args=()):
        with self.lock:
            return self.con.execute(sql, args)

    def tx(self):
        store = self

        class _Tx:
            def __enter__(self):
                store.lock.acquire()
                store.con.execute("BEGIN IMMEDIATE")
                self.pending = []
                store._pending = self.pending
                return store

            def __exit__(self, et, ev, tb):
                try:
                    if et is None:
                        store.con.execute("COMMIT")
                    else:
                        store.con.execute("ROLLBACK")
                        self.pending.clear()
                finally:
                    store._pending = None
                    store.lock.release()
                for e in self.pending:  # publish only after commit
                    store._publish(e)
                return False

        return _Tx()

    _pending = None

    def ui_event(self, type_: str, resource_id: str = "", payload=None, session_id: str = "", revision: int = 0):
        cur = self.x("INSERT INTO ui_events(type,t,session_id,resource_id,revision,payload) VALUES(?,?,?,?,?,?)",
                     (type_, now_iso(), session_id, resource_id, revision, dumps(payload or {})))
        e = {"id": cur.lastrowid, "event": type_, "data": {"t": now_iso(), "session_id": session_id,
                                                          "resource_id": resource_id, "revision": revision,
                                                          "payload": payload or {}}}
        if self._pending is not None:
            self._pending.append(e)
        else:
            self._publish(e)

    def volatile(self, type_: str, payload):
        """Heartbeat-like updates: not persisted, not resumable."""
        self._publish({"id": None, "event": type_, "data": {"t": now_iso(), "payload": payload}})

    def _publish(self, e):
        for fn in list(self.listeners):
            try:
                fn(e)
            except Exception:
                pass


def row(r) -> dict:
    if r is None:
        return None
    d = dict(r)
    for k, v in d.items():
        if isinstance(v, str) and v[:1] in "[{" and k not in ("text",):
            try:
                d[k] = json.loads(v)
            except ValueError:
                pass
    return d


def monotonic() -> float:
    return time.monotonic()
