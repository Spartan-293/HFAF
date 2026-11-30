## What does this PR do?

<!-- One or two sentences. -->

## Why is it needed?

<!-- Link an issue if there is one: Closes #123 -->

## How was it verified?

- [ ] `python -m pytest -q` passes locally
- [ ] `hfaf doctor` checked (if the change affects hardware/toolchains)
- [ ] Relevant `hfaf check <target>` executed (if a target changed)
- [ ] `CHANGELOG.md` updated (if user-visible)

<!-- Paste the exact commands and a short excerpt of the output. -->

## Safety checklist

- [ ] No code path applies model output without explicit approval
- [ ] No secrets are logged or persisted
- [ ] Untrusted content remains inside `<untrusted>` markers
- [ ] Generated patches cannot touch `.hfaf/`, `.git/`, `.github/` or `hfaf.yaml`
