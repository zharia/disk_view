# INC-010 implementation evidence

**Implementation status:** Active; exact-commit CI run 1282 passed all 279 tests on Python 3.10–3.13. Corrected same-device Btrfs mount acceptance, live VFS attribution, direct-I/O/mmap checks and repeated host measurements passed. Independent review and target-node acceptance remain outstanding.  
**Date:** 2027-01-01

## Files delivered

- `disk_view/file_monitor.py` — bounded filesystem metadata sampler, device/inode identity (including kernel `dev_t` normalisation for observer attribution), volatile in-memory history, growth calculations, capacity trend forecast and optional bpftrace VFS observer.
- `disk_view/monitoring_tui.py` — opt-in monitor screen, periodic/manual sampling, cancellation, pause/resume, session-only clear-history, adjustable sampling interval and scan limit, volatile memory ceiling, growth/activity alert thresholds and alert acknowledgement, separately ranked live reader/writer activity controls, growth and capacity presentation.
- `disk_view/usage_tui.py` — `g` action to monitor the selected file/directory.
- `tests/test_file_monitor.py` — scanner safety, single-file sampling, entry limit, growth and allocated-growth rates, zero-baseline percentage, capacity forecast, observer parsing, mountinfo and Btrfs boundary tests, rename/replacement identity tests and bounded-history checks.
- `tests/test_monitoring_tui.py` — wide/narrow layout smoke tests and active scan/observer shutdown tests.
- `scripts/inc010_host_acceptance.py` — optional live Linux bpftrace, buffered/direct-I/O/mmap, single-/multi-device Btrfs, same-device nested bind-mount and repeated large-tree performance probes.

## Implemented semantics

- Complete, non-truncated inventories are retained only in process memory; no monitoring data is written to disk.
- Apparent size and allocated blocks are reported separately.
- Device+inode is the current best-effort file identity; continuity across inode reuse is not guaranteed. The sampler does not yet collect inode generation numbers.
- Symlinks are not followed. Nested mountpoints are identified from `/proc/self/mountinfo` (including same-device bind mounts and Btrfs subvolume mounts) and different-device descendants are excluded. The selected root's filesystem type is resolved from mountinfo; for Btrfs, nested subvolume-root directories (inode 256) are pruned and counted so subvolume-local inode namespaces are not merged.
- In-memory history is created only after the user opens monitoring. No database, cache, log or monitoring file is created. History is capped at 288 samples per file identity and 100,000 total file samples across at most 16 roots; capacity history is capped at 288 samples per root and discarded when the screen closes.
- Capacity forecasting uses the filesystem's reported user-available-byte trend from `statvfs.f_bavail`, requires at least three samples over at least 15 minutes, suppresses capacity changes and non-growing trends, and labels confidence.
- Optional bpftrace observation compile-checks its probes before attachment and attributes requested VFS read/write sizes to normalised device/inode and process ID/comm. stdout and diagnostics share one pipe to prevent stderr backpressure; bounded diagnostics expose warning/error text and reported lost-event counts, and observer termination clears the active state. It does not measure physical media traffic or guarantee completed bytes.
- The host acceptance harness uses temporary filesystems and workload files only. It does not persist monitoring samples or reports.

## Verification

Exact-commit GitHub Actions run [1282](https://github.com/zharia/disk_view/actions/runs/53052843306) passed on commit `ec0c178e00cd4cb087ebafee516070a54aefec5c`: all 279 regression tests on Python 3.10, 3.11, 3.12 and 3.13; compilation; Ruff static checks; wheel/source distribution build and smoke test; virtual-environment and pipx installation checks; and dependency audit.

### Live Linux host acceptance from run 1282

- **VFS observer:** kprobe fallback selected because VFS tracepoints were unavailable to the runner. Five read events totalled 5,242,880 requested bytes; six write events totalled 5,246,976 requested bytes. No lost events were reported. Buffered, direct-I/O and mmap workloads completed.
- **Repeated buffered-I/O timing:** five-run median was 10.0 ms without tracing and 10.2 ms with tracing (ratio 1.019). Observer RSS changed from 195,276 KiB to 195,352 KiB; CPU ticks remained 47. This is a controlled small-file workload on one CI host, not a universal performance estimate.
- **Single-device Btrfs:** one nested subvolume was excluded. A same-device bind mount placed inside the selected scan root was also excluded; the bind source was outside the selected root. This corrected fixture verifies the actual traversal boundary.
- **Multi-device Btrfs:** both devices were detected and the nested subvolume was excluded.
- **Large tree:** five scans of 10,000 files had a 52.9 ms median (51.8–57.8 ms range). Process RSS changed from 18,016 KiB to 29,096 KiB; CPU ticks increased by 27 across the five scans.
- **TUI lifecycle:** automated Textual Pilot tests passed at 100x30 and 42x14, during scan cancellation and during active observer shutdown.

## Outstanding acceptance

1. Independent source review is required by the increment's completion rule.
2. Manual visual review on the target node/terminal remains outstanding; automated layout tests are not a substitute.
3. Run the host acceptance script on the target node and at least one additional supported kernel/distribution.
4. Broader repeated performance characterisation across representative large filesystems and kernels remains outstanding. A dedicated host-acceptance CI job now runs the probes on Ubuntu 22.04 and 24.04; exact-head results are pending.
5. Inode-generation reuse remains a known identity limitation; device+inode cannot prove continuity after an inode number is recycled.

No independent review or target-node acceptance is claimed.


## Cross-LTS host acceptance expansion — 2027-01-01

The previous single Ubuntu-host acceptance job has been split into a dedicated two-release matrix on Ubuntu 22.04 and 24.04. Each job installs bpftrace and btrfs-progs, installs the application, and runs the same temporary-fixture host acceptance script with the required host privileges. This provides an additional kernel/userspace comparison without multiplying the Python unit-test matrix. It does not establish support for all Linux distributions and does not replace visual review or acceptance on the user's target node. Exact-head CI result is pending.


## Legacy bpftrace CLI compatibility correction — 2027-01-01

The first two-release host matrix run (1305) confirmed that the Btrfs and large-tree probes pass on both Ubuntu 22.04 and 24.04, but VFS observer preflight failed on both because their packaged bpftrace CLIs do not recognise `--dry-run` (the option appears in the bpftrace 0.22 documentation; the 0.21 CLI instead documents `-d` debug mode). The observer now detects the older usage response and retries preflight with `-d -e`, which parses/compiles without attaching; the actual observer process still performs the live attachment and is checked by the acceptance harness. A focused regression test covers this legacy CLI path. Exact-head cross-LTS rerun is pending; no VFS success is claimed for run 1305.
