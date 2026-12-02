# HFAF — Hardware & Firmware Assisted Forge

[![PyPI](https://img.shields.io/pypi/v/hfaf.svg)](https://pypi.org/project/hfaf/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A local, human-in-the-loop CLI for hardware and firmware development assisted
by AI. The model **never writes to your repository directly**: it proposes a
unified diff, you approve it, and only then is the real toolchain run inside a
resource-limited sandbox. Every step is recorded in an audit log.

> **Español:** ver [la sección en español](#español) al final de este documento.

## Features

- **Four targets in one tool:** firmware (gcc/clang), HDL (Verilator,
  iverilog, Yosys), VHDL (GHDL) and PCB (KiCad ERC/DRC + structural validation).
- **Local RAG** over datasheets (PDF) and source code, stored in SQLite with
  numpy similarity. No external service, no second model loaded by default.
- **Approval loop:** `generate → propose diff → approve → apply → verify → fix`.
- **Safety:** path traversal checks, backups, CPU/memory/file limits, timeouts
  and an append-only JSONL audit trail.
- **Hardware-aware defaults:** `hfaf init` detects your binary, GGUF model and
  CPU count and writes a usable `hfaf.yaml`.

## Installation

```bash
git clone https://github.com/Spartan-293/HFAF.git
cd HFAF
python3 -m venv .venv
source .venv/bin/activate
pip install -e .

# Optional: llama-cpp-python backend (needs a CPU with AVX)
pip install -e '.[llama-cpp]'
```

Or install the published package directly:

```bash
pip install hfaf
```

## Quick start

```bash
hfaf init                       # create hfaf.yaml in the current directory
hfaf init --backend cloud       # cloud-first configuration
hfaf init --low-spec            # 1.5B Q4 model, short context for modest CPUs
hfaf doctor                     # check models and toolchains
hfaf ingest datasheets/         # index PDFs and source files
hfaf ask "What I2C address does the sensor use?"
hfaf gen "add an I2C driver for the sensor" --target firmware
hfaf check firmware
hfaf fix firmware
hfaf apply patch.hfaf

# Opciones útiles
hfaf check all                  # verifica firmware, HDL y PCB
hfaf doctor --json              # diagnóstico para scripts
hfaf config --check             # valida hfaf.yaml
hfaf ask "..." --context-only   # muestra los fragmentos RAG sin llamar al LLM
hfaf gen "..." --dry-run        # muestra el diff sin aplicarlo
```

## Configuration

```yaml
name: my-project
model:
  backend: llama_cli                       # llama_cli | llama_cpp
  cli_binary: ~/llama.cpp/build/bin/llama-cli
  model_path: ~/.models/gguf/vensa-1.1b.gguf
  embed_path: ""                           # empty => lexical hashing embeddings
  n_ctx: 512
  n_threads: 2
  temperature: 0.1
  max_tokens: 64
  timeout: 420
targets:
  firmware: { compiler: gcc, sources: [src, include], includes: [src, include] }
  hdl: { source_dir: hdl, simulator: verilator }
  pcb: { project: pcb }
chunk_size: 400
chunk_overlap: 60
context_chars: 1600
rag_top_k: 2
```

Paths accept `~` and environment variables. Relative paths are resolved from
the directory containing `hfaf.yaml`.

### Backends

| Backend | When to use | Notes |
|---|---|---|
| `llama_cli` | CPUs without AVX, or when you already have llama.cpp built | Calls the local `llama-cli` binary; no Python extension needed |
| `llama_cpp` | CPUs with AVX / stronger machines | `pip install hfaf[llama-cpp]`; supports GGUF embeddings too |
| `cloud` | Slow CPUs, interactive work | Hybrid: remote generation + local RAG/embeddings; OpenAI-compatible API |

Hybrid configuration example (the key is **never** stored in `hfaf.yaml`):

```yaml
model:
  backend: cloud
  cloud_base_url: https://api.openai.com/v1
  cloud_model: gpt-4o-mini
  cloud_api_key_env: OPENAI_API_KEY   # or HFAF_CLOUD_API_KEY
  cloud_max_tokens: 1024
  cloud_timeout: 120
```

Only `OPENAI_API_KEY` / `HFAF_CLOUD_API_KEY` and a small host allowlist are
accepted, to prevent a cloned `hfaf.yaml` from exfiltrating arbitrary secrets.
HTTPS is enforced except for localhost.

On a 2-core Celeron N2820 with a 1.1 B model, expect roughly **0.3 tokens/s**.
Use the `cloud` backend there, or keep `context_chars` small with a 0.5 B model.

## Toolchains per target

| Target | Required | Optional |
|---|---|---|
| firmware | `gcc` or `clang` | `arm-none-eabi-gcc`, `qemu-system-arm`, `cmake` |
| hdl | `verilator` or `iverilog` | `yosys`, `nextpnr-ice40` |
| pcb | `kicad-cli` (KiCad 8+) | `pcbnew` Python module |

## Development

```bash
pip install -e '.[dev]'
python -m pytest -q
```

## Publishing (maintainers)

1. In PyPI, add a trusted publisher: owner `Spartan-293`, repository `HFAF`,
   workflow `publish.yml` (or `publish-manual.yml`), environment `pypi`.
2. In GitHub, create the repository variable `PYPI_READY` with value `true`.
3. Re-run the **Publish to PyPI (manual retry)** workflow from the Actions tab.
   Pushing changes to that workflow also triggers it, but only when
   `PYPI_READY=true`.

The workflow uses OIDC trusted publishing, so no API token is stored.

## More documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Tutorial: from zero to firmware](docs/TUTORIAL.md)
- [Roadmap](ROADMAP.md)
- [Contributing](CONTRIBUTING.md)
- [Changelog](CHANGELOG.md)

## License

MIT © Spartan-293. See [LICENSE](LICENSE).

---

<a name="español"></a>

## Español

**HFAF** es una CLI local de desarrollo de hardware y firmware asistida por IA,
con aprobación humana obligatoria. El modelo **nunca escribe directamente** en
tu repositorio: propone un diff, tú lo apruebas y entonces se ejecuta el
toolchain real dentro de un sandbox con límites de recursos. Todo queda en
`.hfaf/audit.jsonl`.

### Instalación y uso

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
hfaf init
hfaf doctor
hfaf ingest datasheets/
hfaf ask "¿Qué dirección I2C usa el sensor?"
hfaf gen "añadir driver I2C" --target firmware
hfaf check firmware
```

### Puntos clave

- **Tres targets:** firmware (gcc/clang), HDL (Verilator/iverilog/Yosys) y PCB
  (KiCad ERC/DRC).
- **RAG local:** PDFs y código indexados en SQLite con similitud numpy; sin
  servicios externos ni segundo modelo cargado.
- **Backends:** `llama_cli` (ideal para CPUs sin AVX, como el Celeron N2820),
  `llama_cpp` opcional (`pip install -e '.[llama-cpp]'`) y `cloud` híbrido
  (generación remota + RAG local; clave solo desde variable de entorno).
- **Rutas portables:** `~` y variables de entorno; nada atado a una máquina.
- **Rendimiento:** en 2 núcleos y un modelo de 1,1 B se midieron ~0,3 tokens/s;
  conviene reducir `context_chars` y usar un modelo de 0,5 B para uso interactivo.

Licencia MIT © Spartan-293.
