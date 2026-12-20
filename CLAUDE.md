# Shadow Mirror — reviewer instructions

Canonical architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Data contract: [docs/DATA-FORMAT.md](docs/DATA-FORMAT.md).

- This is Ryan's personal accessibility tool. He relies on dictation, aliases, short codes, and text expanders. Minimize required typing and repeated decisions.
- Keep Bash for launch/orchestration and Python for state, validation, and API work. Use local Markdown/CSV under the configured shadow_mirror root. No web frameworks or complex databases.
- Preserve original entries and unrelated working-tree changes. Never silently rewrite a raw thought or promote an AI interpretation to a fact.
- Capture must work without AI. No foreground command may wait for an LLM. Subsecond dispatch is a target to verify, not a claim derived from source review.
- Red defers review display, Yellow shows a bounded summary, and Green shows the full verified reflection. Intentional access to originals remains available at any energy.
- Use private file permissions, atomic completion records, bounded requests, and recoverable job state. OS account security is a dependency, not application authentication via `$USER`.
- Voice capture/transcription is supplied by the user's existing OS tool. There is no in-tool Whisper or raw-audio pipeline.
- No gamification, streaks, pressure, dashboards, or unsolicited notifications. Do not turn personal use into commercial or compliance work.
- Briefs are selected and previewed local artifacts; do not send them to anyone without explicit authorization. No clinical, diagnostic, monitoring, or therapeutic-effectiveness claims.
- Shell scripts use `set -euo pipefail`. State paths derive from `${XDG_CONFIG_HOME:-$HOME/.config}/shadow_mirror`.
- Lead with the outcome or exact command. Ask at most one material question, with lettered short answers when needed.
- Respect Ryan's current request to supply test commands rather than run tests. Never stage, commit, push, deploy, or publish without explicit delegation.

## Source change checks

Trace affected imports, callers, routes, templates, and focused tests with native repository searches and source reads before editing. Keep unresolved references explicit and follow Ryan's current verification instructions. Staging, commits, pushes, deployment, and publication require his explicit delegation of that action.

Use an owner-supplied GitNexus index as read-only supporting evidence when Ryan requests it. Follow the source when coverage is missing or inconclusive. Index refreshes and tooling setup are owner actions.

<!-- gitnexus:start -->
## GitNexus index snapshot

The owner’s November 12, 2026 index run reported **shadow_mirror** with 234 symbols, 721 relationships, and 20 execution flows.
<!-- gitnexus:end -->
