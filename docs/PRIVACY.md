# Personal data flow and recovery

Shadow Mirror is a personal tool. No account, analytics service, cloud synchronization, or automatic sharing is implemented.
Default mode is capture-only. Choosing a processing destination once enables future completed captures to be submitted there;
ordinary use does not require repeated consent prompts. Status/review/brief/backup do not call a model.

## Where a thought goes

1. Your chosen dictation tool produces text. Its microphone permissions, cloud processing, history, and retention are outside this application.
2. The CLI writes an original locally in a private application directory. A partial/interrupted capture stays a draft.
3. If processing is enabled, a detached worker submits the current entry and energy to the configured compatible model endpoint.
4. A pattern request submits a bounded set of eligible original entries, with IDs. Prior AI summaries are not treated as source facts.
5. Validated output, provenance, and user feedback stay local. No raw provider errors or new command telemetry are logged.
6. A brief contains only selected entries/corrections and, if specifically requested, accepted AI reflections. Export requires preview/approval.
   The app saves a local Markdown snapshot; it has no send/upload function.

Local mode restricts the application connection to loopback. It disables proxies, redirects, and remote fallback.
This does not audit whether your local model server itself forwards requests to another service. Configure that server accordingly.
Remote mode requires HTTPS and a key. Changing endpoint/model after setup blocks further requests until the new destination is acknowledged.
Provider retention, training, routing, jurisdiction, and contractual terms are not established by this application.

`sm setup capture` revokes authorization for future attempts. A request already authorized by the worker may still reach its destination.
After revocation, the worker withholds its result. Each setup gives new jobs a fresh authorization, including setup of the same destination again.
Turning AI on applies to new captures. To process a previously saved thought, use `sm go`.
The worker rechecks authorization before a retry. A timeout may occur after the provider has already received the first attempt.
Nonempty shell variables take precedence over literal values in `.env`. Keep keys out of command arguments, shared screenshots, bug reports,
and committed files.

## Local protection and limits

The application enforces private creation modes (`0700` directories / `0600` files). Use `--repair-permissions` for old files.
These permissions depend on filesystem/OS semantics; they do not protect against your own logged-in account, malware with equivalent access,
or someone with disk access. Use your existing OS screen lock, device encryption, and protected backup practices as appropriate.
No separate password ritual or bespoke encryption system is added to everyday use.

Backups are plaintext ZIP snapshots of originals, outputs, records, prompt versions, corrections, revisions, and briefs.
They preserve the inactive legacy prompt and history if present. Credentials, settings, logs, locks, the last-review pointer,
pending deletion plans, and prior backup and restore folders stay out of the ZIP. Restore verifies paths and hashes before publishing an isolated
capture-only archive. It preserves original bytes when verified ZIP contents contain damaged metadata or stale reflection provenance.
Keep a copy of the ZIP on protected storage on another device for disk-loss recovery.

Deletion is deliberate and previewed. It removes the selected local entry, dependent pattern records, associated corrections/revisions/briefs,
and shared legacy logs; it removes the matching old history row and rebuilds the derived index.
Backups, earlier restore folders, editor recovery files, operating-system snapshots, and copies you shared elsewhere remain.
Filesystem deletion is not secure erasure. No claim of deleting already transmitted provider data is made.
If deletion stops partway, `sm doctor` identifies a pending operation. Run `sm delete ENTRY_ID` again to resume the approved plan.
Local capture remains available during recovery. AI processing pauses while a deletion plan is pending.
Older brief or scratch files without a usable source receipt require individual inspection. Doctor reports these files when it finds them.

## Existing installations

Before updating an installation that is still running an older background worker, allow that worker to finish or stop it deliberately.
Old workers do not participate in the new locking protocol. This implementation does not inspect or kill arbitrary Python processes.
Existing `.env`, original entries, old reflections, and `prompt.md` remain preserved. Existing credentials alone do not enable the new worker.
The old custom prompt is inactive; the bundled neutral contract is versioned and snapshotted for each generated result.
An intentional reprocess preserves the former output in revisions.

## Optional professional use

Bringing your own selected brief to an appointment is the intended professional-facing workflow. You decide what to share.
Do not use this single-person archive for multiple patients. If a separate clinical deployment is ever contemplated, its provider contracts,
consent, records requirements, jurisdiction, and security design need a separate assessment. None is claimed here, and none is a prerequisite
to personal capture-only use.
