import { useState } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import {
  AppWindow,
  MousePointerClick,
  Keyboard,
  Scroll,
  TextCursorInput,
  Brain,
  ClipboardList,
  ListChecks,
  Sparkles,
  TriangleAlert,
  CircleX,
  OctagonAlert,
  Camera,
  RefreshCw,
  X,
  type LucideIcon,
} from "lucide-react";
import type {
  SessionEvents,
  Run,
  AnalysisCall,
  Status,
} from "../../contracts/api-v1";
import events from "../../contracts/examples/session-events.json";
import runs from "../../contracts/examples/run.json";
import calls from "../../contracts/examples/analysis.json";
import { api } from "./api";
import "./history.css";

type Entry = {
  at: string;
  title: string;
  icon: LucideIcon;
  description: string;
  record: unknown;
  tone?: string;
  frame?: string;
};
const kinds: Record<string, LucideIcon> = {
  focus: AppWindow,
  focus_window: AppWindow,
  click: MousePointerClick,
  key: Keyboard,
  type_text: TextCursorInput,
  scroll: Scroll,
  verify: ListChecks,
  select_option: ClipboardList,
};
function history(
  events: SessionEvents,
  runs: Run[],
  calls: AnalysisCall[],
  demo = false,
) {
  const data: Entry[] = [],
    actions: Entry[] = [],
    errors: Entry[] = [];
  const frames = new Set<string>();
  function issue(
    at: string,
    tone: "Warning" | "Error" | "Critical",
    description: string,
    record: unknown,
  ) {
    errors.push({
      at,
      title: tone,
      description,
      record,
      tone,
      icon: { Warning: TriangleAlert, Error: CircleX, Critical: OctagonAlert }[
        tone
      ],
    });
  }
  for (const a of events.actions) {
    const at = new Date(a.t * 1000).toISOString();
    data.push({
      at,
      title: a.kind.replaceAll("_", " "),
      icon: kinds[a.kind] || AppWindow,
      description: [
        a.origin || "System",
        a.window_title,
        a.target?.name,
        a.text,
      ]
        .filter(Boolean)
        .join(" · "),
      record: a,
    });
    if (a.frame_id && !frames.has(a.frame_id)) {
      frames.add(a.frame_id);
      data.push({
        at,
        title: "Linked frame",
        icon: Camera,
        description: a.window_title + " · Time of linked action",
        record: { frame: a.frame_id, action: a.id },
        frame: demo ? undefined : a.frame_id,
      });
    }
  }
  for (const gap of events.gaps)
    issue(gap.received_at, "Warning", gap.payload.reason, gap);
  for (const c of calls) {
    data.push({
      at: c.started_at,
      title: "Analysis",
      icon: Brain,
      description: c.model + " · " + (c.summary?.text || c.status),
      record: c,
    });
    if (c.error || c.status === "failed")
      issue(c.started_at, "Error", c.error || "Analysis failed", c);
  }
  for (const r of runs) {
    if (r.started_at)
      actions.push({
        at: r.started_at,
        title: "Task",
        icon: ClipboardList,
        description: r.id + " · " + r.status,
        record: r,
      });
    for (const s of r.steps || []) {
      if (!s.started_at || ["pending", "skipped"].includes(s.status)) continue;
      const op = r.plan[s.idx];
      actions.push({
        at: s.started_at,
        title: s.action.replaceAll("_", " "),
        icon: kinds[s.action] || ClipboardList,
        description: [op?.window, op?.target?.name, op?.text, s.status]
          .filter(Boolean)
          .join(" · "),
        record: { ...s, operation: op },
      });
      if (["failed", "unverified"].includes(s.status))
        issue(
          s.ended_at || s.started_at,
          s.status === "failed" ? "Error" : "Warning",
          s.action + " · " + s.status,
          s,
        );
    }
    if (r.ended_at && r.status === "succeeded")
      actions.push({
        at: r.ended_at,
        title: "Auto-complete",
        icon: Sparkles,
        description: "Task completed · " + r.id,
        record: r,
      });
    if (r.error || ["failed", "unverified"].includes(r.status))
      issue(
        r.ended_at || r.started_at || "",
        r.status === "unverified" ? "Warning" : "Critical",
        r.error || r.verification?.reason || r.status,
        r,
      );
  }
  if (demo) {
    issue("2026-12-12T18:42:00Z", "Warning", "Recorder missed a frame", {
      source: "Recorder",
      impact: "One frame unavailable",
    });
    issue("2026-12-12T18:42:20Z", "Error", "Analysis timed out", {
      source: "Model",
      result: "Retry scheduled",
    });
    issue("2026-12-12T18:42:45Z", "Critical", "Desktop disconnected", {
      source: "Viewer",
      result: "Recording stopped until reconnection",
    });
  }
  return {
    "Collected data": data,
    "Performed actions": actions,
    Errors: errors,
  };
}
const sample = history(
  events as SessionEvents,
  [runs as Run],
  calls.items as AnalysisCall[],
  true,
);
export function History() {
  const [live, setLive] = useState<ReturnType<typeof history>>();
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const [selected, select] = useState<Entry>();
  async function refresh() {
    setBusy(true);
    setFailure("");
    try {
      const status: Status = await api.get("/status");
      const [events, list, analysis] = await Promise.all([
        api.get(
          "/sessions/" +
            encodeURIComponent(status.session_id) +
            "/events?limit=500",
        ),
        api.get("/runs"),
        api.get("/analysis"),
      ]);
      const details: Run[] = [];
      for (let i = 0; i < list.items.length; i += 5)
        details.push(
          ...(await Promise.all(
            list.items
              .slice(i, i + 5)
              .map((r: Run) => api.get("/runs/" + encodeURIComponent(r.id))),
          )),
        );
      setLive(history(events, details, analysis.items));
    } catch {
      setFailure(
        "Could not load history. Open the authenticated dashboard and retry.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <Dialog.Root
      open={!!selected}
      onOpenChange={(open) => {
        if (!open) select(undefined);
      }}
    >
      <div className="activity">
        <div className="heading">
          <h1>Activity</h1>
          {location.protocol !== "file:" && (
            <button disabled={busy} onClick={refresh}>
              <RefreshCw size={14} />{" "}
              {busy
                ? "Loading…"
                : live
                  ? "Refresh history"
                  : "Load API history"}
            </button>
          )}
        </div>
        <div className="caption">
          {live
            ? "API snapshot · Latest 500 session actions, 50 gaps, 50 runs and 30 analyses. Severity inferred."
            : "Sample history · Simulated errors"}{" "}
          · Oldest first · UTC
        </div>
        {failure && (
          <p role="alert">
            {failure} Showing {live ? "previous snapshot" : "sample data"}.
          </p>
        )}
        {Object.entries(live || sample).map(([name, items]) => (
          <section key={name}>
            <h2>
              {name} <small>{items.length}</small>
            </h2>
            <div className="track">
              {!items.length && "No records returned"}
              {items
                .slice()
                .sort((a, b) => Date.parse(a.at) - Date.parse(b.at))
                .map((item, i) => (
                  <Dialog.Trigger asChild key={i}>
                    <button
                      className={item.tone}
                      title={item.description}
                      onClick={() => select(item)}
                    >
                      <i>
                        <item.icon size={18} />
                      </i>
                      {item.title}
                      <time>
                        {item.at
                          ? new Date(item.at).toISOString().slice(11, 19)
                          : "Unknown"}
                      </time>
                    </button>
                  </Dialog.Trigger>
                ))}
            </div>
          </section>
        ))}
      </div>
      {selected && (
        <Dialog.Portal>
          <Dialog.Overlay className="shade" />
          <Dialog.Content className="inspect">
            <Dialog.Close aria-label="Close details">
              <X size={18} />
            </Dialog.Close>
            <small>
              {live ? "API SNAPSHOT" : "SAMPLE DATA"} ·{" "}
              {selected.at || "Time unknown"}
            </small>
            <Dialog.Title>{selected.title}</Dialog.Title>
            <Dialog.Description>{selected.description}</Dialog.Description>
            {selected.frame && (
              <img
                alt="Captured frame unavailable or expired"
                src={"/api/v1/artifacts/" + encodeURIComponent(selected.frame)}
              />
            )}
            <pre>{JSON.stringify(selected.record, null, 2)}</pre>
          </Dialog.Content>
        </Dialog.Portal>
      )}
    </Dialog.Root>
  );
}
