<div align="center">

# Disk View

### Understand your storage. Navigate it with precision.

**A visual, keyboard-driven Linux disk and partition explorer — right in your terminal.**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Textual](https://img.shields.io/badge/Terminal_UI-Textual-5B8DEF)](https://textual.textualize.io/)
[![Platform](https://img.shields.io/badge/Platform-Linux-FCC624?logo=linux&logoColor=black)](https://www.kernel.org/)

</div>

---

Disk View brings essential disk and partition information into a compact, interactive terminal interface. Instead of piecing together the output of several command-line utilities, you can inspect detected storage devices, navigate their partitions, understand mounted filesystem usage, and perform basic mount operations from one place.

It is designed for people who work close to their systems: Linux desktop users, developers, administrators, and anyone who would rather see the shape of their storage than guess at it. Its keyboard-first interface is equally at home on a local machine or an SSH session.

The ambition is straightforward: make storage easier to understand, easier to inspect, and harder to manage by accident.

<p align="center">
  <img src="app_screenshot.png" alt="Disk View terminal interface showing detected storage devices, partition usage bars and keyboard-driven navigation" width="900">
</p>

## Why Disk View?

Storage is foundational infrastructure, yet understanding its state often requires moving between tools, remembering device names, and mentally assembling a picture from disconnected outputs. That friction wastes time and makes it easier to overlook a full filesystem, an unexpected mount, or a device whose identity is unclear.

Disk View aims to make that picture immediate.

- **Less guesswork:** see disks and their partitions together, with visual usage indicators.
- **Faster diagnosis:** inspect filesystem details and mount points without repeatedly switching tools.
- **A more approachable terminal:** make useful storage information accessible through a navigable interface rather than requiring users to memorise command syntax.
- **A lighter operational footprint:** keep the experience terminal-native, suitable for remote administration and systems where a full graphical disk utility is unnecessary.

Better visibility is a modest but meaningful contribution to better computing: it helps people use existing storage more deliberately, diagnose problems sooner, and make informed decisions before taking action. Disk View is being developed with that practical purpose in mind.

## Features

### Available today

- **Structured storage inventory** — discover block-device topology with `lsblk`, retain layered nodes and unfamiliar device/filesystem types, and expose parent/backing relationships.
- **Filesystem and mount inventory** — reconcile canonical filesystem UUIDs, source/member devices and actual mount instances; preserve identity provenance and Btrfs subvolume metadata from `findmnt`.
- **Filesystem-first navigator** — inspect each filesystem once, browse its Btrfs subvolumes and mount instances separately from block topology, view filesystem-wide capacity, and navigate to backing block nodes.
- **Storage overview** — see top-level devices, storage-layer count, mount instances, largest top-level node capacity, and known health warnings.
- **Hierarchical topology explorer** — navigate disks, partitions, mapper layers and other block nodes while retaining parent/child context.
- **Filesystem capacity indicators** — see filesystem size, used capacity, available-to-user capacity and utilisation where the host exposes those measurements; contradictory or stale observations are invalidated and their unavailable status is made explicit rather than leaving old figures visible.
- **Keyboard-first navigation** — move through the topology using Vim-style keys or the arrow keys.
- **Search and sorting** — filter by device name, path, filesystem, UUID, model or mount point; sort by name, capacity, mount point, filesystem type or health status.
- **Detailed storage inspection** — inspect identity, parent/backing relationships, transport, filesystem type/version, labels, UUIDs, mount targets and capacity semantics.
- **Optional device health** — request SMART or NVMe telemetry on demand for a selected physical disk; health is distinct from filesystem utilisation.
- **Guarded mount and unmount** — revalidate the selected filesystem and exact confirmed target set, require a trustworthy `findmnt` snapshot, reject symlink/non-directory/non-empty/already-mounted targets, and verify the resulting mount table.
- **Safe removable-device power-off** — refresh and verify disk identity, require complete sysfs relationship discovery and `findmnt`, traverse child/holder/backing edges with cycle protection, reject mounted or unresolved layers, and verify disappearance from refreshed inventory.
- **Operational convenience** — copy device/filesystem identifiers, open a mounted filesystem in the desktop file manager, and inspect recent kernel warnings/errors without automatically elevating privileges.
- **Filesystem growth and activity monitoring (INC-010, implementation delivered; Linux host acceptance passed)** — from the usage tree press `g` on a file or directory to begin opt-in metadata sampling and retain bounded, volatile history in process memory only; no monitoring data is written to disk, and all history is discarded when the monitoring screen closes. Rank growing files by apparent and allocated size, inspect growth acceleration and guarded filesystem-capacity forecasts; press `s` to sample, `c` to cancel, `p` to pause/resume, `x` to clear volatile history, `[`/`]` to adjust sampling interval, `n`/`Shift+n` to adjust the scan limit, `-`/`=` to adjust growth alerts, `h`/`l` to adjust activity alerts, `m` to cycle the volatile memory ceiling, `y` to acknowledge alerts, and `a` to start/stop optional filesystem-filtered `bpftrace` VFS observation after a complete inventory. Tracepoints are preferred with kprobe fallback. Nested Btrfs subvolume roots and nested mountpoints are excluded; same-device bind mounts and single-/multi-device Btrfs were exercised on a Linux host. Five 10,000-file scans had a 52.9 ms median. Exact-commit CI run 1282 passed 279 tests on Python 3.10–3.13, including narrow/wide TUI and worker-shutdown tests. Five-run buffered-I/O overhead was 1.9% on the CI host. Independent review, manual target-node review, broader host/kernel performance characterisation and inode-generation handling remain open. Observer counters are requested VFS bytes, not physical device traffic. See [INC-010](increments/INC-010-filesystem-activity-and-growth-monitoring.md) for limitations and evidence.
- **Baobab-inspired filesystem usage map** — scan a selected mounted filesystem and inspect a nested proportional treemap. Rectangle area represents allocated bytes; directories contain their child rectangles, with a keyboard-navigable hierarchy alongside the map. Apparent and allocated sizes remain distinct, and the scan remains cancellable and bounded.
- **Dedicated disk visualisation screen** — inspect physical disks and their partitions separately from the topology explorer, with distinct used-space and free-filesystem-space graphs, independent read/write activity traces over a five-minute window, and conservative ASCII rendering on limited terminals.
- **Read-only storage analytics (INC-008 implementation delivered; acceptance in progress)** — a dedicated analytics view derives throughput, IOPS, average queue depth, average read/write latency, device busy time, read/write mix, filesystem growth rate, smoothed acceleration and conditional time-to-full from existing kernel counters and `statvfs` observations. Samples are bounded and volatile; analytics does not create telemetry files, benchmark devices, crawl directories or invoke SMART/NVMe queries.

### On the roadmap

The correctness, structured-inventory, storage-console, on-demand filesystem-usage and INC-008 analytics implementations are delivered. Analytics has a structured, responsive terminal dashboard for throughput, device response, filesystem allocation and qualified capacity outlook. Sustained resource profiling and genuine live-host/terminal acceptance remain open. Other planned work includes:

- Filesystem-specific maintenance integrations, subject to a separate safety and approval gate. On-demand directory-usage analysis is implemented in INC-004, not planned work.

The project is working toward a production-quality **1.0** release. The [1.0 golden path](docs/RELEASE-1.0-PLAN.md) is the authoritative release plan and defines the required product, safety, live-host, installation, packaging, documentation and release gates. Do not interpret the current pre-1.0 release or passing CI as production acceptance. See the [development roadmap](increments/ROADMAP.md) and [increment plans](increments/README.md) for the delivery sequence, milestones, sprint scopes, and acceptance criteria. INC-001 through INC-005 are complete; INC-006 restores the original disk visualisation as a dedicated screen, separate from the topology tree. Press `v` to open it and `Esc` to return. The current interface changes are covered by regression tests; see the exact-commit workflow run for the verified test count and matrix. See the [engineering audit](increments/AUDIT-INC-001-005.md) for the closure record and remaining environment limitations. Planned capabilities should not be mistaken for features already implemented.

## Installation

### Requirements

- Linux
- Python 3.10 or later
- `lsblk` from util-linux (required); `findmnt` is required for mount-state verification and guarded mount/unmount/eject; `blkid` is an optional identity enrichment
- The Python dependencies declared in `pyproject.toml`

**Current compatibility evidence:** automated CI exercises Ubuntu with Python 3.10–3.13. Disk View targets Linux, but Arch/CachyOS, Fedora and other distributions have not yet completed live-host acceptance; do not infer distro support from the Ubuntu CI matrix alone.

The application currently uses:

- Linux `lsblk`, `findmnt`, and `blkid` from util-linux for read-only storage discovery.
- Optional `smartctl` and `nvme` command-line utilities for on-demand health data; neither is required for normal inventory.
- [Textual](https://textual.textualize.io/) for the terminal user interface.
- [Pydantic](https://docs.pydantic.dev/) for data models.

Basic inspection is intended to run as an ordinary user. Mounting and unmounting generally require appropriate system privileges; removable-device power-off uses `udisksctl` and the host's polkit policy. Disk View asks for confirmation before consequential operations, requires fresh inventory before mutation, and verifies the observed state afterwards. Health telemetry is explicitly requested from the interface and is not part of mandatory discovery. Base inventory does not invoke `smartctl` or request elevated privileges.

### Recommended standalone installation (pipx)

For a standalone installation, use the checksum-verifying release installer. First install pipx with your Linux distribution's package manager, then clone the repository and run:

```bash
git clone https://github.com/zharia/disk_view.git
cd disk_view
python3 scripts/install_release.py
pipx ensurepath
```

The installer fetches the latest stable GitHub release, verifies the wheel against the published SHA-256 manifest, and installs it into an isolated pipx environment. It does not write to system Python or bypass PEP 668. Rerun `python3 scripts/install_release.py` from the repository checkout to install/upgrade to the latest stable release. Remove the application with:

```bash
pipx uninstall disk_view
```

Ensure `~/.local/bin` is on your `PATH` and precedes any older system-wide `disk-view` executable. The installer requires an internet connection and an installed `pipx` command.

### Install from source

Clone this repository and install it into a virtual environment:

```bash
git clone https://github.com/zharia/disk_view.git
cd disk_view

python -m venv .venv
source .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install .
```

Start Disk View:

```bash
disk-view
```

For development, install the project in editable mode:

```bash
python -m pip install -e .
```

For common installation, PEP 668, missing-utility and telemetry issues, see the [troubleshooting guide](docs/TROUBLESHOOTING.md).

## Usage

Launch the application with:

```bash
disk-view
```

### Keyboard controls

| Key | Action |
|:---:|---|
| `j` / `↓` | Move to the next topology node |
| `k` / `↑` | Move to the previous topology node |
| `h` / `←` | Collapse the selected node or move to its parent |
| `l` / `→` | Expand the selected node or move to a child |
| `Enter` | Select the highlighted node |
| `Space` | Expand or collapse the highlighted node |
| `/` | Focus the search field |
| `s` | Focus the sort selector |
| `H` | Request optional SMART / NVMe health for a physical disk |
| `m` | Mount the selected filesystem-bearing node |
| `M` | Unmount the selected filesystem-bearing node |
| `r` | Refresh the storage inventory |
| `p` | Expand or collapse all top-level branches |
| `i` | Focus the selected-node details panel |
| `b` | Return to the previous visible storage selection |
| `u` | Open filesystem usage analysis for the selected mounted node (prompts for a root when ambiguous) |
| `g` (usage screen) | Monitor growth and optional live file activity for the selected file/directory |
| `f` | Open the filesystem/subvolume navigator |
| `v` | Open the dedicated disk visualisation screen |
| `A` | Open aggregate system storage analytics |
| `a` | Open detailed analytics for the selected node |
| `Esc` (visualisation screen) | Return to the topology screen |
| `Esc` (analytics screen) | Return to the topology screen |
| `c` | Copy selected device and filesystem identifiers |
| `o` | Open the selected mount point in the desktop file manager |
| `d` | View recent kernel warnings and errors |
| `e` | Request guarded power-off of a removable/USB disk |
| `Ctrl+P` | Open the searchable command palette (uses existing action handlers) |
| `?` | Open keyboard help |\n| `q` | Quit / return from secondary screens |

The topology explorer is the primary screen. Press `Ctrl+P` to search the command palette or `?` for keyboard help. Palette actions dispatch through the same handlers as the keyboard shortcuts, so guarded mount, unmount and eject confirmations remain in force. Press `v` to open a separate, full-screen disk visualisation; press `A` to open aggregate system storage analytics, or `a` on a selected node for detailed per-device analytics. The aggregate view sums counters from Linux `disk`-class nodes only (partitions and mapped layers are excluded from the disk subtotal) and deduplicates mounted filesystem capacity by filesystem UUID or source path. It displays per-device rate bars on one common absolute scale; IOPS is completed operations per second, busy time is the percentage of the interval with I/O in progress, queue depth is average outstanding requests, and latency is milliseconds per completed operation. Traffic share is calculated only when both read and write counters are available. It does not invent a universal device score. Performance interpretation remains local to each device. The detailed view compares its selected-window median against the same drive's preceding retained-history median and observed 95th percentile; these are historical references, not hardware limits. Both views offer 5-minute, 15-minute and 1-hour in-memory windows; their history is discarded when Disk View exits. The two views are never squeezed into the same workspace. The visualisation has its own filter and sort controls and shows each physical disk with its partition/filesystem cards. Each filesystem card includes a used-capacity graph and a distinct free-space graph based on available-to-user capacity; any reserved or unavailable remainder is distinguished rather than mislabelled as free. Missing or contradictory measurements are reported as unavailable instead of being fabricated. Press `Esc` or `q` on the visualisation screen to return to the topology tree. The topology screen retains its existing `j`, `k`, `h`, `l`, `Enter`, `Space` and `p` navigation semantics. Press `f` to open the filesystem-first navigator, which groups canonical filesystem identities, Btrfs subvolumes and mount instances separately from block topology. In that navigator, `u` scans the selected mounted root, `b` returns to a backing block node (expand and select a member on multi-device filesystems), and `r` returns to the topology screen and refreshes the inventory. Repeated mount instances remain distinct; path-based scans are refused when stacked mounts share the same target because the lower mount cannot be addressed unambiguously by that path. Press `u` on a mounted filesystem node to launch a read-only directory scan; when multiple roots exist, choose the intended mount/subvolume in the filesystem navigator. In the usage tree, press `g` to open filesystem growth/activity monitoring for the selected file or directory. The usage view presents a nested treemap whose rectangle areas represent allocated bytes, with a directory hierarchy for keyboard selection and drill-down. It reports apparent and allocated sizes separately, skips unrelated nested mounts and symlinks, and includes nested Btrfs subvolumes only when canonical filesystem UUID and distinct subvolume IDs confirm their relationship, and supports `j`/`k` to select, `Enter` to expand/collapse, `Home` to return to the root, `c` to cancel, `r` to rescan, and `Esc` to return.

## Safety and operational notes

Disk View is a storage inspection tool with basic mount-management functionality. Mounting and unmounting change system state and may require elevated privileges.

- Review the selected device and partition before invoking a mount operation.
- Do not run the entire application as root merely to inspect storage.
- Avoid experimenting with mount or unmount operations on filesystems that are in active use.
- Disk View is not currently a partition editor, formatter, filesystem repair utility, backup tool, or substitute for specialist storage administration software.
- Always maintain independent backups of data that matters.

Inventory collection is read-only and does not require elevated privileges. Mount, unmount and removable-device power-off remain explicit state-changing operations; review each confirmation carefully and use established system tools for critical storage-management tasks.

## Development

Disk View is developed incrementally, with correctness and trustworthy inventory as completed foundations.

| Increment | Focus |
|---|---|
| **INC-001** | Correctness and reliability of existing behaviour |
| **INC-002** | Storage topology and device/filesystem intelligence |
| **INC-003** | TUI interaction and storage overview |
| **INC-004** | Filesystem usage analysis |
| **INC-005** | Advanced and safe storage operations |
| **INC-009** | Filesystem identity and subvolume awareness |

Each increment is divided into sprints with deliverables and testable acceptance criteria.

- [Development plan and status](increments/README.md)
- [Full roadmap and milestones](increments/ROADMAP.md)
- [INC-007 — Terminal-native product polish](increments/INC-007-terminal-product-polish.md) — five milestones and eighteen planned sprints covering the complete terminal UX refinement programme.
- [Engineering audit of INC-001 through INC-005](increments/AUDIT-INC-001-005.md)
- [Completed: INC-001 — Correctness and reliability](increments/INC-001-correctness.md)  
[Completed: INC-002 — Storage topology and intelligence](increments/INC-002-storage-model.md)  
[Completed: INC-003 — TUI interaction and storage overview](increments/INC-003-interaction.md)  
[Completed: INC-004 — Filesystem usage analysis](increments/INC-004-usage-analysis.md)  
[Completed: INC-005 — Advanced and safe operations](increments/INC-005-advanced-operations.md)
[Active: INC-009 — Filesystem Identity and Subvolume Awareness](increments/INC-009-filesystem-identity-subvolume-awareness.md) — canonical filesystem identity, multi-device Btrfs reconciliation, explicit mount/subvolume relationships, subvolume-aware usage navigation, and filesystem-record-based capacity reporting and conservative handling of contradictory mount identities (latest safeguards awaiting exact-commit CI).

### Running the tests

Storage telemetry uses separate polling paths to keep the interface responsive: mounted filesystem capacity is refreshed with lightweight `statvfs` calls every 15 seconds; Linux block counters are sampled from sysfs every second; full block topology, partition and mount discovery runs every 30 seconds. INC-008 analytics reuses the existing block-counter sampling path, retains at most 900 in-memory samples per identity across at most 64 identities (5-second analytics cadence), and records filesystem capacity at the slower 15-second cadence. Its history is discarded at exit; no persistent telemetry store is created. Optional SMART/NVMe health telemetry is polled independently every 60 seconds. Press `r` on either the topology or visualisation screen to trigger an immediate full inventory refresh. First I/O samples, counter resets and disappearing devices are shown as unknown rather than fabricated as zero activity. Failed full inventory refreshes retain the last good snapshot and mark it stale.

The regression suite uses Python's standard library and mocks system-command boundaries; it does not mount, unmount, or power off real devices. CI additionally runs Ruff and builds/import-tests both wheel and source distributions:

```bash
python -m unittest discover -s tests -v
```

### Development principles

- Correctness before feature expansion.
- Read-only inspection by default.
- Clear distinction between observed system state and requested actions.
- Graceful handling of missing tools, permissions, and changing devices.
- Tests that do not require real disks, root privileges, or destructive host operations.
- A lightweight, keyboard-first terminal experience.

## Licence

No LICENSE file or licence metadata is currently declared for this repository. Public availability on GitHub does not itself grant permission to redistribute or modify the software. The licence decision is an explicit blocker for the 1.0 release.

## Contributing

Ideas, bug reports, and improvements are welcome.

Before undertaking substantial work:

1. Read the [roadmap](increments/ROADMAP.md) to understand the intended direction.
2. Check the relevant increment for scope and acceptance criteria.
3. Keep changes focused and include tests for corrected behaviour.
4. Update documentation when user-visible behaviour or requirements change.

When reporting a bug, include where possible:

- Linux distribution and kernel version.
- Python version.
- Disk View version.
- The command used to launch the application.
- Relevant terminal output or a screenshot.
- A description of what you expected and what happened instead.

Please do not include sensitive device identifiers, serial numbers, or filesystem details in public reports unless you are comfortable sharing them.

## Project lineage

Disk View is maintained in this repository as a fork of [Pratham-Chauhan/disk_view](https://github.com/Pratham-Chauhan/disk_view). The upstream project established the original Textual-based disk and partition interface; this repository continues that work with a documented programme of reliability, storage-model, and usability improvements.

---

<div align="center">

**Know what is attached. Know where the space goes. Make informed decisions.**

</div>


## Command-line help, updates and manual

Disk View provides command-line help, version reporting and explicit release updates:

```bash
disk-view --help
disk-view --version
disk-view --check-update
disk-view --update
```

`--check-update` compares the installed version with the latest stable GitHub release. `--update` downloads the matching wheel and `SHA256SUMS` release asset, verifies the wheel checksum, then invokes pip through the same Python interpreter that runs Disk View. It does not use `sudo`, change environments, or update automatically. It now refuses to invoke pip when running from an externally managed system Python (PEP 668). For legacy system-Python installations from releases predating the PEP 668 guard (including 0.4.1), use the checksum-verifying pipx bootstrap above to move into an isolated environment. The current published 0.4.8 release includes the PEP 668 refusal guard. Release checks require an internet connection and a published stable GitHub release. The first release can be published from GitHub Actions using the **Publish Release** workflow.

You can also launch it as a Python module with `python -m disk_view`. After installation, the section 1 manual page is available as `man disk-view` where the installer places packaged manual pages. See the [command-line reference](docs/CLI.md) for invocation details and the manual-page installation note.
## Project support and contribution

- [Troubleshooting](docs/TROUBLESHOOTING.md) covers installation, PEP 668, missing utilities, telemetry and stale information.
- [Security policy](SECURITY.md) explains private vulnerability reporting and the scope of automated dependency auditing.
- [Contributor guide](docs/CONTRIBUTING.md) describes the development environment, test commands and storage-safety requirements.
- [1.0 Golden Path](docs/RELEASE-1.0-PLAN.md) is the authoritative statement of release gates and current acceptance status.

## Licence status

No licence is currently declared. This repository is a fork of [Pratham-Chauhan/disk_view](https://github.com/Pratham-Chauhan/disk_view); neither repository currently contains a LICENSE file or licence metadata. Do not assume that redistribution or reuse rights have been granted. A licence will be added only after copyright ownership and any required upstream/contributor permissions are confirmed. See the [1.0 release plan](docs/RELEASE-1.0-PLAN.md).
