# Disk View roadmap

## 1.0 production-readiness target

The [Disk View 1.0 Golden Path](../docs/RELEASE-1.0-PLAN.md) is the authoritative release plan. The increments below record feature delivery, not production acceptance. The 1.0 plan governs remaining work, release gates, live-host validation, installation/update support, licensing, packaging and release evidence.

## Product direction

Evolve Disk View from a compact disk-and-partition TUI into a dependable **storage inspection and management console** for Linux. It should remain fast, legible over SSH, and useful without elevated privileges. The roadmap separates correcting today's implementation from adding new intelligence and management capabilities.

## Delivery sequence

| Order | Increment | Outcome | Exit milestone |
|---|---|---|---|
| 1 | [INC-001 — Correctness and reliability](INC-001-correctness.md) | Existing information and actions are accurate, resilient, and testable. | Existing workflows behave correctly under empty, unusual, refreshed, mounted, and failing conditions. |
| 2 | [INC-002 — Storage topology and intelligence](INC-002-storage-model.md) | The app represents the Linux storage stack and reports optional health without blocking discovery. | Device, partition, layer, filesystem, and mount relationships are represented without silently dropping unknown types. |
| 3 | [INC-003 — Interaction and overview](INC-003-interaction.md) | The TUI makes storage state and navigation substantially clearer. | Overview and detail workflows work across terminal sizes and keyboard-only operation. |
| 4 | [INC-004 — Filesystem usage analysis](INC-004-usage-analysis.md) | Users can find where mounted filesystem capacity is being consumed. | An efficient, cancellable directory-usage view reports meaningful sizes and respects permission boundaries. |
| 5 | [INC-005 — Advanced and safe operations](INC-005-advanced-operations.md) | Selected storage operations are available through explicit, guarded workflows. | High-impact actions are gated, accurately reported, and never implied by read-only inspection. |
| 6 | [INC-006 — Restore the visual disk layout](INC-006-visual-layout.md) | A dedicated disk visualisation screen presents physical disks, partitions, capacity and live activity separately from topology navigation. | Automated regression passes; live-host visual and telemetry acceptance remains required. |
| 7 | [INC-007 — Terminal-native product polish](INC-007-terminal-product-polish.md) | A cohesive, keyboard-first storage instrument with refined visual language, information architecture, telemetry, command discovery and terminal resilience. | Five milestone gates pass, including genuine live-terminal acceptance and updated release documentation. |
| 8 | [INC-008 — Read-only storage analytics](INC-008-read-only-storage-analytics.md) | A passive, in-memory analytical layer explains storage deltas, rates, ratios, acceleration and conditional capacity forecasts. | Four milestone gates pass, including mathematical correctness, bounded resource use, no-write/observer-integrity tests and live-host acceptance. |

## Milestones

### M0 — Baseline correctness
INC-001 is complete and M0 has passed. The Linux CI matrix (Python 3.10–3.13) verifies dependency installation, application compilation, the regression suite, read-only host inventory discovery, and empty-inventory TUI behaviour. The app must not crash on an empty device list, misstate capacity, lose selection unpredictably, or claim an operation succeeded when observed system state disagrees.

### M1 — Trustworthy storage inventory
INC-002 is complete and M1 has passed. Inventory derives from structured system interfaces, represents layered devices and mount instances, and degrades gracefully when optional utilities or permissions are absent. The Python 3.10–3.13 CI matrix passed all 44 tests.

### M2 — Usable storage console
INC-003 is complete and M2 has passed. The Textual interface now provides a responsive storage overview, searchable and sortable topology explorer, node details, and opt-in device-health inspection. Initial discovery and subsequent refresh/health operations run in background workers. The Python 3.10–3.13 CI matrix passed all 47 tests.

### M3 — Actionable capacity insight
INC-004 is complete and M3 has passed. The on-demand TUI scanner reports apparent and allocated sizes, respects nested mount boundaries, avoids symlink traversal, de-duplicates hard links, and supports live progress, cancellation and bounded scans. The Python 3.10–3.13 CI matrix passed all 55 tests.

### M4 — Controlled storage management
INC-005 is complete and M4 has passed. Disk View provides confirmed mount/unmount, verified removable-device power-off, identifier clipboard support, file-manager handoff and read-only kernel diagnostics. Filesystem maintenance remains deferred behind a separate approval gate. The Python 3.10–3.13 CI matrix passed all 66 tests.

### M5 — Dedicated disk visualisation
INC-006 restores the visual disk layout as a separate full-screen experience with independent filtering/sorting, explicit used/free graphs and live filesystem/block-I/O telemetry. Automated regression is recorded in the 1.0 plan; live-host rendering and telemetry acceptance remain outstanding.

### M6 — Terminal-native product polish
INC-007 is **in progress** across all five milestones. Shared semantic styling, grouped storage details, five-minute read/write traces, inventory/health change awareness, contextual command palette/help, stable-identity previous selection, ASCII fallback, and responsive/performance regressions are implemented. Exact-commit CI run [#633](https://github.com/zharia/disk_view/actions/runs/52712863375) passed 171 regression tests on Python 3.10–3.13 plus packaging, installation and dependency-audit gates. The increment still requires remaining focus/terminal matrices, complete degraded-state and performance review, an independent second-party review, and genuine live-host acceptance. Its eighteen sprints and safety gates remain authoritative; no milestone or increment completion is claimed. It contributes to 1.0 workstream W2 and does not authorise new destructive storage capabilities.

### M7 — Read-only storage analytics
INC-008 is **active**. The passive analytics engine, sysfs byte/operation/latency/busy/weighted-queue counters, bounded in-memory history, median-smoothed rates, read/write mix, average read/write latency, average queue depth, filesystem growth, acceleration, conditional time-to-full, sustained-write trend classification, selected-window capacity/I/O traces, dedicated per-device analytics and separate aggregate system overview are implemented. The aggregate view sums disk-class block counters without adding partitions or mapped layers to parent-disk totals, deduplicates mounted filesystem capacity, shows common-scale per-device contribution bars, and preserves per-device detailed response metrics. Exact-head CI run [#52727098927](https://github.com/zharia/disk_view/actions/runs/52727098927) passed 195 tests on Python 3.10–3.13, along with compileall, Ruff, wheel build and wheel-import smoke test. The analytics view also reports sample freshness and marks observations stale after 30 seconds. Sustained resource profiling and genuine live-host observer-integrity acceptance remain outstanding. The increment prohibits persistent telemetry, benchmarks, directory crawling, analytics-triggered SMART/NVMe polling and feedback-triggered sampling. See [INC-008](INC-008-read-only-storage-analytics.md) and the [M1–M4 implementation evidence packet](evidence/INC008-M1-M4-implementation.md) for criterion traceability and remaining host acceptance. No milestone or increment completion is claimed.

## Cross-cutting quality gates

- **Correctness:** displayed values have documented meanings and consistent units.
- **Resilience:** missing commands, permissions, device changes, malformed output, and timeouts do not crash the TUI.
- **Safety:** discovery is read-only; operations are explicit; no automatic formatting, repair, wiping, or partition changes.
- **Responsiveness:** slow external commands do not freeze navigation or prevent cancellation/quit.
- **Portability:** unit conversions follow explicit source-API contracts (not assumed hardware sector sizes), and unfamiliar filesystem types are not silently filtered out.
- **Testability:** parsing and domain logic have fixture-driven tests; subprocess boundaries are mocked; host integration tests are explicitly gated.
- **Documentation:** user-visible behaviour, dependencies, key bindings, and limitations remain accurate.

## Post-audit quality gate

The cross-increment hardening pass is complete. CI now passes **100 tests** on Python 3.10–3.13, runs selected Ruff static checks, builds wheel and source distributions, and smoke-imports the built wheel. The original M0–M4 test counts above remain historical milestone records; the post-audit matrix is the current cross-increment verification baseline. See [AUDIT-INC-001-005.md](AUDIT-INC-001-005.md) for resolved findings and residual environment limitations.

## Scope discipline

The original five capability increments have been delivered, with INC-006 and INC-007 tracking the visualisation and product-polish work. The post-delivery hardening audit is closed. INC-008 is a separately scoped, passive analytics increment; it does not authorise persistent telemetry, synthetic I/O, automated device interrogation or new storage-management operations. Filesystem repair, formatting, partitioning, RAID/LVM mutation and encryption changes remain behind an independent safety/design approval gate.
