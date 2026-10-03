# Security and private reporting

Shadow Mirror is a personal prototype with local files and optional model requests. It does not claim HIPAA compliance,
clinical validation, encryption at rest, secure erasure, or protection from software running as the same OS user.
See [privacy and recovery](docs/PRIVACY.md) for the actual data flow and limitations.

Do not include journal entries, API keys, provider response bodies, identifying patient information, or archive backups in public issues.
Use synthetic examples and sanitized error categories. No private reporting address has been established in this repository;
ask the maintainer to establish an appropriate private channel before sending sensitive vulnerability details. Do not invent or assume one.

Model data never executes shell commands. Local-mode requests use loopback without environment proxies/redirects;
remote requests use HTTPS to the acknowledged destination. A local model server may have its own forwarding behavior and must be assessed separately.
Permissions and hashes do not replace device security or trusted backups. A compromised same-user process can read data and rewrite metadata.

Runtime dependency surface is Python's standard library. Keep the supported Python/OS patched. Tests use synthetic temporary archives
and mocked provider responses. Passing them does not establish a penetration test, compliance assessment, or clinical safety evaluation.
