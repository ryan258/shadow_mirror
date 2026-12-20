# Shadow Mirror — current brief

Shadow Mirror is a personal CLI accessibility tool for capturing thoughts when typing and sustained cognitive effort are difficult.
It accepts text from OS dictation, preserves originals locally, optionally produces neutral AI reflections asynchronously,
and prepares selected-entry briefs that the user may choose to discuss with a clinician.

Energy settings adjust presentation. Red defers review, Yellow shows a bounded summary, and Green allows full review.
Intentional access to an original remains available at every energy level.
Short aliases, latest-entry defaults, voice-friendly choices, and text expanders are essential workflow features.
No frequency goals, scores, streaks, interruption notifications, or complex dashboard are planned.

Capture is useful without AI or network access. A destination must be chosen explicitly before model processing is enabled.
Raw entries are the source of truth; AI interpretations have provenance and can be rejected. Corrections are separate from originals.
Briefs are selected, previewed local artifacts. The tool never automatically contacts a professional.

Architecture: Bash launcher, Python standard library, private CSV/Markdown files. See [the canonical contract](docs/ARCHITECTURE.md).
Voice capture/transcription remains in the user's existing OS tool. No web framework, database, model framework, or cloud sync is needed.

The [roadmap](ROADMAP.md) records the implementation and verification status. A provider trial and on-device checks
for assistive technology and fatigue-day usability remain separate from the offline suite.
