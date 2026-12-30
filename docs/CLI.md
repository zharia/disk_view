# Command-line reference

Disk View is an interactive terminal application with explicit release-update commands.

## Commands

| Invocation | Behaviour |
|---|---|
| `disk-view` | Launch the interactive storage explorer |
| `disk-view --help` | Show command-line help and exit |
| `disk-view --version` | Print the installed version and exit |
| `disk-view --check-update` | Check the latest stable GitHub release without installing it |
| `disk-view --update` | Download, verify and install the latest stable release |
| `python -m disk_view` | Launch the same interactive application |
| `python -m disk_view --check-update` | Check for a release update |
| `python -m disk_view --update` | Install a release update |

The two update options are mutually exclusive. Neither is automatic.

## Update behaviour

`--check-update` queries the GitHub Releases API for `zharia/disk_view` and compares the release tag with the installed package version.

`--update` performs these steps:

1. Retrieve the latest published stable release.
2. Locate the wheel whose filename matches the release version and the `SHA256SUMS` manifest.
3. Refuse the update before downloading release assets if the running interpreter is an externally managed base Python with an `EXTERNALLY-MANAGED` marker (PEP 668).
4. Download both assets over HTTPS from GitHub.
5. Verify the wheel against its SHA-256 entry. A missing checksum or mismatch aborts installation.
6. Write the verified bytes to a temporary directory using the wheel's exact published filename (pip validates the wheel filename, not merely its `.whl` suffix).
7. Invoke `python -m pip install --upgrade --force-reinstall` using the same interpreter that launched Disk View.
8. Remove the temporary directory and wheel after pip exits.

The updater does not use `sudo`, alter shell configuration, change the active Python environment, or install a release that fails checksum verification. It never silently updates the application. Virtual environments, including pipx environments, remain eligible for in-environment updates. A PEP 668-managed system interpreter is rejected with instructions to use pipx or the relevant operating-system package manager.

## Publishing a release

The repository's **Publish Release** workflow runs the release-gating tests, builds a wheel and source distribution, generates `SHA256SUMS`, and publishes those assets as a GitHub Release.

For the first release or a later manually selected version, run **Actions → Publish Release → Run workflow** and provide a stable `MAJOR.MINOR.PATCH` version without the `v` prefix. The workflow validates the version, commits the matching `pyproject.toml` version change to `master` when needed, and creates the release tag against that updated source. This keeps the tagged source distribution and the wheel metadata on the same version. It refuses an existing release tag.

For a release prepared manually, update and commit `pyproject.toml` first, then push a matching `vMAJOR.MINOR.PATCH` tag. A pushed tag whose version differs from `pyproject.toml` is rejected before publication.

## Recommended pipx installation and recovery

Install pipx with the operating-system package manager. Then clone the repository and run the release installer:

```sh
git clone https://github.com/zharia/disk_view.git
cd disk_view
python3 scripts/install_release.py
pipx ensurepath
```

The installer retrieves the latest stable GitHub release, checks the exact wheel against SHA256SUMS, and invokes `pipx install --force` with the verified local wheel. It never invokes pip against the system interpreter. Run the same installer again to install/upgrade to the latest stable release; remove Disk View with `pipx uninstall disk_view`. Ensure `~/.local/bin` is on PATH and precedes an older system-wide `disk-view` executable.

This is also the recovery route for users whose published 0.4.1 installation is running from a PEP 668-managed system interpreter: 0.4.1 predates the PEP 668 guard and cannot update itself there. The bootstrap script is maintained on the repository's default branch and can install the published release into pipx without relying on the broken in-application update path.

## Supported installation policy for 1.0

The 1.0 release must explicitly support and test each documented installation method. In particular, PEP 668 externally managed system Python environments must not be modified by system-wide pip. Do not use `sudo pip` or `--break-system-packages` to install or update Disk View.

For a standalone application installation, the intended recommended route is pipx, which creates and manages an isolated environment. Once Disk View is published to PyPI, the expected lifecycle is:

```sh
pipx install disk-view
pipx upgrade disk-view
pipx uninstall disk-view
```

Until a PyPI package is actually published, these commands are illustrative of the intended lifecycle, not a claim that the package is currently available there. The release plan requires a tested pipx installation from the actual published GitHub Release assets before that route is declared supported. A virtual environment remains the source/developer route.

The published 0.4.1 updater invokes pip using the interpreter running Disk View and predates the PEP 668 preflight guard. It cannot update itself when launched from a PEP 668-managed system interpreter; install a supported isolated version with pipx or use the package manager instead. The unreleased development version now rejects this case before attempting installation. Never recommend `--break-system-packages` as a workaround.

## Environment limitations

The updater installs into the Python environment represented by `sys.executable`. This is appropriate for a writable virtual environment and for the environment created by pipx. The development version detects the PEP 668 marker in a base interpreter and exits before download or pip execution; use pipx or the operating-system package manager rather than running Disk View with elevated privileges. This guard is not present in the already-published 0.4.1 updater.

An internet connection and at least one published stable GitHub release are required. If no release exists yet, the check/update command reports the GitHub response and leaves the installed application untouched.

## Manual page

After installing the package, consult the manual with:

```sh
man disk-view
```

The section 1 manual page documents invocation, options, interactive keyboard shortcuts, runtime requirements and safety boundaries. The page is included in the Python distribution under `share/man/man1/disk-view.1`; whether it is installed into the system manual directory depends on the installer or operating-system package used.

## Runtime requirements

- Linux and Python 3.10 or later.
- `lsblk` from util-linux for block-device discovery.
- `findmnt` for mount-state verification and guarded mount/unmount/power-off.
- `blkid` for optional filesystem identity enrichment.
- Optional `smartctl` and `nvme` utilities for on-demand device health data.

See the [README](../README.md) for installation, operational safety and the interactive key reference.
