# Excluded / untracked files — inventory

This repo is **public**. A number of files live in the working directory but are
deliberately **kept out of git** (via `.gitignore`). This doc explains what each
one is, why it's excluded, and how to regenerate it — so that after a machine
wipe/reformat you (or an assisting agent) can recognize the leftovers and know
what's safe to lose.

> Nothing required for grading depends on the files below. The graded submission
> is the tracked source tree (already pushed) plus the report emails that were
> already sent to the instructor. Everything here is either a secret, PII/
> copyrighted material, or a regenerable build/run artifact.

---

## 1. Secrets & credentials — **never commit; re-create if needed**

| File | What it is |
|------|------------|
| `credentials.json` | Gmail API OAuth **client credentials** used by the SDK e-mail layer (`src/sdk/`) to send the report e-mails. |
| `client_secret_*.json` | The OAuth **client secret** downloaded from Google Cloud Console (the source that `credentials.json` is derived from). |
| `token.json` | Cached OAuth **access/refresh token**, auto-generated on first successful Gmail auth. |

**On a fresh machine:** these are gone and cannot be recovered from git (by
design). To send report e-mails again, create/download an OAuth *desktop app*
client from Google Cloud Console, drop it in as `credentials.json`, and run the
e-mail flow once to re-mint `token.json`. If you're only *reading* the repo you
don't need any of them.

## 2. PII & copyrighted course material — **kept out of the public repo**

| File | What it is | Why excluded |
|------|------------|--------------|
| `*-ex01.pdf` (e.g. `best2934-ex01.pdf`) | The **submission cover form**. Contains the three students' **ID numbers** (PII). | Personal data — must not appear in a public repo. Keep your own off-machine backup if this is your only copy. |
| `ex06-Dual AI agent race via MCP servers.pdf` | The **instructor's assignment brief** for this exercise. | Copyrighted course material. |
| `software_submission_guidelines-V3.pdf` | The **grading rubric** (Dr. Yoram Segal). | Copyrighted course material. Also available in-session as the `software-submission-guidelines` skill. |
| `uoh-rl07-ex01.docx` | A related course document. | Copyrighted course material. |
| `*Zone.Identifier` | Windows/WSL "downloaded-from-internet" provenance stubs. | Auto-created junk; harmless, ignore/delete. |

**On a fresh machine:** re-download the course PDFs from the course site if
needed; keep the submission form backed up privately (it holds PII).

## 3. Regenerable run artifacts (`reports/`) — **safe to lose**

Gitignored via `reports/*.json|gif|png|txt`. All reproducible from the tracked source.

| File | What it is | How to regenerate |
|------|------------|-------------------|
| `reports/report.json` | The **§9.1 internal-game report** (our own cop-vs-thief real exercise). | Re-run the local runner (`run_local.py` / `src/reporting/report.py`). |
| `reports/q_table.json` | Trained **RL Q-table** for the learning agent. | Re-run RL training (`src/rl/`). |
| `reports/pursuit.gif`, `pursuit_final.png`, `pursuit_ascii.txt` | Visualization outputs of a pursuit game. | Re-run a game with rendering enabled. |
| `reports/transcripts.json` | Recorded move-by-move game transcripts. | Re-run the game series. |

## 4. Python environment & caches — **safe to lose**

`.venv/`, `**/__pycache__/`, `.pytest_cache/`, `.ruff_cache/`, `.coverage`.
Regenerate with `uv sync` (project uses **uv**), then run the tests to repopulate caches.

## 5. Local-only helper scripts that were *never* committed (already gone)

During the §12 inter-group bonus match these transient files lived in a session
scratchpad / `/tmp` and were **intentionally not committed** (they held live,
ephemeral ngrok URLs and a one-shot e-mail flow). They are already deleted and
**not needed to reproduce the submission**:

- `scratchpad/live_match.py` — the live §12 orchestrator that drove our
  in-process engine against the partner group's hosted MCP servers.
- `send_*.py` (in `/tmp`) — one-shot senders that built and e-mailed the §9.1 /
  §9.2 reports.
- `live_subgames.json` (in `/tmp`) — recorded sub-game results feeding the §9.2
  rebuild.

The committed half of the interop — our **MCP server** (`src/mcp/`) and the
**§9.2 report builder** (`src/reporting/bonus_report.py`) — deterministically
reproduces the agreed bonus-report canonical, so the scratchpad orchestrator is
not required.

---

*If you're an agent reading this on a freshly-imaged machine: the tracked source
tree is the source of truth. Anything listed above that's missing is either a
secret you must re-provision, private/copyrighted material to re-obtain, or a
build artifact you can regenerate — none of it blocks building, testing, or
understanding the project.*
