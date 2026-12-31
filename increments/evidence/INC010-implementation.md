# INC-010 implementation evidence

**Implementation status:** Implementation and Linux host acceptance delivered; exact-commit CI run 1278 passed 279 tests; independent review, manual node review and repeat performance characterization remain open.  
**Date:** 2027-01-01

## Files delivered

- `disk_view/file_monitor.py` — bounded filesystem metadata sampler, device/inode identity (including kernel `dev_t` normalization for observer attribution), volatile in-memory history, growth calculations, capacity trend forecast and optional bpftrace VFS observer.
- `disk_view/monitoring_tui.py` — opt-in monitor screen, periodic/manual sampling, cancellation, pause/resume, session-only clear-history, adjustable sampling interval and scan limit, volatile memory ceiling, growth/activity alert thresholds and alert acknowledgement, separately ranked live reader/writer activity controls, growth and capacity presentation.
- `disk_view/usage_tui.py` — `g` action to monitor the selected file/directory.
- tests/test_file_monitor.py — scanner safety, growth analytics, identity continuity/replacement, observer fallback/filtering and event parser tests.
- tests/test_monitoring_tui.py — wide/narrow layout smoke tests and scan/observer shutdown lifecycle tests.
- scripts/inc010_host_acceptance.py — optional live Linux bpftrace, single-/multi-device Btrfs and 10,000-file scan acceptance probes.

## Implemented semantics

- Complete, non-truncated inventories are retained only in process memory; no monitoring data is written to disk.
- Apparent size and allocated blocks are reported separately.
- Device+inode is the current best-effort file identity. Rename continuity and replacement identity are tested; inode reuse remains unresolvable without a generation identifier. Nested Btrfs subvolumes and nested mountpoints are excluded, so cross-subvolume identity collisions are not merged into the selected-root inventory.
- Symlinks are not followed. Nested mountpoints are identified from `/proc/self/mountinfo` (including same-device Btrfs subvolume mounts) and different-device descendants are excluded. The selected root's filesystem type is resolved from mountinfo; for Btrfs, nested subvolume-root directories (inode 256) are pruned and counted so subvolume-local inode namespaces are not merged.
- In-memory history is created only after the user opens monitoring. No database, cache, log or monitoring file is created. History is capped at 288 samples per file identity and 100,000 total file samples across at most 16 roots; capacity history is capped at 288 samples per root and discarded when the screen closes.
- Capacity forecasting uses the filesystem's reported user-available-byte trend from `statvfs.f_bavail`, requires at least three samples over at least 15 minutes, suppresses capacity changes and non-growing trends, and labels confidence.
- Optional bpftrace observation performs a --dry-run preflight, prefers VFS tracepoints and falls back to VFS kprobes, and filters events to the selected filesystem before emission. The TUI retains activity only for identities in the latest complete inventory. stdout and diagnostics share one pipe; bounded diagnostics expose warnings and lost-event counts, and observer termination clears the active state. The observer reports requested VFS bytes, not completed bytes or physical media traffic.

## Verification

Exact-commit GitHub Actions run [1278](https://github.com/zharia/disk_view/actions/runs/53052065369) passed on commit `14ffb2153e01c5f2eb8eb06dd35460d003a6562d`: all 279 regression tests on Python 3.10, 3.11, 3.12 and 3.13; compilation; Ruff static checks; wheel/source distribution build and smoke test; virtual-environment and pipx installation checks; and dependency audit. This includes observer filtering/fallback, identity continuity, responsive TUI layout and observer/scan shutdown tests.

## Outstanding acceptance

1. Live bpftrace attachment and file/process attribution on a supported host; verify kernel tracepoint/BTF and privilege requirements.
2. Controlled buffered, direct-I/O and mmap comparisons, with event-loss and CPU/memory overhead measurements.
3. Host validation of rename/replacement/inode reuse and Btrfs cross-subvolume attribution; device+inode generation remains a known identity limitation.
4. Real Btrfs subvolume and nested-mount boundary validation on supported filesystems; automated fixtures now cover mountinfo type resolution and inode-256 subvolume pruning.
5. Narrow/wide terminal visual review and live worker shutdown validation.
6. Independent source review and host performance evidence. Persistent export is excluded by design.

No live-host or independent-review acceptance is claimed.


## Linux host acceptance (run 1278)

The workflow ran scripts/inc010_host_acceptance.py as root on a GitHub-hosted Linux runner.

- VFS observer: kprobe backend selected because the runner did not expose the preferred VFS tracepoints. One 1 MiB read event and two write events (1,052,672 requested bytes) were attributed to the test inode; no lost events were reported. Buffered, direct-I/O and mmap workloads completed. Buffered baseline/traced wall time was 9.1/10.0 ms (1.09 ratio, single-run diagnostic). Observer RSS was 195,328–195,424 KiB; CPU ticks did not increase during the measured interval.
- Single-device Btrfs: nested subvolume exclusion and same-device nested bind-mount exclusion passed.
- Multi-device Btrfs: two devices were detected; nested subvolume exclusion passed.
- Large-tree scan: 10,000 files inventoried in 0.054 s; process RSS increased from 18,076 to 23,444 KiB; CPU ticks increased by six.
- TUI: Textual Pilot tests cover 100x30 and 42x14 layouts, exit during an active scan, and stopping an active observer.

These are actual Linux-host integration results, but the single-run timing is not a cross-host benchmark and does not substitute for testing the user's target node.

## Remaining acceptance

1. Independent source review (mandatory completion gate).
2. Manual visual review on the target terminal and host acceptance on the user's node/additional kernel profiles.
3. Repeated performance characterization across representative filesystems; observer RSS and single-run timing remain disclosed.
4. Inode reuse generation remains a best-effort identity limitation.
5. Btrfs qgroup/shared-extent physical accounting is explicitly out of scope; no physical-consumption claim is made.
