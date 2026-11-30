# HFAF architecture

**Español:** al final hay un resumen en español.

## Principle

The model never writes to the user's repository. It proposes a unified diff;
the user approves it; only then is the real toolchain executed in a
resource-limited sandbox. Every step is appended to `.hfaf/audit.jsonl`.

```
[CLI: typer + rich]
        |
        v
[agent/loop.py]  plan -> propose -> APPROVE -> apply -> verify -> fix
        |                 |                        |
        v                 v                        v
[llm backend]      [agent/patch.py]         [targets/* -> sandbox.run]
        |                 |
        v                 v
[rag/store + ingest]   .hfaf/backups + audit.jsonl
```

## Modules

| Module | Responsibility |
|---|---|
| `cli.py` | Commands: `init`, `doctor`, `ingest`, `ask`, `gen`, `check`, `sim`, `fix`, `apply`, `log` |
| `config.py` | `hfaf.yaml` loading, validation and portable path resolution (`~`, env vars) |
| `llm/` | Backends `llama_cli`, `llama_cpp`, `cloud`; hashing embedder |
| `rag/` | PDF/source ingestion, chunking, SQLite + numpy cosine search |
| `targets/` | `firmware` (gcc/clang), `hdl` (Verilator/iverilog/Yosys), `pcb` (KiCad ERC/DRC) |
| `agent/` | Context assembly, patch parsing/applying, approval loop |
| `safety/` | Sandbox (`setrlimit`, `killpg`, timeouts) and redacted audit log |

## Backends

| Backend | Use case |
|---|---|
| `llama_cli` | Default. Calls a local llama.cpp binary; works on CPUs without AVX |
| `llama_cpp` | Optional extra (`pip install hfaf[llama-cpp]`); needs an AVX-capable CPU |
| `cloud` | Hybrid: remote OpenAI-compatible generation, local RAG/embeddings |

The cloud backend accepts only allowlisted environment variables and hosts,
requires HTTPS except on localhost, and stores the API key in unredirected
headers so it cannot leak to a redirect target.

## Data flow for `gen` / `fix`

1. Retrieve top-k chunks from the local index.
2. Assemble a prompt: target instructions first, then `<untrusted>` blocks
   containing RAG hits, project files and compiler errors.
3. Ask the LLM for complete files in `<<<FILE: path>>> ... <<<END>>>` blocks.
4. Parse blocks, reject protected paths and render a unified diff.
5. Ask for confirmation. Large diffs are written to `.hfaf/pending.patch`
   (mode `0600`, redacted) with a SHA256 and file list for informed approval.
6. Apply with backups, then run `target.check()`. On failure, feed the errors
   back into the context and repeat (bounded by `--iterations`).

## Security rules

- Patches cannot touch `.hfaf/`, `.git/`, `.github/` or `hfaf.yaml`, including
  nested paths and symlinks that resolve into them.
- Audit entries are redacted (`sk-`, `ghp_`, `gsk_`, `Bearer`, `api_key=...`,
  env secrets) and written with mode `0600`.
- `sandbox.run()` uses a minimal environment, `setrlimit` for memory/file size,
  and kills the whole process group on timeout. No `RLIMIT_CPU`: multithreaded
  toolchains consume CPU seconds faster than wall time.
- Ingestion skips hidden directories and credential-like filenames.
- Compiler errors are always preserved in the context; they are the signal
  that lets `fix` correct a patch.

## Hardware adaptation

`hfaf init` detects CPU count, a local `llama-cli` and GGUF models under
`$HOME`. On a 2-core Celeron N2820 (no AVX, 3.7 GB RAM) the defaults are
`n_ctx: 512`, `max_tokens: 64`, `context_chars: 1600`, `rag_top_k: 2` and
lexical hashing embeddings, so only one model instance is loaded. For a faster
workflow, switch to the `cloud` backend.

## Adding a target

Subclass `hfaf.targets.base.Target`, implement `probe()`, `collect_files()` and
`check()` (optionally `sim()` and `system_prompt()`), and register it in
`TARGET_CLASSES` in `cli.py`. Add a demo fixture and a test.

---

## Resumen en español

El modelo **nunca escribe directamente** en el repo: propone un diff, tú lo
apruebas y entonces se ejecuta el toolchain en un sandbox. El contexto para el
modelo separa las instrucciones de los datos no confiables (`<untrusted>`), los
secretos se redactan en la auditoría y los parches no pueden tocar archivos de
estado ni de configuración. Hay tres backends (`llama_cli`, `llama_cpp`,
`cloud`) y tres targets (firmware, HDL y PCB). En CPUs sin AVX se usa
`llama_cli` con presupuestos pequeños; para trabajo interactivo conviene el
backend híbrido `cloud`.
