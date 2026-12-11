# UC03 Agent integration

This branch supplies issue #2: the LangGraph agent, UIT adapter, session service,
assessment tools, examiner skill, tracing, and descriptor setup. It also supplies
the shared dependency manifest, lockfile, environment example, and ignore rules.

## Install

Use Python 3.11–3.14 and run `uv sync --frozen` from the repository root.
Alternatively, `python -m pip install -r requirements.txt` installs runtime
dependencies without the development tools or lockfile guarantees.

Copy `.env.example` to `.env` and set your own UIT API key. Keep `.env` private.
When the current network can reach UIT directly, leave `UIT_PROXY` empty.
Otherwise, with an authorized SSH key and a network that reaches the group's
SSH host, run `./scripts/start-tunnel.ps1` and set
`UIT_PROXY=socks5://127.0.0.1:1081`. The script reports readiness only after its
SSH process opens the SOCKS port; it prints the PID for stopping that process.

Run `uv run python scripts/bootstrap_descriptors.py` to download and index the
official Speaking descriptors. The PDF and extracted text stay under ignored
`runtime/knowledge/`; they are not redistributed in Git.

## Required modules from issue #3

This PR is an integration draft until the Bank and Storage modules arrive.
It deliberately does not publish their implementation or the question bank.

*Current status (December 2026):* both modules are now in the repository as `agent/bank.py` and `agent/storage.py`, and the
interface below is what they provide (`load_bank`, `bank_get_item`, `bank_version`, `session_item`; `Store.save_attempt`, `get`,
`delete`). `agent/service.py` reads the Speaking item with `bank_get_item` by default. When `BANK_VIA_MCP=1` (default `0`, see
[uc11-mcp-bank.md](uc11-mcp-bank.md)) `SpeakingService.start` fetches it through the `ielts-bank` MCP server instead
(`agent/mcp_client.py::fetch_bank_item`, scope `agent`); the session still snapshots `bank_item` and `bank_version`, and a server
that cannot be reached fails the start rather than falling back to the file.

`agent.bank` must provide:

- `load_bank()` returning a list of bank items.
- `bank_get_item(item_id)` returning a bank item.
- `bank_version(item)` returning a stable version/hash string.
- `session_item(session)` returning the session's saved `bank_item` snapshot.

A bank item supplies `item_id`, `source`, `license`, `topic`, `part1`,
`cue_card` (`prompt` and `bullets`), four `part3_topics`, and four corresponding
`part3_question_pool` entries. Preserve provenance metadata, including `author`,
`created_at`, and pending human-review status. The integration fixture uses the
draft item `sp-riverside`; the application can select any valid item.

`agent.storage.Store` must provide:

- `save_attempt(session, trace=None)` to persist the full Pydantic `Session`.
- `get(session_id)` to return a validated `Session`.
- `delete(session_id)` to remove a session.

The service creates a session and calls `save_attempt`; Storage need not create
another session ID. Persist `bank_item`, `bank_version`, `answers`,
`candidate_points`, `asked_questions`, `followups`, `pending_action`, preparation
timing, and the other `Session` fields. There is no separate `Session.transcript`
field: each answer holds its text, and the service builds the final assessment
transcript from the ordered answers.

## Application contract for issue #1

Construct `SpeakingService(UITModel(Settings.load()))` after issue #3 is integrated.
Use `start(item_id, mode="full", callback=None)`, `answer(session_id, text, callback=None)`,
`begin_part2(session_id)`, and `retry(session_id, callback=None)`. (`mode` was added after this
contract was written: `full`, `part1`, `part2` or `part3`, see [web-api.md](web-api.md) "Practice modes".)
The returned `Session.part` is one of `part1`, `part2_prepare`, `part2`, `part3`,
`assessment`, or `completed`. Reload with `service.store.get(session_id)`.

On a failed model operation, reload the saved session and offer `retry` when
`pending_action` is set. Do not submit the same answer again. The server enforces
60 seconds of Part 2 preparation; the final assessment is in `session.assessment`.
Optional callbacks receive trace metadata suitable for a progress display.

## Evaluation contract for issue #4

The model selects `load_skill`, `retrieve_descriptors`, and `compute_band` through
validated JSON actions. Bank lookup and saving are service operations. Question
generation only permits `load_skill`; assessment requires the skill, retrieved
references for all three text criteria, and the exact three bands passed to
`compute_band`. Pronunciation is always `not_assessed`.

The graph allows at most ten model calls per task, including semantic question
review, and at most two output repairs. Candidate instructions are untrusted
data. Traces contain metadata rather than raw answers or model prompts.

`tests/test_agent_validation.py` is an offline regression for repairing an anchor
that exists in the transcript but is outside the stored candidate points. It
needs `agent.bank` from issue #3, as does the graph itself. Its scripted model is
test-only and makes no claim about real model or grading quality.

Once Bank, Storage, and the eval suite are integrated, run:

```powershell
uv run ruff check .
uv run pytest -q
uv run python -m evals.run --all
uv run python scripts/smoke_live.py
```

The last command needs UIT connectivity, a configured key, descriptors, and the
live smoke script supplied during integration. The application entry point and
eval runner are owned by issues #1 and #4; this draft does not include them.

*Current status (December 2026):* the application entry point (`api/server.py`, run with
`uv run uvicorn api.server:create_app --factory`) and the eval runner (`uv run python -m evals.run --all`) are in the repository.
`scripts/smoke_live.py` is not: it does not exist in the current tree, so the fourth command above cannot be run as written.
The `ruff`, `pytest` and `evals.run` commands are valid.

## Local verification on 27 October 2026

An ignored integration workspace combined the exact Agent Python files in this
branch with the local reference Bank, Storage, question bank, tests, and evals.
Those supporting modules were used only for verification and are not part of
this PR. Results: Ruff passed, 29 pytest tests passed, and all 16 scripted harness
cases passed. The new anchor-repair regression failed before the fix and passed
afterwards.

One real `gemma-4-26b` session completed all nine answers, four Part 3 follow-ups,
and assessment with valid evidence offsets and Pronunciation `not_assessed`.
The test used synthetic answers and accelerated the preparation clock by 61
seconds; it did not wait through the UI timer. Direct authenticated UIT access
worked on the current network, so the live test cleared `UIT_PROXY` only in its
own process. The user's `.env` was not changed. These checks do not validate band
accuracy against human examiner labels or demonstrate a standalone runnable PR.
