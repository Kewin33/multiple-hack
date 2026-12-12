// Proposal only. Backend maintainers can promote these types into contracts/api-v1.ts.
export type ConsoleLane = "data" | "actions" | "errors";
export type ConsoleSeverity = "warning" | "error" | "critical";
export type ConsoleQuery = {
  lane: ConsoleLane;
  session_id?: string;
  from?: string;
  until?: string;
  severity?: ConsoleSeverity;
  cursor?: string;
  limit?: number;
};
type Common = {
  id: string;
  occurred_at: string | null;
  recorded_at: string;
  session_id: string | null;
  kind: string;
  component: string;
  origin: "human" | "agent" | "system" | "unknown";
  summary: string;
  run_id: string | null;
  trace_id: string | null;
};
export type ConsoleItem = Common & (
  | { lane: "errors"; severity: ConsoleSeverity; code: string }
  | { lane: "data" | "actions"; severity: null }
);
export type ConsolePage = {
  items: ConsoleItem[];
  next_cursor: string | null;
  snapshot_event_id: string;
  history_from: string | null;
  coverage: "complete" | "partial";
  limitations: string[];
};
export type ConsoleDetail = ConsoleItem & {
  fields: Record<string, unknown>;
  related_ids: string[];
  artifact_id: string | null;
  artifact_state: "available" | "expired" | "none";
};
export type ConsoleDiagnostics = {
  as_of: string;
  since: string;
  components: Array<{
    component: string;
    health: "ok" | "degraded" | "offline" | "unknown";
    last_error_id: string | null;
  }>;
  counts: Record<ConsoleSeverity, number>;
  coverage: ConsolePage["coverage"];
};
export type ConsoleChange = {
  id: string;
  lane: ConsoleLane;
  session_id: string | null;
  change: "upsert" | "remove";
};
