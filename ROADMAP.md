# HFAF Roadmap / Hoja de ruta

> **Español:** la sección en español está al final de este documento.

Current stable release: **0.1.1** (2026-12-02). See [CHANGELOG.md](CHANGELOG.md)
and the [releases](https://github.com/Spartan-293/HFAF/releases). This roadmap is
public and intentionally concrete: each planned item lists what will be delivered
and how it will be verified.

---

## EN — English

### Now: 0.1.1 (released)

- CLI with `init`, `doctor`, `ingest`, `ask`, `gen`, `check`, `sim`, `fix`, `apply`, `log`, `config`.
- Three targets: firmware (gcc/clang), HDL (Verilator/iverilog/Yosys), PCB (KiCad ERC/DRC).
- Three backends: `llama_cli`, `llama_cpp` and hybrid `cloud` (remote generation, local RAG/embeddings).
- Mandatory human approval: the model proposes a diff and never writes directly to the repository.
- Resource-limited sandbox, backups and an append-only, redacted audit log (`.hfaf/audit.jsonl`).
- `check all`, `doctor --json`, `config --check`, `ask --context-only`, `gen --dry-run`.

### Next: 0.2.0 (planned)

1. **`init` for cloud and low-spec machines.** A guided/flag-driven profile that
   detects CPU count, AVX support and existing binaries, and offers a `cloud`
   setup without requiring a local GGUF. It will check service connectivity and
   availability, validate the host against the built-in allowlist and point to
   the environment variable for the key (never written to `hfaf.yaml`).
   *Verified by:* a fresh-directory init test for both profiles plus a demo config.
2. **Actionable errors.** Structured diagnostics everywhere: command that failed,
   `file:line` when available, likely cause and the exact next command to run.
   `doctor --json` and `config --check` will share the same error schema.
   *Verified by:* tests asserting message content for common failures (missing
   toolchain, invalid YAML, unreachable service, denied patch path).
3. **KiCad-aware context.** Parse `.kicad_sch` / `.kicad_pcb` nets, symbols,
   footprints and pin mappings so prompts and ERC/DRC fixes refer to real nets
   and components instead of raw text. Tolerates KiCad 8+ CLI differences.
   *Verified by:* the existing PCB demo fixture and new net-extraction tests.
4. **GHDL support.** A GHDL adapter for VHDL simulation alongside Verilator and
   iverilog, registered as a normal target with `probe()`, `collect_files()`,
   `check()` and `sim()`.
   *Verified by:* a VHDL demo fixture, probe/simulation tests and a docs update.
5. **RAG cache.** Content-hash + mtime caching of chunks and embeddings for
   incremental `hfaf ingest`, so re-indexing a large datasheet folder only
   processes changed files. Cache statistics exposed via `doctor --json`.
   *Verified by:* tests proving unchanged files are skipped and changed files
   are re-indexed.

### Later: 0.3.0 (planned)

- **Review view:** an interactive review of the proposed diff with per-file /
  per-hunk accept and reject, side-by-side original vs. generated content, and
  the patch hash and file list shown before any approval. The audit trail will
  record each decision individually.
- **More targets:** additional firmware build systems (Zephyr/CMake flows),
  further HDL synthesis/simulation flows, and richer PCB checks (placement,
  manufacturing outputs). Every target follows the same `Target` interface and
  ships with a demo fixture and tests.

### Ideas for the future (no date)

- Project-level memory of decisions and conventions, stored locally and audited.
- Streaming diff proposals for very large files, with progressive approval.
- Reusable "recipes" for common board/MCU families, kept as plain text in the repo.
- Export of an audit session as a reproducible report.
- Optional local embeddings backend selected per project.

### How we prioritize

1. **Real utility on modest hardware.** Features must work on a 2-core machine
   with a slow CPU; budgets (`context_chars`, `rag_top_k`, token limits) stay
   small and nothing requires a powerful GPU.
2. **Security.** The propose → approve → apply → verify loop stays intact;
   untrusted datasheets/files/compiler output remain inside `<untrusted>`;
   secrets are never logged or stored in config; patches cannot touch state or
   config paths.
3. **Tests.** Every behavior change has a test, runs in CI on Python 3.11, 3.12
   and 3.13, and is reproducible with the included demo.

### Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md) for the development setup and pull
request rules. Bug reports should include `hfaf doctor` output and the exact
command (with the relevant, redacted part of `.hfaf/audit.jsonl`). For
user-visible changes, update `CHANGELOG.md` under `[Unreleased]`.

---

## ES — Español

### Estado actual: 0.1.1 (publicado)

- CLI con `init`, `doctor`, `ingest`, `ask`, `gen`, `check`, `sim`, `fix`, `apply`, `log`, `config`.
- Tres targets: firmware (gcc/clang), HDL (Verilator/iverilog/Yosys) y PCB (ERC/DRC con KiCad).
- Tres backends: `llama_cli`, `llama_cpp` y `cloud` híbrido (generación remota, RAG/embeddings locales).
- Aprobación humana obligatoria: el modelo propone un diff y nunca escribe directamente en el repo.
- Sandbox con límites, backups y registro de auditoría append-only y redactado (`.hfaf/audit.jsonl`).
- `check all`, `doctor --json`, `config --check`, `ask --context-only`, `gen --dry-run`.

### Próximo: 0.2.0 (planificado)

1. **`init` para cloud y equipos modestos.** Perfil guiado o por flags que detecte
   CPU, AVX y binarios disponibles, y permita configurar `cloud` sin GGUF local.
   Comprobará conectividad y disponibilidad del servicio, validará el host contra
   la allowlist integrada y señalará la variable de entorno de la clave (nunca
   escrita en `hfaf.yaml`). *Verificación:* test de init en directorio nuevo para
   ambos perfiles y un config de demo.
2. **Errores accionables.** Diagnósticos estructurados: comando fallido,
   `archivo:línea` cuando aplique, causa probable y el siguiente comando exacto.
   `doctor --json` y `config --check` compartirán el mismo esquema.
   *Verificación:* tests que comprueben los mensajes ante fallos comunes (sin
   toolchain, YAML inválido, servicio no disponible, ruta de parche denegada).
3. **Contexto KiCad-aware.** Analizar redes, símbolos, footprints y pines de
   `.kicad_sch` / `.kicad_pcb` para que los prompts y las correcciones ERC/DRC
   hablen de redes y componentes reales. Compatible con las variantes de KiCad 8+.
   *Verificación:* el fixture PCB del demo y nuevos tests de extracción de redes.
4. **Soporte GHDL.** Adaptador para simulación VHDL junto a Verilator e
   iverilog, registrado como target normal con `probe()`, `collect_files()`,
   `check()` y `sim()`.
   *Verificación:* fixture VHDL de demo, tests de probe/simulación y documentación.
5. **Caché RAG.** Caché por hash de contenido y mtime de chunks y embeddings para
   un `hfaf ingest` incremental: reindexar una carpeta de datasheets solo procesa
   lo que cambió. Estadísticas disponibles en `doctor --json`.
   *Verificación:* tests que prueben que los archivos sin cambios se omiten y los
   modificados se reindexan.

### Después: 0.3.0 (planificado)

- **Vista de revisión:** revisión interactiva del diff propuesto con aceptación o
  rechazo por archivo/fragmento, comparación original vs. generado, y hash y lista
  de archivos visibles antes de aprobar. La auditoría registrará cada decisión.
- **Más targets:** sistemas de build adicionales para firmware (Zephyr/CMake),
  más flujos de síntesis/simulación HDL y comprobaciones PCB más ricas
  (colocación, salidas de fabricación). Cada target sigue la interfaz `Target` y
  se entrega con fixture de demo y tests.

### Ideas futuras (sin fecha)

- Memoria local y auditada de decisiones y convenciones del proyecto.
- Propuestas de diff en streaming para archivos muy grandes, con aprobación progresiva.
- "Recetas" reutilizables para familias de placas/MCU, como texto plano en el repo.
- Exportación de una sesión de auditoría como informe reproducible.
- Backend de embeddings local opcional, seleccionable por proyecto.

### Cómo priorizamos

1. **Utilidad real en hardware modesto.** Las funciones deben funcionar en una
   máquina de 2 núcleos con CPU lenta; los presupuestos (`context_chars`,
   `rag_top_k`, límites de tokens) se mantienen bajos y nada exige una GPU potente.
2. **Seguridad.** El ciclo proponer → aprobar → aplicar → verificar se mantiene;
   datasheets, archivos y salidas del compilador siguen dentro de `<untrusted>`;
   los secretos nunca se registran ni se guardan en la configuración; los parches
   no pueden tocar rutas de estado ni de configuración.
3. **Tests.** Todo cambio de comportamiento tiene un test, pasa en CI con Python
   3.11, 3.12 y 3.13, y es reproducible con el demo incluido.

### Contribuir

Lee [CONTRIBUTING.md](CONTRIBUTING.md) para el entorno de desarrollo y las reglas
de pull requests. Los informes de error deben incluir la salida de `hfaf doctor`
y el comando exacto (con la parte relevante y redactada de `.hfaf/audit.jsonl`).
Los cambios visibles para el usuario se anotan en `CHANGELOG.md` bajo
`[Unreleased]`.
