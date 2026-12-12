import { useEffect, useState } from "react";
import { api } from "./api";
import { localTime } from "./time";

type Frame = {
  id: string;
  captured_at: string;
  window_title: string;
  indexed: boolean;
  image: boolean;
};
type Line = { text: string; seen: number; embedded: boolean };
type View = {
  lines: number;
  state: string;
  adapter: string;
  scope: string;
  matches: number;
  frames: Frame[];
  records: Line[];
};

/** Read-only view of the local screen memory (screen_vectors) and recent screenshots. */
export function Memory() {
  const [query, setQuery] = useState("");
  const [view, setView] = useState<View | null>(null);
  const [error, setError] = useState("");
  const [open, setOpen] = useState("");

  useEffect(() => {
    let alive = true;
    const load = () =>
      api
        .get(`/memory?limit=300&q=${encodeURIComponent(query)}`)
        .then((v: View) => {
          if (!alive) return;
          setView(v);
          setError("");
        })
        .catch((e: Error) => alive && setError(e.message));
    const first = setTimeout(load, query ? 250 : 0);
    const timer = setInterval(load, 3000);
    return () => {
      alive = false;
      clearTimeout(first);
      clearInterval(timer);
    };
  }, [query]);

  return (
    <div className="memory">
      <h1>Screen memory</h1>
      <p>
        Text read from screenshots of this desktop and stored locally in{" "}
        <code>out/copilot.sqlite</code>. Autocomplete only suggests text listed
        here. Refreshes every 3 seconds.
      </p>
      {error && <p role="alert">{error}</p>}
      {view && (
        <div className="livebar">
          <span>
            {view.lines} lines stored · {view.state} · {view.adapter} ·{" "}
            {view.scope}
          </span>
        </div>
      )}
      <section>
        <h2>Recent screenshots</h2>
        <p>
          A screenshot is taken 0.7 s after each click, key press or scroll.
          Its text is in the database once it shows “Indexed”. When screenshots
          arrive faster than OCR, the newest is read first and skipped ones
          follow when the desktop is quiet.
        </p>
        <ul className="frames">
          {view?.frames.map((f) => (
            <li key={f.id}>
              <button
                aria-expanded={open === f.id}
                disabled={!f.image}
                onClick={() => setOpen(open === f.id ? "" : f.id)}
              >
                <time>{localTime(f.captured_at)}</time>
                <span>{f.window_title || "Untitled window"}</span>
                <b data-indexed={f.indexed}>
                  {f.indexed ? "Indexed" : "Waiting"}
                </b>
              </button>
              {open === f.id && (
                <img
                  src={`/api/v1/artifacts/${f.id}`}
                  alt={`Screenshot of ${f.window_title}`}
                />
              )}
            </li>
          ))}
          {view && !view.frames.length && <li>No screenshots yet.</li>}
        </ul>
      </section>
      <section>
        <h2>Stored text</h2>
        <input
          type="search"
          value={query}
          placeholder="Search stored lines, e.g. a word from the web page"
          aria-label="Search stored lines"
          onChange={(e) => setQuery(e.target.value)}
        />
        {view && (
          <p>
            {view.matches} {query ? "matching" : ""} lines
            {view.matches > view.records.length
              ? `, newest ${view.records.length} shown`
              : ""}
          </p>
        )}
        <table className="records">
          <thead>
            <tr>
              <th>Last seen</th>
              <th>Text</th>
            </tr>
          </thead>
          <tbody>
            {view?.records.map((r) => (
              <tr key={r.text}>
                <td>{localTime(new Date(r.seen * 1000).toISOString())}</td>
                <td>
                  {r.text}
                  {!r.embedded && <small> · no vector</small>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
