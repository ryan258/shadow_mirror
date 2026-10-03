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

`sm setup capture` disables future requests. Already transmitted text cannot be recalled. An in-flight result whose configuration was revoked
is not published as completed. Previously captured thoughts are never sent merely because you enabled AI.
Environment settings are literal values, never executed as code. They take precedence when nonempty. Do not put keys in shell command arguments,
shared screenshots, bug reports, or committed files.

## Local protection and limits

The application enforces private creation modes (`0700` directories / `0600` files). Use `--repair-permissions` for old files.
These permissions depend on filesystem/OS semantics; they do not protect against your own logged-in account, malware with equivalent access,
or someone with disk access. Use your existing OS screen lock, device encryption, and protected backup practices as appropriate.
No separate password ritual or bespoke encryption system is added to everyday use.

Backups are plaintext ZIP snapshots: originals, outputs, records, prompt versions, corrections, revisions, and brief artifacts.
They exclude `.env`, settings/processing consent, legacy process logs, locks, and prior backup/restore folders. Their hashes detect corruption;
they are not cryptographic signatures. Restore verifies all paths and hashes, rejects traversal/symlinks, and writes an isolated recovery folder.
The restored archive defaults to capture-only. Restore is recovery for inspection/use, not an automatic merge into active history.

Deletion is deliberate and previewed. It removes the selected local entry, dependent pattern records, associated corrections/revisions/briefs,
and shared legacy logs; it removes the matching old history row and rebuilds the derived index.
Backups, earlier restore folders, editor recovery files, operating-system snapshots, and copies you shared elsewhere remain.
Filesystem deletion is not secure erasure. No claim of deleting already transmitted provider data is made.
If deletion fails partway because the disk is unavailable or permissions changed, stop and use the backup/doctor information;
there is no multi-file transactional rollback guarantee.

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
