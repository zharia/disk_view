# Contributing to Disk View

Disk View is a pre-1.0 Linux storage application. Contributions should improve correctness, safety, clarity or maintainability without casually broadening storage-mutation scope.

## Before changing code

1. Read the [1.0 Golden Path](RELEASE-1.0-PLAN.md), [quality-assurance protocol](QUALITY-ASSURANCE-PROTOCOL.md), and relevant increment plan.
2. Check whether the behaviour is already implemented and whether an outstanding acceptance gate is automated, host-only, or dependent on a project-owner decision.
3. Keep changes within the stated acceptance criteria. Record newly discovered work in the relevant increment or release plan rather than silently expanding scope.

## Development environment

Python 3.10–3.13 are the currently exercised CI versions. Linux is the target operating system; the automated workflow runs on a GitHub-hosted Ubuntu runner. This is a tested CI reference, not a claim that every Linux distribution has completed host acceptance.

Create an isolated environment and install the project:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
```

Run the regression suite and static checks:

```sh
python -m compileall -q disk_view tests
python -m unittest discover -s tests -v
ruff check --select E4,E7,E9,F disk_view tests
```

The CI workflow also builds wheel and source distributions, smoke-tests installation, exercises the virtual-environment and pipx paths, and audits declared runtime dependencies.

## Engineering requirements

- Keep ordinary discovery and inspection read-only. Tests must not require root, real disks or destructive host changes.
- Test missing utilities, malformed and partial input, unknown values, permission failures, cancellation, timeouts and stale observations where relevant.
- Never turn unavailable telemetry into a fabricated zero.
- Revalidate device/filesystem identity immediately before consequential operations and verify observed post-operation state.
- Keep monitoring and analytics history bounded and volatile. Do not introduce database, cache, log or telemetry-file persistence without an explicit product decision.
- Distinguish filesystem allocation, apparent file size, requested VFS bytes and physical-device traffic.
- Preserve keyboard navigation and narrow-terminal behaviour; add layout/lifecycle regressions for TUI changes.
- Update the README, CLI reference, manual, increment evidence and release plan when user-visible behaviour or acceptance status changes.
- Record exact commit and CI evidence. A green unit suite is not live-host acceptance.

## Pull requests and review

For external contributions, describe the problem, scope, implementation, tests, safety implications and remaining limitations. Include screenshots or terminal captures for visual changes, with sensitive host details redacted. Do not include real device identifiers, private mount paths or user data in fixtures or logs.

Changes affecting storage mutation, privilege boundaries, updater behaviour, telemetry semantics or release automation require focused review of adjacent failure modes, not merely the happy path.
