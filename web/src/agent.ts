import type { Status } from "../../contracts/api-v1";

export type AgentState = "idle" | "thinking" | "error" | "paused" | "running" | "review";
export function agentState(
  status: Status | undefined,
  online: boolean,
  requestError: string,
  runError: boolean,
): AgentState {
  if (!status || !online || requestError) return "error";
  if (status.paused) return "paused";
  if (!status.recorder.alive) return "error";
  if (status.executor.current_run) return "running";
  if (status.observer.busy) return "thinking";
  if (
    !status.model.configured ||
    status.model.last_error ||
    runError ||
    /^(Fehler|Analyse fehlgeschlagen)/i.test(status.observer.state)
  )
    return "error";
  return "idle";
}
