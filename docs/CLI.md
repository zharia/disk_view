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
3. Download both assets over HTTPS from GitHub.
4. Verify the wheel against its SHA-256 entry. A missing checksum or mismatch aborts installation.
5. Invoke `python -m pip install --upgrade --force-reinstall` using the same interpreter that launched Disk View.
6. Remove the temporary wheel after pip exits.

The updater does not use `sudo`, alter shell configuration, change the active Python environment, or install a release that fails checksum verification. It never silently updates the application.

The repository's release workflow builds a versioned wheel and source distribution, generates the checksum manifest, and publishes those assets as a GitHub Release. Publish a stable `vMAJOR.MINOR.PATCH` tag, or run **Actions → Publish Release** and provide the version without the `v` prefix. The workflow runs the full regression suite and static checks before publishing; it refuses an already-existing tag.

### Environment limitations

The updater installs into the Python environment represented by `sys.executable`. This is appropriate for a writable virtual environment and for the environment created by pipx. System-managed Python installations may reject direct pip writes under PEP 668; in that case use the environment manager, such as `pipx upgrade`, rather than running Disk View with elevated privileges.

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
