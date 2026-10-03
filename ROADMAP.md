# Shadow Mirror — bounded next actions

This roadmap records implementation separately from verification. It is not a 12-week checklist implying completed user validation.
The primary user is Ryan; ordinary operation must minimize typing, remembered flags, and repeated setup decisions.

| Work | Implementation status | Evidence / remaining checks |
| --- | --- | --- |
| Unique capture IDs; private storage; preserved drafts | Implemented in current working tree | Verified passing in check.sh (40 Python tests + CLI smoke checks). |
| Atomic completion; single-worker queue; truthful status; safe retries | Implemented | Verified passing in check.sh; actual device dispatch timing remains unmeasured. |
| Neutral reflection; schema/quote validation; bounded patterns | Implemented | Verified passing in check.sh; chosen-provider behavior and content review remain optional next checks. |
| Yellow summaries; read-only review; content search | Implemented | Verified passing in check.sh; screen-reader/dictation interaction on device remains unconfirmed. |
| Short commands and latest-entry defaults | Implemented | Verified passing in check.sh; try the daily flow with Ryan's aliases/text expanders. |
| Corrections; selected briefs; previewed local exports | Implemented | Verified passing in check.sh; assess usefulness at an appointment if desired. |
| Capture/local/remote modes; configuration acknowledgement | Implemented | Verified passing in check.sh; verify any chosen local server's own behavior separately. |
| Backup, isolated restore, deletion scope | Implemented | Verified passing in check.sh (synthetic round-trip and malicious-archive tests). |
| Documentation reconciliation and source contracts | Updated | Verified inline with passing check.sh suite and implementation state. |

## Verification and next actions

The full offline verification suite passes cleanly:

```bash
bash tests/check.sh
```

This gate runs shell syntax checks, the 40-test Python regression suite (`tests/test_process.py`), CLI smoke tests (`tests/test_cli.sh`), and `git diff --check`.
After offline checks pass, any live-provider request should use a synthetic thought and the user's deliberately chosen provider.
Measure post-capture dispatch on the actual device before claiming subsecond performance. Passing offline checks does not validate clinical output.

## Keep optional

A short clinician-discussion pilot and accessibility observations may improve personal usefulness. They are not commercial release gates.
A distribution license and private security-contact channel are owner decisions if the repository is distributed more broadly.
There is no new legal/compliance project attached to personal use.

## Deferred until requested and justified

Jungian or other reflection-style presets; structured exercises; digest variants; embeddings; MCP archive exposure;
practice integrations; multiple-patient operation; diagnostic/screening instruments; cloud sync; web/mobile clients.
The neutral reflection and selected brief are the current scope. Do not add these capabilities to close a checklist.
