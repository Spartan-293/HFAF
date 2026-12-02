from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import yaml

CONFIG_NAME = "hfaf.yaml"


@dataclass
class ModelConfig:
    # "llama_cli" usa el binario ya compilado (compatible con CPUs sin AVX).
    # "llama_cpp" usa el binding Python (requiere wheel nativo o compilación).
    backend: str = "llama_cli"
    cli_binary: str = "llama-cli"
    model_path: str = ""
    embed_path: str = ""  # vacío => embeddings léxicos por hashing
    n_ctx: int = 512
    n_threads: int = 2
    temperature: float = 0.1
    max_tokens: int = 64
    timeout: int = 420
    # Backend cloud (OpenAI-compatible): llave leída siempre del entorno.
    cloud_base_url: str = "https://api.openai.com/v1"
    cloud_model: str = "gpt-4o-mini"
    cloud_api_key_env: str = "OPENAI_API_KEY"
    cloud_max_tokens: int = 1024
    cloud_timeout: int = 120


@dataclass
class ProjectConfig:
    name: str = "hfaf-project"
    root: Path = field(default_factory=Path.cwd)
    model: ModelConfig = field(default_factory=ModelConfig)
    targets: dict[str, dict[str, Any]] = field(default_factory=dict)
    chunk_size: int = 400
    chunk_overlap: int = 60
    context_chars: int = 24000
    rag_top_k: int = 6

    @property
    def state_dir(self) -> Path:
        return self.root / ".hfaf"

    @property
    def db_path(self) -> Path:
        return self.state_dir / "index.sqlite3"

    @property
    def audit_path(self) -> Path:
        return self.state_dir / "audit.jsonl"

    def resolve_path(self, value: str | Path) -> Path:
        """Resuelve rutas con variables de entorno y '~' sin atarlas a una máquina."""
        import os

        path = Path(os.path.expandvars(str(value))).expanduser()
        return path if path.is_absolute() else self.root / path

    @classmethod
    def load(cls, path: Path | None = None) -> ProjectConfig:
        if path is None:
            found = find_config(Path.cwd())
            if found is None:
                raise FileNotFoundError(
                    "No se encontró hfaf.yaml. Ejecuta 'hfaf init' primero."
                )
            path = found
        path = path.resolve()
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        raw_model = data.get("model") or {}
        if not isinstance(raw_model, dict):
            raise ValueError("Configuración inválida: 'model' debe ser un mapa")
        fields = set(ModelConfig.__dataclass_fields__)
        model_kwargs = {k: v for k, v in raw_model.items() if k in fields}
        defaults = ModelConfig()
        for key in ("n_ctx", "n_threads", "max_tokens", "timeout",
                    "cloud_max_tokens", "cloud_timeout"):
            if key in model_kwargs:
                model_kwargs[key] = _int_value(
                    raw_model, key, int(getattr(defaults, key))
                )
        if "temperature" in model_kwargs:
            model_kwargs["temperature"] = _float_value(
                raw_model, "temperature", defaults.temperature
            )
        model = ModelConfig(**model_kwargs)
        return cls(
            name=str(data.get("name") or path.parent.name),
            root=path.parent,
            model=model,
            targets=dict(data.get("targets") or {}),
            chunk_size=_int_value(data, "chunk_size", 400),
            chunk_overlap=_int_value(data, "chunk_overlap", 60),
            context_chars=_int_value(data, "context_chars", 24000),
            rag_top_k=_int_value(data, "rag_top_k", 6),
        )

    def to_yaml(self) -> str:
        data = {
            "name": self.name,
            "model": asdict(self.model),
            "targets": self.targets,
            "chunk_size": self.chunk_size,
            "chunk_overlap": self.chunk_overlap,
            "context_chars": self.context_chars,
            "rag_top_k": self.rag_top_k,
        }
        return yaml.safe_dump(data, sort_keys=False, allow_unicode=True)

    def save(self, path: Path | None = None) -> Path:
        target = path or self.root / CONFIG_NAME
        target.write_text(self.to_yaml(), encoding="utf-8")
        return target


def _int_value(data: dict[str, Any], key: str, default: int) -> int:
    value = data.get(key, default)
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"Configuración inválida: '{key}' debe ser un entero, recibido {value!r}"
        ) from exc


def _float_value(data: dict[str, Any], key: str, default: float) -> float:
    value = data.get(key, default)
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"Configuración inválida: '{key}' debe ser un número, recibido {value!r}"
        ) from exc


def find_config(start: Path) -> Path | None:
    """Busca hfaf.yaml hacia arriba desde `start`."""
    for directory in (start, *start.parents):
        candidate = directory / CONFIG_NAME
        if candidate.is_file():
            return candidate
    return None


def _portable(path: Path) -> str:
    """Convierte rutas del HOME a '~/...' para no atarlas a una máquina."""
    try:
        return "~/" + str(path.resolve().relative_to(Path.home().resolve()))
    except ValueError:
        return str(path)


def _detect_cli_binary() -> str:
    from shutil import which

    found = which("llama-cli")
    if found:
        return "llama-cli"
    candidate = Path.home() / "llama.cpp" / "build" / "bin" / "llama-cli"
    return _portable(candidate) if candidate.is_file() else "llama-cli"


def _detect_model() -> str:
    folder = Path.home() / ".models" / "gguf"
    if folder.is_dir():
        models = sorted(folder.glob("*.gguf"), key=lambda p: p.stat().st_size)
        if models:
            return _portable(models[0])
    return "models/modelo.gguf"


LOW_SPEC_MODEL = "models/Qwen2.5-Coder-1.5B-Instruct-Q4_K_M.gguf"


def default_config(
    root: Path, *, backend: str = "auto", low_spec: bool = False
) -> ProjectConfig:
    """Config inicial adaptada al equipo detectado (CPU, RAM, binarios)."""
    import os

    if backend not in ("auto", "llama_cli", "llama_cpp", "cloud"):
        raise ValueError(f"backend no válido: {backend}")

    root = root.resolve()
    threads = max(1, min(2, os.cpu_count() or 2))
    if backend == "auto":
        detected = Path(_detect_model()).expanduser()
        chosen = "cloud" if not low_spec and not detected.is_file() else "llama_cli"
    else:
        chosen = backend
    model = ModelConfig(
        backend=chosen,
        cli_binary=_detect_cli_binary(),
        model_path=(
            "" if chosen == "cloud"
            else (LOW_SPEC_MODEL if low_spec else _detect_model())
        ),
        embed_path="",
        n_ctx=512,
        n_threads=threads,
        temperature=0.1,
        max_tokens=64,
        timeout=420,
    )
    return ProjectConfig(
        name=root.name or "hfaf-project",
        root=root,
        model=model,
        targets={
            "firmware": {
                "compiler": "gcc",
                "sources": ["src", "include"],
                "includes": ["src", "include"],
            },
            "hdl": {"source_dir": "hdl", "simulator": "verilator"},
            "pcb": {"project": "pcb"},
            "ghdl": {"source_dir": "vhdl"},
        },
        context_chars=1600 if low_spec else 24000,
        rag_top_k=2 if low_spec else 6,
    )
