# INC-010 implementation evidence

**Implementation status:** Active; initial implementation landed, acceptance not complete.  
**Date:** 2026-12-31

## Files delivered

- `disk_view/file_monitor.py` — bounded filesystem metadata sampler, device/inode identity, SQLite history, growth calculations, capacity trend forecast and optional bpftrace VFS observer.
- `disk_view/monitoring_tui.py` — opt-in monitor screen, periodic/manual sampling, pause/resume, live activity controls, growth and capacity presentation.
- `disk_view/usage_tui.py` — `g` action to monitor the selected file/directory.
- `tests/test_file_monitor.py` — scanner safety, single-file sampling, entry limit, growth and allocated-growth rates, zero-baseline percentage, capacity forecast and event parser tests.

## Implemented semantics

- Growth history is written only after complete, non-truncated inventories.
- Apparent size and allocated blocks are reported separately.
- Device+inode is the current best-effort file identity; continuity across inode reuse is not guaranteed.
- Symlinks are not followed. Nested mountpoints and different-device descendants are excluded.
- SQLite history is created only after the user opens monitoring. The database file is owner read/write only, with 30-day default age retention, 288 samples per file and a one-million-row global file-sample ceiling.
- Capacity forecasting uses the filesystem's reported user-available-byte trend from `statvfs.f_bavail`, requires at least three samples over at least 15 minutes, suppresses capacity changes and non-growing trends, and labels confidence.
- Optional bpftrace observation attributes requested VFS read/write sizes to device/inode and process ID/comm. It does not measure physical media traffic or guarantee completed bytes.

## Verification

Automated verification is pending exact-commit CI. Tests are committed, but no test result is claimed until the workflow reports success.

## Outstanding acceptance

1. Exact-commit CI on Python 3.10–3.13 and static checks.
2. Live bpftrace compilation and operation on a supported host; verify privilege and kernel requirements.
3. Controlled buffered, direct-I/O and mmap comparisons, with event-loss and overhead measurements.
4. Rename/replacement/inode-reuse identity validation; generation identifiers remain a known gap.
5. Real Btrfs subvolume and nested mount boundary validation.
6. TUI visual review at narrow and wide terminal sizes and worker shutdown testing.
7. User-facing configuration, alert thresholds, history export/clear and independent review.

No live-host or independent-review acceptance is claimed.
