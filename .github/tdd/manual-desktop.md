# Manual desktop regression evidence

Approved scope: keyless interactive manual desktop, unchanged restricted AI demo,
project dotenv instructions and Windows Cua discovery. No commits requested.

## RED / GREEN

- Before implementation: `python -m unittest discover -s tests -v` ran 10
  tests; existing replay/live tests passed, new cases produced 9 errors
  (including subtests) because desktop mode and the new entry points were absent.
- After implementation: the same command passed all 10 tests.
- All subprocesses, browser launches and SDK calls are mocked in this suite.

| Guarantee | Tests in `tests/test_openai_first_run.py` |
|---|---|
| Manual mode uses interactive viewer, no kiosk, files disabled, no agent/replay | `test_desktop_is_interactive_keyless_and_does_not_run_agent_or_replay` |
| Interrupt, EOF and registration failure stop the owned container | `test_desktop_cleanup_on_interrupt_or_eof`, `test_registration_failure_cleans_up` |
| Live/watch retains kiosk and view-only; replay stays offline | `test_live_watch_keeps_kiosk_and_view_only`, `test_replay_stays_offline_without_viewer` |
| Missing live key and conflicting modes fail before Docker | `test_cli_rejects_live_without_key_before_container`, `test_desktop_live_rejected_even_with_key`, `test_direct_conflicting_modes_rejected_before_container` |
| Keyless CLI dispatch and ordered Cua discovery | `test_cli_desktop_dispatches_without_key`, `test_cua_discovery_prefers_path_then_windows_then_unix` |

## Coverage and integration

`python -m trace --count --summary --missing --coverdir out/test-coverage --module unittest discover -s tests`
reported **92% line coverage** for `starter.openai_first_run` (183 lines).
Stdlib trace does not measure branch/function coverage; those thresholds remain
unverified. Coverage.py was not installed.

Real Docker replay passed with:

```powershell
$env:PYTHONIOENCODING='utf-8'
uv run starter/openai_first_run.py
```

Result: `Marble purchase desk | P-104 → Vendor review - Chromium`.
Without the UTF-8 setting, this host's cp1252 stdout failed printing the arrow
after successfully verifying the receipt; cleanup still ran via `finally`.
No live API calls or real interactive viewer session were tested.

Installed `cua sb view --help` confirmed `--files none`, `--view-only` and
`--no-open`. Context7 confirmed Cua flags and uv dotenv precedence.
`git diff --check` passed; `git check-ignore .env` confirmed the secret is ignored.
The existing `.env` was not read or modified.

## Review follow-up: bounded host CLI calls

Added regression cases for registration timeout and separate viewer-link
generation failure/timeout. RED: 12 tests ran, with three failing assertions
because the host subprocess calls had no timeout. Both calls now use 60 seconds;
all 12 tests pass. Each failure path verifies that the owned container is stopped
and no browser is opened. README now documents the Windows UTF-8 setting above.
