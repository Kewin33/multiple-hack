import { agentState, type AgentState } from "./agent";
import { newestCreated } from "./time";
import { api } from "./api";
import type { Status, Proposal, IntentQuestion } from "../../contracts/api-v1";
import { History } from "./History";
import { useEffect, useState, useRef } from "react";

const providers = ["Gemini", "OpenAI"] as const;
type Provider = (typeof providers)[number];
type KeyStatus = Record<Provider, "env" | "session" | "empty">;
const browserKeys = new Map<Provider, string>();
type State = {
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
  const [delay, setDelay] = useState(localStorage.delay || "1.5");
  const [keys, setKeys] = useState<KeyStatus>();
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
  const [saved, save] = useState(false);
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
  const running = status?.executor.current_run;
  const paused = status?.paused ?? true;
  const proposal = proposals.find((p) => p.notification === "notified");
  const pending = useRef(false);
  const sequence = useRef(0);
  async function load() {
    const id = ++sequence.current;
    try {
      const [s, p, q]: [
        Status,
        { items: Proposal[] },
        { items: IntentQuestion[] },
      ] = await Promise.all([
        api.get("/status"),
        api.get("/proposals"),
        api.get("/questions"),
      ]);
      if (id !== sequence.current) return;
      if (!s.session_id) throw Error();
      const items = p.items.filter(
        (x) => x.session_id === s.session_id && x.status === "pending",
      );
      setStatus(s);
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
      activity,
      paused: !online || paused,
      run: running?.id || "",
      hint: proposal?.id || "",
      label: proposal?.target_context?.record_key || proposal?.record_key || "",
    });
  }, [activity, online, paused, running, proposal]);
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
      "To undo a saved draft or ticket assignment, press Ctrl+Shift+Z in its confirmation window.",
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
    if (name === "undo") undo();
    else if (name === "pause") pause();
    else if (name === "escape") escape();
    else if (name === "refresh") {
      void load();
      go("console");
    } else go(name);
  };
  useEffect(() => {
    desktop?.listen(setTray);
    desktop?.navigate((name) => handler.current(name));
    if (bubble) return;
    desktop?.action("delay", Number(delay));
    void load();
    const stream = new EventSource("/api/v1/events");
    const refresh = () => {
      if (!pending.current) void load();
    };
    for (const event of [
      "analysis.status",
      "analysis.completed",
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
        e.ctrlKey &&
        e.shiftKey &&
        !e.altKey &&
        !e.metaKey &&
        e.key.toLowerCase() === "z" &&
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
      if (e.key === "Escape") {
        if (bubble) desktop?.action("escape");
        else escape();
        return;
      }
      if (!desktop && e.ctrlKey && e.altKey && e.code === "Space") {
        e.preventDefault();
        void load();
        return;
      }
      if (
        e.key !== "Tab" ||
        e.shiftKey ||
        e.ctrlKey ||
        e.altKey ||
        e.metaKey ||
        !proposal ||
        page !== "console" ||
        document.querySelector('[role="dialog"]')
      ) {
        last = -Infinity;
        return;
      }
      const now = performance.now();
      if (
        now - last <= 350 &&
        document.activeElement?.closest('[data-preview="active"]')
      ) {
        e.preventDefault();
        approve(proposal);
        last = -Infinity;
      } else last = now;
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [proposal, paused, page, online, busy, running]);
  if (bubble)
    return (
      <aside
        className={tray.expanded ? "expanded" : ""}
        onContextMenu={(e) => {
          e.preventDefault();
          desktop?.action("menu");
        }}
      >
        {tray.expanded && (
          <div>
            <small>MARBLE · LIVE</small>
            <p>
              {tray.phase === "running"
                ? "Run in progress"
                : "Review suggestion " + tray.label}
            </p>
            <button
              onClick={() =>
                desktop?.action(tray.phase === "running" ? "escape" : "console")
              }
            >
              {tray.phase === "running" ? "Stop" : "Review"}
            </button>
            <button onClick={() => desktop?.action("later")}>Hide</button>
          </div>
        )}
        <button
          className="orb"
          data-activity={tray.activity}
          title={"Marble · " + tray.activity}
          aria-label={"Show Marble · " + tray.activity}
          onClick={() => desktop?.action("restore")}
        >
          {tray.activity === "paused" ? "Ⅱ" : logo}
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
        <button disabled={busy || !online} onClick={pause}>
          {paused ? "Resume" : "Pause"}
        </button>
        <button onClick={() => go("console")}>Console</button>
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
      {page === "console" ? (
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
          {["General", "Model"].map((tab) => (
            <button
              key={tab}
              aria-pressed={page === tab}
              onClick={() => go(tab)}
            >
              {tab}
            </button>
          ))}
          <section>
            <form
              onChange={() => save(false)}
              onSubmit={(e) => {
                e.preventDefault();
                if (page === "General") {
                  localStorage.delay = delay;
                  desktop?.action("delay", Number(delay));
                } else {
                  // The backend owns model selection.
                }
                save(true);
              }}
            >
              {page === "General" ? (
                <>
                  <label>
                    Idle time before a suggestion (seconds)
                    <input
                      type="number"
                      required
                      min="1"
                      step="0.1"
                      max="3600"
                      value={delay}
                      onChange={(e) => setDelay(e.target.value)}
                    />
                  </label>
                  <p>
                    Desktop notifications wait for the backend and idle time
                    after you stop using the mouse and keyboard.
                  </p>
                </>
              ) : (
                <>
                  <p>
                    Active backend model ·{" "}
                    {status?.model.model || "Unavailable"}
                  </p>
                  {providers.map((provider) => {
                    const source = keys?.[provider];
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
                              locked || source === "session"
                                ? "************"
                                : ""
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
              <button className="primary">Save preferences</button>{" "}
              {saved && <span role="status">Saved locally</span>}
            </form>
          </section>
        </>
      )}
    </main>
  );
}
