"""Local OCR and vector retrieval. No screenshots or queries leave this module."""

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
import time
import urllib.request

CACHE = Path.home() / ".cache/marble/minilm"
FILES = {
    "model.onnx": (
        "onnx/model_quint8_avx2.onnx",
        "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21",
    ),
    "tokenizer.json": (
        "tokenizer.json",
        "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
    ),
}
PRIVATE = re.compile(
    r"password|passwort|passcode|one.time.code|authorization|secret|bearer|token|api.?key|private.key|"
    r"credit.card|verification.code|(?:\d[ -]?){9}|(?:sk-|ghp_|AIza)|[\w-]{28,}|https?://\S*[?@]",
    re.I,
)


def model_files(download=False):
    CACHE.mkdir(parents=True, exist_ok=True)
    for name, (remote, checksum) in FILES.items():
        path = CACHE / name
        if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == checksum:
            continue
        if not download:
            raise RuntimeError("Run uv run python -m copilot.semantic")
        url = (
            "https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/main/"
            + remote
        )
        with urllib.request.urlopen(url, timeout=60) as response:
            data = response.read(32_000_000)
        if hashlib.sha256(data).hexdigest() != checksum:
            raise ValueError("MiniLM checksum mismatch")
        path.write_bytes(data)


class Encoder:
    def __init__(self):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        model_files()
        self.tokenizer = Tokenizer.from_file(str(CACHE / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=96)
        self.tokenizer.enable_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.model = ort.InferenceSession(
            str(CACHE / "model.onnx"), options, providers=["CPUExecutionProvider"]
        )

    def encode(self, texts):
        import numpy as np

        tokens = self.tokenizer.encode_batch(texts)
        ids = np.asarray([t.ids for t in tokens], dtype=np.int64)
        mask = np.asarray([t.attention_mask for t in tokens], dtype=np.int64)
        hidden = self.model.run(
            None,
            dict(input_ids=ids, attention_mask=mask, token_type_ids=np.zeros_like(ids)),
        )[0]
        vectors = (hidden * mask[:, :, None]).sum(1) / mask.sum(1)[:, None]
        return [v.astype("<f4").tobytes() for v in vectors]


def completion(prefix, rows):
    """Rank exact continuations by context, or retrieve a strongly related labelled value."""
    best = (0, "")
    label_query = re.search(r"(?:[:=]|\b(?:is|at|to|on|was))\s*$", prefix, re.I)
    starts = [word.start() for word in re.finditer(r"\w+", prefix)][-16:]
    for text, distance in rows:
        score = 1 - distance
        text = text.rstrip(" |{}~")
        if PRIVATE.search(text):
            continue
        for start in starts:
            fragment = prefix[start:]
            if len(fragment.strip()) < 3:
                break
            match = re.search(r"(?<!\w)" + re.escape(fragment), text, re.I)
            if match and match.end() < len(text):
                tail = text[match.end() :]
                if len(tail.strip()) < 2:
                    continue
                if len(fragment.split()) == 1 and tail[0].isspace() and score < 0.35:
                    continue
                best = max(best, (score + 1 + min(len(fragment), 60) / 20, tail))
                break
        if score >= 0.58 and label_query and ":" in text:
            value = text.partition(":")[2].strip()
            if value:
                best = max(best, (score, ("" if prefix.endswith(" ") else " ") + value))
    return best[1][:160]


class ScreenMemory:
    def __init__(self, core):
        self.core = core
        self.db = core.store
        self.scope = core.desktop.kind + ":" + getattr(core.desktop, "display", ":1")
        self.state = "Starting"
        self.adapter = "Waiting for index"
        self.stop = threading.Event()
        self.wake = threading.Event()
        self.lock = threading.RLock()
        self.generation = 0
        self.children = []
        self.browser_status = ""
        self.db.x("""CREATE TABLE IF NOT EXISTS screen_vectors(
            scope TEXT, text TEXT, vector BLOB, seen REAL, PRIMARY KEY(scope,text))""")
        self.db.x(
            "CREATE TABLE IF NOT EXISTS indexed_frames(scope TEXT, id TEXT, PRIMARY KEY(scope,id))"
        )
        self.db.listeners.append(self.event)

    def status(self):
        n = self.db.one(
            "SELECT count(*) FROM screen_vectors WHERE scope=?", (self.scope,)
        )[0]
        return dict(
            lines=n,
            state="Paused" if self.core.paused else self.state,
            adapter=self.adapter + self.browser_status,
        )

    def records(self, search="", limit=200, frames=30):
        """Read-only view for the console: recent screenshots with index state and stored lines."""
        display = getattr(self.core.desktop, "display", ":1")
        native = self.core.desktop.kind == "native"
        shots = self.db.q(
            """SELECT a.id, e.captured_at, e.window_title, a.availability,
            EXISTS(SELECT 1 FROM indexed_frames f WHERE f.id=a.id AND f.scope=?) AS indexed
            FROM events e JOIN artifacts a ON a.id=e.artifact_id
            JOIN sessions s ON s.id=e.session_id JOIN desktop_instances d ON d.id=s.desktop_id
            WHERE e.type='frame' AND a.kind='screenshot' AND d.display=? AND (d.image_digest='native-x11')=?
            ORDER BY e.captured_at DESC LIMIT ?""",
            (self.scope, display, native, frames),
        )
        where, args = "scope=?", [self.scope]
        if search.strip():
            where += " AND text LIKE ? ESCAPE '\\'"
            args.append("%" + re.sub(r"([%_\\])", r"\\\1", search.strip()) + "%")
        lines = self.db.q(
            f"SELECT text, seen, vector IS NOT NULL AS embedded FROM screen_vectors WHERE {where} "
            "ORDER BY seen DESC, rowid DESC LIMIT ?",
            (*args, limit),
        )
        matches = self.db.one(f"SELECT count(*) FROM screen_vectors WHERE {where}", args)[0]
        return dict(
            **self.status(),
            scope=self.scope,
            matches=matches,
            frames=[
                dict(id=r["id"], captured_at=r["captured_at"], window_title=r["window_title"] or "",
                     indexed=bool(r["indexed"]), image=r["availability"] == "present")
                for r in shots
            ],
            records=[dict(text=r["text"], seen=r["seen"], embedded=bool(r["embedded"])) for r in lines],
        )

    def event(self, e):
        if e["event"] == "frame.captured":
            self.wake.set()
        if e["event"] in ("capture.status", "memory.reset"):
            with self.lock:
                self.generation += 1
                if e["event"] == "memory.reset":
                    self.db.x("DELETE FROM screen_vectors")
                    self.db.x("DELETE FROM indexed_frames")
                    self.db.x("""INSERT OR IGNORE INTO indexed_frames
                        SELECT DISTINCT CASE WHEN d.image_digest='native-x11' THEN 'native:' ELSE 'docker:' END || d.display,
                        e.artifact_id FROM events e JOIN sessions s ON e.session_id=s.id
                        JOIN desktop_instances d ON s.desktop_id=d.id WHERE e.artifact_id IS NOT NULL""")
            self.wake.set()

    def start(self):
        threading.Thread(target=self.run, daemon=True, name="screen-memory").start()

    def close(self):
        self.stop.set()
        self.wake.set()
        for child in self.children:
            if child.poll() is None:
                child.terminate()

    def enabled(self):
        return not (
            self.core.paused or self.stop.is_set() or self.core.executor.current
        )

    def run(self):
        try:
            import sqlite_vec

            with self.db.lock:
                self.db.con.enable_load_extension(True)
                try:
                    sqlite_vec.load(self.db.con)
                finally:
                    self.db.con.enable_load_extension(False)
            self.state = "Loading local MiniLM"
            self.encoder = Encoder()
            if not shutil.which("tesseract"):
                self.state = "Install Tesseract OCR"
                return
            threading.Thread(target=self.bridge, daemon=True, name="caret").start()
            while not self.stop.is_set():
                self.wake.clear()
                frame = self.db.one(
                    """SELECT a.id,a.path FROM artifacts a
                    JOIN events e ON e.artifact_id=a.id JOIN sessions s ON s.id=e.session_id
                    JOIN desktop_instances d ON d.id=s.desktop_id
                    WHERE a.availability='present' AND a.kind='screenshot' AND d.display=?
                    AND (d.image_digest='native-x11')=? AND NOT EXISTS
                    (SELECT 1 FROM indexed_frames f WHERE f.id=a.id AND f.scope=?)
                    ORDER BY a.created_at DESC LIMIT 1""",
                    (
                        getattr(self.core.desktop, "display", ":1"),
                        self.core.desktop.kind == "native",
                        self.scope,
                    ),
                )
                if not frame or not self.enabled():
                    self.state = "Ready"
                    self.wake.wait(5)
                    continue
                self.state = "Indexing screen text"
                generation = self.generation
                try:
                    lines = self.ocr(self.core.settings.data_dir / frame["path"])
                    self.index(frame["id"], lines, generation)
                except (OSError, subprocess.SubprocessError):
                    self.state = "OCR failed"
                    self.stop.wait(3)
                self.stop.wait(0.25)
        except RuntimeError as exc:
            self.state = (
                str(exc) if str(exc).startswith("Run uv") else "Index unavailable"
            )
        except Exception as exc:
            self.state = "Index unavailable · " + type(exc).__name__

    def ocr(self, path):
        if not path.is_file():
            return []
        result = subprocess.run(
            [
                "tesseract",
                str(path),
                "stdout",
                "-l",
                os.getenv("MARBLE_OCR_LANG", "eng"),
            ],
            capture_output=True,
            text=True,
            timeout=20,
            check=True,
            env={**os.environ, "OMP_THREAD_LIMIT": "1"},
        )
        return list(
            dict.fromkeys(
                " ".join(line.split())
                for line in result.stdout.splitlines()
                if 6 <= len(line.strip()) <= 300 and not PRIVATE.search(line)
            )
        )[:100]

    def index(self, fid, lines, generation):
        new = [
            line
            for line in lines
            if not self.db.one(
                "SELECT 1 FROM screen_vectors WHERE scope=? AND text=?",
                (self.scope, line),
            )
        ]
        vectors = {}
        for i in range(0, len(new), 16):
            if not self.enabled() or generation != self.generation:
                return
            batch = new[i : i + 16]
            vectors.update(zip(batch, self.encoder.encode(batch)))
        with self.lock, self.db.tx():
            if not self.enabled() or generation != self.generation:
                return
            for line in lines:
                self.db.x(
                    """INSERT INTO screen_vectors VALUES(?,?,?,?)
                    ON CONFLICT(scope,text) DO UPDATE SET seen=excluded.seen""",
                    (self.scope, line, vectors.get(line), time.time()),
                )
            self.db.x(
                "INSERT OR IGNORE INTO indexed_frames VALUES(?,?)", (self.scope, fid)
            )
            self.db.x(
                """DELETE FROM screen_vectors WHERE rowid IN (SELECT rowid FROM screen_vectors
                WHERE scope=? ORDER BY seen DESC LIMIT -1 OFFSET 5000)""",
                (self.scope,),
            )

    def query(self, prefix):
        if (
            not self.enabled()
            or not self.core.suggestions.values["autocomplete_enabled"]
            or PRIVATE.search(prefix)
        ):
            return ""
        vector = self.encoder.encode([prefix])[0]
        rows = self.db.q(
            """SELECT text, vec_distance_cosine(vector,?) AS distance FROM screen_vectors
            WHERE scope=? ORDER BY distance,seen DESC LIMIT 80""",
            (vector, self.scope),
        )
        return completion(prefix, rows)

    def bridge(self):
        if self.core.desktop.kind != "native":
            self.adapter = "Guest browser only"
            return
        display = os.getenv("MARBLE_BROWSER_DISPLAY")
        if display and display.split(".")[0] != self.core.desktop.display.split(".")[0]:
            env = dict(os.environ, DISPLAY=display)
            for name in ("XAUTHORITY", "DBUS_SESSION_BUS_ADDRESS"):
                value = os.getenv("MARBLE_BROWSER_" + name)
                if value:
                    env[name] = value
                else:
                    env.pop(name, None)
            threading.Thread(
                target=self.caret_process,
                args=(env, True),
                daemon=True,
                name="browser-caret",
            ).start()
        self.caret_process(os.environ, False)

    def caret_process(self, env, browser_only):
        import Xlib

        script = Path(__file__).with_name("caret.py")
        try:
            child = subprocess.Popen(
                [
                    "/usr/bin/python3",
                    str(script),
                    str(Path(Xlib.__file__).parent.parent),
                    *(["--browser-only"] if browser_only else []),
                ],
                env=env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                text=True,
                bufsize=1,
            )
            self.children.append(child)
            threading.Thread(
                target=self.settings_loop, args=(child,), daemon=True
            ).start()
            for line in child.stdout:
                msg = json.loads(line)
                if "status" in msg:
                    if browser_only:
                        self.browser_status = " · Browser connected"
                    else:
                        self.adapter = msg["status"]
                elif "prefix" in msg:
                    generation = self.generation
                    result = self.query(msg["prefix"])
                    if generation == self.generation and self.enabled():
                        self.send(child, dict(id=msg["id"], suffix=result))
        except Exception:
            pass
        if browser_only:
            self.browser_status = " · Browser unavailable"
        else:
            self.adapter = "Desktop adapter unavailable"

    def send(self, child, data):
        with self.lock:
            child.stdin.write(json.dumps(data) + "\n")
            child.stdin.flush()

    def settings_loop(self, child):
        last = None
        while not self.stop.wait(0.15) and child.poll() is None:
            prefs = self.core.suggestions
            value = dict(
                enabled=bool(self.enabled() and prefs.values["autocomplete_enabled"]),
                idle=prefs.values["autocomplete_idle_s"],
                keys=prefs.values.get("shortcuts", {}),
                trigger=prefs.trigger,
                generation=self.generation,
            )
            if value != last:
                try:
                    self.send(child, value)
                except BrokenPipeError:
                    return
                last = value


if __name__ == "__main__":
    model_files(download=True)
