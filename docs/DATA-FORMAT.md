# Data format — schema 2

Root: `${XDG_CONFIG_HOME:-$HOME/.config}/shadow_mirror`. Empty XDG_CONFIG_HOME uses the default; relative paths are rejected.
Managed directories are `0700`; new ordinary files are `0600`. Symlinked archive roots/managed directories/files are rejected.
No encryption is implemented. Text uses UTF-8. Integrity hashes on text use the UTF-8 encoding of Python's newline-normalized text;
backup manifest hashes use exact file bytes.

| Path | Contract |
| --- | --- |
| `raw/entry_<id>.txt` | Original captured UTF-8 text; created exclusively, never overwritten by capture or AI. |
| `data/records/<id>.csv` | One header and one authoritative record; schema `2`. |
| `synthesis/entry_<id>.md` | Validated reflection/theme output; published atomically, checked against record hash. |
| `data/index.csv` | Rebuildable record listing; never used as AI memory. |
| `data/settings.csv` | Capture/local/remote mode, endpoint, model, acknowledgement time, consent hash, and `consent_generation` in newly saved settings. No API key. |
| `.env` | Optional literal provider settings/key. Never sourced as shell code; excluded from backups. |
| `data/prompts/<sha256>.md` | Exact prompt snapshot used for an output. |
| `data/corrections/<entry-id>_<revision-id>.md` | User-authored correction, separate from the original. |
| `data/revisions/<entry-id>_<revision-id>.md` | Previous output preserved before replacement after explicit reprocessing/recovery. |
| `data/exports/draft_<brief-id>.md` | User-editable local brief; not an approved sharing artifact. |
| `data/exports/<brief-id>.csv` | Selected IDs and fingerprints, accepted-reflection inclusion flag, approved-content hash, and creation time in new receipts. Older receipts remain readable. |
| `data/exports/approved_<brief-id>.md` | Explicitly approved local snapshot. No automatic transmission. |
| `data/backups/<id>.zip` | Private but unencrypted snapshot plus `manifest.csv` with SHA-256 hashes. |
| `data/restores/<restore-id>/shadow_mirror/` | Isolated recovered archive; no copied API keys or processing consent. |
| `data/last-review.json` | Entry ID, output hash, and full-review flag from interactive review, used by `sm yes` and `sm no`. An unfinished review clears the prior target. |
| `data/deletion.json` | Pending approved deletion plan, used to resume interrupted deletion. |
| `data/locks/*.lock` | Advisory locks. Existence does not imply a lock is held; never delete to “unlock”. |

Record columns: `schema,id,kind,created_at,generated_at,spoons,state,updated_at,error,attempts,raw_hash,output_hash,summary,review,model,endpoint,prompt_version,prompt_hash,sources,source_hashes,omitted,consent_hash`.
`kind` is entry or patterns. Review is unreviewed, accepted, or rejected. Energy is Red, Yellow, Green, or Unknown for incomplete legacy evidence.
Sources and their hashes are positionally paired semicolon-separated lists for pattern jobs. Reflection source is its own record/raw hash.
Accepted records user feedback for the current verified output after a full preview. Replacement output requires a new acceptance.
Corrections mark old interpretations rejected and leave the raw file as captured.

States: `capturing` (input active), `draft` (interrupted/partial, never automatically submitted), `saved` (local only), `queued`, `running`,
`complete` (validated published result), `failed` (recoverable processing/integrity failure), `legacy` (old output without v2 provenance).
Capture metadata is written before processing. `sm save` changes a draft to saved without queuing it. Retry retains original energy and ID.
Repeated processing of a completed record is a no-op.
Running jobs without a worker and queued jobs older than 15 seconds without a worker become failed during reconciliation.
No automatic retry or submission occurs on status. A restored queued/running record with intact sources becomes saved.

New IDs: UTC `YYYYMMDD_HHMMSS_` plus 12 random hexadecimal characters; timestamps include microseconds and UTC offset in metadata.
Chronological selection uses metadata, not random suffix order. Legacy `YYYYMMDD_HHMMSS` IDs remain supported; their original timezone is unknown.
Legacy `entries.csv` and `prompt.md` are preserved. The former may supply energy metadata; summaries never become factual AI context.
Legacy outputs have no generated short summary and cannot silently appear as Yellow summaries.

Capture stops after a roughly 4 MB byte ceiling, retaining only the captured portion as a labeled draft. AI input is capped separately at 12,000
characters and never truncated silently. Briefs accept up to ten sources / 30,000 output characters. Backups are capped at 10,000 payload files
and 128 MB uncompressed including the manifest. Exceeding a limit stops the operation. Oversized existing originals remain on disk.

CSV files are internal records, not spreadsheet exports; open them in a text editor. Hashes detect accidental changes under the application contract;
they are not signatures or protection against a person who can rewrite both files and metadata.
