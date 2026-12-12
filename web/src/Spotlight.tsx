import { useState, useEffect, useRef } from "react";
import { api } from "./api";
import { localTime } from "./time";

export const defaults: Record<string, string> = {
  spotlight: "Alt+Shift+Space",
  preview: "Control+Alt+Space",
  accept: "Tab",
  undo: "Control+Shift+Z",
  stop: "Escape",
};
const labels: Record<string, string> = {
  spotlight: "Open Spotlight",
  preview: "Request autocomplete",
  accept: "Accept completion",
  undo: "Undo Marble entry",
  stop: "Stop or dismiss",
};
export function chord(e: KeyboardEvent) {
  const key =
    e.code === "Space"
      ? "Space"
      : e.key.length === 1
        ? e.key.toUpperCase()
        : e.key;
  return e.metaKey
    ? ""
    : [e.ctrlKey && "Control", e.altKey && "Alt", e.shiftKey && "Shift", key]
        .filter(Boolean)
        .join("+");
}
export function Shortcuts({
  keys,
  save,
}: {
  keys: Record<string, string>;
  save: (v: Record<string, string>) => void;
}) {
  const [draft, set] = useState(keys);
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        save(draft);
      }}
    >
      <h2>Keyboard shortcuts</h2>
      <p>
        Focus a field and press Ctrl or Alt with a letter, number or Space.
        Escape always stops or dismisses.
      </p>
      {Object.keys(defaults).map((k) => (
        <label key={k}>
          {labels[k]}{" "}
          <input
            readOnly
            value={draft[k] === "Tab" ? "Tab Tab" : draft[k]}
            onKeyDown={(e) => {
              if (e.key === "Tab") return;
              e.stopPropagation();
              e.preventDefault();
              const combo = chord(e.nativeEvent);
              if (/^(Control|Alt).*\+([A-Z0-9]|Space)$/.test(combo))
                set({ ...draft, [k]: combo });
            }}
          />
        </label>
      ))}
      <button type="button" onClick={() => set(defaults)}>
        Restore defaults
      </button>{" "}
      <button>Save shortcuts</button>
    </form>
  );
}
type Task = {
  id: string;
  state: string;
  target: string;
  prompt: string;
  steps: string[];
  results: string[];
  errors: string[];
  at: string;
};
function Details({ task: t }: { task: Task }) {
  return (
    <article>
      <small>
        {t.target} · {t.state.toUpperCase()}
      </small>
      <ol>
        {t.steps.map((s, i) => (
          <li key={i}>
            <code>{s}</code>
            {t.results[i] && <pre>{t.results[i]}</pre>}
          </li>
        ))}
      </ol>
      {t.errors.map((e, i) => (
        <p role="alert" key={i}>
          {e}
        </p>
      ))}
    </article>
  );
}
export function Tasks({ timeline = false }) {
  const [tasks, set] = useState<Task[]>([]);
  const [err, error] = useState("");
  useEffect(() => {
    const load = () =>
      api
        .get("/tasks")
        .then(set)
        .catch((e) => error(e.message));
    void load();
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, []);
  return (
    <section className="tasks">
      <h2>{timeline ? "Task timeline" : "Tasks"}</h2>
      {err || (!tasks.length && "No tasks yet. Click the Marble dot to start.")}
      <section className={timeline ? "taskstrip" : ""}>
        {tasks.map((t) => (
          <details key={t.id}>
            <summary title={t.prompt}>
              {t.state === "error" ? "⚠" : t.state === "done" ? "✓" : "◇"}{" "}
              {localTime(t.at, !timeline)} {!timeline && t.prompt}
            </summary>
            {timeline && <p>{t.prompt}</p>}
            <Details task={t} />
          </details>
        ))}
      </section>
    </section>
  );
}
export function Spotlight({
  visible,
  glow,
}: {
  visible: boolean;
  glow: (s: string) => void;
}) {
  const [task, set] = useState<Task>(),
    [prompt, edit] = useState(""),
    [err, error] = useState(""),
    [pending, busy] = useState(false);
  const [submitted, resize] = useState(false);
  useEffect(
    () => window.marble?.action("spotSize", Number(submitted)),
    [submitted],
  );
  const generation = useRef(0);
  const input = useRef<HTMLTextAreaElement>(null);
  const state = task?.state,
    active = state === "thinking" || state === "running";
  useEffect(() => {
    if (visible) input.current?.focus();
  }, [visible]);
  useEffect(() => {
    window.marble?.action("taskActive", Number(active));
    glow(err ? "error" : state === "done" ? "success" : state || "");
    if (state === "done") {
      const timer = setTimeout(() => glow(""), 1800);
      return () => clearTimeout(timer);
    }
  }, [state, err]);
  useEffect(() => {
    if (!active) return;
    let live = true;
    const timer = setInterval(
      () =>
        api
          .get("/tasks")
          .then((rows: Task[]) => {
            const row = rows.find((r) => r.id === task?.id);
            if (live && row) set(row);
          })
          .catch((e) => error(e.message)),
      450,
    );
    return () => {
      live = false;
      clearInterval(timer);
    };
  }, [active, task?.id]);
  async function send(action: string) {
    if (action === "plan") resize(true);
    const request = ++generation.current;
    busy(true);
    error("");
    try {
      const next = await api.post("/tasks", { action, id: task?.id, prompt });
      if (request !== generation.current) {
        if (action !== "cancel")
          await api.post("/tasks", { action: "cancel", id: next.id });
        return;
      }
      set(action === "cancel" ? undefined : next);
    } catch (e) {
      error(String(e));
    } finally {
      busy(false);
    }
  }
  function close() {
    resize(false);
    generation.current++;
    if (task && (active || state === "review")) void send("cancel");
    set(undefined);
    edit("");
    error("");
    window.marble?.action("later");
  }
  useEffect(() => {
    window.addEventListener("stopTask", close);
    return () => window.removeEventListener("stopTask", close);
  });
  return (
    <form
      className={submitted ? "spot" : "spot compact"}
      hidden={!visible}
      onSubmit={(e) => {
        e.preventDefault();
        void send("plan");
      }}
    >
      <small>MARBLE · SPOTLIGHT</small>
      <button type="button" onClick={close} aria-label="Close Spotlight">
        ×
      </button>
      <textarea
        aria-label="Automation prompt"
        ref={input}
        placeholder="What would you like Marble to do?"
        value={prompt}
        disabled={active || pending}
        onChange={(e) => edit(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            if (prompt.trim()) void send("plan");
          }
        }}
      />
      {!submitted && (
        <button
          type="submit"
          className="send"
          aria-label="Submit prompt"
          disabled={!prompt.trim()}
        >
          ↑
        </button>
      )}
      <section>
        {err && <p role="alert">{err}</p>}
        {task ? (
          <Details task={task} />
        ) : (
          <p>
            Try “Check disk space and show uptime”. Requests may use your
            configured model. Keep secrets out of prompts.
          </p>
        )}
      </section>
      <footer>
        {active ? (
          <button type="button" onClick={close}>
            Stop
          </button>
        ) : (
          <>
            {task &&
              prompt === task.prompt &&
              (state === "review" ||
                (state === "error" && task.steps.length > 0)) && (
                <button
                  type="button"
                  disabled={pending}
                  onClick={() => void send("run")}
                >
                  {state === "error"
                    ? "Retry remaining steps"
                    : task.steps.some(
                          (s) => !s.startsWith("open ") && s !== "calculator",
                        )
                      ? "Approve & run commands"
                      : "Approve & run"}
                </button>
              )}
            <button disabled={!prompt.trim() || pending}>
              {state === "error" && !task?.steps.length
                ? "Retry"
                : task
                  ? "Revise plan"
                  : "Submit"}
            </button>
            {task && (
              <button
                disabled={pending}
                type="button"
                onClick={() => {
                  resize(false);
                  generation.current++;
                  if (state === "review") void send("cancel");
                  set(undefined);
                  edit("");
                  input.current?.focus();
                }}
              >
                New
              </button>
            )}
          </>
        )}
      </footer>
    </form>
  );
}
