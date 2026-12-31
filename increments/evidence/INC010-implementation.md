# INC-010 implementation evidence

**Implementation status:** Active; observer pipe/loss reporting and Btrfs subvolume-boundary hardening implemented; exact-commit CI run 1235 passed; real-host and independent acceptance remain outstanding.  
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
- Symlinks are not followed. Nested mountpoints are identified from `/proc/self/mountinfo` (including same-device Btrfs subvolume mounts) and different-device descendants are excluded. The selected root's filesystem type is resolved from mountinfo; for Btrfs, nested subvolume-root directories (inode 256) are pruned and counted so subvolume-local inode namespaces are not merged.
- In-memory history is created only after the user opens monitoring. No database, cache, log or monitoring file is created. History is capped at 288 samples per file identity and 100,000 total file samples across at most 16 roots; capacity history is capped at 288 samples per root and discarded when the screen closes.
- Capacity forecasting uses the filesystem's reported user-available-byte trend from `statvfs.f_bavail`, requires at least three samples over at least 15 minutes, suppresses capacity changes and non-growing trends, and labels confidence.
- Optional bpftrace observation compile-checks its probes before attachment and attributes requested VFS read/write sizes to normalised device/inode and process ID/comm. stdout and diagnostics share one pipe to prevent stderr backpressure; bounded diagnostics expose warning/error text and reported lost-event counts, and observer termination clears the active state. It does not measure physical media traffic or guarantee completed bytes.

## Verification

Exact-commit GitHub Actions run [1235](https://github.com/zharia/disk_view/actions/runs/53047705312) passed on commit `b9359f10da4370b94fa486049a4601296dab1fe0`: all 273 regression tests on Python 3.10, 3.11, 3.12 and 3.13; compilation; Ruff static checks; wheel/source distribution build and smoke test; virtual-environment and pipx installation checks; and dependency audit. The added regressions cover merged observer diagnostics, lost-event parsing, mountinfo filesystem resolution and nested Btrfs subvolume pruning.

## Outstanding acceptance

1. Live bpftrace attachment and file/process attribution on a supported host; verify kernel tracepoint/BTF and privilege requirements.
2. Controlled buffered, direct-I/O and mmap comparisons, with event-loss and CPU/memory overhead measurements.
3. Host validation of rename/replacement/inode reuse and Btrfs cross-subvolume attribution; device+inode generation remains a known identity limitation.
4. Real Btrfs subvolume and nested-mount boundary validation on supported filesystems; automated fixtures now cover mountinfo type resolution and inode-256 subvolume pruning.
5. Narrow/wide terminal visual review and live worker shutdown validation.
6. Independent source review and host performance evidence. Persistent export is excluded by design.

No live-host or independent-review acceptance is claimed.
