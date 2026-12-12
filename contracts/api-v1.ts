/**
 * Workflow Copilot – Dashboard-Vertrag v1 (HTTP/SSE unter /api/v1).
 *
 * Quelle: copilot/api/server.py (Ist-Stand 12.12.2026) und docs/03-api-schnittstellen.md.
 * Beispiele: contracts/examples/*.json. Änderungen an diesem Vertrag nur abgestimmt (PR an das Backend).
 * Alle Zeitpunkte UTC (ISO 8601). IDs sind opake Strings mit Präfix (wf_, pr_, run_, q_, ep_, fr_, ac_).
 */

// ---------- Zugang ----------
// Die CLI druckt einen Bootstrap-Link GET /api/v1/auth?code=… . Er setzt die Cookies
// copilot_session (HttpOnly) und copilot_csrf (lesbar) und leitet auf "/" um.
// Jede Mutation (POST) braucht den Header  X-CSRF-Token: <copilot_csrf>  und dieselbe Origin.

export interface ApiError {
  error: { code: string; message: string; details?: Record<string, unknown> };
  request_id: string;
}
// Typische Codes: 401 unauthorized, 403 csrf|bad_origin, 404 unknown, 409 stale_preview|already_approved|
// proposal_<status>|workflow_changed|desktop_epoch_changed|idempotency_conflict|revision|closed|not_running,
// 410 expired, 422 invalid_kind, 503 dashboard_not_built

// ---------- Gemeinsame Typen ----------
export type Level = "low" | "medium" | "high";
export type Origin = "human" | "agent" | "unknown" | null; // null = Systemereignis (z. B. Fensterwechsel)

export interface Confidence { level: Level; reason: string }

// ---------- GET /status ----------
// POST /settings/suggestions accepts a nonempty Partial<SuggestionSettings>.
export interface SuggestionSettings {
  workflow_idle_s: number;
  autocomplete_idle_s: number;
  autocomplete_enabled: boolean;
  shortcuts?: Record<string,string>;
}
export interface Status {
  semantic?: {lines:number; state:string; adapter:string};
  suggestions?: SuggestionSettings;
  session_id: string;
  desktop: { desktop_id: string; epoch: string; kind: "docker" | "native"; container: string; resolution: string; image: string };
  viewer: { open: boolean; url: string | null };
  recorder: {
    alive: boolean; paused: boolean; frames_sent: number; frames_deduped: number; gaps: number;
    last_human_input_s_ago: number | null;
  };
  model: {
    provider: "openai" | "gemini"; model: string; configured: boolean; calls: number; errors: number;
    input_tokens: number; output_tokens: number; last_error: string | null;
  };
  observer: { state: string; busy: boolean; last_seq: number; paused: boolean };
  executor: { current_run: { id: string; status: RunStatus } | null };
  telemetry: { enabled: boolean; exported: number; error: string | null };
  storage: { retained_bytes: number; pending_bytes: number };
  paused: boolean;
  min_human_episodes: number;
}

// ---------- Sitzung ----------
// POST /sessions/{id}/pause   -> { status: "paused" }    (stoppt auch einen laufenden Lauf vor der nächsten Eingabe)
// POST /sessions/{id}/resume  -> { status: "observing" } (nur Beobachtung, keine Freigabe)
// GET  /sessions/{id}/events?limit=200 -> SessionEvents

export type ActionKind = "click" | "type_text" | "key" | "scroll" | "focus";

export interface A11yTarget { role: string; name: string; value: string; bounds: [number, number, number, number] }

/** Normalisierte Aktion der Action Chain (keine Rohereignisse). */
export interface Action {
  id: string; session_id: string; seq: number; t: number /* Unix-Sekunden */;
  origin: Origin; kind: ActionKind; window_title: string;
  target: A11yTarget | null; text: string | null; x: number | null; y: number | null;
  event_ids: string[]; frame_id: string | null; dispatch_token: string | null;
}
export interface SessionEvents { actions: Action[]; gaps: Array<{ id: string; received_at: string; payload: { reason: string } }> }

// GET /artifacts/{frame_id} -> image/png  (410 expired, wenn der Puffer verfallen ist)

// ---------- Workflows ----------
export type StepOp = "focus_window" | "click" | "type_text" | "select_option" | "key" | "verify";
export interface Step {
  op: StepOp; window?: string; target?: { role?: string; name: string };
  text?: string; keys?: string; expect_text?: string; evidence?: string[];
  skip?: string; // nur in Vorschlags-Plänen: Schritt entfällt (z. B. fehlender Wert)
}
export interface Parameter { name: string; description: string; source: "screen" | "rule" }
export interface Rule { question: string; answer: string; source: "user"; question_id: string; confirmed_at: string }

export interface WorkflowVersion {
  workflow_id: string; version: number; schema_version: number;
  intent: string; intent_status: "inferred" | "confirmed";
  parameters: Parameter[]; steps: Step[]; preconditions: string[]; expected_result: string;
  confidence: { repetition: Confidence; intent: Confidence; executability: Confidence } | Record<string, never>;
  ambiguities: string[]; rules: Rule[]; app_signature: string[];
  model: string; prompt_version: string; executor_supported: 0 | 1; unsupported_reason: string;
  created_at: string; created_by: "model" | "user_answer";
  evidence_episodes: string[]; human_episodes: number;
  episodes?: Episode[]; // nur bei GET /workflows/{id}/versions/{v}
}
export interface Workflow {
  id: string; title: string; status: "candidate" | "active" | "archived";
  current_version: number; revision: number; created_at: string;
  current: WorkflowVersion | null;
}
// GET /workflows -> { items: Workflow[] }
// POST /workflows/{id}/versions body { base_version: number, intent?, parameters?, steps?, preconditions?, expected_result?, ambiguities? }
//   -> { workflow_id, version }   (409 base_version_changed, wenn die Ausgangsversion nicht mehr aktuell ist)
// GET /workflows/{id}/versions/{version} -> WorkflowVersion (mit episodes)

export interface Episode {
  id: string; session_id: string; start_seq: number; end_seq: number; boundary_reason: string;
  complete: 0 | 1; origin: "human" | "agent" | "unknown"; steps: string[]; result: string;
  workflow_id: string | null; parameters: Record<string, string> /* inkl. _record_key */; created_at: string;
}
// GET /episodes -> { items: Episode[] }

// ---------- Rückfragen ----------
export interface IntentQuestion {
  id: string; workflow_id: string; version: number; question: string; options: string[]; evidence: string[];
  status: "open" | "answered" | "dismissed"; answer: string | null; answered_at: string | null;
  result_version: number | null; revision: number; created_at: string;
  held_reason: GateReason | null; notified: 0 | 1;
}
// GET  /questions -> { items: IntentQuestion[] }
// POST /questions/{id}/answer  body { answer: string, expected_revision: number }
//   -> { confirmed: false }                                   ("weiß ich nicht"/leer ist keine Bestätigung)
//   -> { confirmed: true, workflow_id: string, version: number } (neue Workflow-Version mit Regel)

// ---------- Vorschläge (konkreter nächster Durchlauf) ----------
export type ProposalStatus = "pending" | "consumed" | "dismissed" | "stale";
/** Melde-Zustand aus dem Melde-Gate (docs/README.md „Wann der Copilot sich meldet“). */
export type NotificationState = "held" | "notified" | "snoozed" | "suppressed";
export type GateReason =
  | "new" | "user_active" | "mid_episode" | "uncertain_boundary" | "snoozed" | "rejected" | "run_active"
  | "other_hint_visible";

export interface Proposal {
  id: string; workflow_id: string; version: number; session_id: string; desktop_id: string; epoch: string;
  parameters: Record<string, string>; // leere Strings = fehlender Wert
  target_context: { source_title: string; record_key: string };
  plan: Step[]; context_fingerprint: string; preview_hash: string; expires_at: number /* Unix-Sekunden */;
  status: ProposalStatus; dismiss_reason: string | null; revision: number;
  notification: NotificationState; held_reason: GateReason | null;
  record_key: string; rationale: string; evidence: string[] /* Frame-/Aktions-IDs */; missing: string[];
  created_at: string;
  workflow?: Workflow; workflow_version?: WorkflowVersion; // nur bei GET /proposals/{id}
}
// GET  /proposals?all=0|1 -> { items: Proposal[] }   (Standard: nur pending)
// GET  /proposals/{id}    -> Proposal (mit workflow, workflow_version)
// POST /proposals/{id}/approve body ApproveRequest -> 202 ApproveResponse
// POST /proposals/{id}/dismiss body { kind: "later" | "reject", reason?: string } -> { status: "dismissed", kind }
export interface ApproveRequest {
  expected_revision: number; workflow_version: number; preview_hash: string;
  idempotency_key: string; // pro Klick einmal erzeugen; Wiederholung liefert dieselben IDs
}
export interface ApproveResponse { approval_id: string; run_id: string; status: "queued" | RunStatus; replayed?: boolean }

// ---------- Läufe ----------
export type RunStatus = "queued" | "running" | "verifying" | "succeeded" | "paused" | "failed" | "cancelled" | "unverified";
export type StepStatus = "pending" | "dispatched" | "input_sent" | "verified" | "failed" | "unverified" | "cancelled" | "skipped";
export interface RunStep {
  run_id: string; idx: number; dispatch_token: string | null; action: StepOp; target: unknown;
  status: StepStatus; started_at: string; ended_at: string | null; result: Record<string, unknown>;
}
export interface Run {
  id: string; approval_id: string; session_id: string; plan: Step[]; status: RunStatus;
  started_at: string | null; ended_at: string | null;
  verification: { ok?: boolean; checked?: string[]; values?: string[]; missing?: string[]; reason?: string } | null;
  trace_id: string | null; previous_run: string | null; error: string | null;
  steps?: RunStep[]; // nur bei GET /runs/{id}
}
// GET  /runs -> { items: Run[] }
// GET  /runs/{id} -> Run (mit steps)
// POST /runs/{id}/cancel -> { status: "cancel_requested" }  (409 not_running)

// ---------- Analyse ----------
export interface AnalysisCall {
  id: string; session_id: string; started_at: string; duration_s: number; status: "ok" | "failed"; model: string;
  input_tokens: number | null; output_tokens: number | null; images: number; actions: number; error: string | null;
  summary: { text: string; results: Array<{ tool: string; decision_id: string; status: string; [k: string]: unknown }> };
  trace_id: string | null;
}
// GET /analysis -> { items: AnalysisCall[] }

// ---------- Demo-Steuerung (kein Teil gelernter Workflows) ----------
// POST /demo/open-a | /demo/open-b | /demo/reset-demo | /demo/reset-memory -> { ok: boolean, note?: string }

// ---------- SSE: GET /events ----------
// text/event-stream. Persistente Ereignisse haben "id:" (Wiederaufnahme über Last-Event-ID),
// flüchtige (frame.captured, analysis.status) nicht. Bei zu altem Cursor kommt "event: resync_required".
export interface SseData<P = Record<string, unknown>> {
  t: string; session_id?: string; resource_id?: string; revision?: number; payload: P;
}
export type SseEventType =
  | "action.recorded" | "action.enriched" | "capture.gap" | "capture.status" | "frame.captured"
  | "suggestions.changed" | "analysis.status" | "analysis.completed" | "episode.recorded" | "workflow.created"
  | "question.created" | "question.held" | "question.notified" | "question.answered"
  | "proposal.created" | "proposal.held" | "proposal.notified" | "proposal.dismissed" | "proposal.stale"
  | "run.updated" | "step.updated" | "memory.reset" | "resync_required";
// Empfehlung: SSE nur als Auslöser nutzen und die betroffene Ressource per GET neu laden.
