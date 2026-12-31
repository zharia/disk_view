# INC-010 implementation evidence

**Implementation status:** Active; persistence violation corrected, volatile implementation and exact-commit CI pending.  
**Date:** 2026-12-31

## Files delivered

- `disk_view/file_monitor.py` — bounded filesystem metadata sampler, device/inode identity, volatile in-memory history, growth calculations, capacity trend forecast and optional bpftrace VFS observer.
- `disk_view/monitoring_tui.py` — opt-in monitor screen, periodic/manual sampling, cancellation, pause/resume, separately ranked live reader/writer activity controls, growth and capacity presentation.
- `disk_view/usage_tui.py` — `g` action to monitor the selected file/directory.
- `tests/test_file_monitor.py` — scanner safety, single-file sampling, entry limit, growth and allocated-growth rates, zero-baseline percentage, capacity forecast and event parser tests.

## Implemented semantics

- Complete, non-truncated inventories are retained only in process memory; no monitoring data is written to disk.
- Apparent size and allocated blocks are reported separately.
- Device+inode is the current best-effort file identity; continuity across inode reuse is not guaranteed.
- Symlinks are not followed. Nested mountpoints and different-device descendants are excluded.
- In-memory history is created only after the user opens monitoring. No database, cache, log or monitoring file is created. History is capped at 288 samples per file identity and 100,000 total file samples across at most 16 roots; capacity history is capped at 288 samples per root and discarded when the screen closes.
- Capacity forecasting uses the filesystem's reported user-available-byte trend from `statvfs.f_bavail`, requires at least three samples over at least 15 minutes, suppresses capacity changes and non-growing trends, and labels confidence.
- Optional bpftrace observation attributes requested VFS read/write sizes to device/inode and process ID/comm. It does not measure physical media traffic or guarantee completed bytes.

## Verification

Exact-commit GitHub Actions run [1150](https://github.com/zharia/disk_view/actions/runs/53039389444) passed on commit `e9d687310ff3411c7eaa84f65ef67a29449c79e8`: all 259 regression tests on Python 3.10, 3.11, 3.12 and 3.13; compilation; Ruff static checks; wheel/source distribution build and smoke test; and dependency audit. The latest implementation is on the default branch after the run's tested commit only for documentation updates; no application code changed after that commit.

## Outstanding acceptance

1. Live bpftrace compilation and operation on a supported host; verify privilege and kernel requirements.
2. Controlled buffered, direct-I/O and mmap comparisons, with event-loss and overhead measurements.
3. Rename/replacement/inode-reuse identity validation; generation identifiers remain a known gap.
4. Real Btrfs subvolume and nested mount boundary validation.
5. TUI visual review at narrow and wide terminal sizes and worker shutdown testing.
6. User-facing configuration, alert thresholds, in-session clear-history controls and independent review; persistent export is excluded by design.

No live-host or independent-review acceptance is claimed.
