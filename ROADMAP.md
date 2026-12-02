# HFAF Roadmap

**Vision:** HFAF should be the best AI orchestrator for modest hardware — a CPU
without AVX, little RAM, no GPU. Retrieval, approval and verification always run
locally; when generation is too slow on that machine, the `cloud` backend is the
fast path. The goal is useful work on the hardware people actually have, not a
powerful workstation.

Current stable release: **0.2.0** (2026-12-02). See [CHANGELOG.md](CHANGELOG.md)
and the [releases](https://github.com/Spartan-293/HFAF/releases). This roadmap
is public and intentionally concrete: planned items say what will be delivered
and how it will be verified.

## Now — 0.2.0 (released)

- CLI with `init`, `doctor`, `ingest`, `ask`, `gen`, `check`, `sim`, `fix`,
  `apply`, `log` and `config`.
- Three backends: `llama_cli` (works on CPUs without AVX), optional `llama_cpp`,
  and hybrid `cloud` (remote generation, local RAG and embeddings).
- Local RAG over datasheets (PDF and text) and source code, stored in SQLite
  with lexical-hash embeddings; no second model loaded by default.
- Three targets: firmware (gcc/clang), HDL (Verilator/iverilog/Yosys) and PCB
  (KiCad ERC/DRC).
- Mandatory human approval: the model proposes file contents as a diff and
  HFAF never writes to the repository without explicit confirmation.
- Resource-limited sandbox, backups before applying patches, and an
  append-only, redacted audit log (`.hfaf/audit.jsonl`).
- CI on Python 3.11, 3.12 and 3.13; published on PyPI as `hfaf`.

## Next — 0.2.0 (planned)

1. **`init` profiles for cloud and low-spec machines.** A flag-driven profile
   that detects CPU count, AVX and available binaries, and sets up `cloud`
   without requiring a local GGUF. It validates the host against the built-in
   allowlist and points to the environment variable for the key, which is
   never written to `hfaf.yaml`.
   *Verified by:* init tests in a fresh directory for both profiles, plus a
   demo configuration.
2. **Actionable diagnostics.** Structured errors everywhere: failed command,
   `file:line` when available, likely cause and the exact next command to run.
   `doctor --json` and `config --check` share one error schema.
   *Verified by:* tests asserting messages for missing toolchains, invalid
   YAML, unreachable services and denied patch paths.
3. **GHDL support.** A GHDL adapter for VHDL simulation next to Verilator and
   iverilog, registered as a normal target with `probe()`, `collect_files()`,
   `check()` and `sim()`.
   *Verified by:* a VHDL demo fixture, probe/simulation tests and docs.
4. **KiCad-aware context.** Parse nets, symbols, footprints and pin mappings
   from `.kicad_sch` / `.kicad_pcb` so prompts and ERC/DRC fixes refer to real
   components instead of raw text, tolerating KiCad 8+ CLI differences.
   *Verified by:* the PCB demo fixture and new net-extraction tests.
5. **RAG cache.** Content-hash and mtime caching of chunks and embeddings for
   incremental `hfaf ingest`, so re-indexing a datasheet folder only processes
   changed files; cache statistics appear in `doctor --json`.
   *Verified by:* tests showing unchanged files are skipped and changed files
   are re-indexed.
6. **Public documentation.** This roadmap and the Spanish
   [tutorial](docs/TUTORIAL.md), "de cero a firmware", covering the
   cloud-first path end to end.
   *Verified by:* a copy/paste walkthrough in a clean project directory.

## Later — 0.3.0+ (ideas, no dates)

- **Lightweight TUI:** `hfaf review`, an interactive review of the proposed
  diff with per-file / per-hunk accept and reject, shown with the patch hash
  and file list before approval. Each decision is recorded in the audit trail.
- **More simulators:** cocotb-based testbenches for HDL alongside the existing
  Verilator, iverilog and GHDL flows.
- **More targets:** additional firmware build systems (Zephyr/CMake) and
  further HDL and PCB flows, each following the same `Target` interface and
  shipped with a demo fixture and tests.
- **Tests on real hardware:** optional jobs that build, flash and run on
  actual boards, kept separate from the fast local CI suite.

## How we prioritize

1. **Utility on modest hardware.** Features must work on a 2-core machine
   with a slow CPU; context and token budgets stay small and nothing requires
   a GPU.
2. **Security.** The propose → approve → apply → verify loop stays intact;
   datasheets, source files and compiler output remain inside `<untrusted>`;
   secrets are never logged or stored in config.
3. **Tests.** Every behavior change has a test, runs in CI on Python 3.11,
   3.12 and 3.13, and is reproducible with the included demo.

## How to contribute

Read [CONTRIBUTING.md](CONTRIBUTING.md) for the development setup and pull
request rules. Bug reports should include `hfaf doctor` output, the exact
command and the relevant redacted part of `.hfaf/audit.jsonl`. For
user-visible changes, add an entry under `[Unreleased]` in `CHANGELOG.md`.
