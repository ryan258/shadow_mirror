# Changelog

## Unreleased — 2026-11-12

- Added local draft finalization, clearer review selection and status, and feedback scoped to the reviewed output.
- Hardened worker authorization, archive recovery, brief provenance, and archive deletion.
- Clarified setup, recovery, and historical verification. Made installer collision reporting and shell check coverage more precise.
- Verified with `bash tests/check.sh`: 57 Python regression tests, CLI smoke checks, shell syntax checks, and Git whitespace checks pass (ShellCheck unavailable in this environment).

## 2026-10-03 — schema 2

- Reworked capture, storage, and jobs for private files, unique IDs, atomic output, preserved drafts, explicit state, and idempotent serialized processing.
- Replaced external runtime packages with a bounded standard-library compatible API client; capture works without provider setup.
- Added neutral versioned reflections, output/source validation, bounded asynchronous themes, and genuine Yellow summaries.
- Added short `sm` commands, voice-friendly energy input, content search, corrections, and selected-entry briefs with previewed local export.
- Added explicit capture/local/remote modes, destination acknowledgement, backup/isolated restore, scoped deletion, and local diagnostics.
- Reconciled architecture, privacy, data contracts, agent instructions, and evidence claims. Existing legacy files remain preserved.
- Fixed shared test-fixture context-manager setup and cleanup; all 40 Python regression tests pass in 0.263 seconds.
- Fixed non-interactive redirected output and energy prompting for CLI search (`sm find`).
- Verified offline check suite (`tests/check.sh`), covering unit tests and shell CLI smoke checks. Live-provider requests and on-device accessibility checks remain separate/optional.

Older entries below describe historical implementation claims and should not be read as verification of the current revision.


## 2026-07-11

### Added

- `shadow-mirror --status` reports mirrored, processing, and retryable entries in one calm line.
- `shadow-mirror --retry` re-launches failed entries in the background with a safe Yellow default.
- Syntheses receive the last 20 trigger summaries as reference-only context for gentle loop detection.
- `shadow-mirror --patterns` names up to three recurring themes on Green days.
- `install.sh`, `requirements.txt`, `.env.example`, and README instructions provide a minimal installation path.
- The system prompt is operator-editable at `~/.config/shadow_mirror/prompt.md`, seeded from `prompts/synthesis.md`.
- `OPENROUTER_BASE_URL` supports OpenAI-compatible local model servers such as Ollama.
- `docs/DATA-FORMAT.md` documents the flat-file storage contract.

### Fixed

- Processing failures now create generic `failed_<timestamp>` markers, including empty model responses, so failures remain visible and retryable.
- API calls now time out after 120 seconds and retry twice before becoming a visible failure.
- Script resolution now works through a symlinked installation without GNU `readlink`.
- Review remains functional without `fzf` by opening the newest synthesis in `$PAGER`.
- Ctrl+C during capture preserves and processes a partial thought.
- Markdown-wrapped and backslash-escaped `TRIGGER_SUMMARY` lines now populate trigger history correctly.
- Surfacing patterns via `--patterns` now handles missing trigger history files gracefully.
- `telemetry.csv` now receives a header row.

### Changed

- Red-day review now reassures the operator that the mirror is holding everything safely instead of denying access.
- Removed unused direct-audio scaffolding and documented OS-level dictation as the capture path.
- Added comprehensive test coverage for various trigger summary markdown formats.
