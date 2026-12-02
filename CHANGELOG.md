# Changelog

All notable changes to this project are documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.0] - 2026-12-02

### Added

- `hfaf init --backend cloud` and `hfaf init --low-spec` (Qwen2.5-Coder-1.5B Q4).
- Actionable diagnostics for gcc, Verilator, KiCad and GHDL errors, shown by
  `check`, `sim` and injected into `fix`.
- GHDL target for VHDL with a counter/testbench demo.
- KiCad structural validation of `.kicad_sch`/`.kicad_pcb` before ERC/DRC.
- Cached embedding matrix in the vector store for faster repeated RAG queries,
  invalidated across store instances when the index changes.
- Public `ROADMAP.md` and `docs/TUTORIAL.md` ("from zero to firmware").

## [0.1.1] - 2026-12-02

### Added

- Global `--version` option.
- `hfaf check all` to verify firmware, HDL and PCB in one command.
- `hfaf config` to print the effective configuration with secrets redacted.
- `hfaf config --check` to validate the configuration.
- `hfaf doctor --json` for machine-readable diagnostics.
- `hfaf ask --context-only` to inspect RAG hits without calling the model.
- `hfaf gen --dry-run` to show the proposed diff without applying it.

### Changed

- README now links to the published PyPI package.

### Added

- OpenAI-compatible `cloud` backend for hybrid operation (remote generation,
  local RAG/embeddings), with API key read only from an allowlisted env var.

### Fixed

- Full diff and explicit hash-based confirmation before applying large patches.
- Bearer token stripped from cross-host redirects and HTTPS enforced.
- Secret redaction and `0600` permissions for the audit log.
- Protected `.hfaf/`, `.git/`, `.github/` and `hfaf.yaml` from generated patches.
- Process groups killed on sandbox timeouts.
- `contents: read` permission added to the PyPI publish workflow.
- Secret-like filenames excluded from ingestion.
- Cloud backend no longer requires a local GGUF; shared key/host allowlist.
- Context truncation keeps compiler errors and always closes `<untrusted>`.
- Large patches are stored with `0600` and redacted before confirmation.
- Patches cannot touch nested or symlinked state/config paths.
- Removed `RLIMIT_CPU` (it killed multithreaded llama.cpp before the wall timeout)
  and incomplete `llama-cli` output is now an error.
- `hfaf check pcb` fails when `kicad-cli` fails even if a report exists.
- Ingestion works under hidden ancestor directories and no longer skips
  legitimate files such as `tokenizer.c`.
- `hfaf init` writes portable `~/...` paths; invalid YAML values fail cleanly.
- PCB reports with invalid JSON are rejected; `ask` also marks RAG as untrusted;
  numeric model settings are validated at load time.

### Tests

- 41 tests covering approval, sandbox, cloud, audit, patch denylist, toolchains
  and regressions found during review.

### Project infrastructure

- CI workflow running pytest on Python 3.11, 3.12 and 3.13.
- Manual PyPI publish workflow with `PYPI_READY` guard and push trigger.
- Release assets workflow that builds and uploads sdist/wheel.
- `CONTRIBUTING.md`, issue templates, PR template and architecture docs.

## [0.1.0] - 2026-11-29

### Added

- CLI `hfaf` with `init`, `doctor`, `ingest`, `ask`, `gen`, `check`, `sim`,
  `fix`, `apply` and `log`.
- Local LLM backends: `llama_cli` (prebuilt llama.cpp binary) and optional
  `llama_cpp` via `pip install hfaf[llama-cpp]`.
- RAG over PDFs and source code using SQLite + numpy and lexical hashing
  embeddings (no second model loaded).
- Targets for firmware (gcc/clang), HDL (Verilator/iverilog/Yosys) and PCB
  (KiCad ERC/DRC).
- Human approval loop: unified diff, explicit confirmation and backups before
  applying any model-generated patch.
- Append-only audit log in `.hfaf/audit.jsonl`.
- Resource-limited sandbox for toolchain execution.
- Hardware-aware `hfaf init` defaults and a portable demo project.

[Unreleased]: https://github.com/Spartan-293/HFAF/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/Spartan-293/HFAF/releases/tag/v0.2.0
[0.1.1]: https://github.com/Spartan-293/HFAF/releases/tag/v0.1.1
[0.1.0]: https://github.com/Spartan-293/HFAF/releases/tag/v0.1.0
