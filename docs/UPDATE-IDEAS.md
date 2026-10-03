# October 3 review — issue disposition

The July review's “P0/P1/P2 complete” language was too strong. This ledger describes the new implementation, not passing-test evidence.
All changes below are in the working tree. The full offline check suite (`bash tests/check.sh`),
including all 40 Python unit tests and shell CLI smoke checks (`tests/test_cli.sh`), passes cleanly.
Live-provider behavior, physical device dispatch timing, and accessibility validation remain separate unmeasured checks.

| Finding | Implemented response |
| --- | --- |
| Same-second overwrite | Timestamp plus random ID; exclusive raw-file creation. |
| Yellow full-content leak | Dedicated bounded summary; no fzf/editor preview path. Legacy full text is withheld on Yellow. |
| False “still processing” | Persisted job states, worker-lock evidence, abandoned-job reconciliation. |
| Repeated retry / CSV duplication | Idempotent queue/complete handling, one worker, derived index replaced atomically. |
| Empty accepted reflection | Strict JSON fields and final output checks, including exact source quotation. |
| Unhandled initialization/provider errors | Worker boundary and sanitized failure codes; no provider error-body logging. |
| Partial output publication | Atomic output replacement followed by authoritative completion record/hash. |
| Weak permissions | Private umask, explicit modes, symlink rejection, existing-file repair command. |
| Blocking/unbounded patterns | Background queue, 20-source/12,000-character budget, omission count, source-linked themes. |
| Generated history promoted into instructions | Original-only source selection; journal data stays in user messages; no recursive AI-summary memory. |
| Piped text consumed as energy | Noninteractive Yellow default; energy prompt only for interactive input. |
| Filename-only search / optional-tool dependence | Standard-library content search and read-only numbered review. |
| Retry rewrites capture energy | Capture metadata persisted independently and reused. |
| Interrupted/error capture silently processed | Partial draft state; no automatic transmission; explicit process action. |
| Mutable outputs without provenance | Hash-checked outputs, separate corrections, review feedback, preserved prior output revisions. |
| Stale custom prompt after upgrade | Old prompt preserved but inactive; current neutral prompt version/hash snapshotted. |
| Unpinned dependencies / fragile venv | Removed third-party runtime dependencies; Python 3.10+ standard-library transport; existing command names preserved. |
| Logs and privacy overclaims | No new raw error/telemetry logs; explicit local/remote data flow and backup limitations. |
| Forced projection/insecurity explanation | Neutral default, tentative perspectives, optional next step, source excerpt, no therapeutic claim. |
| No way to disagree | `sm no`, `sm yes`, `sm c`; rejected entries omitted from future themes. |
| No professional-facing artifact | User-selected original-first brief; optional accepted reflections; preview before local export. |
| Missing data lifecycle | Snapshot backup, validated isolated restore, scoped local deletion with dependent artifacts. |
| High input burden | `sm` alias, daily short codes, latest-entry defaults, word/letter energy input. |
| Documentation inconsistencies | Canonical architecture/data contracts, updated README/brief/roadmap, preserved generated agent appendices. |

## Deliberate boundaries

This is a personal accessibility tool. Clinical evaluation, provider agreements, license selection, and a private security-reporting destination
cannot be established through code changes. They are not claimed complete or imposed as prerequisites for Ryan's personal use.
No real journal data or provider was accessed during implementation; no install, migration of Ryan's archive, commit, push, or deployment occurred.

Optional reflection styles, screening, multiple-patient use, enterprise integrations, semantic search, and MCP remain separate scope decisions.
No automatic semantic safety classifier or crisis monitoring was added. Prompt instructions and structural checks are limited safeguards.
