"""AC-06 / AC-11: backend restart and container re-creation keep memory, never resume old actions.

Uses the memory left by a previous e2e run (workflows, rules, evidence, demo drafts).
Simulates a crash mid-run by marking a run as 'running' and leaving a pending proposal
of the old desktop epoch, then starts a fresh core (new container, new epoch).
"""

from __future__ import annotations

import json
from dataclasses import replace
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from copilot.config import Settings  # noqa: E402
from copilot.core import Core  # noqa: E402
from copilot.storage.db import new_id, now_iso  # noqa: E402


def snapshot(core):
    s = core.store
    retained = s.q("SELECT path FROM artifacts WHERE retention='retained'")
    return {
        "workflows": [dict(r) for r in s.q("SELECT id, status, current_version FROM workflows ORDER BY id")],
        "rules": sum(len(json.loads(r["rules"] or "[]")) for r in s.q("SELECT rules FROM workflow_versions")),
        "retained_evidence": len(retained),
        "retained_files_present": sum((core.settings.data_dir / r["path"]).exists() for r in retained),
        "episodes_human": s.one("SELECT COUNT(*) c FROM episodes WHERE origin='human' AND complete=1")["c"],
    }


def main():
    res = {}
    core = Core(replace(Settings.load(), desktop_kind="docker"))
    core.start(open_viewer=False)
    time.sleep(2)
    before = snapshot(core)
    drafts_before = len(core.desktop.harness("/__harness/state")["crm_drafts"])
    old_epoch = core.desktop.epoch
    # simulate: a run was in flight and a preview was open when the backend died
    wf = core.store.one("SELECT id, current_version FROM workflows LIMIT 1")
    with core.store.tx():
        pid, aid, rid = new_id("pr"), new_id("ap"), new_id("run")
        core.store.x("INSERT INTO proposals(id,workflow_id,version,session_id,desktop_id,epoch,parameters,plan,preview_hash,"
                     "expires_at,status,record_key,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (pid, wf["id"], wf["current_version"], core.session_id, core.desktop_id, old_epoch, "{}", "[]", "h",
                      time.time() + 600, "pending", "A-999", now_iso()))
        crashed = new_id("pr")
        core.store.x("INSERT INTO proposals(id,workflow_id,version,session_id,desktop_id,epoch,parameters,plan,preview_hash,"
                     "expires_at,status,record_key,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (crashed, wf["id"], wf["current_version"], core.session_id, core.desktop_id, old_epoch, "{}", "[]", "h2",
                      time.time() + 600, "consumed", "A-998", now_iso()))
        core.store.x("INSERT INTO approvals VALUES(?,?,?,?,?,?,?)", (aid, crashed, "h2", now_iso(), new_id("k"), "x", now_iso()))
        core.store.x("INSERT INTO runs(id,approval_id,session_id,plan,status,started_at) VALUES(?,?,?,?,?,?)",
                     (rid, aid, core.session_id, "[]", "running", now_iso()))
    core.executor.stop_flag.set()  # the "crash": nothing finishes this run
    core.stop()                    # container removed (temporary file system gone)
    time.sleep(2)

    core2 = Core(replace(Settings.load(), desktop_kind="docker"))
    core2.start(open_viewer=False)
    time.sleep(4)
    after = snapshot(core2)
    drafts_after = len(core2.desktop.harness("/__harness/state")["crm_drafts"])
    res["memory_kept"] = before == after
    res["before"], res["after"] = before, after
    res["demo_data_kept"] = drafts_before == drafts_after
    res["new_epoch"] = core2.desktop.epoch != old_epoch
    res["old_proposal_status"] = core2.store.one("SELECT status FROM proposals WHERE id=?", (pid,))["status"]
    res["crashed_run_status"] = core2.store.one("SELECT status, error FROM runs WHERE id=?", (rid,))["status"]
    code, body = core2.approvals.approve(pid, 1, wf["current_version"], "h", new_id("k"))
    res["old_preview_approve"] = [code, body.get("code")]
    time.sleep(3)
    res["no_run_started"] = core2.store.one("SELECT COUNT(*) c FROM runs WHERE status IN ('queued','running')")["c"] == 0
    core2.stop()
    out = core.settings.data_dir / "e2e" / "result_restart.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
