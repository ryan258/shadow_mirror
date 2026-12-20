# Shadow Mirror

A personal, terminal-native reflection tool for days when energy and typing are difficult.
Dictate or paste a thought, keep the original, and optionally prepare a short brief to bring to an appointment.
AI reflection is optional and off until you choose a destination once. This is a personal accessibility tool,
not a diagnostic, treatment, crisis-monitoring, or multi-patient record system.

## Start here

Requires macOS or Linux, Bash, and Python 3.10+. No pip packages, database, model download, or virtual environment is required for capture.
If you are upgrading from an older checkout, [stop or finish its background worker first](#recovery-and-upgrades).

```bash
./install.sh
sm e
```

The installer links available command names under `~/.local/bin` and tells you which one to use. Keep this checkout in place
and put `~/.local/bin` on your PATH. If both `sm` and `shadow-mirror` are already taken, run `./bin/shadow-mirror` from
the checkout or point your text expander at that launcher.

| Daily command | What it does |
| --- | --- |
| `sm e` | Save a thought. Speak through your existing OS dictation tool, then Ctrl+D. |
| `sm r` | Review. Yellow shows the latest item’s summary when available. In Green, choose a number or page with `n` and `p`. |
| `sm s` | Compact saved/queued/running/complete/failed status. |
| `sm raw` | Read the latest original intentionally, at any energy level. |
| `sm b` | Prepare a local brief from the latest original. |
| `sm x` | Preview the latest brief and approve a local export. Nothing is sent. |
| `sm c` | Dictate a correction for the latest entry; the original stays unchanged. |
| `sm no` / `sm yes` | Give feedback on the exact version just displayed in interactive review. Use Green to read the full reflection before accepting it. Add an ID for a specific reflection. |
| `sm save` | Finish the latest draft locally so you can use it in a brief. Add an ID to finish an older draft. |
| `sm go` | Explicitly process the latest saved entry or draft, if AI is configured. |
| `sm retry` | Retry up to 20 temporary processing failures. Use `sm doctor` for failures that need attention first. |
| `sm p` | Queue a bounded theme review on a Green day. |
| `sm find work meeting` | Search original text and eligible reflections for “work meeting”. |
| `sm doctor` | Check local setup, metadata, and permissions without a network request. |

Energy accepts `green`, `yellow`, `red`, their first letters, or `1`, `2`, `3`. Enter means Yellow.
Piped input defaults to Yellow unless you give an energy value. Say or type `sm e red`, `sm r 2`, or `sm p g`
to skip the prompt. The long `--energy` flag takes the same values. Bind `sm e red` to a voice phrase or shortcut
in your existing dictation tool or text expander.

Red defers review display. A complete Red capture can still queue a reflection if AI is enabled.
Yellow is enough to reject a reflection with `sm no`. For acceptance, use `sm r green`, open the full reflection,
then use `sm yes`. `sm yes ID` opens the specific reflection and asks for approval of that version.

Ctrl+C preserves text already captured as a local draft. A capture or write limit failure also leaves a partial draft.
Use `sm raw` to inspect it and `sm save` to finish it locally. Ctrl+D saves a complete capture.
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

For remote processing, add `OPENROUTER_API_KEY` to the archive's `.env` with your existing editor. The default archive
is `~/.config/shadow_mirror`. With a custom `XDG_CONFIG_HOME`, use `$XDG_CONFIG_HOME/shadow_mirror/.env`.

```bash
sm setup remote --model YOUR_PROVIDER_MODEL --consent
```

The default remote base URL is OpenRouter. Set a different compatible HTTPS endpoint with `--endpoint` or `OPENROUTER_BASE_URL`.
Nonempty shell variables take precedence over values in `.env`. The effective `OPENROUTER_BASE_URL` and `OPENROUTER_MODEL` must
match the acknowledged setup. The `.env` parser reads simple `KEY=value` assignments and quoted literal values.

```bash
sm setup capture
```

This revokes processing for future attempts. A request the worker already authorized can still reach the provider,
and its result is withheld after revocation. Setting up the same destination again gives new jobs a fresh authorization.
Use `sm go` when you want to submit a previously saved thought. New completed captures queue automatically while processing
is enabled. A detached worker makes the requests and keeps credentials out of command arguments and ordinary logs.

Reflections use neutral, tentative wording and must pass structural, length, and quotation checks before display.
Those checks do not establish clinical correctness. Each output records its sources or source record, endpoint, model, prompt version/hash,
and review status. Raw journal text is never interpolated into system instructions. Old AI interpretations are not fed back as facts.

## Briefs and sharing

`sm b` builds a deterministic brief from your latest original; no model call is needed.
To include particular older entries, use `shadow-mirror --brief ID ID`. Up to ten originals are allowed.
The draft contains your selected words and corrections. You can redact/edit its Markdown in your existing accessible editor before `sm x`.
Exports are local files under `data/exports/`; the app does not email, upload, or contact a clinician.
Changed sources or corrections block export until the brief is rebuilt.

By default the brief includes your words and corrections. To add AI text, review the full reflection and accept that version
with `sm yes`, then run `sm b --include-reflections`. Acceptance records that you want to use that version for discussion.
An approved export is a fixed snapshot. Create a new brief to revise it.

## Recovery and upgrades

Before upgrading an installation that may still be processing a thought with the older worker, let it finish or stop it deliberately.
Then run `./install.sh`. The installer checks local metadata and imports records for older originals.

- `sm backup` creates a private **unencrypted** ZIP in the archive's `data/backups/` directory. Copy the ZIP to protected
  storage on another device to prepare for loss of this one. Credentials and processing setup stay out of the ZIP.
- `sm restore BACKUP_ID` verifies ZIP hashes and writes a separate recovery archive with AI off. If entry metadata needs repair,
  restore preserves the original bytes and reports the issue. Use the printed commands to inspect that copy.
- `sm delete ENTRY_ID` previews the entry, dependent patterns, briefs, corrections, revisions, and shared legacy logs.
  If an approved deletion stops partway, run the same command to resume it. Backups, prior restores, and copies elsewhere remain.
- `shadow-mirror --repair-permissions` repairs modes on ordinary archive files/directories and reports symlinks for attention.
- `shadow-mirror --rebuild-index` rebuilds the derived CSV; it cannot reconstruct corrupt authoritative metadata.

On a replacement device, install the CLI, copy the ZIP to the new archive's `data/backups/` directory, and run
`sm restore BACKUP_ID` using the filename without `.zip`. The default backup directory is
`~/.config/shadow_mirror/data/backups/`. The restore remains separate from the active archive.

Existing raw entries, syntheses, `.env`, and `prompt.md` are preserved. Legacy reflections are labeled and have no Yellow summary.
Legacy `prompt.md` is inactive: the bundled versioned neutral prompt replaces the old assumption of hidden projection/insecurity.
A reprocessed legacy output is preserved under `data/revisions/`. Legacy timestamps have unknown timezone; new captures use UTC.
Old `entries.csv` is read only for recoverable capture energy; model-generated summaries are not promoted to facts.
The old `venv/` is no longer used and need not be removed to upgrade.

A worker interrupted by a crash is reconciled on status/retry. Queued jobs without an active worker become retryable after 15 seconds.
There is no daemon, scheduler, automatic notification, or restart-time transmission. A missing/broken Python runtime requires repairing
Python first; a command cannot capture text if its own interpreter is unavailable.

## Validation and scope

The repository includes offline tests using temporary archives and fake model responses.

```bash
bash tests/check.sh
```

The checks cover file integrity, job recovery, bounded rendering, source tracking, configuration isolation, briefs, and backups.
The [roadmap](ROADMAP.md) records verification status. Provider compatibility, dispatch timing, and on-device dictation,
screen-reader, and fatigue-day usability need their own checks.

- [Architecture](docs/ARCHITECTURE.md)
- [Data format](docs/DATA-FORMAT.md)
- [Privacy and recovery](docs/PRIVACY.md)
- [Review findings and disposition](docs/UPDATE-IDEAS.md)
- [Next actions](ROADMAP.md)
- [Optional clinician discussion and evaluation](docs/PROFESSIONAL-USE.md)
- [Security reporting](SECURITY.md)

To uninstall, remove the symlinks the installer created. Your archive stays at
`~/.config/shadow_mirror/` (or `$XDG_CONFIG_HOME/shadow_mirror/`). No distribution license has been selected;
that owner decision is separate from using this personal tool.
