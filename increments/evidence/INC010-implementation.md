# INC-010 implementation evidence

**Implementation status:** Active; volatile-only correction implemented and exact-commit CI passed; live-host acceptance remains outstanding.  
**Date:** 2026-12-31

## Files delivered

- `disk_view/file_monitor.py` — bounded filesystem metadata sampler, device/inode identity (including kernel `dev_t` normalization for observer attribution), volatile in-memory history, growth calculations, capacity trend forecast and optional bpftrace VFS observer.
- `disk_view/monitoring_tui.py` — opt-in monitor screen, periodic/manual sampling, cancellation, pause/resume, session-only clear-history, adjustable sampling interval and scan limit, volatile memory ceiling, growth/activity alert thresholds and alert acknowledgement, separately ranked live reader/writer activity controls, growth and capacity presentation.
- `disk_view/usage_tui.py` — `g` action to monitor the selected file/directory.
- `tests/test_file_monitor.py` — scanner safety, single-file sampling, entry limit, growth and allocated-growth rates, zero-baseline percentage, capacity forecast and event parser tests.

## Implemented semantics

- Complete, non-truncated inventories are retained only in process memory; no monitoring data is written to disk.
- Apparent size and allocated blocks are reported separately.
- Device+inode is the current best-effort file identity; continuity across inode reuse is not guaranteed. Btrfs cross-subvolume inode collisions remain an event-attribution ambiguity pending live host validation.
- Symlinks are not followed. Nested mountpoints are identified from `/proc/self/mountinfo` (including same-device Btrfs subvolume mounts) and different-device descendants are excluded.
- In-memory history is created only after the user opens monitoring. No database, cache, log or monitoring file is created. History is capped at 288 samples per file identity and 100,000 total file samples across at most 16 roots; capacity history is capped at 288 samples per root and discarded when the screen closes.
- Capacity forecasting uses the filesystem's reported user-available-byte trend from `statvfs.f_bavail`, requires at least three samples over at least 15 minutes, suppresses capacity changes and non-growing trends, and labels confidence.
- Optional bpftrace observation compile-checks its probes before attachment and attributes requested VFS read/write sizes to normalised device/inode and process ID/comm. It does not measure physical media traffic or guarantee completed bytes.

## Verification

Exact-commit GitHub Actions run [1167](https://github.com/zharia/disk_view/actions/runs/53042684567) passed on commit `09de9fd475cf56b7700601c2951d6968e4af15db`: all 261 regression tests on Python 3.10, 3.11, 3.12 and 3.13; compilation; Ruff static checks; wheel/source distribution build and smoke test; virtual-environment and pipx installation checks; and dependency audit. No application code changed after the tested commit; subsequent changes are documentation-only.

## Outstanding acceptance

1. Live bpftrace compilation and operation on a supported host; verify privilege and kernel requirements.
2. Controlled buffered, direct-I/O and mmap comparisons, with event-loss and overhead measurements.
3. Rename/replacement/inode-reuse identity validation; generation identifiers remain a known gap.
4. Real Btrfs subvolume and nested mount boundary validation.
5. TUI visual review at narrow and wide terminal sizes and worker shutdown testing.
6. Narrow/wide terminal review, live worker shutdown validation, real-host tracing and performance acceptance, and independent review. Persistent export is excluded by design.

No live-host or independent-review acceptance is claimed.
