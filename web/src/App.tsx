import { Spotlight, Tasks, Shortcuts, defaults, chord } from "./Spotlight";
import { agentState, type AgentState } from "./agent";
import { newestCreated } from "./time";
import { api } from "./api";
import type {
  Workflow,
  Status,
  Proposal,
  IntentQuestion,
} from "../../contracts/api-v1";
import { History } from "./History";
import { Memory } from "./Memory";
import { useEffect, useState, useRef } from "react";

const providers = ["Gemini", "OpenAI"] as const;
type Provider = (typeof providers)[number];
type KeyStatus = Record<Provider, "env" | "session" | "empty">;
const browserKeys = new Map<Provider, string>();
type State = {
  spotlight?: boolean;
  keys?: Record<string, string>;
  activity: AgentState;
  paused: boolean;
  expanded: boolean;
  phase: string;
  label: string;
};
declare global {
  interface Window {
    marble?: {
      report: (value: {
        keys: Record<string, string>;
        activity: AgentState;
        paused: boolean;
        run: string;
        hint: string;
        label: string;
      }) => void;
      keyStatus: (provider?: Provider, value?: string) => Promise<KeyStatus>;
      action: (name: string, value?: number) => void;
      listen: (fn: (s: State) => void) => void;
      navigate: (fn: (s: string) => void) => void;
    };
  }
}
const desktop = window.marble;
const bubble = location.hash === "#bubble";
const logo = <img width="40" height="40" src="./marble.png" alt="" />;
export function App() {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [page, go] = useState("console");
  const [apiKeys, setKeys] = useState<KeyStatus>();
  const [keyError, keyFailed] = useState(false);
  async function updateKeys(provider?: Provider, value?: string) {
    try {
      if (desktop) setKeys(await desktop.keyStatus(provider, value));
      else {
        if (provider && value !== undefined) {
          if (value) browserKeys.set(provider, value);
          else browserKeys.delete(provider);
        }
        setKeys({
          Gemini: browserKeys.has("Gemini") ? "session" : "empty",
          OpenAI: browserKeys.has("OpenAI") ? "session" : "empty",
        });
      }
      keyFailed(false);
    } catch {
      keyFailed(true);
      setKeys(undefined);
    }
  }
  useEffect(() => {
    if (page === "Model") void updateKeys();
  }, [page]);

  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [status, setStatus] = useState<Status>();
  const [proposals, setProposals] = useState<Proposal[]>([]);
  const [questions, setQuestions] = useState<IntentQuestion[]>([]);
  const [notice, setNotice] = useState("");
  const [online, setOnline] = useState(false);
  const [tray, setTray] = useState<State>({
    activity: "idle",
    paused: false,
    expanded: false,
    phase: "",
    label: "",
  });
  const [runError, setRunError] = useState(false);
  const activity = agentState(status, online, error, runError);
  const prefs = status?.suggestions;
  const [glow, setGlow] = useState("");
  const keys = (bubble ? tray.keys : prefs?.shortcuts) || defaults;
  const running = status?.executor.current_run;
  const paused = status?.paused ?? true;
  const proposal = proposals.find((p) => p.notification === "notified");
  const pending = useRef(false);
  const sequence = useRef(0);
  async function load() {
    const id = ++sequence.current;
    try {
      const [s, p, q, w]: [
        Status,
        { items: Proposal[] },
        { items: IntentQuestion[] },
        { items: Workflow[] },
      ] = await Promise.all([
        api.get("/status"),
        api.get("/proposals"),
        api.get("/questions"),
        api.get("/workflows").catch(() => null),
      ]);
      if (id !== sequence.current) return;
      if (!s.session_id) throw Error();
      const items = p.items.filter(
        (x) => x.session_id === s.session_id && x.status === "pending",
      );
      setStatus(s);
      if (w) setWorkflows(w.items);
      setProposals(items.sort(newestCreated));
      setQuestions(
        q.items.filter((x) => x.status === "open").sort(newestCreated),
      );
      setOnline(true);
    } catch {
      if (id !== sequence.current) return;
      setOnline(false);
    }
  }
  useEffect(() => {
    if (bubble) return;
    desktop?.report({
      keys,
      activity,
      paused: !online || paused,
      run: running?.id || "",
      hint: proposal?.id || "",
      label: proposal?.target_context?.record_key || proposal?.record_key || "",
    });
  }, [activity, online, paused, running, proposal, keys]);
  function undo() {
    if (running) {
      escape();
      return;
    }
    if (proposal && online && !paused) {
      void post(
        "/proposals/" + encodeURIComponent(proposal.id) + "/dismiss",
        { kind: "reject", reason: "Ctrl+Shift+Z" },
        "Suggestion dismissed for this record.",
      );
      return;
    }
    setNotice(
      "Press " +
        keys.undo +
        " in the confirmation window to undo the latest agent save. Manual saves are preserved.",
    );
  }
  async function post(path: string, body: unknown = {}, success = "") {
    if (pending.current || !online) return;
    pending.current = true;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const res = await api.post(path, body);
      if (res.ok === false) throw Error("Command rejected");
      if (
        path.endsWith("/approve") &&
        res.approval_id &&
        res.run_id &&
        !res.replayed
      )
        desktop?.action("minimize");
      setNotice(success);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Request failed");
    } finally {
      await load();
      pending.current = false;
      setBusy(false);
    }
  }
  function pause() {
    if (status)
      void post(
        "/sessions/" +
          encodeURIComponent(status.session_id) +
          (paused ? "/resume" : "/pause"),
      );
  }
  function escape() {
    desktop?.action("later");
    if (running)
      void post(
        "/runs/" + encodeURIComponent(running.id) + "/cancel",
        {},
        "Stop requested",
      );
  }
  function approve(p: Proposal) {
    if (
      !online ||
      paused ||
      running ||
      busy ||
      p.notification !== "notified" ||
      p.expires_at <= Date.now() / 1000
    )
      return;
    void post(
      "/proposals/" + encodeURIComponent(p.id) + "/approve",
      {
        expected_revision: p.revision,
        workflow_version: p.version,
        preview_hash: p.preview_hash,
        idempotency_key: crypto.randomUUID(),
      },
      "Approval sent",
    );
  }
  const handler = useRef((name: string) => {});
  handler.current = (name) => {
    if (name === "reveal") {
      go("console");
      setTimeout(
        () =>
          document
            .querySelector('[data-preview="active"]')
            ?.scrollIntoView({ block: "center" }),
        100,
      );
      return;
    }
    if (name === "stopTask") window.dispatchEvent(new Event("stopTask"));
    else if (name === "undo") undo();
    else if (name === "pause") pause();
    else if (name === "escape") escape();
    else if (name === "completion") void post("/autocomplete/request");
    else if (name === "refresh") {
      void load();
      go("console");
    } else go(name);
  };
  useEffect(() => {
    desktop?.listen(setTray);
    desktop?.navigate((name) => handler.current(name));
    if (bubble) return;
    void load();
    const stream = new EventSource("/api/v1/events");
    const refresh = () => {
      if (!pending.current) void load();
    };
    for (const event of [
      "suggestions.changed",
      "analysis.status",
      "analysis.completed",
      "workflow.created",
      "run.updated",
      "proposal.notified",
    ])
      stream.addEventListener(event, refresh);
    const timer = setInterval(() => {
      if (!pending.current) void load();
    }, 2500);
    return () => {
      clearInterval(timer);
      stream.close();
    };
  }, []);
  useEffect(() => {
    let last = -Infinity;
    function key(e: KeyboardEvent) {
      if (e.repeat) return;
      if (
        chord(e) === keys.undo &&
        !(
          e.target instanceof Element &&
          e.target.closest("input,textarea,[contenteditable]")
        )
      ) {
        e.preventDefault();
        if (bubble) desktop?.action("undo");
        else undo();
        return;
      }
      if (e.key === "Escape" || chord(e) === keys.stop) {
        if (desktop) desktop.action("escape");
        else escape();
        return;
      }
      if (!desktop && chord(e) === keys.preview) {
        e.preventDefault();
        void post("/autocomplete/request");
        return;
      }
      if (
        chord(e) !== keys.accept ||
        !proposal ||
        page !== "console" ||
        document.querySelector('[role="dialog"]')
      ) {
        last = -Infinity;
        return;
      }
      const now = performance.now();
      if (
        (keys.accept !== "Tab" || now - last <= 350) &&
        document.activeElement?.closest('[data-preview="active"]')
      ) {
        e.preventDefault();
        approve(proposal);
        last = -Infinity;
      } else last = now;
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [proposal, paused, page, online, busy, running, keys]);
  if (bubble)
    return (
      <aside
        className={
          tray.spotlight ? "spot-open" : tray.expanded ? "expanded" : ""
        }
        onContextMenu={(e) => {
          e.preventDefault();
          desktop?.action("menu");
        }}
      >
        <Spotlight visible={!!tray.spotlight} glow={setGlow} />
        {tray.expanded && !tray.spotlight && (
          <div>
            <small>MARBLE · {tray.label.slice(0, 22) || "AUTOMATION"}</small>
            <p>
              {tray.phase === "running"
                ? "Run in progress"
                : "Automate this workflow?"}
            </p>
            <button
              onClick={() =>
                desktop?.action(tray.phase === "running" ? "escape" : "review")
              }
            >
              {tray.phase === "running" ? "Stop" : "Review steps"}
            </button>
            <button onClick={() => desktop?.action("later")}>Hide</button>
          </div>
        )}
        <button
          className="orb"
          data-activity={
            tray.expanded && !tray.spotlight
              ? tray.activity
              : glow || tray.activity
          }
          title={"Marble · " + tray.activity}
          aria-label={"Show Marble · " + tray.activity}
          onClick={() => desktop?.action("dot")}
        >
          {!glow && tray.activity === "paused" ? "Ⅱ" : logo}
        </button>
      </aside>
    );
  return (
    <main>
      <header>
        {logo}
        <strong>Marble Cognition</strong>
        <small>{!online ? "OFFLINE" : activity.toUpperCase()}</small>
        <span />
        <button onClick={() => go("console")}>Console</button>
        <button onClick={() => go("Tasks")}>Tasks</button>
        <button onClick={() => go("Memory")}>Memory</button>
        <button onClick={() => go("General")}>Preferences</button>
      </header>
      {!online && (
        <p role="alert">
          Waiting for the backend. Open the authenticated dashboard link from
          the backend CLI.
        </p>
      )}
      {error && <p role="alert">{error}</p>}
      {notice && <p role="status">{notice}</p>}
      {page === "Tasks" ? (
        <Tasks />
      ) : page === "Memory" ? (
        <Memory />
      ) : page === "console" ? (
        <>
          {status && (
            <>
              <div className="livebar">
                <span>
                  {status.recorder.alive
                    ? "Recorder connected"
                    : "Recorder offline"}{" "}
                  · {status.recorder.frames_sent} frames · {status.model.model}{" "}
                  · {status.model.calls} calls
                </span>
                {running && (
                  <button onClick={escape}>Stop {running.status}</button>
                )}
              </div>
              {status.model.last_error && (
                <p role="alert">{status.model.last_error}</p>
              )}
              {status.semantic && (
                <p className="semantic">
                  Screen memory · {status.semantic.lines} passages ·{" "}
                  {status.semantic.state} · {status.semantic.adapter}
                </p>
              )}
              <div className="cases">
                {(["a", "b"] as const).map((id) => (
                  <button
                    key={id}
                    disabled={!online || busy || !!running}
                    onClick={() =>
                      post(
                        "/demo/open-" + id,
                        {},
                        "Opened scenario " +
                          id.toUpperCase() +
                          " on the test desktop",
                      )
                    }
                  >
                    <strong>
                      {id === "a" ? "A · Inbox → CRM" : "B · Support Desk"} ↗
                    </strong>
                    <span>
                      {id === "a"
                        ? "Transfer inquiries into contact records."
                        : "Route billing and technical tickets."}
                    </span>
                  </button>
                ))}
              </div>
              <details className="guide">
                <summary>How to test both scenarios</summary>
                <p>
                  <strong>A · Inbox → CRM</strong> Open A-101, A-102 and A-103
                  one at a time. Transfer the sender, company and subject to the
                  CRM and save each draft. Open A-104 and wait for a suggestion.
                </p>
                <p>
                  <strong>B · Support Desk</strong> Classify T-201, T-202 and
                  T-203 and save each assignment. Try the ambiguous T-205,
                  answer any question in this console, then open T-208 to check
                  the learned rule.
                </p>
                <p>
                  Use the scenario windows on the test desktop. Suggestions
                  require observed activity and may take a few moments. Review
                  each proposed run before approval.
                </p>
              </details>
              {questions.map((q) => (
                <section key={q.id}>
                  <h2>{q.question}</h2>
                  {q.options.map((o) => (
                    <button
                      key={o}
                      disabled={busy || !online}
                      onClick={() =>
                        post("/questions/" + q.id + "/answer", {
                          expected_revision: q.revision,
                          answer: o,
                        })
                      }
                    >
                      {o}
                    </button>
                  ))}
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      void post("/questions/" + q.id + "/answer", {
                        expected_revision: q.revision,
                        answer: new FormData(e.currentTarget).get("answer"),
                      });
                    }}
                  >
                    <input required name="answer" placeholder="Your answer" />
                    <button disabled={!online || busy}>Answer</button>
                  </form>
                </section>
              ))}
              {proposals.map((p) => (
                <section
                  key={p.id}
                  data-preview={p === proposal ? "active" : undefined}
                >
                  <small>
                    {p.notification} {p.held_reason}
                  </small>
                  <h2>
                    {p.target_context?.source_title} · {p.record_key}
                  </h2>
                  <p>{p.rationale}</p>
                  {Object.entries(p.parameters).map(([key, v]) => (
                    <div className="entry" key={key}>
                      <b>{key}</b>
                      {v || "Missing"}
                    </div>
                  ))}
                  <details>
                    <summary>Steps and evidence</summary>
                    <pre>
                      {JSON.stringify(
                        { steps: p.plan, evidence: p.evidence },
                        null,
                        2,
                      )}
                    </pre>
                  </details>
                  {p.notification === "notified" && (
                    <button
                      className="primary"
                      disabled={
                        !online ||
                        busy ||
                        paused ||
                        !!running ||
                        p.expires_at <= Date.now() / 1000
                      }
                      onKeyDown={(e) => {
                        if (e.key === "Enter") e.preventDefault();
                      }}
                      onClick={() => approve(p)}
                    >
                      Approve this run
                    </button>
                  )}
                  {["later", "reject"].map((kind) => (
                    <button
                      key={kind}
                      disabled={!online || busy}
                      onClick={() =>
                        post("/proposals/" + p.id + "/dismiss", { kind })
                      }
                    >
                      {kind}
                    </button>
                  ))}
                </section>
              ))}
              <section className="recognized">
                <h2>Recognized workflows · {workflows.length}</h2>
                {!workflows.length && (
                  <p>
                    No patterns recognized yet. Complete the same workflow twice
                    to give Marble examples.
                  </p>
                )}
                {workflows.map(({ id, title, status, current: v }) => (
                  <details key={id}>
                    <summary>
                      <strong>{title}</strong> · {status} ·{" "}
                      {v?.human_episodes ?? 0} completed examples
                    </summary>
                    {v && (
                      <>
                        <p>{v.intent}</p>
                        <small>
                          VERSION {v.version} · {v.steps.length} STEPS
                        </small>
                        <ol>
                          {v.steps.map((step, i) => (
                            <li key={i}>
                              {step.op.replaceAll("_", " ")}{" "}
                              {step.target?.name ||
                                step.window ||
                                step.keys ||
                                step.expect_text}
                            </li>
                          ))}
                        </ol>
                        {v.expected_result && (
                          <p>Expected result · {v.expected_result}</p>
                        )}
                        {!v.executor_supported && (
                          <p>Automation unavailable · {v.unsupported_reason}</p>
                        )}
                      </>
                    )}
                  </details>
                ))}
              </section>
              <Tasks timeline />
              <History
                onRunError={setRunError}
                key={status.session_id}
                session={status.session_id}
              />
            </>
          )}
        </>
      ) : (
        <>
          <h1>Preferences</h1>
          {["General", "Model", "Shortcuts"].map((tab) => (
            <button
              key={tab}
              aria-pressed={page === tab}
              onClick={() => go(tab)}
            >
              {tab}
            </button>
          ))}
          <section>
            {page === "Shortcuts" ? (
              <Shortcuts
                keys={keys}
                save={(shortcuts) =>
                  void post(
                    "/settings/suggestions",
                    { shortcuts },
                    "Shortcuts saved",
                  )
                }
              />
            ) : page === "General" ? (
              prefs ? (
                <form
                  key={prefs.workflow_idle_s + "-" + prefs.autocomplete_idle_s}
                  onSubmit={(e) => {
                    e.preventDefault();
                    const fields = new FormData(e.currentTarget);
                    void post(
                      "/settings/suggestions",
                      {
                        workflow_idle_s: Number(fields.get("workflow_idle_s")),
                        autocomplete_idle_s: Number(
                          fields.get("autocomplete_idle_s"),
                        ),
                      },
                      "Suggestion delays saved.",
                    );
                  }}
                  onChange={() => setNotice("")}
                >
                  <div className="general-controls">
                    <button
                      type="button"
                      role="switch"
                      aria-label="Continuously record and suggest"
                      aria-checked={!paused}
                      disabled={busy || !online}
                      onClick={pause}
                    >
                      <span>
                        Continuously record and suggest
                        <small>
                          Turn off to pause background activity. Spotlight stays
                          available.
                        </small>
                      </span>
                      <span className="toggle-track" aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      role="switch"
                      aria-label="Autocomplete suggestions"
                      aria-checked={prefs.autocomplete_enabled}
                      disabled={busy || !online}
                      onClick={() =>
                        post("/settings/suggestions", {
                          autocomplete_enabled: !prefs.autocomplete_enabled,
                        })
                      }
                    >
                      <span>
                        Autocomplete suggestions
                        <small>
                          {paused && prefs.autocomplete_enabled
                            ? "Suggestions will resume when you resume recording."
                            : "Show inline suggestions in accessible text fields."}
                        </small>
                      </span>
                      <span className="toggle-track" aria-hidden="true" />
                    </button>
                  </div>
                  <h2>Suggestion delays</h2>
                  <details className="guide">
                    <summary>Browser autocomplete setup</summary>
                    <p>
                      In Chrome, open <code>chrome://accessibility</code> and
                      enable Native accessibility API support, Web accessibility
                      and Text metrics. Return to the page and type in a text
                      field.
                    </p>
                    <p>
                      Pause at the end of your text for{" "}
                      {prefs.autocomplete_idle_s} seconds. Accept a gray
                      suggestion with{" "}
                      {keys.accept === "Tab" ? "Tab Tab" : keys.accept}, or
                      dismiss it with Escape.
                    </p>
                    <p>
                      Marble looks for a match in local screen memory. On a
                      separate browser display, only the last 240 characters of
                      the focused page field are used to search. The browser
                      address bar and password fields are excluded.
                    </p>
                  </details>
                  <div className="delay-fields">
                    <label>
                      After desktop activity (seconds)
                      <input
                        type="number"
                        required
                        min="0.1"
                        step="0.1"
                        max="3600"
                        name="workflow_idle_s"
                        defaultValue={prefs.workflow_idle_s}
                      />
                    </label>
                    <label>
                      After typing (seconds)
                      <input
                        type="number"
                        required
                        min="0.1"
                        step="0.1"
                        max="3600"
                        name="autocomplete_idle_s"
                        defaultValue={prefs.autocomplete_idle_s}
                      />
                    </label>
                  </div>
                  <button disabled={!online || busy} className="primary">
                    Save delays
                  </button>
                </form>
              ) : (
                <p>Waiting for suggestion settings…</p>
              )
            ) : (
              <>
                <p>
                  Active backend model · {status?.model.model || "Unavailable"}
                </p>
                {providers.map((provider) => {
                  const source = apiKeys?.[provider];
                  const locked = source === "env";
                  return (
                    <div className="keyRow" key={provider}>
                      <label>
                        {provider} API key
                        <input
                          className={locked ? "configured" : ""}
                          disabled={!source || locked}
                          autoComplete="off"
                          spellCheck={false}
                          value={
                            locked || source === "session" ? "************" : ""
                          }
                          placeholder="Paste API key"
                          onChange={() => {}}
                          onBeforeInput={(e) => e.preventDefault()}
                          onPaste={(e) => {
                            e.preventDefault();
                            const value = e.clipboardData
                              .getData("text")
                              .trim();
                            if (value && !locked)
                              void updateKeys(provider, value);
                          }}
                          onCopy={(e) => e.preventDefault()}
                          onCut={(e) => e.preventDefault()}
                          onDrop={(e) => e.preventDefault()}
                          onDragStart={(e) => e.preventDefault()}
                          onContextMenu={(e) => e.preventDefault()}
                        />
                      </label>
                      {locked && <span>Configured in .env</span>}
                      {source === "session" && (
                        <button
                          type="button"
                          onClick={() => updateKeys(provider, "")}
                        >
                          Clear
                        </button>
                      )}
                    </div>
                  );
                })}
                {keyError && <p role="alert">Unable to read key settings.</p>}
                <p>
                  {desktop
                    ? "Green fields use the root .env file. "
                    : "Environment status is available in the desktop app. "}
                  Paste with Ctrl+V. Pasted keys stay in memory until{" "}
                  {desktop ? "you quit Marble" : "this page reloads"}. The
                  running backend uses its own startup credentials.
                </p>
              </>
            )}
          </section>
        </>
      )}
    </main>
  );
}
