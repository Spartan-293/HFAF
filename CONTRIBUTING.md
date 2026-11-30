# Contributing to HFAF

Thanks for helping improve HFAF. This document explains how to set up a
development environment and what is expected in a pull request.

## Development setup

```bash
git clone https://github.com/Spartan-293/HFAF.git
cd HFAF
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
python -m pytest -q
```

The default backend is `llama_cli`, which calls a local llama.cpp binary. You
do not need a model to run the test suite: LLM calls are mocked. For real
generation, either build llama.cpp and configure `hfaf.yaml`, or use the
`cloud` backend with an OpenAI-compatible endpoint.

## Ground rules

- **The model never writes directly to a repository.** Keep the
  propose → approve → apply → verify flow intact. Never add an auto-apply path.
- Every new toolchain adapter must implement `probe()`, `collect_files()` and
  `check()` from `hfaf.targets.base.Target`.
- Treat datasheets, source files and compiler output as **untrusted input**.
  Keep them inside `<untrusted>` markers in the prompt.
- Never log or persist API keys. Use the existing redaction in
  `hfaf.safety.audit`.
- Add a test for every bug fix and every new behavior. CI runs pytest on
  Python 3.11, 3.12 and 3.13.

## Pull requests

1. Fork the repository and create a topic branch.
2. Keep changes focused; one concern per PR.
3. Run `python -m pytest -q` locally before pushing.
4. Fill in the PR template, including how you verified the change.
5. Update `CHANGELOG.md` under `[Unreleased]` when the change is user-visible.

## Reporting bugs

Use the bug report template. Include the output of `hfaf doctor`, the exact
command you ran, and the relevant part of `.hfaf/audit.jsonl` (redacted).

## License

By contributing you agree that your contribution is licensed under the MIT
License, as the rest of the project.
