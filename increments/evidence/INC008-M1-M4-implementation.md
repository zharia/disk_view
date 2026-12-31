# INC-008 implementation evidence

**Increment:** INC-008 — Read-only storage analytics  
**Implementation state:** Feature implementation and automated regression are in place. Live-host and sustained-resource acceptance remain open.  
**Verified code commit:** `6d66fa97581af05f4c45e60f8f1e0674195bec4c`  
**CI evidence:** [Run #52727098927](https://github.com/zharia/disk_view/actions/runs/52727098927) — all four Python jobs passed.

## 1. Requirement-to-implementation traceability

| Requirement | Implementation | Automated evidence | Status |
|---|---|---|---|
| Read-only block telemetry | `DeviceManager.read_io_metrics()` reads Linux sysfs `stat` counters; `read_io_counters()` remains a compatibility projection | `test_sysfs_metrics_include_operation_counts_and_busy_time`; existing malformed/missing source tests | Implemented; CI verified |
| Stable identity and bounded history | `AnalyticsEngine` uses per-identity deques, 900 samples each, 64 identities globally; selected node is sampled last | `test_history_is_bounded_and_volatile`; `test_total_identity_history_is_bounded_with_recent_use_eviction`; identity-retention test | Implemented; CI verified |
| No persistent analytics I/O | Analytics engine contains no filesystem or subprocess adapter; calculations use in-memory records | `test_analytics_calculation_never_opens_files`; sysfs parser test asserts the command runner is not called | Implemented; code-path reviewed |
| Monotonic sampling and counter discontinuity | `AnalyticsEngine.record()` rejects non-monotonic time and marks counter resets/missing intervals | `test_rejects_non_monotonic_timestamps`; `test_counter_reset_starts_a_new_valid_interval`; `test_missing_io_interval_breaks_rate_without_losing_capacity_sample` | Implemented; CI verified |
| Filesystem sampling independent of block counters | `DiskTuiApp._complete_io_sample()` records capacity observations for mounted inventory nodes even when the sysfs counter is unavailable | `test_filesystem_growth_is_sampled_without_block_io_counters` | Implemented; CI verified |
| Deltas, throughput and IOPS | `AnalyticsEngine.summary()` derives read/write byte rates and operation rates from cumulative counters | `test_throughput_iops_and_read_write_ratio`; `test_rate_series_returns_windowed_throughput` | Implemented; CI verified |
| Robust rates and rolling windows | Median aggregation of valid adjacent intervals; 5-minute, 15-minute and 1-hour selectable windows | `test_median_rate_suppresses_an_isolated_spike`; `test_series_respects_requested_window`; UI time-window test | Implemented; CI verified |
| Latency and queue depth | Read/write milliseconds per operation and weighted I/O milliseconds per elapsed millisecond | `test_average_latency_and_queue_depth`; sysfs parser test | Implemented; CI verified |
| Device busy percentage | Delta of cumulative I/O busy milliseconds over monotonic elapsed time | `test_device_busy_percentage_is_clamped_and_finite` | Implemented; CI verified |
| Capacity growth, acceleration and time-to-full | Median filesystem growth rate; two-half median-rate acceleration with a 120-second minimum; conditional available-space forecast | `test_filesystem_growth_and_time_to_full`; zero/negative-growth tests; sparse-capacity and acceleration tests | Implemented; CI verified |
| Workload ratios and change signal | Read/write byte mix; descriptive device-write/net-growth ratio; sustained write-intensity classifier | ratio and sustained-write classifier tests | Implemented; CI verified |
| UI and keyboard navigation | `AnalyticsScreen`, `a` shortcut, command-palette action, `Esc`/`q` return, time-window `Select`, ASCII-capable traces and sample-freshness/stale indication | `AnalyticsScreenTests.test_analytics_screen_opens_for_selected_node_and_returns`; monotonic freshness assertion | Implemented; CI verified |
| Startup and shutdown | Engine is created in application memory; first capacity refresh follows successful inventory; no persisted history or service | sampling cadence test and analytics UI lifecycle test | Implemented; automated lifecycle evidence; real-host boot/exit review open |

## 2. Sampling and boot-up contract

- Block counters are read through the existing one-second telemetry worker.
- Analytics admits one in-memory sample every five seconds; it does not create another polling loop.
- Filesystem capacity is refreshed through `statvfs` every 15 seconds and is not dependent on block-counter availability.
- The first filesystem-capacity sample is scheduled after the initial inventory succeeds, avoiding premature reads against incomplete topology.
- At most 900 samples are retained per identity and at most 64 identities per application session. The selected identity is sampled last to keep its history resident.
- Analytics history exists only in RAM. Application exit discards it; the next launch begins with an empty observation window.
- The analytics path does not write files, create a database/cache, run a benchmark, recursively scan directories, flush caches, invoke `sync`, or query SMART/NVMe.
- Existing device-health functionality is a separate pre-existing application path, not a dependency of the analytics engine.

## 3. Exact automated verification

**Run:** [#52726056936](https://github.com/zharia/disk_view/actions/runs/52726056936)  
**Head:** `6d66fa97581af05f4c45e60f8f1e0674195bec4c`

| Python | Result |
|---|---|
| 3.10 | Passed |
| 3.11 | Passed |
| 3.12 | Passed |
| 3.13 | Passed |

Each matrix job ran **195 tests** successfully and also passed:

- `python -m compileall -q disk_view tests`
- `ruff check --select E4,E7,E9,F disk_view tests`
- Wheel build and wheel import smoke test
- Full `python -m unittest discover -s tests -v`

The follow-on documentation commit does not alter executable code. Its exact-head CI run is tracked in the increment status ledger.

## 4. Acceptance still outstanding

Automated CI does not establish real device/kernel behaviour or the physical observer effect. The following work remains open and must not be implied complete:

1. Sustained-session CPU and memory profiling on a real Linux host with a representative multi-device inventory.
2. Real-host confirmation of startup inventory → first `statvfs` sample → steady sampling → clean exit.
3. Visual review of the analytics screen at narrow, medium and wide terminal sizes, including a real SSH/ASCII-only terminal.
4. Naturally occurring workload comparison against host-visible counters; do not manufacture disk writes or run benchmarks for acceptance.
5. Record actual distribution, kernel, Python, terminal, hardware, duration, overhead and any unavailable metric sources.

## 5. Interpretation limits

- Time-to-full is conditional on recent positive growth continuing; it is not a promise.
- Acceleration is suppressed until sufficient continuous history exists.
- The device-write/net-filesystem-growth ratio is descriptive, not write amplification.
- Queue depth and latency are derived from Linux cumulative block counters and may be unavailable for unsupported devices.
- No SMART/NVMe temperature, wear or media-error trend is collected by this increment.
- No file-level attribution or sequential/random workload classification is claimed.


## 6. Analytics screen presentation rework — 30 December 2026

The initial view placed all metrics in a single long text block. It exposed the numbers but did not establish a useful visual hierarchy between instantaneous device activity, device response, filesystem allocation and forecast interpretation. The screen has now been restructured into:

- A device identity and sample-freshness header, with the selected observation window and valid sample count.
- Headline metric cards for used capacity, read throughput, write throughput and net filesystem growth.
- Separate throughput and device-response panels, so rates and traces are not interleaved with latency, queue depth, device busy percentage and workload signal.
- A capacity composition bar and table that distinguish used, available-to-user and reserved/unavailable space.
- A forecast panel that exposes its qualification and confidence alongside growth and acceleration.
- A concise methodology panel that states the read-only sources and interpretation limits.

The screen uses Rich panels, tables and adaptive columns; narrow terminals can stack the paired sections. ASCII-only terminals use ASCII chart and capacity-bar glyphs. The analytics screen test now renders the actual view at 72, 100 and 120 columns and verifies the content hierarchy and absence of horizontal overflow.

**Scope invariant:** this was a presentation-only change. It does not add a sampler, change the 1-second/5-second/15-second cadence, persist history, initiate disk I/O, run benchmarks, crawl directories or add SMART/NVMe queries.

**Still outstanding:** real terminal and SSH/ASCII visual acceptance, sustained CPU/memory profiling, and naturally occurring live-host comparison remain open. Automated rendering tests cannot establish the real-host acceptance criteria.


## 7. Aggregate and per-device analytics — 30 December 2026

The analytics experience now has two entry points:

- **System overview (`A`):** aggregates read/write throughput and IOPS across Linux `disk`-class block nodes; shows a combined trend only for aligned valid intervals; compares each disk's read/write contribution using bars on one common absolute rate scale; and summarises unique mounted filesystem capacity.
- **Device detail (`a`):** retains the selected-node drill-down for its own throughput, IOPS, latency, queue depth, busy time, capacity dynamics and forecast.

Aggregation safeguards:
- Only nodes with `node_type == "disk"` contribute to the block-device subtotal. Partition and mapped-layer counters are not added to their parent device totals.
- Aggregate totals report the count of disks with valid measurements. Missing metrics are not converted to zero.
- Mounted filesystem capacities are deduplicated by filesystem UUID, falling back to source path; capacity totals are labelled as mounted-filesystem totals, never raw media capacity.
- No universal performance score is calculated. Throughput contributions can be summed; quality and performance comparisons remain device-specific.

The system overview refreshes through the existing I/O, filesystem-capacity and inventory callbacks. Sampling cadence and the read-only observer contract are unchanged. Dedicated regression tests exercise parent/partition non-double-counting, duplicate filesystem identities, aggregate arithmetic, terminal widths and navigation from system overview to device detail.


## 8. Device-local historical references — 30 December 2026

Each device detail view now presents its current selected-window median read/write rate against its own preceding retained-history window. The reference shows prior median, observed P95 and percentage deviation. The comparison requires at least 12 valid prior intervals and reports warming/insufficient history until the gate is met. The available preceding window is bounded by the 900-sample in-memory history and its actual duration is shown. The P95 is an observed historical envelope, not a hardware maximum or rating. Aggregate device cards show the same per-device deviation labels; no cross-device performance score or shared baseline is calculated.


Reference verification: `DeviceLocalReferenceTests` proves independent baselines and deviation calculations for two devices with different rate histories, and verifies that no comparison is reported until a preceding window exists.


Aggregate missing-counter handling: read and write IOPS now retain independent reporting counts; device traffic share is withheld unless both read and write throughput are available for that device. `SystemAnalyticsOverviewTests.test_missing_counters_keep_independent_coverage_and_no_share` asserts these incomplete-data states explicitly.
