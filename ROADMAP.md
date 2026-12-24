# Shadow Mirror — bounded next actions

The current CLI supports local capture and draft recovery, optional background reflections, energy-aware review,
corrections, selected briefs, and backup, restore, and deletion. The [architecture](docs/ARCHITECTURE.md) describes
how these commands share local records.

## Verification and next actions

The October 3, 2026 [schema 2 milestone](changelog.md) recorded a passing offline check at the time.
The offline check suite (`bash tests/check.sh`) passes for the current working state: 57 Python regression tests,
CLI smoke checks (`tests/test_cli.sh`), shell syntax checks, and Git whitespace checks.

```bash
bash tests/check.sh
```

The Python regressions use temporary archives and fake provider responses.
ShellCheck was unavailable in this environment, so shell lint was skipped during `tests/check.sh`.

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
