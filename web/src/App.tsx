import { api } from "./api";
import type { Status } from "../../contracts/api-v1";
import { History } from "./History";
import { useEffect, useState } from "react";
import sample from "../../contracts/examples/proposal-detail.json";

type State = { paused: boolean; expanded: boolean; phase: string };
declare global {
  interface Window {
    marble?: {
      action: (name: string, value?: number) => void;
      listen: (fn: (s: State) => void) => void;
      navigate: (fn: (s: string) => void) => void;
    };
  }
}
const desktop = window.marble;
const bubble = location.hash === "#bubble";
const logo = <img width="40" height="40" src="./marble.png" alt="" />;
const record = sample.target_context.record_key;

export function App() {
  const [{ paused, expanded, phase }, setState] = useState<State>({
    phase: "ready",
    paused: false,
    expanded: false,
  });
  const [session, setSession] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const connected =
    !desktop &&
    document.cookie.split("; ").some((s) => s.startsWith("copilot_csrf="));
  const [page, go] = useState("console");
  const [delay, setDelay] = useState(localStorage.delay || "1.5");
  const [model, setModel] = useState(
    localStorage.model || sample.workflow_version.model,
  );
  const [masked, mask] = useState("");
  const [saved, save] = useState(false);
  useEffect(() => {
    if (connected)
      api
        .get("/status")
        .then((status: Status) => {
          if (!status.session_id) throw Error();
          setSession(status.session_id);
          setState((s) => ({ ...s, paused: status.paused }));
        })
        .catch(() =>
          setError("Could not read recorder status. Reload to reconnect."),
        );
    desktop?.listen(setState);
    desktop?.navigate(go);
    if (!bubble) desktop?.action("delay", Number(localStorage.delay || 1.5));
  }, []);
  useEffect(() => {
    save(false);
    mask("");
  }, [page]);
  const action = async (name: string) => {
    if (desktop) return desktop.action(name);
    if (name === "pause") {
      if (connected) {
        if (busy || !session) return;
        setBusy(true);
        try {
          const result = await api.post(
            "/sessions/" +
              encodeURIComponent(session) +
              (paused ? "/resume" : "/pause"),
          );
          if (result.status !== (paused ? "observing" : "paused"))
            throw Error();
          setError("");
        } catch {
          setError("Could not confirm recorder state. Reload to check.");
          return;
        } finally {
          setBusy(false);
        }
      }
      setState({ paused: !paused, expanded: false, phase: "ready" });
    } else if (!paused) {
      if (name === "preview" && phase !== "running")
        setState({ paused, expanded: true, phase: "ready" });
      if (name === "restore") setState({ paused, expanded: true, phase });
      if (name === "accept" && expanded && phase === "ready")
        setState({ paused, expanded: true, phase: "running" });
      if (name === "later" || name === "review" || name === "escape")
        setState({
          paused,
          expanded: false,
          phase: name === "escape" && phase === "running" ? "stopped" : phase,
        });
    }
  };
  useEffect(() => {
    if (desktop || phase !== "running") return;
    const id = setTimeout(
      () => setState((s) => ({ ...s, phase: "completed" })),
      3000,
    );
    return () => clearTimeout(id);
  }, [phase]);
  useEffect(() => {
    let last = -Infinity;
    function key(e: KeyboardEvent) {
      if (e.repeat) return;
      if (e.key === "Escape") {
        void action("escape");
        if (connected && session)
          api
            .get("/status")
            .then((s: Status) => {
              const run = s.executor.current_run;
              if (run)
                return api.post(
                  "/runs/" + encodeURIComponent(run.id) + "/cancel",
                );
            })
            .catch(() =>
              setError("Could not confirm stop. Check the active run."),
            );
        return;
      }
      if (!desktop && e.ctrlKey && e.altKey && e.code === "Space") {
        e.preventDefault();
        void action("preview");
        return;
      }
      if (
        e.key !== "Tab" ||
        e.shiftKey ||
        e.ctrlKey ||
        e.altKey ||
        e.metaKey ||
        document.querySelector('[role="dialog"]') ||
        !expanded ||
        phase !== "ready"
      ) {
        last = -Infinity;
        return;
      }
      const now = performance.now();
      if (now - last <= 350) {
        e.preventDefault();
        void action("accept");
        last = -Infinity;
      } else last = now;
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [paused, expanded, phase, session]);
  const assistant = (
    <aside
      className={expanded ? "expanded" : ""}
      onContextMenu={(e) => {
        e.preventDefault();
        action("menu");
      }}
    >
      {expanded && (
        <div>
          <small>
            MARBLE · DEMO {phase === "ready" ? " · TAB TAB TO ACCEPT" : ""}
          </small>
          <p>
            {phase === "running"
              ? "Completing " + record + "…"
              : phase === "completed"
                ? "Demo completed · " + record
                : phase === "stopped"
                  ? "Demo stopped"
                  : "Copy request " + record + " into the CRM?"}
          </p>
          {phase === "ready" ? (
            <>
              <button onClick={() => action("accept")}>Accept</button>
              <button
                onClick={() => {
                  go("review");
                  action("review");
                }}
              >
                Review
              </button>
            </>
          ) : phase === "running" ? (
            <button onClick={() => action("escape")}>Stop</button>
          ) : null}
          <button onClick={() => action("later")}>Hide</button>
        </div>
      )}
      <button
        className="orb"
        aria-label={paused ? "Resume" : "Show last notification"}
        onClick={() => {
          action(paused ? "pause" : "restore");
        }}
      >
        {paused ? "Ⅱ" : logo}
      </button>
    </aside>
  );
  if (bubble) return assistant;
  return (
    <main>
      <header>
        {logo}
        <strong>Marble Cognition</strong>
        <small>DEMO</small>
        <span />
        <button onClick={() => go("console")}>Console</button>
        <button onClick={() => go("General")}>Preferences</button>
      </header>
      {error && <p role="alert">{error}</p>}
      {page === "console" || page === "review" ? (
        <>
          {page === "console" && <History />}
          <div className="demoTools">
            <button
              disabled={paused || phase === "running"}
              onClick={() => action("preview")}
            >
              Show suggestion ↗
            </button>
            <button
              disabled={busy || (connected && !session)}
              onClick={() => action("pause")}
            >
              {paused ? "Resume" : "Pause"}
            </button>
          </div>
          <p role="status">
            {paused
              ? "Paused"
              : phase === "running"
                ? "Demo in progress · Esc to stop"
                : phase === "completed"
                  ? "Demo completed"
                  : phase === "stopped"
                    ? "Demo stopped"
                    : "Ctrl+Alt+Space for a suggestion · Tab twice to accept · Esc to dismiss"}
          </p>
          <section>
            <small>REQUEST {record} &nbsp; → &nbsp; CRM</small>
            <h2>Review the proposed entry</h2>
            {Object.entries(sample.parameters).map(([key, value]) => (
              <div className="entry" key={key}>
                <b>{key}</b>
                {value}
              </div>
            ))}
            <p>Sample data only. No records will be changed.</p>
          </section>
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
                  localStorage.model = model;
                  mask("");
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
                    The desktop demo shows one suggestion after you stop using
                    the mouse and keyboard.
                  </p>
                </>
              ) : (
                <>
                  <label>
                    Model
                    <select
                      value={model}
                      onChange={(e) => setModel(e.target.value)}
                    >
                      {[
                        sample.workflow_version.model,
                        "gemini-2.5-flash",
                        "gemini-2.5-pro",
                      ].map((m) => (
                        <option key={m}>{m}</option>
                      ))}
                    </select>
                  </label>
                  <label>
                    API key
                    <input
                      readOnly
                      autoComplete="off"
                      placeholder="Paste a sample key"
                      value={masked}
                      onPaste={(e) => {
                        e.preventDefault();
                        if (e.clipboardData.getData("text")) {
                          mask("************");
                          save(false);
                        }
                      }}
                      onCopy={(e) => e.preventDefault()}
                      onCut={(e) => e.preventDefault()}
                      onDrop={(e) => e.preventDefault()}
                      onContextMenu={(e) => e.preventDefault()}
                    />
                  </label>
                  <p>
                    Demo only. Use Ctrl+V to test pasting. Keys are discarded
                    immediately. Model selection stays on this device.
                  </p>
                </>
              )}
              <button className="primary">Save preferences</button>{" "}
              {saved && <span role="status">Saved locally</span>}
            </form>
          </section>
        </>
      )}
      {!desktop && assistant}
    </main>
  );
}
