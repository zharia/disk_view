# INC-010 — Filesystem Activity and Growth Monitoring

**Status:** Active — implementation and Linux host acceptance delivered; 279-test exact-commit CI passed on run 1278. Five-run performance probes are committed and follow-up CI run 1282 is in progress. Independent review, target-node acceptance and inode-generation handling remain open  
**Depends on:** INC-004 (filesystem usage analysis), INC-008 (read-only storage analytics), INC-009 (filesystem identity and subvolume awareness)  
**Priority:** Observability, capacity intelligence and operational diagnosis  
**Scope owner:** Filesystem monitoring and analytics

## 1. Objective

Extend Disk View from point-in-time filesystem inspection into a read-only filesystem observability tool. Identify (1) files generating the greatest read/write activity, (2) files growing fastest, (3) processes responsible for observed activity where attribution is reliable, and (4) workloads likely to exhaust filesystem capacity.

The increment combines periodic filesystem inventory sampling with optional live kernel-level I/O observation. These are complementary data sources: metadata sampling detects size changes; kernel instrumentation observes I/O events and rates. Neither alone answers every question.

## 2. Problem statement

The current usage explorer answers where space is allocated at scan time. Existing system analytics provide bounded host/device telemetry, but Disk View does not maintain file-level histories or attribute active I/O to individual files.

A file can be highly active without growing; a file can grow without being especially I/O-intensive. These must be separate rankings and measurements. Process-level I/O is not file-level I/O, and filesystem metadata events are not byte counts.

## 3. Measurement semantics and invariants

### 3.1 Activity

| Metric | Meaning | Unit |
|---|---|---|
| Read throughput | Bytes attributed to file reads during an observation interval | B/s, KiB/s, MiB/s |
| Write throughput | Bytes attributed to file writes during an observation interval | B/s, KiB/s, MiB/s |
| Read operations | Observed read operations attributed to a file | operations/s |
| Write operations | Observed write operations attributed to a file | operations/s |
| Active events/time | Event count or observed duration, subject to backend capability | Explicitly labelled |

The UI must state whether values represent requested/logical I/O, syscall-level activity, page-cache activity, block-layer I/O or another defined observation point. Buffered writes, writeback, memory mapping, direct I/O, cache hits and kernel-version differences affect attribution. Never label process/file operation counts as physical device IOPS.

### 3.2 Growth

| Metric | Meaning |
|---|---|
| Apparent size delta | Difference in logical file length between samples |
| Allocated-size delta | Difference in filesystem-reported allocated blocks |
| Absolute growth rate | Size delta divided by actual elapsed wall-clock time |
| Percentage growth rate | Relative size change, with zero/near-zero baselines handled explicitly |
| Growth acceleration | Change in growth rate over time |
| Churn | Observed or inferred rewrite/replacement activity; measurement basis must be stated |
| Continuity | Whether growth continues across multiple intervals rather than one transient sample |

Use actual timestamps, not assumed sample intervals. Represent clock changes, missed samples and long gaps. Negative deltas (truncation, replacement or shrinkage) are valid observations.

### 3.3 File identity

Paths are mutable and insufficient as durable identity. Use a filesystem-scoped identity strategy, preferably canonical filesystem identity plus inode and generation/version evidence where available. Consider device/inode reuse, hard links, rename, replacement, bind mounts, overlay filesystems and namespace boundaries.

Where identity continuity cannot be established, start a new observation series or mark the relationship uncertain. Never merge histories merely because paths match. Multiple hard links to one inode must not be double-counted in inode-based totals; path aliases may be displayed separately.

### 3.4 Btrfs and physical accounting

Apparent size, allocated blocks, qgroup referenced/exclusive values and unique physical extent consumption are different concepts.

- Apparent and allocated sizes may be sampled where supported.
- Snapshots, reflinks, compression, deduplication and shared extents prevent naive per-file allocation sums from representing unique physical consumption.
- qgroup information may be displayed only when available and clearly scoped; qgroup configuration or rescan is out of scope.
- Do not claim exact per-file exclusive physical extent consumption without a supported, validated source.
- Filesystem-wide capacity remains sourced from the canonical filesystem observation path, not summed file samples.

## 4. Scope

### In scope

- Periodic, read-only file metadata sampling for selected filesystem roots.
- Per-file growth histories and rankings.
- Live/windowed per-file read/write activity through an optional Linux eBPF/BCC/bpftrace-compatible observer or another validated backend.
- Process attribution where the backend exposes reliable process identity.
- Backend-neutral event and measurement models.
- Volatile in-memory history with explicit user activation and strict resource limits.
- TUI views for busiest readers, busiest writers, fastest-growing files, trends and file detail history.
- Selection from the existing usage tree to inspect file history and activity.
- Thresholds and alerts for configured growth/activity conditions.
- Capacity forecasting based on observed trends, with confidence and caveats.
- Tests, documentation, diagnostics and performance evidence.

### Out of scope

- Modifying, truncating, deleting, compressing, rotating or otherwise managing files.
- Automatic remediation or process termination.
- Mandatory root privileges or mandatory eBPF support.
- A full system-wide audit trail or security-forensics product.
- Capturing file contents, command-line arguments, environment variables or unrelated process metadata.
- Treating inotify notifications as byte counts or complete I/O telemetry.
- Treating process-level I/O counters as per-file activity.
- Exact physical extent attribution where the kernel/filesystem provides no reliable evidence.
- Persistent monitoring databases or unlimited background crawling.
- Automatic monitoring of every mounted filesystem without explicit scope and resource controls.

## 5. Architecture

Collection, volatile retention, analysis and presentation must remain separate; no monitoring component may persist collected data.

### 5.1 Inventory sampler

A cancellable, bounded scanner samples selected roots at a configurable interval. It records canonical filesystem identity and selected mount/subvolume identity; filesystem-scoped file identity and path observations; apparent size and allocated blocks; file type and relevant timestamps; sample timestamp and provenance; and inaccessible, vanished, changed-during-scan and excluded-boundary outcomes.

Reuse INC-009 mount/subvolume boundaries and canonical filesystem identity. Do not cross nested mount boundaries unintentionally, follow symlinks, or silently omit unreadable paths. Sampling must be incremental where feasible and report partial coverage.

### 5.2 Activity observer

Define a backend interface for event collection. The first Linux implementation may use eBPF tracepoints/kprobes or an established BCC/bpftrace implementation, but attachment points and semantics must be documented and validated.

Capture only the minimum required fields: timestamp, process identity, file identity when resolvable, operation, byte count where available, and loss/error counters. Do not collect file contents or unrelated process metadata.

Requirements:
- Optional and explicitly enabled.
- Privilege and kernel capability checks before activation.
- Graceful unavailable, unsupported and permission-denied states.
- Bounded event buffers and aggregation windows.
- Visible event-loss and attribution-quality indicators.
- No silent fallback from file-level to process-level data.
- No claim that observed bytes equal physical media traffic.

A process-level fallback may be shown as a separate process view, never inserted into per-file rankings.

### 5.3 Volatile recorder and retention

Monitoring is strictly non-persistent. Samples, capacity observations and activity aggregates exist only in bounded process memory and are discarded when the monitoring screen/session ends. The implementation must not create databases, cache files, logs, exports, or other monitoring artefacts. Do not add a persistence option to this increment.

Bound memory by monitored roots, files, samples per identity, capacity samples and activity aggregation keys. On reaching a limit, evict the oldest in-memory observations and expose truncation/coverage status. There is no storage location, schema migration, disk retention, crash recovery or export path.

Do not place monitoring state on the monitored filesystem by default if doing so materially distorts its own measurements. Prevent feedback loops in which monitoring writes are interpreted as workload activity.

### 5.4 Analytics

Compute rankings and time series from timestamped observations. Support configurable windows such as 1 minute, 5 minutes, 1 hour, 24 hours and 7 days where sufficient data exists.

Handle irregular/missing samples; file deletion, recreation, truncation and replacement; identity uncertainty and inode reuse; zero-size baselines; counter resets and observer restarts; event loss and incomplete scans; outliers and transient bursts; and clock discontinuities.

Forecasts must be conservative. Report the measured window, observed rate, assumptions, uncertainty and whether the trend is sufficiently sustained. Do not extrapolate a short burst as a reliable exhaustion date. Suppress forecasts when data quality or remaining capacity makes them misleading.

### 5.5 TUI integration

Provide a dedicated filesystem activity/monitoring screen with:
- Busiest readers and writers.
- Highest read/write operation rates where available.
- Fastest-growing files by absolute and percentage rate.
- Growth acceleration and trend history.
- Process attribution and attribution confidence.
- Selected-file history and metadata.
- Active roots, sampling interval and observer status.
- Scan coverage, event loss, permissions and backend limitations.
- In-memory retention and resource-budget status.

Integrate with the filesystem usage tree: selecting a file opens its history without losing filesystem/subvolume context. Distinguish live rates, rolling-window aggregates and historical deltas.

The screen remains useful when eBPF is unavailable: growth analytics and historical metadata remain independently accessible. Responsive narrow-terminal behaviour and keyboard navigation are required.

## 6. Milestones and sprints

### M1 — Measurement contract and identity model

**Outcome:** A precise backend-neutral model defines file identity, growth observations, I/O events, provenance and data quality.

**Sprint 1.1 — Source and capability audit**
- Audit Linux interfaces for file metadata sampling and per-file I/O attribution.
- Compare candidate eBPF/BCC/bpftrace attachment points and supported kernel ranges.
- Document permission requirements, event semantics, blind spots and overhead.
- Establish what can and cannot be attributed under buffered I/O, mmap, writeback and direct I/O.

**Sprint 1.2 — Typed measurement model**
- Define filesystem-scoped file identity and path aliases.
- Define timestamped metadata samples, activity aggregates, process identity and quality flags.
- Specify units, counter semantics, provenance and missing-data representation.
- Define hard-link, rename, replacement and inode-reuse handling.

**M1 acceptance gate**
- [x] Measurement definitions are explicit and internally consistent.
- [x] File identity is scoped to the selected filesystem and inventory; rename/replacement continuity is tested. Device+inode remains best-effort for inode reuse.
- [x] Logical size and allocated blocks are reported separately; qgroup and physical consumption are not inferred from per-file allocation.
- [x] Activity backend semantics and blind spots are documented.
- [x] Unknown values have explicit representations rather than fabricated zeros.

### M2 — Incremental growth sampler

**Outcome:** Disk View establishes trustworthy file-level growth histories for selected roots.

**Sprint 2.1 — Bounded sampler**
- Implement cancellable periodic metadata sampling with configurable root, interval and limits.
- Reuse canonical filesystem/mount/subvolume boundaries.
- Record apparent and allocated size, identity, timestamps and provenance.
- Surface permission failures, disappearing files, mutation during scan, excluded mounts and partial coverage.

**Sprint 2.2 — Change reconciliation**
- Reconcile successive samples by filesystem-scoped identity.
- Handle rename, hard links, truncation, deletion, replacement and inode reuse.
- Compute apparent/allocated deltas and rates using actual elapsed time.
- Add sustained-growth and acceleration calculations.

**Sprint 2.3 — Volatile growth history**
- Add bounded process-local sample retention and explicit memory ceilings; prohibit persistent storage.
- Support live-only mode and bounded history.
- Ensure monitoring writes do not contaminate observed results.
- Provide explicit pause, resume and clear-history behaviour.

**M2 acceptance gate**
- [x] Repeated samples produce correct rates for stable, growing, shrinking and replaced files.
- [x] Renames preserve history only when device/inode continuity is proven; replacement receives a new identity.
- [x] Hard links do not double-count inode totals.
- [x] Boundaries, cancellation and partial coverage are visible.
- [x] Monitoring history remains memory-only and is discarded at session end.
- [x] Resource use is measured on a 10,000-file tree; scan limits and cancellation remain responsive.

### M3 — Live file activity observer

**Outcome:** On supported Linux systems, Disk View identifies files responsible for observed read/write activity.

**Sprint 3.1 — Backend prototype and validation**
- Implement one optional observer backend behind a stable interface.
- Validate file identity resolution and read/write byte semantics on supported kernels.
- Test buffered writes, direct I/O, mmap, cache hits, renamed/unlinked files and short-lived files.
- Measure event loss, CPU/memory overhead and privilege requirements.

**Sprint 3.2 — Aggregation and attribution**
- Aggregate read/write bytes and operations by file identity and time window.
- Attribute events to process identity where reliable.
- Expose unresolved descriptors, deleted-open files, unknown attribution and event loss.
- Keep process-only observations separate from file-level measurements.

**M3 acceptance gate**
- [x] Per-file activity is reported only when attribution is supported by evidence.
- [x] The UI identifies the observation layer and does not label logical bytes as physical device traffic.
- [x] No process-only fallback is exposed; unavailable per-file attribution is reported as unavailable.
- [x] Unsupported kernels, missing tracepoints and denied capabilities degrade cleanly; tracepoint-first probing falls back to VFS kprobes.
- [x] Buffer limits, event loss and overhead are measurable and surfaced.
- [x] No file contents are read; VFS events are filesystem-filtered and non-inventory identities are discarded before aggregation or retention.

### M4 — Analytics, rankings and forecasts

**Outcome:** Users identify busiest and fastest-growing files and understand trends without misleading extrapolation.

**Sprint 4.1 — Rankings and trends**
- Implement top readers, writers, operation rates and growth rankings.
- Support absolute and percentage growth, acceleration and configurable windows.
- Distinguish sustained activity from bursts.
- Provide selected-file history and process attribution.

**Sprint 4.2 — Capacity intelligence**
- Forecast exhaustion only from sufficiently complete, sustained observations.
- Include current filesystem capacity from the canonical filesystem model.
- Explain rate window, assumptions, confidence and uncertainty.
- Suppress forecasts for inadequate history, incomplete scans or unstable trends.

**M4 acceptance gate**
- [x] Rankings are deterministic and use explicit units/windows.
- [x] Growth and activity are separate dimensions.
- [x] Irregular samples, missing data, resets and outliers are handled.
- [x] Forecasts are guarded, reproducible and accompanied by assumptions.
- [x] Btrfs shared extents and snapshots are not misrepresented as additive physical consumption; no physical-consumption claim is made.

### M5 — TUI, operational controls and release acceptance

**Outcome:** Monitoring is discoverable, understandable, controllable and safe for normal use.

**Sprint 5.1 — Monitoring experience**
- Add the activity/growth screen and selected-file history.
- Integrate file selection from the existing usage tree.
- Show observer, sampler, in-memory retention, coverage and quality status.
- Provide narrow/medium/wide layouts and keyboard-only workflows.

**Sprint 5.2 — Controls and alerts**
- Add explicit enable/disable, pause/resume, root selection and sampling configuration.
- Add configurable growth/activity thresholds and alert acknowledgement.
- Add memory limits and an in-session clear-history control.
- Offer no destructive file or process action.

**Sprint 5.3 — Performance and host acceptance**
- Profile scan duration, CPU, memory, event loss and memory use and in-memory eviction.
- Test large directories, deep trees, high churn, many short-lived files and long-running workloads.
- Validate on real Linux hosts with supported and unsupported eBPF capabilities.
- Validate Btrfs single-/multi-device and subvolume cases, plus ext4/XFS where available.
- Complete terminal visual review and independent source review.

**M5 acceptance gate**
- [x] Monitoring is opt-in and can be stopped immediately.
- [x] Resource budgets and retention limits are enforced.
- [x] Growth-only mode works without eBPF or elevated privileges where filesystem permissions permit.
- [x] Activity mode reports precise capability and privilege requirements.
- [x] TUI remains responsive during sampling and aggregation; wide/narrow layout and active-worker exit are covered by Textual Pilot tests.
- [x] Alerts are explainable and never trigger automatic remediation.
- [x] Host evidence, performance measurements and exact-commit CI are recorded. Independent review remains an external completion gate.

## 7. Cross-cutting quality requirements

### Correctness
- Unit-test rate calculations with irregular timestamps, counter resets, negative deltas and missing observations.
- Test identity continuity across rename, hard links, replacement, inode reuse and filesystem remount.
- Include positive and negative tests for nested mounts, symlinks, unreadable paths and Btrfs subvolume boundaries.
- Test observer event loss, unresolved descriptors and unsupported kernel features.
- Compare observer output against controlled workloads; document unavoidable differences.

### Performance
- Bound traversal concurrency, event queues, aggregation memory and in-memory sample and aggregation bounds.
- Make scans cancellable and report progress.
- Do not rescan the entire tree for every UI refresh.
- Do not run expensive tracing or sampling merely because the TUI is open.
- Measure idle overhead, active overhead and high-churn behaviour on representative filesystems.

### Privacy and security
- Monitoring is off by default and explicit in scope.
- Collect no file contents.
- Minimise process metadata; do not retain command lines or environment variables.
- Provide an in-session clear-history control and bounded eviction; no local store exists.
- Explain privilege requirements and kernel attachment points before enabling the observer.
- Never silently elevate privileges or install/load kernel components.

### Reliability
- Treat incomplete scans and event loss as first-class quality states.
- Recover cleanly after observer restarts; volatile history is intentionally lost on application exit or crash.
- Do not introduce persistent monitoring schemas or migrations.
- Avoid duplicate sampling workers and unbounded background tasks.
- Ensure monitoring does not materially observe or amplify its own storage writes.

## 8. Dependencies and sequencing

- INC-009 supplies canonical filesystem identity, mount/subvolume boundaries and filesystem-wide capacity semantics.
- INC-004 supplies the usage-tree model and scanner interaction patterns.
- INC-008 supplies rate, delta, acceleration and forecast conventions, but its in-memory telemetry is not persistent per-file history.
- The monitoring subsystem is independent of the TUI and exposes deterministic interfaces for testing.
- Growth-only functionality remains viable if the optional activity observer cannot run.

## 9. Deliverables

1. Measurement contract and capability matrix.
2. Typed file identity, sample and activity-event models.
3. Bounded, cancellable metadata sampler.
4. Reconciliation and growth analytics.
5. Bounded process-local historical store.
6. Optional Linux per-file activity observer and capability diagnostics.
7. Rankings, trends, selected-file history and cautious capacity forecasts.
8. TUI monitoring screen and operational controls.
9. Regression, integration, performance and host-acceptance evidence.
10. Updated user documentation, increment evidence packet and release notes.


## 10. Completion rule

INC-010 is Complete only when every milestone gate is satisfied, exact-commit CI passes across the supported Python matrix, performance and event-loss evidence is recorded, real-host acceptance covers supported and unsupported observer capabilities, Btrfs accounting limitations are verified, terminal review passes, and independent review is recorded.

A working growth sampler does not establish completion of live activity monitoring. A process-level view does not establish per-file attribution. An eBPF prototype does not establish acceptable overhead or coverage. Unsupported cases remain explicit in the UI and evidence ledger.

## 11. Initial implementation order

1. Complete M1 measurement and identity contract before choosing a tracing implementation.
2. Deliver M2 growth sampling and history first; this provides useful functionality without elevated privileges or eBPF.
3. Prototype and validate M3 observer semantics independently before TUI integration.
4. Deliver M4 analytics only against verified measurement semantics.
5. Integrate controls and presentation in M5, then perform host and performance acceptance.

This order separates the broadly available, low-privilege growth capability from optional kernel-level activity observation. It prevents a sophisticated tracing backend from becoming a prerequisite for the core user value.

## 12. Implementation progress (2027-01-01)

### Delivered implementation

- disk_view/file_monitor.py provides a bounded, no-follow metadata sampler for regular-file and directory roots. It excludes symlinks, nested mountpoints (including same-device bind mounts), different-device descendants and nested Btrfs subvolume roots (inode 256). Hard links are deduplicated within each complete inventory.
- InMemoryGrowthStore retains only bounded process-local history: 288 samples per identity, 100,000 total file samples across at most 16 roots, and 288 capacity samples per root. There is no database, log, cache or monitoring-data persistence. History is cleared on screen exit.
- Apparent size and allocated blocks are distinct metrics. Growth deltas, rates, percentage changes, acceleration and guarded filesystem-capacity forecasts are calculated independently. Forecasts use statvfs.f_bavail and require at least three samples over 15 minutes.
- The optional VFS observer uses bpftrace. It performs a --dry-run preflight, prefers VFS tracepoints and falls back to VFS kprobes when tracepoints are absent. Kernel-side filtering restricts emitted events to the selected filesystem; the application retains activity only for file identities in the latest complete inventory. Event output and diagnostics share one drained pipe, lost-event reports are counted, and unexpected observer termination is surfaced. The user must take a complete sample before starting activity observation.
- The monitoring TUI is opened with g from filesystem usage. It supports manual sampling, cancellation, pause/resume, opt-in observer start/stop, session-only history clearing, adjustable interval/scan/memory/alert limits and alert acknowledgement. Activity is ranked separately for readers and writers. No automatic remediation is performed.
- scripts/inc010_host_acceptance.py exercises live bpftrace attribution, buffered/direct-I/O/mmap workloads, single- and multi-device Btrfs subvolume boundaries, same-device nested bind mounts and a 10,000-file inventory. It writes only temporary test workloads and removes them on exit.
- Rename continuity and replacement identity are tested. Inode-generation reuse remains an explicit limitation because the sampler does not collect an inode generation number.
- Textual Pilot tests cover 100x30 and 42x14 terminal layouts, exit during an active scan, and stopping an active VFS observer.

### Verification evidence

- Exact-commit GitHub Actions run [1278](https://github.com/zharia/disk_view/actions/runs/53052065369) passed 279 tests on Python 3.10, 3.11, 3.12 and 3.13, together with compilation, Ruff checks, wheel/source distribution builds and smoke tests, virtual-environment and pipx installation checks, and dependency audit. Tested commit: 14ffb2153e01c5f2eb8eb06dd35460d003a6562d.
- The same run's live Linux host acceptance passed using the VFS kprobe fallback (the runner did not expose the preferred VFS tracepoints): one 1 MiB read event, two write events totalling 1,052,672 requested bytes, zero reported lost events, and successful buffered, direct-I/O and mmap workloads. The single-run buffered wall-time ratio was 1.09; observer RSS was approximately 195 MiB with no CPU-tick increase during the measured interval. This is a diagnostic sample, not a benchmark-grade distribution.
- Single-device Btrfs acceptance passed: one nested subvolume excluded and a same-device nested bind mount excluded. Two-device Btrfs acceptance also passed: two devices detected and the nested subvolume excluded.
- The 10,000-file metadata scan completed in 0.054 seconds; process RSS rose from 18,076 KiB to 23,444 KiB and CPU usage increased by five clock ticks in that run.

### Follow-up performance verification

The host acceptance harness now repeats buffered baseline/traced workloads and the 10,000-file inventory five times, reporting medians and individual observations rather than relying on single-run timings. This revision is commit `ec0c178e00cd4cb087ebafee516070a54aefec5c`; [Actions run 1282](https://github.com/zharia/disk_view/actions/runs/53052843306) is the exact-commit verification. The evidence packet records the run as pending until GitHub reports its final result; no performance result is claimed prematurely.

### Remaining external acceptance

- [ ] Obtain an independent source review; the increment's completion rule explicitly requires it.
- [ ] Perform manual visual review on the target node/terminal. Automated wide/narrow layout and worker-lifecycle tests pass, but they do not replace human visual inspection.
- [ ] Run the host acceptance script on the target node and at least one additional supported kernel/distribution. GitHub-hosted Linux acceptance is evidence, not a claim that the user's node has identical capabilities.
- [ ] Repeat performance measurements across several runs and representative large filesystems. The recorded observer memory footprint (approximately 195 MiB) and single-run latency ratio are disclosed, not treated as a universal performance guarantee.
- [ ] Inode reuse remains best-effort: device+inode cannot prove continuity after an inode number is recycled. A generation identifier is not yet collected.

### Explicit non-claims

- VFS counters are requested operation sizes. They are not completed bytes, physical media traffic, throughput at the device, or device IOPS.
- Btrfs qgroup accounting, shared-extent attribution and unique physical extent accounting are not implemented. Per-file allocated blocks are not summed or labelled as unique physical consumption.
- Nested Btrfs subvolumes and nested mountpoints are excluded from the selected root's inventory; cross-subvolume activity attribution is not attempted.
- Monitoring history is volatile and session-scoped. Persistent export remains intentionally excluded.
- The bpftrace observer is opt-in and has a measurable resident-memory cost; growth monitoring remains available without it.
