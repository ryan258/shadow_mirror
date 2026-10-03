# Shadow Mirror

A personal, terminal-native reflection tool for days when energy and typing are difficult.
Dictate or paste a thought, keep the original, and optionally prepare a short brief to bring to an appointment.
AI reflection is optional and off until you choose a destination once. This is a personal accessibility tool,
not a diagnostic, treatment, crisis-monitoring, or multi-patient record system.

## Start here

Requires macOS or Linux, Bash, and Python 3.10+. No pip packages, database, model download, or virtual environment is required for capture.

```bash
./install.sh
sm e
```

The installer provides `shadow-mirror` and the short alias `sm` under `~/.local/bin` without replacing unrelated commands.
Keep this checkout in place; the commands link to it. Ensure `~/.local/bin` is on your PATH.
If `sm` already belongs to another tool, use `shadow-mirror` or your own text expansion.

| Daily command | What it does |
| --- | --- |
| `sm e` | Save a thought. Speak through your existing OS dictation tool, then Ctrl+D. |
| `sm r` | Review. Yellow opens the latest summary directly; Green offers a numbered choice. |
| `sm s` | Compact saved/queued/running/complete/failed status. |
| `sm raw` | Read the latest original intentionally, at any energy level. |
| `sm b` | Prepare a local brief from the latest original. |
| `sm x` | Preview the latest brief and approve a local export. Nothing is sent. |
| `sm c` | Dictate a correction for the latest entry; the original stays unchanged. |
| `sm no` / `sm yes` | Mark the latest reflection as not fitting / accepted for your own use. |
| `sm go` | Explicitly process the latest saved entry or draft, if AI is configured. |
| `sm retry` | Retry failures, up to 20 at a time. Saved-only thoughts and drafts stay local. |
| `sm p` | Queue a bounded theme review on a Green day. |
| `sm find work` | Search original text and eligible reflections for “work”. |
| `sm doctor` | Check local setup, metadata, and permissions without a network request. |

Energy accepts `green`, `yellow`, `red`, their first letters, or 1/2/3. Enter means Yellow.
Piped input is never used as an energy answer and defaults to Yellow. Existing long flags still work.
You can also say/type `sm e red`, `sm r yellow`, or `sm p green` to skip the energy question.
Aliases and text expanders can bind `sm e red` to a single voice phrase or shortcut.
Direct audio capture/transcription is handled by your chosen OS tool; no specific app or hotkey is assumed.

Ctrl+C preserves bytes already captured as a local draft without starting a model request. A capture/write limit failure
is labeled a partial draft rather than silently treated as a complete thought. Ctrl+D submits a complete capture.
If your terminal has a partial line, Ctrl+D may need a second press after that line is delivered.

## Optional AI setup — once

Read [the data flow](docs/PRIVACY.md) before enabling processing. Setup acknowledges a destination; it is not a clinical consent form.
The ordinary capture/review workflow does not repeatedly ask for provider approval.

For an already-running local OpenAI-compatible server:

```bash
sm setup local --model YOUR_INSTALLED_MODEL --consent
```

The default local endpoint is `http://127.0.0.1:11434/v1`. Set `--endpoint` during setup if needed.
Local mode accepts only loopback addresses; redirects, environment proxies, and remote fallbacks are disabled.
If it needs authentication, use the separate `SHADOW_MIRROR_LOCAL_KEY` value; remote keys are not reused locally.
Your local server must itself run locally without forwarding prompts elsewhere. Shadow Mirror cannot inspect its implementation.

For remote processing, put a key in `~/.config/shadow_mirror/.env` using your existing accessible editor:

```bash
sm setup remote --model YOUR_PROVIDER_MODEL --consent
```

The default remote base URL is OpenRouter. A different compatible endpoint requires `--endpoint https://…`.
Nonempty `OPENROUTER_BASE_URL` and `OPENROUTER_MODEL` in the environment or `.env` override settings. A changed destination/model
blocks requests until setup acknowledges that exact configuration. The parser supports simple `KEY=value` assignments and quoted
literal values; it does not execute shell syntax, interpolate variables, or support inline comments.

```bash
sm setup capture
```

This disables future requests. It cannot recall an already transmitted request. Old entries do not automatically get sent when AI is enabled;
`sm go` explicitly submits the latest original. New completed captures queue automatically only while processing is enabled.
All model requests run in a detached worker. No API key appears in command arguments or ordinary logs.

Reflections use neutral, tentative wording and must pass structural, length, and quotation checks before display.
Those checks do not establish clinical correctness. Each output records its sources or source record, endpoint, model, prompt version/hash,
and review status. Raw journal text is never interpolated into system instructions. Old AI interpretations are not fed back as facts.

## Briefs and sharing

`sm b` builds a deterministic brief from your latest original; no model call is needed.
To include particular older entries, use `shadow-mirror --brief ID ID`. Up to ten originals are allowed.
The draft contains your selected words and corrections. You can redact/edit its Markdown in your existing accessible editor before `sm x`.
Exports are local files under `data/exports/`; the app does not email, upload, or contact a clinician.
Changed sources or corrections block export until the brief is rebuilt.

AI text is excluded by default. `--include-reflections` requires every included reflection to have been explicitly accepted by you.
“Accepted” means it fits your intended discussion, not that a professional has validated it. An approved export is a fixed snapshot;
create a new brief to revise it. The person you share it with chooses how to use it.

## Recovery and upgrades

- `sm backup` creates a private **unencrypted** local ZIP snapshot without credentials or processing consent.
- `sm restore BACKUP_ID` verifies hashes and restores to a separate directory. It never overwrites the active archive or enables AI.
- `sm delete ENTRY_ID` previews the entry, dependent patterns, briefs, corrections, revisions, and legacy-log deletion scope.
  It asks once before deleting. Backups, prior restores, and copies elsewhere remain; this is not secure erasure.
- `shadow-mirror --repair-permissions` repairs modes on ordinary archive files/directories and reports symlinks for attention.
- `shadow-mirror --rebuild-index` rebuilds the derived CSV; it cannot reconstruct corrupt authoritative metadata.

Existing raw entries, syntheses, `.env`, and `prompt.md` are preserved. Legacy reflections are labeled and have no Yellow summary.
Legacy `prompt.md` is inactive: the bundled versioned neutral prompt replaces the old assumption of hidden projection/insecurity.
A reprocessed legacy output is preserved under `data/revisions/`. Legacy timestamps have unknown timezone; new captures use UTC.
Old `entries.csv` is read only for recoverable capture energy; model-generated summaries are not promoted to facts.
The old `venv/` is no longer used and need not be removed to upgrade.

A worker interrupted by a crash is reconciled on status/retry. Queued jobs without an active worker become retryable after 15 seconds.
There is no daemon, scheduler, automatic notification, or restart-time transmission. A missing/broken Python runtime requires repairing
Python first; a command cannot capture text if its own interpreter is unavailable.

## Validation and scope

The repository includes offline tests using temporary archives and fake model responses. Run:

```bash
bash tests/check.sh
```

No real journal, provider, credentials, or installed archive is used by these checks. They cover file integrity, job recovery, bounded rendering,
source tracking, configuration isolation, briefs, and backups. All 40 Python regression tests and shell CLI smoke checks pass cleanly in `tests/check.sh`.
Live-provider compatibility, subsecond dispatch on your device, dictation, screen-reader behavior, and fatigue-day
usability are not yet established by those tests. No therapeutic-effectiveness or clinical-readiness claim is made.

- [Architecture](docs/ARCHITECTURE.md)
- [Data format](docs/DATA-FORMAT.md)
- [Privacy and recovery](docs/PRIVACY.md)
- [Review findings and disposition](docs/UPDATE-IDEAS.md)
- [Next actions](ROADMAP.md)
- [Optional clinician discussion and evaluation](docs/PROFESSIONAL-USE.md)
- [Security reporting](SECURITY.md)

To uninstall, remove only the two symlinks created by the installer. Your archive stays at
`~/.config/shadow_mirror/` (or `$XDG_CONFIG_HOME/shadow_mirror/`). No distribution license has been selected;
that owner decision is separate from using this personal tool.
