"""Explicit Spotlight requests. Plans are immutable after review."""
import json
import os
import re
import shutil
import shlex
import subprocess
import threading
from urllib.parse import urlsplit

from copilot.storage.db import dumps, new_id, now_iso

COMMANDS = ("date", "pwd", "df -h", "free -h", "uptime", "uname -a", "whoami", "ls", "ls -la")
SYSTEM = f"""Plan the user's desktop request. Return only a JSON array of 1-12 strings.
Each string must be one exact command from {COMMANDS}, mkdir NAME (one simple folder in home),
calculator, or open https://... (public URL without query or credentials).
Never invent credentials or substitute unrelated actions. Return [] if any part is unsupported.
When revising, omit completed actions unless explicitly requested."""
SECRET = re.compile(r"(?i)(?:\b(?:password|secret|token|api[_ -]?key|bearer)\b\s*[:= ]+\S+|(?:ghp_|sk-|AIza)\S+|https?://\S*[?@]\S*)")


def validate(steps):
    if not isinstance(steps, list) or not 1 <= len(steps) <= 12:
        raise ValueError("No supported plan. Try opening a website, creating a folder or checking disk space.")
    for step in steps:
        if not isinstance(step, str) or len(step) > 500 or SECRET.search(step):
            raise ValueError("Invalid or sensitive step.")
        if step in COMMANDS or step == "calculator" or re.fullmatch(r"mkdir [a-zA-Z0-9_][\w.-]{0,99}", step):
            continue
        if re.fullmatch(r"open https://[a-zA-Z0-9.-]+(?:/[a-zA-Z0-9_./%-]*)?", step) and urlsplit(step[5:]).hostname:
            continue
        raise ValueError("Unsupported action. Only approved desktop tools and basic terminal commands are available.")
    return steps


class Tasks:
    def __init__(self, core):
        self.core = core
        self.lock = threading.RLock()
        self.active = None
        self.process = None
        self.store = core.store
        self.store.x("CREATE TABLE IF NOT EXISTS spotlight(id TEXT PRIMARY KEY, data TEXT)")
        for r in self.store.q("SELECT data FROM spotlight"):
            task = json.loads(r[0])
            if task["state"] in ("running", "review", "thinking"):
                self.save(task, "cancelled")

    def history(self):
        return [json.loads(r[0]) for r in self.store.q("SELECT data FROM spotlight ORDER BY rowid DESC LIMIT 100")]

    def save(self, task, state):
        task.update(state=state, at=now_iso())
        self.store.x("INSERT OR REPLACE INTO spotlight VALUES(?,?)", (task["id"], dumps(task)))
        return task.copy()

    def plan(self, prompt, previous=None):
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 3000 or SECRET.search(prompt):
            raise ValueError("Enter a request under 3,000 characters without credentials or private links.")
        with self.lock:
            if self.active and self.active["state"] in ("running", "thinking"):
                raise ValueError("A task is already in progress.")
            if self.active and self.active["state"] == "review":
                self.save(self.active, "cancelled")
            context = ""
            if previous and self.active and self.active["id"] == previous:
                context = dumps({"previous": self.active["steps"], "completed": len(self.active["results"])})
            desktop = self.core.desktop
            target = "Docker guest" if desktop.kind == "docker" else "Linux desktop " + os.getenv("DISPLAY", "")
            self.active = task = dict(id=new_id("task"), prompt=prompt, steps=[], results=[], target=target, errors=[])
            self.save(task, "thinking")
            threading.Thread(target=self.prepare, args=(task,context), daemon=True).start()
            return task.copy()

    def prepare(self, task, context):
        prompt = task["prompt"]
        try:
            steps = [s.strip() for s in prompt.splitlines() if s.strip()]
            try:
                validate(steps)
            except ValueError:
                _, text, _ = self.core.gemini.call(name="spotlight", session_id=self.core.session_id,
                    system=SYSTEM, parts=[context, prompt] if context else [prompt], timeout_s=40)
                steps = validate(json.loads(text.strip().removeprefix("```json").removesuffix("```")))
            with self.lock:
                if task["state"] != "thinking":
                    return task
                task["steps"] = steps
                self.save(task, "review")
                if steps == ["calculator"]:
                    self.action(task["id"], "run")
        except Exception as exc:
            with self.lock:
                if task["state"] != "thinking":
                    return task
                task["errors"].append(str(exc) if type(exc) is ValueError else "Planning failed. Check model configuration and connectivity.")
                return self.save(task, "error")

    def action(self, tid, action):
        with self.lock:
            task = self.active
            if not task or task["id"] != tid:
                raise ValueError("Plan expired. Submit again.")
            if action == "cancel" and task["state"] in ("thinking", "review", "running", "error"):
                if self.process and self.process.poll() is None:
                    self.process.kill()
                return self.save(task, "cancelled")
            if action != "run" or task["state"] not in ("review", "error") or not task["steps"]:
                raise ValueError("This plan cannot run.")
            result = self.save(task, "running")
            threading.Thread(target=self.execute, args=(task,), daemon=True).start()
            return result

    def execute(self, task):
        for step in task["steps"][len(task["results"]):]:
            try:
                with self.lock:
                    if task["state"] != "running":
                        return
                    cmd = shlex.split(step)
                    if step == "calculator":
                        cmd = ["xcalc" if self.core.desktop.kind == "native" and shutil.which("xcalc") else "gnome-calculator"]
                    elif step.startswith("open "):
                        cmd[0] = "xdg-open"
                    desktop = self.core.desktop
                    if desktop.kind == "docker":
                        cmd = ["docker", "exec", "-u", "cua", "-w", "/home/cua", "-e", "HOME=/home/cua", "-e", "DISPLAY=:1", desktop.box, *cmd]
                    env = {k: os.environ[k] for k in ("HOME","PATH","DISPLAY","XAUTHORITY","DBUS_SESSION_BUS_ADDRESS",
                            "XDG_RUNTIME_DIR","LANG","USER","WAYLAND_DISPLAY","DOCKER_HOST") if k in os.environ}
                    gui = step == "calculator" or step.startswith("open ")
                    self.process = proc = subprocess.Popen(cmd, cwd=os.path.expanduser("~"), env=env,
                        stdout=subprocess.DEVNULL if gui else subprocess.PIPE, stderr=subprocess.PIPE if not gui else subprocess.DEVNULL,
                        stdin=subprocess.DEVNULL, text=True, errors="replace")
                if gui:
                    try:
                        proc.wait(timeout=.6)
                    except subprocess.TimeoutExpired:
                        threading.Thread(target=proc.wait, daemon=True).start()
                    output, error = "Launched", ""
                else:
                    try:
                        output, error = proc.communicate(timeout=15)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()
                        raise ValueError("Command timed out.")
                if proc.returncode:
                    raise ValueError(error[:250] or f"{cmd[0]} exited with status {proc.returncode}")
                with self.lock:
                    if task["state"] != "running":
                        return
                    task["results"].append(SECRET.sub("[hidden]", output[:1500].strip()) or "Done")
                    self.process = None
                    self.save(task, "running" if len(task["results"]) < len(task["steps"]) else "done")
            except Exception as exc:
                with self.lock:
                    if task["state"] == "running":
                        task["errors"].append(SECRET.sub("[hidden]", str(exc)[:250]))
                        self.process = None
                        self.save(task, "error")
                return
