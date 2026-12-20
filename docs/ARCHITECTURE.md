# Architecture contract

Personal, single-operator accessibility tool. Bash launcher, Python 3.10+ standard library, local Markdown/CSV.
macOS/Linux only: advisory `flock`, POSIX signals, and file permission semantics are used. No network filesystem guarantee.

| Owner | Responsibility |
| --- | --- |
| `bin/shadow-mirror` | Resolve a symlinked install, set private umask, invoke Python. |
| `scripts/cli.py` | Voice-friendly commands, capture and draft recovery, energy-aware review, search, feedback, setup. |
| `scripts/storage.py` | Paths, private permissions, IDs, atomic writes, validated CSV metadata, locks, legacy import. |
| `scripts/model.py` | Configuration/consent binding, loopback-only local transport, response limits, schema/evidence checks. |
| `scripts/process.py` | Detached single-worker queue draining, deadlines, retries, completion/provenance. |
| `scripts/lifecycle.py` | Selected-entry briefs, explicit local export, snapshot backup, isolated restore, scoped deletion. |

New captures use an exclusive raw file and a per-entry capture lock. A `capturing` record distinguishes active input from a completed original.
Ctrl+C or a failed write preserves a `draft`; a successful capture becomes `saved` before any AI setup is consulted.
`sm save` finishes a draft locally. A draft can enter processing only through a deliberate action.
Only explicitly configured processing moves it to `queued`. `running` means the exclusive worker has claimed the record.
Validated output is atomically published before the authoritative record transitions to `complete`.
A crash between the two cannot make a half-written output look complete. Original files are never overwritten by capture.

The archive lock serializes metadata changes, import, and index replacement. Network calls never hold that lock.
The worker lock spans the queue drain, bounding simultaneous model calls to one. It is released under the archive lock when the queue empties,
closing the enqueue/worker-exit race. Retry batches enqueue at most 20 jobs and launch one drainer.
Foreground dispatch performs local I/O and process launch only. The under-one-second target still requires local measurement;
large maintenance operations, slow/full disks, or another archive operation can delay local I/O. No timing guarantee is inferred from code review.

Each job has a 95-second wall deadline, 40-second per-attempt transport timeout, and at most two transport attempts.
The worker checks the current authorization before each attempt and again before publishing. A configuration change
revokes earlier jobs' authorization, even when the same endpoint and model are configured again.
Input is limited to 12,000 characters without silent truncation. Output is limited to 1,600 requested tokens and 64,000 response bytes,
then field-level limits are enforced. A response must finish with `stop`; JSON shape, nonempty required fields, and exact source excerpts are checked.
Patterns select at most 20 original entries within the same aggregate character budget, omit rejected entries/drafts, and disclose omissions.
Each theme needs exact quotations from at least two distinct selected originals. This proves quotation origin, not interpretive validity.

Stable prompts are system messages; journal data is a separate JSON user message. No shell evaluation, tool calls, dynamic plugins,
model-command execution, or model-driven file access exists. Prompt-injection resistance is limited; output structure is deterministic,
while semantic judgments remain model-generated and unvalidated. Clinical-risk instructions are guidance, not a reliable detector.

The raw original and per-entry record are authoritative. The derived CSV can be rebuilt on demand.
Routine status reads metadata. Doctor and commands that consume a reflection verify files where needed.
Feedback is tied to the verified output version. A replaced reflection needs its own acceptance before inclusion in a brief.
A corrupted record is reported and skipped, never silently regenerated with invented provenance.
Restoration verifies archive paths/hashes and creates an isolated archive with processing disabled; it does not merge into current records.
A backup is a plaintext snapshot, not an encryption scheme. Local file permissions do not protect against the same user account or disk access.

Keep the ordinary flow short. Retain full command forms for scripts and text expanders, but prefer `sm e`, `sm r`, `sm s`, `sm b`, and `sm x`.
Do not add web frameworks, databases, engagement scores, notifications, multi-patient use, or clinical claims without a new explicit scope decision.
