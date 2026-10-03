# Shadow Mirror — reviewer instructions

Canonical architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Data contract: [docs/DATA-FORMAT.md](docs/DATA-FORMAT.md).

- This is Ryan's personal accessibility tool. He relies on dictation, aliases, short codes, and text expanders. Minimize required typing and repeated decisions.
- Keep Bash for launch/orchestration and Python for state, validation, and API work. Use local Markdown/CSV under the configured shadow_mirror root. No web frameworks or complex databases.
- Preserve original entries and unrelated working-tree changes. Never silently rewrite a raw thought or promote an AI interpretation to a fact.
- Capture must work without AI. No foreground command may wait for an LLM. Subsecond dispatch is a target to verify, not a claim derived from source review.
- Red defers reflection, Yellow shows a bounded summary, Green allows full read-only review. Intentional access to originals remains available at any energy.
- Use private file permissions, atomic completion records, bounded requests, and recoverable job state. OS account security is a dependency, not application authentication via `$USER`.
- Voice capture/transcription is supplied by the user's existing OS tool. There is no in-tool Whisper or raw-audio pipeline.
- No gamification, streaks, pressure, dashboards, or unsolicited notifications. Do not turn personal use into commercial or compliance work.
- Briefs are selected and previewed local artifacts; do not send them to anyone without explicit authorization. No clinical, diagnostic, monitoring, or therapeutic-effectiveness claims.
- Shell scripts use `set -euo pipefail`. State paths derive from `${XDG_CONFIG_HOME:-$HOME/.config}/shadow_mirror`.
- Lead with the outcome or exact command. Ask at most one material question, with lettered short answers when needed.
- Respect Ryan's current request to supply test commands rather than run tests or GitNexus analysis. Never stage, commit, push, deploy, or publish without explicit delegation.

Generated tooling notes below, if present, are preserved evidence from the owner's indexing run; they do not override direct user instructions.

<!-- gitnexus:start -->
# GitNexus — Code Intelligence

This project is indexed by GitNexus as **shadow_mirror** (101 symbols, 110 relationships, 0 execution flows).

> Index stale? Run `node .gitnexus/run.cjs analyze --index-only` from the project root — it auto-selects an available runner. No `.gitnexus/run.cjs` yet? Bootstrap with `npx`, `bunx`, or `pnpm dlx` — e.g. `bunx gitnexus@latest analyze` (npm 11 npx crash; #1939).

## Always Do

- **MUST run impact before editing.** Use `impact({target: "symbolName", direction: "upstream"})` or `node .gitnexus/run.cjs impact "symbolName" --direction upstream --repo .`; report callers, processes, and risk. Never substitute grep for graph analysis.
- **MUST analyze graph changes before committing.** Use `detect_changes({scope: "all"})` (MCP) or `node .gitnexus/run.cjs detect-changes --scope all --repo .` (CLI fallback). `partial: true` or `truncated: true` is not a clean check — a zero means unseen, not unaffected; re-run it. For regression review: `detect_changes({scope: "compare", base_ref: "main"})` or `node .gitnexus/run.cjs detect-changes --scope compare --base-ref "main" --repo .`.
- MUST warn on HIGH/CRITICAL `risk` pre-edit; never use `riskSharedAxes` to waive a HIGH/CRITICAL `risk` warning. Compare File/symbol: MCP File omits axes; Graph-RAG expands File.
- **MUST treat `risk: UNKNOWN` as unresolved, not as low.** An empty caller set is not evidence the symbol is unused — it can also mean the callers are not resolvable by the index (plain-object property access, dynamic dispatch, cross-language calls). `impact` pairs `UNKNOWN` with a `riskNote` saying so. Confirm with a text search before treating the symbol as safe to change or delete; do not proceed on the strength of a zero.
- **MUST use `query({search_query: "concept"})` for concepts/flows, `context({name: "symbolName"})` for a named symbol, or `impact` for blast radius, on read-only callers, dependencies, imports, or execution flow.** Graph first; text search only for empty/`UNKNOWN`/literals.
- For security review, `explain({target: "fileOrSymbol"})` lists taint findings (source→sink flows; needs `analyze --pdg`).

## Never Do

- NEVER edit a function, class, or method before MCP/CLI impact analysis.
- NEVER ignore HIGH or CRITICAL risk warnings from impact analysis, and never read `UNKNOWN` as an all-clear — it means the walk could not answer, which is the one verdict that requires confirming by other means.
- NEVER rename symbols with find-and-replace — use `rename` which understands the call graph.
- NEVER commit before MCP/CLI graph change analysis.

## Resources

| Resource | Use for |
| --- | --- |
| `gitnexus://repo/shadow_mirror/context` | Codebase overview, check index freshness |
| `gitnexus://repo/shadow_mirror/clusters` | All functional areas |
| `gitnexus://repo/shadow_mirror/processes` | All execution flows |
| `gitnexus://repo/shadow_mirror/process/{name}` | Step-by-step execution trace |

## CLI

| Task | Read this skill file |
| --- | --- |
| Understand architecture / "How does X work?" | `.claude/skills/gitnexus-exploring/SKILL.md` |
| Blast radius / "What breaks if I change X?" | `.claude/skills/gitnexus-impact-analysis/SKILL.md` |
| Trace bugs / "Why is X failing?" | `.claude/skills/gitnexus-debugging/SKILL.md` |
| Rename / extract / split / refactor | `.claude/skills/gitnexus-refactoring/SKILL.md` |
| Tools, resources, schema reference | `.claude/skills/gitnexus-guide/SKILL.md` |
| Index, status, clean, wiki CLI commands | `.claude/skills/gitnexus-cli/SKILL.md` |

<!-- gitnexus:end -->
