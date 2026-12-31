# INC-008 — Read-only storage analytics

**Status:** Active — analytics engine, passive sysfs metrics, TUI screen and regression tests implemented; exact-commit CI and host acceptance pending  
**Priority:** Active capability increment; reuse INC-006 telemetry and INC-007 TUI conventions without changing their scope  
**Depends on:** INC-006 live telemetry foundations; INC-007 UI conventions and responsiveness work  
**Constraint:** Analytics is a passive observer. No persistent telemetry, storage writes, benchmarking, or automatic device-health interrogation.

## 1. Objective

Extend Disk View from showing storage state to explaining storage behaviour over time. Users should be able to inspect changes, rates, ratios, acceleration/deceleration, workload composition and cautious capacity projections.

The increment is successful when the application can answer:

- What changed during the selected observation window?
- How quickly is capacity being consumed?
- Is the rate of consumption increasing or decreasing?
- What proportion of observed block I/O is reads versus writes?
- How busy is a device, and what are its queue and throughput characteristics where the kernel exposes them?
- What might happen if an observed capacity trend continues, and how much evidence supports that estimate?

The feature must remain a lightweight, foreground TUI capability built primarily from existing Linux kernel counters and filesystem metadata.

## 2. Non-negotiable invariants

### 2.1 Passive, read-only observation

The analytics subsystem MUST NOT:

- Write files, logs, caches, databases, temporary files or telemetry history to monitored devices.
- Modify monitored filesystem contents or deliberately modify filesystem metadata.
- Run benchmarks, synthetic workloads, directory crawls or recursive file enumeration to collect analytics.
- Flush caches, call `sync`, trigger filesystem maintenance, or alter device power/standby state to obtain measurements.
- Read files merely to manufacture activity or validate a rate.
- Automatically invoke SMART/NVMe health interrogation as part of the analytics sampling loop.
- Generate additional sampling or notification activity in response to a detected increase in storage activity.
- Treat its own application activity as an independent workload signal or claim to have subtracted it accurately.

Ordinary inspection must not require root. Existing explicit mount/unmount/eject workflows remain separate and unchanged.

### 2.2 In-memory only

- All samples and derived values are held in bounded volatile memory. The implementation caps history at 900 samples per identity and 64 retained identities per application session.
- Use fixed-capacity ring buffers with explicit sample-count and memory limits.
- No SQLite, time-series database, daemon, service, external metrics collector or persistent history in this increment.
- History is intentionally lost when the application exits.
- Memory use must remain bounded regardless of session duration or device count.

### 2.3 Honest measurement

- Distinguish zero activity from unavailable, stale, unsupported, reset or discontinuous counters.
- Use monotonic elapsed time for rates; wall-clock timestamps are for display only.
- Associate samples with stable device identity and detect device replacement, reboot, counter reset and discontinuity.
- Never calculate a rate across an invalid interval.
- Label measured values, estimates and forecasts distinctly.
- Do not call the ratio of device writes to filesystem net growth “write amplification”; it is only a descriptive comparison and is not causally equivalent.
- Do not present a forecast without its observation window, assumptions and confidence/quality qualification.

### 2.4 Bounded observer overhead

- Sampling is lightweight, cancellable and performed off the UI event loop where required.
- No recursive filesystem traversal.
- No unbounded subprocess execution.
- No high-frequency health polling.
- Sampling failures must not trigger retry storms.
- The UI must remain responsive while samples are collected and calculations are updated.

## 3. Measurement model

For a measured quantity (x(t)):

- **State:** (x(t)), the observed value.
- **Delta:** (Delta x = x(t_2)-x(t_1)), over a valid interval.
- **Rate:** (v(t) approx Delta x/Delta t).
- **Acceleration:** (a(t) approx Delta v/Delta t), calculated from smoothed rates over a sufficiently long window.
- **Ratio:** a quotient of explicitly named quantities with compatible units and a documented denominator.
- **Forecast:** a conditional estimate derived from a stated observation window and model.

Numerical differentiation amplifies noise. Retain raw samples, smooth rates before estimating acceleration, enforce minimum sample counts and elapsed windows, and suppress acceleration/forecasts when evidence is insufficient. A zero or negative growth rate must not produce a misleading finite time-to-full.

## 4. Initial data sources and sampling policy

| Signal | Initial source | Starting interval | Notes |
|---|---|---:|---|
| Block read/write sectors and operation counters | `/proc/diskstats` or existing validated kernel-counter adapter | 1–2 seconds | Prefer the existing telemetry path where suitable; validate units and kernel semantics. |
| Filesystem total/used/available capacity | `statvfs()` on already-known mount points | 15 seconds | No directory enumeration. Respect mount identity and availability. |
| Device identity/topology association | Existing inventory snapshot and sysfs metadata | On inventory refresh / change | Do not add a separate aggressive discovery loop. |
| Device temperature, wear and health | Existing explicit on-demand health path only | Not sampled automatically | No automatic SMART/NVMe interrogation in INC-008. |
| Derived trends | In-memory analytical engine | 15–60 seconds | Recalculate only when sufficient new valid samples exist. |
| Forecasts | In-memory analytical engine | 1–5 minutes | Recalculate only with adequate history and valid growth. |

These are starting defaults, not immutable guarantees. The implementation must account for existing application polling and avoid duplicating an already available source. Sampling intervals should be centralised and testable.

## 5. Milestones and sprints

### M1 — Telemetry semantics and passive sampling foundation

**Outcome:** A single, bounded, read-only sample stream with stable identity, timestamps, validity and reset handling.

#### Sprint 1.1 — Source and semantics audit

- [ ] Audit current filesystem and block-I/O telemetry implementations before adding new readers.
- [ ] Document source fields, units, counter widths/semantics, identity keys, refresh cadence and failure modes.
- [ ] Identify reusable adapters and remove any proposed duplicate polling path.
- [ ] Define sample records for device counters, filesystem capacity, timestamps, source status and quality flags.
- [ ] Define stable identity and replacement rules; do not key long-lived history solely by ephemeral names such as `/dev/sda`.
- [ ] Document which signals are directly observed, derived or unavailable on unsupported systems.

**Acceptance**
- [ ] **INC008-M1-S1.1-AC01** — Every planned metric maps to a documented source, unit and interpretation.
- [ ] **INC008-M1-S1.1-AC02** — Existing telemetry is reused where correct; no redundant polling source is introduced without a recorded reason.
- [ ] **INC008-M1-S1.1-AC03** — Sample schema distinguishes valid zero, unknown, stale, unavailable and discontinuous observations.
- [ ] **INC008-M1-S1.1-AC04** — Stable device/filesystem identity and replacement behaviour are specified and fixture-tested.

#### Sprint 1.2 — Bounded in-memory sampling

- [ ] Implement or adapt a central sampler that consumes existing kernel counters and filesystem capacity measurements.
- [ ] Use bounded per-identity ring buffers with explicit retention/sample-count limits.
- [ ] Use monotonic timestamps for elapsed-time calculations and wall-clock timestamps for display.
- [ ] Ensure filesystem capacity sampling uses metadata calls only; never walk directory trees.
- [ ] Reuse existing inventory refresh lifecycle and avoid unnecessary full topology discovery.
- [ ] Ensure sampling does not block the Textual event loop and stops cleanly on screen/application shutdown.
- [ ] Expose sample freshness and source availability to the analytical layer.

**Acceptance**
- [ ] **INC008-M1-S1.2-AC01** — Memory use is bounded across long sessions and increasing sample volume.
- [ ] **INC008-M1-S1.2-AC02** — Sampling performs no deliberate writes, flushes, benchmarks, directory scans or device power-state changes.
- [ ] **INC008-M1-S1.2-AC03** — Sampling cancellation and application shutdown leave no orphaned tasks or subprocesses.
- [ ] **INC008-M1-S1.2-AC04** — UI interaction remains responsive during sampling and source failure.
- [ ] **INC008-M1-S1.2-AC05** — Tests prove that no persistent history or telemetry file is created.

#### Sprint 1.3 — Counter continuity and data quality

- [ ] Detect first sample, counter reset, wraparound where the source semantics permit safe handling, reboot, device replacement and counter discontinuity.
- [ ] Reject invalid intervals rather than emitting enormous, negative or fabricated deltas.
- [ ] Distinguish device removal, permission failure, unsupported source, stale sample and genuine zero activity.
- [ ] Handle filesystem remount, mount-point reuse and changed filesystem identity without joining unrelated histories.
- [ ] Define minimum sample count and elapsed-time requirements for each derived metric.

**Acceptance**
- [ ] **INC008-M1-S1.3-AC01** — No derived rate spans a reset, replacement, reboot or invalid interval.
- [ ] **INC008-M1-S1.3-AC02** — Counter reset/removal/reappearance tests produce explicit discontinuity states, not spikes.
- [ ] **INC008-M1-S1.3-AC03** — Zero activity remains distinguishable from unavailable telemetry.
- [ ] **INC008-M1-S1.3-AC04** — Filesystem remount and identity changes cannot merge unrelated capacity histories.

**M1 exit gate:** A bounded, read-only, identity-aware sampling foundation passes source, continuity, lifecycle and no-write tests.

### M2 — Deltas, rates and workload ratios

**Outcome:** Users can quantify what changed and how quickly, without noisy or misleading calculations.

#### Sprint 2.1 — Delta and rate engine

- [ ] Implement pure, independently testable calculations for byte/operation deltas and elapsed-time rates.
- [ ] Derive read/write throughput and read/write IOPS from validated device counters.
- [ ] Derive filesystem used/free/available capacity deltas and growth/depletion rates.
- [ ] Use correct kernel counter units and sector-size semantics; do not assume a hardware sector size without source evidence.
- [ ] Handle zero elapsed time, missing samples, counter regression and unit conversion safely.
- [ ] Keep raw observations separate from calculated values.

**Acceptance**
- [ ] **INC008-M2-S2.1-AC01** — Known counter fixtures produce exact expected deltas, throughput and IOPS.
- [ ] **INC008-M2-S2.1-AC02** — Rates use monotonic elapsed time and correct units.
- [ ] **INC008-M2-S2.1-AC03** — Invalid or insufficient observations return an explicit unavailable result, never a fabricated zero.
- [ ] **INC008-M2-S2.1-AC04** — Calculations are pure and unit-tested independently of Textual and host hardware.

#### Sprint 2.2 — Rolling windows and smoothing

- [ ] Provide bounded rolling summaries for short and medium observation windows.
- [ ] Calculate mean and robust/median rates where useful; expose the window used.
- [ ] Suppress isolated spikes from being mistaken for sustained workload changes.
- [ ] Preserve raw samples for graphing and diagnostics while keeping displayed summaries understandable.
- [ ] Ensure window calculations behave correctly when samples are missing or irregularly spaced.

**Acceptance**
- [ ] **INC008-M2-S2.2-AC01** — Rolling windows produce correct results for regular, irregular and missing samples.
- [ ] **INC008-M2-S2.2-AC02** — A single outlier does not dominate a sustained-rate summary.
- [ ] **INC008-M2-S2.2-AC03** — Displayed values identify their time window and aggregation method.
- [ ] **INC008-M2-S2.2-AC04** — Buffer limits and calculation cost remain bounded.

#### Sprint 2.3 — Ratios and workload characterisation

- [ ] Derive read/write volume ratio and read/write operation ratio with explicit numerator and denominator.
- [ ] Derive read/write throughput asymmetry and IOPS per MB/s where meaningful.
- [ ] Derive device busy percentage and average queue depth only where supported by reliable source counters.
- [ ] Compare device write bytes with net filesystem growth only as a clearly labelled descriptive ratio.
- [ ] Do not claim sequential/random access classification or operation-size distributions unless the available source actually supports those conclusions.
- [ ] Define zero-denominator, low-volume and insufficient-observation behaviour.

**Acceptance**
- [ ] **INC008-M2-S2.3-AC01** — Every ratio has documented units, denominator and zero-denominator behaviour.
- [ ] **INC008-M2-S2.3-AC02** — Read/write ratios are not confused with throughput or operation-count ratios.
- [ ] **INC008-M2-S2.3-AC03** — Device writes versus filesystem net growth is never labelled write amplification.
- [ ] **INC008-M2-S2.3-AC04** — Unsupported workload classifications are omitted rather than inferred.

**M2 exit gate:** Delta, rate and ratio calculations pass deterministic tests for normal, boundary, missing and discontinuous observations.

### M3 — Acceleration, capacity forecasts and trend quality

**Outcome:** Disk View can identify changing rates and provide cautious, explainable capacity projections.

#### Sprint 3.1 — Derivatives and acceleration

- [ ] Calculate rate changes from smoothed rates over an explicit time window.
- [ ] Derive filesystem growth acceleration/deceleration only after minimum sample and duration thresholds are met.
- [ ] Apply smoothing appropriate to the signal; do not calculate filesystem acceleration from noisy one-second samples.
- [ ] Expose the observation window and units (for example, GB/hour²) correctly.
- [ ] Suppress acceleration when data is sparse, stale, discontinuous or dominated by outliers.

**Acceptance**
- [ ] **INC008-M3-S3.1-AC01** — Synthetic constant-rate, accelerating, decelerating and reversing series produce the expected qualitative and quantitative results.
- [ ] **INC008-M3-S3.1-AC02** — Noise and isolated spikes do not create persistent false acceleration.
- [ ] **INC008-M3-S3.1-AC03** — Insufficient data suppresses acceleration with an explicit reason.
- [ ] **INC008-M3-S3.1-AC04** — Derivative units and time windows are correct and displayed.

#### Sprint 3.2 — Time-to-capacity and conditional forecasts

- [ ] Calculate time-to-full only when filesystem growth is positive, sufficiently stable and supported by adequate history.
- [ ] Distinguish available-to-user capacity from reserved/unavailable space and filesystem total.
- [ ] Provide a simple, explainable baseline forecast using a documented rolling growth estimate.
- [ ] Consider a trend/regression estimate only if it materially improves accuracy without adding fragility.
- [ ] Show observation duration, recent growth rate, assumptions and a qualitative confidence/data-quality label.
- [ ] Suppress or qualify forecasts after remount, counter discontinuity, capacity change or insufficient observation history.
- [ ] Avoid false precision in dates and durations.

**Acceptance**
- [ ] **INC008-M3-S3.2-AC01** — Forecast fixtures cover positive growth, zero growth, negative growth, sudden changes and capacity changes.
- [ ] **INC008-M3-S3.2-AC02** — No finite time-to-full is shown for zero or negative growth.
- [ ] **INC008-M3-S3.2-AC03** — Forecasts disclose observation window and assumptions.
- [ ] **INC008-M3-S3.2-AC04** — Insufficient or poor-quality data produces “not enough data” rather than a speculative date.
- [ ] **INC008-M3-S3.2-AC05** — Forecasts are explicitly conditional estimates, not guarantees.

#### Sprint 3.3 — Trend quality and anomaly primitives

- [ ] Define lightweight, explainable checks for unusual sustained write activity, abrupt capacity growth and sustained changes in throughput.
- [ ] Use local rolling baselines only; do not introduce external services or opaque machine-learning dependencies.
- [ ] Require persistence/hysteresis before classifying a change as noteworthy.
- [ ] Suppress alerts when the baseline is too short, stale or discontinuous.
- [ ] Keep anomaly detection informational; never trigger storage actions or more aggressive polling.

**Acceptance**
- [ ] **INC008-M3-S3.3-AC01** — Known synthetic normal, burst, sustained-change and discontinuity series produce expected classifications.
- [ ] **INC008-M3-S3.3-AC02** — A single transient spike does not create repeated alerts.
- [ ] **INC008-M3-S3.3-AC03** — Anomaly logic cannot trigger writes, benchmarks, health interrogation or sampling escalation.
- [ ] **INC008-M3-S3.3-AC04** — Every classification can be explained from visible inputs and thresholds.

**M3 exit gate:** Acceleration and forecasts are mathematically tested, qualified by data quality and incapable of triggering additional device activity.

### M4 — Analytics presentation, performance and acceptance

**Outcome:** Analytics is useful, comprehensible and demonstrably passive in the existing terminal application.

#### Sprint 4.1 — Analytics view and navigation

- [x] Add a dedicated per-node analytics view and a separate aggregate system overview; do not overload existing topology or inventory cards.
- [x] Present aggregate activity, unique mounted filesystem capacity and per-device contributions progressively; retain per-device response and forecast detail in the drill-down.
- [ ] Provide supported observation windows such as 5 minutes, 1 hour and 24 hours, bounded by available in-memory history.
- [ ] Show units, window, freshness and unavailable/insufficient-data states.
- [ ] Preserve selection, focus, scroll and filters when samples update.
- [ ] Keep keyboard navigation consistent with INC-007 conventions and existing screen return behaviour.

**Acceptance**
- [x] **INC008-M4-S4.1-AC01** — Analytics has distinct system-aggregate and per-node screens and does not crowd existing topology screens.
- [ ] **INC008-M4-S4.1-AC02** — Every displayed metric includes a clear label, unit and observation window where applicable.
- [ ] **INC008-M4-S4.1-AC03** — Unknown, stale and insufficient-data states are visually and textually distinct from zero.
- [x] **INC008-M4-S4.1-AC04** — Keyboard navigation, focus, return navigation and screen-local state pass aggregate/per-node UI tests.
- [ ] **INC008-M4-S4.1-AC05** — Graphs have legible ASCII/low-Unicode fallbacks and do not rely on colour alone.

#### Sprint 4.2 — Graphs, summaries and explanation

- [ ] Graph capacity usage and free/available capacity over the retained window.
- [ ] Graph read/write throughput with distinct series and meaningful scaling.
- [ ] Present growth rate and acceleration with clear units and a concise explanation of what they mean.
- [ ] Present time-to-full only when the forecast gate passes.
- [ ] Show read/write ratios and supported device activity/queue measures without dashboard clutter.
- [ ] Make raw observation window and data gaps discoverable without exposing implementation noise.

**Acceptance**
- [ ] **INC008-M4-S4.2-AC01** — Graphs correctly represent fixture-driven sample sequences, gaps and resets.
- [ ] **INC008-M4-S4.2-AC02** — Rate and acceleration summaries agree with the analytical engine outputs.
- [ ] **INC008-M4-S4.2-AC03** — Forecast labels communicate uncertainty and assumptions.
- [ ] **INC008-M4-S4.2-AC04** — Narrow, medium and wide terminal layouts remain legible and usable.
- [ ] **INC008-M4-S4.2-AC05** — No graph implies continuity across invalid or missing sample intervals.

#### Sprint 4.3 — Performance, observer-effect and live-host acceptance

- [ ] Profile sampler CPU, memory, filesystem metadata calls, UI update cost and redraw behaviour on representative inventories.
- [ ] Verify ring-buffer and per-device memory ceilings over a prolonged session.
- [ ] Verify no analytics file/database/log is created on monitored filesystems and no deliberate write/flush/benchmark/scan is initiated by analytics.
- [ ] Verify sampling does not cause duplicate telemetry polling or feedback-triggered sampling.
- [ ] Compare device counters with analytics output during naturally occurring host activity; do not generate synthetic I/O for acceptance.
- [ ] Verify idle, active, mounted, unmounted, removed/reinserted and unavailable-device states where safe hardware is available.
- [ ] Record host, kernel, distribution, Python, terminal, device class, sampling configuration, duration, observed resource overhead and limitations.
- [ ] Reconcile README, increment index, roadmap, CLI/help and release documentation with actual delivered behaviour.

**Acceptance**
- [ ] **INC008-M4-S4.3-AC01** — Automated tests prove bounded memory and no persistent analytics output.
- [ ] **INC008-M4-S4.3-AC02** — Static/code-path review finds no analytics-triggered write, flush, benchmark, directory crawl, automatic SMART/NVMe polling or power-state operation.
- [ ] **INC008-M4-S4.3-AC03** — Sampling and calculations stay within documented CPU, memory and responsiveness budgets.
- [ ] **INC008-M4-S4.3-AC04** — No duplicate polling path or feedback loop is present.
- [ ] **INC008-M4-S4.3-AC05** — Live-host acceptance uses naturally occurring activity and does not manufacture disk workloads.
- [ ] **INC008-M4-S4.3-AC06** — Documentation distinguishes automated evidence, host evidence and untested hardware cases.

**M4 exit gate:** The analytics view is accepted in the real TUI, overhead is measured, passive-observer invariants are demonstrated, and documentation matches implementation.

## 6. Test strategy and required suites

Tests must be batched around coherent components and run against the supported Python matrix. No test may require root, mount/unmount/eject, destructive operations, synthetic disk writes or a real disk.

### A. Source and sampling tests

- Fixture parsing for representative `/proc/diskstats` records and supported kernel variants.
- Filesystem capacity sampling with mocked `statvfs()` and mount identity.
- Stable identity, device rename, removal/reappearance and replacement.
- Sampling cadence, cancellation, lifecycle and duplicate-poller prevention.
- Missing permissions, missing source, malformed data, timeout and stale data.
- Assert no file creation, persistent store, subprocess write command, flush, benchmark or recursive scan is invoked.

### B. Counter and mathematics tests

- Exact byte/operation deltas and unit conversion.
- Throughput and IOPS over regular and irregular monotonic intervals.
- Counter reset, wraparound, reboot, negative delta and zero elapsed time.
- Rolling mean/median, gaps, outliers and buffer eviction.
- Read/write ratios, zero denominators and low-volume thresholds.
- Busy percentage and queue depth where source counters support them.
- Constant, accelerating, decelerating, reversing and noisy time series.
- Forecast positive/zero/negative growth, abrupt changes, remount and capacity changes.
- Property-based or generated-series tests for non-negative rates where valid, bounded output, monotonicity assumptions and no NaN/Infinity leakage.

### C. UI tests

- Analytics screen opening, return navigation, selection identity and keyboard focus.
- Time-window selection and empty/insufficient/stale states.
- Graph rendering for gaps, resets, zero activity and high-volume changes.
- Narrow/medium/wide dimensions, small height, ASCII and monochrome fallbacks.
- Refresh while selected/focused; no focus, scroll or selection jumps.
- No false forecast or acceleration display when evidence gates fail.

### D. Performance and observer-integrity tests

- Long-session ring-buffer memory ceiling with multiple devices.
- Sampling and analytics CPU/latency budget under a representative fixture inventory.
- No unbounded task, worker or subprocess growth.
- No analytics writes or persistent telemetry artefacts.
- No polling escalation after bursts, anomaly classifications or repeated failures.
- Confirm ordinary sampling does not invoke SMART/NVMe commands.
- Code-path audit for all filesystem and subprocess interactions introduced by the increment.

### E. Required regression and release checks

- Full existing unittest suite.
- Ruff checks and compilation.
- Wheel and source-distribution build and installed-package smoke tests.
- Python 3.10–3.13 CI matrix, consistent with the current project baseline.
- Exact commit SHA and CI run recorded for each milestone acceptance.
- Live-host evidence recorded separately; CI alone cannot establish device/kernel behaviour or zero physical observer effect.

## 7. Explicit exclusions

The following are outside INC-008 and require a separate approved increment:

- Persistent history, SQLite or export services.
- A background daemon or system service.
- SMART/NVMe health polling or automated wear monitoring.
- Directory-level growth attribution or file-watcher integration.
- Benchmarking, synthetic workload generation or performance tuning.
- Automated remediation, cleanup, mount changes or device power management.
- Cross-machine aggregation, remote metrics and alert delivery.
- Machine-learning models or opaque anomaly detection.
- Claims of sequential/random I/O or write amplification unsupported by source data.

## 8. Delivery order and dependencies

1. M1 must establish trustworthy passive samples before calculations are added.
2. M2 consumes only validated samples and delivers deterministic deltas/rates/ratios.
3. M3 builds derivatives and forecasts only on top of qualified rolling rates.
4. M4 exposes the analytics in the TUI and completes overhead/observer-integrity acceptance.

Sprints may be batched where dependencies permit. Do not implement isolated fragments merely to claim activity; deliver coherent layers with their associated positive, negative, regression and performance tests.

## 9. Status ledger

| Milestone | Status | Evidence / outstanding work |
|---|---|---|
| M1 — Passive sampling foundation | Planned | Source audit, bounded sampler, stable identity and continuity tests not started. |
| M2 — Deltas, rates and ratios | Planned | Pure calculation engine and deterministic fixtures not started. |
| M3 — Derivatives and forecasts | Planned | Smoothing, acceleration, capacity forecasts and anomaly primitives not started. |
| M4 — Analytics UI and acceptance | Planned | Dedicated view, graphs, performance and live-host evidence not started. |

**Sprint status:** All ten sprints are planned; none is represented as implemented or tested.

## 10. Definition of done

INC-008 is complete only when:

- All four milestone exit gates pass.
- All ten sprints have criterion-level implementation and test evidence.
- Passive-observer invariants are verified by tests and code-path review.
- Memory, CPU and responsiveness overhead are measured and within recorded budgets.
- Mathematical outputs are deterministic, correctly dimensioned and qualified by data quality.
- UI tests and live-host acceptance pass; unavailable hardware coverage is explicitly disclosed.
- The full supported Python CI matrix, static checks and packaging checks pass against the exact accepted commit.
- Documentation and the roadmap accurately record delivered capability, evidence and limitations.
- No unresolved blocking correctness, safety, observer-effect or performance defect remains.

A green CI run, a plausible graph or a successful code inspection alone is not completion evidence.


## 11. Implementation and verification progress

**Current implementation state:** Active. This section records actual source changes separately from acceptance. The increment is not complete.

### Delivered source changes

- `disk_view/analytics.py`: bounded per-identity in-memory history (900 samples maximum), monotonic timestamp validation, counter-reset and filesystem-capacity discontinuity handling, median-smoothed throughput/IOPS and filesystem growth rates, read/write byte mix, device busy percentage, capacity acceleration, descriptive device-write/net-growth ratio, and qualified time-to-full estimates.
- `disk_view/disk_utils.py`: added `read_io_metrics()` using existing Linux sysfs block-stat counters (bytes, operations, cumulative read/write milliseconds, busy milliseconds and weighted I/O milliseconds); retained `read_io_counters()` as a compatibility projection. This reads kernel-exported counters and does not issue block-device I/O.
- `disk_view/disk_tui.py`: integrated analytics into the existing one-second block-counter sampling path; no second block-polling loop. Analytics samples every five seconds; filesystem metadata sampling is set to 15 seconds and continues even where a node has no block-counter telemetry. The screen reports sample freshness and marks observations stale after 30 seconds. Analytics identities incorporate kernel node identity plus serial/path and filesystem UUID hints; histories for removed identities are discarded. Added the dedicated analytics screen, `a` shortcut and command-palette action.
- `disk_view/disk_tui.tcss` and `disk_view/operation_screens.py`: added screen styling and keyboard/help guidance.
- `tests/test_analytics.py`: deterministic coverage for bounded history, monotonicity, throughput, IOPS, ratios, counter resets, growth, time-to-full, acceleration, smoothing/outliers, capacity changes across sparse samples, identity eviction and analytics-screen navigation.
- `tests/test_io_telemetry.py`: added sysfs operation-count, latency, busy-time and weighted-queue parsing coverage.
- `README.md`: documented the feature as in progress, its shortcut, sampling cadence and passive-observer limits.

### Startup and shutdown behaviour

1. The analytics engine is constructed in the TUI application's in-memory initialisation. It creates no file, directory, database, cache or service. The engine records at a five-second cadence, retaining at most 900 samples per identity (approximately 75 minutes) across at most 64 identities; filesystem capacity is admitted at no more than 15-second intervals, independently of block-counter availability. The oldest identity is evicted when the global identity ceiling is reached, with the currently selected identity sampled last to preserve its history.
2. Startup performs the existing storage inventory refresh. When the first successful inventory snapshot arrives, Disk View schedules the initial filesystem-capacity `statvfs` refresh. The existing one-second block-counter sampler is reused.
3. Capacity samples are admitted to analytics no more frequently than the configured 15-second interval, independently for every mounted filesystem node, even when block I/O counters are unavailable. Block counters continue at the existing one-second cadence; analytics records a five-second sample from that existing poll. No additional block polling path is created. Both run through existing Textual workers, not the UI event loop.
4. Press `a` on the topology screen to open analytics for the selected node. The view updates as ordinary telemetry arrives; early history is labelled as warming up. Press `Esc` or `q` to return.
5. The engine retains at most 900 samples per current identity. Removed identities are evicted. Exiting the application destroys the volatile history; restart begins with a fresh observation window. No boot-time replay or persistent telemetry restoration occurs.
6. Analytics itself does not invoke SMART/NVMe commands, trigger benchmarks, crawl directories, flush caches, call `sync`, or write to monitored storage. Existing device-health behaviour remains a separate pre-existing application path and is not used by the analytics engine.

### Current sprint ledger

| Sprint | Implementation status | Verification status |
|---|---|---|
| 1.1 — Source and semantics audit | Complete at source level; existing sysfs and `statvfs` paths reused | Automated CI verified; live-host source/semantics review open |
| 1.2 — Bounded in-memory sampling | Integrated into existing sampling lifecycle; 900 samples × 64 identities maximum | Cadence, identity and lifecycle tests passed CI; sustained resource profiling open |
| 1.3 — Counter continuity and data quality | Reset, monotonicity, missing-interval, capacity-change and identity-retention handling implemented | Deterministic tests passed CI |
| 2.1 — Delta and rate engine | Median-smoothed byte rates and IOPS implemented | Deterministic tests passed CI |
| 2.2 — Rolling windows and smoothing | 5m/15m/1h windows and median interval aggregation implemented | Window-boundary, outlier and series tests passed CI |
| 2.3 — Ratios and workload characterisation | Read/write byte mix, device busy, average read/write latency, average queue depth and descriptive write/net-growth ratio implemented | Ratio, latency, queue-depth and busy-time tests passed CI |
| 3.1 — Derivatives and acceleration | Median-smoothed two-half capacity acceleration with 120-second minimum history | Synthetic acceleration and insufficient-history tests passed CI |
| 3.2 — Time-to-capacity forecasts | Conditional time-to-full; no finite estimate for zero/negative growth | Positive/zero/negative and data-quality tests passed CI |
| 3.3 — Trend quality primitives | Data-quality gating and sustained write-intensity classifier implemented; descriptive only, never changes sampling or triggers actions | Synthetic baseline/change tests passed CI |
| 4.1 — Analytics view and navigation | Dedicated screen, `a` shortcut, command-palette entry, time selector and return navigation implemented | Textual screen/navigation tests passed CI |
| 4.2 — Graphs, summaries and explanation | Capacity and read/write throughput traces follow the 5m/15m/1h selection; labelled summaries and uncertainty text implemented | Series-window tests passed; the analytics view now uses a responsive metric/card hierarchy with 72/120-column render tests; real-terminal/SSH visual review remains open |
| 4.3 — Performance, observer effect and live host | Single sampler path, bounded buffers and no-persistent-store design implemented | CI no-file/no-subprocess checks passed; sustained CPU/memory profiling and genuine live-host acceptance outstanding |

### CI and acceptance evidence

The first CI attempts exposed a test-fixture interaction: eagerly sampling `statvfs` during application mount overwrote fixture capacity values. The startup path was corrected to defer that initial capacity read until the first successful inventory refresh. This preserves production boot-up seeding without mutating fixture state before inventory setup. A subsequent CI run exposed an incorrect expected boundary in the new windowed-series test; the test was corrected to match the documented trailing-window semantics.

**Verified intermediate baseline:** GitHub Actions run [#52722674336](https://github.com/zharia/disk_view/actions/runs/52722674336), exact head `6e346bb723922892461c1e2c6390dd7d244d1a97`, passed all **188 tests** on Python 3.10, 3.11, 3.12 and 3.13. This run includes the initial analytics engine, TUI screen, sampling cadence, and time-window/trace presentation before the subsequent workload-signal and window-boundary refinements.

**Verified analytical baseline:** run [#52723839907](https://github.com/zharia/disk_view/actions/runs/52723839907), exact head `42c7416ca4a185fc4297254e632a4e85f424d35d`, passed **191 tests** on Python 3.10–3.13, including read/write latency and average queue-depth calculations.

**Verified sampling integration:** run [#52725918003](https://github.com/zharia/disk_view/actions/runs/52725918003), exact head `df3c1aba165176fce22184e6d357d937fadb3454`, passed **195 tests** on Python 3.10–3.13. This includes the analytics UI navigation/time-window test, independent filesystem-growth sampling when block counters are unavailable, and the explicit 1s/5s/15s cadence assertions.

**Verified source checkpoint:** `6b9ec413c6f29e47540a608ba2dbe1acac55b218`. Exact-head GitHub Actions run [#52726056936](https://github.com/zharia/disk_view/actions/runs/52726056936) passed all four Python jobs and **195 tests per job**. It also passed compileall, Ruff (`E4,E7,E9,F`), wheel build and wheel-import smoke test. The selected-identity LRU refinement is included in this verified commit.

The latest verified source checkpoint is `6d66fa97581af05f4c45e60f8f1e0674195bec4c`; exact-head GitHub Actions run [#52727098927](https://github.com/zharia/disk_view/actions/runs/52727098927) passed all four Python jobs and **195 tests per job**, including sample-freshness reporting. The run also passed compileall, Ruff (`E4,E7,E9,F`), wheel build and wheel-import smoke test. The implementation evidence packet is [INC-008 M1–M4 implementation evidence](evidence/INC008-M1-M4-implementation.md). The feature implementation is automated-CI verified; do not mark the increment complete until the remaining sustained-resource and genuine live-host checks are completed.

**Remaining acceptance work:** verify the latest exact-head CI result; profile CPU/memory over a sustained session; review responsive analytics presentation; capture genuine host evidence using naturally occurring activity only. No synthetic disk workload is permitted.


### Analytics presentation rework — 30 December 2026

The first analytics screen exposed correct measurements but presented them as a single undifferentiated text listing. That presentation was inadequate for comparing activity, device response and filesystem behaviour. The screen has been reworked into:

- A selected-device identity and observation/freshness banner.
- Distinct capacity, read-throughput, write-throughput and filesystem-growth headline metrics.
- Paired I/O-throughput and device-response panels, separating rates/traces from latency, queue depth, busy time and workload signal.
- A filesystem allocation panel distinguishing used, available-to-user and reserved/unavailable capacity.
- A capacity-outlook panel that keeps growth, acceleration and conditional time-to-full together, with forecast qualification visible.
- A read-only methodology panel describing sources and limits without competing with the operational metrics.

Rich column layouts reflow within terminal width; the screen test renders the real dashboard at 72, 100 and 120 columns and rejects horizontal overflow. ASCII-only terminals retain an ASCII chart/bar fallback. This is automated layout evidence, not a substitute for a real terminal/SSH visual review. No analytics source, sampling cadence, persistent storage or storage-I/O behaviour was changed by the presentation work.


### System aggregate and per-device analytics — 30 December 2026

A second analytics level has been added. Press **A** on the topology screen for the system overview; press **a** on a selected node for detailed analytics. The aggregate screen shows:
- Read/write throughput totals and IOPS, with reporting coverage for each total.
- A combined read/write trend only where all included disk-class nodes have aligned valid intervals.
- One contribution card per Linux `disk`-class block node. Read/write bars share one absolute rate scale, so their lengths are comparable between devices; no independent per-card normalisation is used.
- Device busy time, queue depth and read/write latency alongside each device's own rate contribution.
- Mounted filesystem capacity totals deduplicated by filesystem UUID, falling back to source path, with used, available-to-user and reserved/unavailable capacity distinguished.
- The top mounted filesystems by utilisation.

The disk subtotal includes Linux nodes whose `lsblk` type is `disk`; partitions and mapper layers are not added to their parent disk totals. The filesystem subtotal is explicitly a sum of unique mounted filesystem identities, not raw physical-media capacity. Missing device data is reflected in coverage rather than silently treated as zero. No overall score is calculated; performance interpretation remains per device.

The overview reuses the existing 1-second block-counter poll and 5-second analytics admission. It creates no sampler, persistent history, benchmark, directory crawl or device interrogation. Screen refreshes are attached to the existing telemetry, `statvfs` and inventory completion paths.


### Device-local historical reference — 30 December 2026

The per-device detail view now compares the selected-window median read/write rate with the preceding available retained-history window for that same device. It shows the prior-window median, observed 95th percentile and percentage deviation. Comparison history is bounded by the existing in-memory 900-sample limit; for long selected windows the available preceding comparison window may be shorter and is labelled with its actual duration. At least 12 valid prior intervals are required. Until then the view says that the reference is warming up. These values describe observed behaviour, not advertised hardware capability. The aggregate device cards also show each disk's deviation from its own preceding median; they never compare one drive's quality against another's.
