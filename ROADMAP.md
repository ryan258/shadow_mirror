# Shadow Mirror — bounded next actions

The current CLI supports local capture and draft recovery, optional background reflections, energy-aware review,
corrections, selected briefs, and backup, restore, and deletion. The [architecture](docs/ARCHITECTURE.md) describes
how these commands share local records.

## Verification and next actions

The October 3, 2026 [schema 2 milestone](changelog.md) recorded a passing offline check at the time.
Verification of the November 12 changes is pending. Run the CLI smoke check from the checkout.

```bash
bash tests/test_cli.sh
```

The full offline gate, `bash tests/check.sh`, includes shell checks, Python regressions, CLI smoke tests, and Git whitespace checks.
The Python regressions use temporary archives and fake provider responses.

- Try a synthetic capture, interruption, local draft save, review, and brief with your normal dictation and shortcuts.
- Rehearse restoring a synthetic backup into an isolated folder on your device.
- Measure dispatch on your device before relying on a subsecond target.
- If you choose to evaluate a provider, start with synthetic text and the exact destination you intend to use.

## Keep optional

A short clinician-discussion pilot and accessibility observations may improve personal usefulness. They are not commercial release gates.
A distribution license and private security-contact channel are owner decisions if the repository is distributed more broadly.
There is no new legal/compliance project attached to personal use.

## Deferred until requested and justified

Jungian or other reflection-style presets; structured exercises; digest variants; embeddings; MCP archive exposure;
practice integrations; multiple-patient operation; diagnostic/screening instruments; cloud sync; web/mobile clients.
The neutral reflection and selected brief are the current scope. Do not add these capabilities to close a checklist.
