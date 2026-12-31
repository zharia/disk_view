# Development increments

This directory is the working plan for Disk View. It records the agreed sequence, milestone outcomes, sprint-sized work packages, acceptance criteria, and material decisions.

## Delivery principles

1. **Correctness before capability.** Fix inaccurate information, unsafe assumptions, and unreliable interactions before adding features.
2. **Read-only by default.** Discovery and inspection never modify storage. Mutating operations remain explicit, separately confirmed, and verifiable.
3. **Preserve the lightweight TUI.** Textual remains the interaction foundation; new dependencies require a clear benefit.
4. **Model storage faithfully.** Distinguish physical devices, partition tables, block-device layers, filesystems, and mount instances. Do not hide unfamiliar storage merely because it is not yet understood.
5. **Test without modifying the host.** Core logic uses fixtures and mocked system commands; ordinary tests require neither real disks nor privileges.
6. **Demonstrable delivery.** Each sprint ends with a coherent, testable result. Update this plan as evidence and scope change.

## Planning vocabulary

- **Increment:** a coherent body of product capability with a measurable outcome.
- **Milestone:** a release-quality checkpoint within or across increments.
- **Sprint:** a bounded implementation package with explicit outputs and acceptance criteria.

Sprint labels indicate order, not fixed calendar duration. Split oversized work rather than weakening acceptance criteria.

## 1.0 release target

The authoritative production-readiness programme is [Disk View 1.0 — Golden Path to Production](../docs/RELEASE-1.0-PLAN.md). It supersedes this increment index as the source of release gates and acceptance status. Increment completion records feature delivery; it does not by itself establish 1.0 readiness.

## Current status

| Increment | Theme | Status |
|---|---|---|
| INC-001 | Correctness and reliability of existing behaviour | **Complete — M0 passed** |
| INC-002 | Storage topology and trustworthy device/filesystem intelligence | **Complete — M1 passed** |
| INC-003 | TUI interaction and storage overview | **Complete — M2 passed** |
| INC-004 | Filesystem usage analysis | **Complete — M3 passed** |
| INC-005 | Safe, advanced storage operations | **Complete — M4 passed** |
| INC-006 | Restore and extend the visual disk layout | **Active — dedicated visualisation screen restored with free-space graphs; live visual usage scan completeness and responsive usage-screen improvements passed run 1097 (252 tests per Python 3.10–3.13); live-host, terminal review and independent review outstanding** |
| INC-007 | Terminal-native product polish | **In progress — implementation across all five milestones; 171 tests pass on Python 3.10–3.13; independent review and live-host acceptance outstanding** |
| INC-008 | Read-only storage analytics | **Active — implementation and 195-test Python 3.10–3.13 CI matrix verified; sustained resource profiling and live-host acceptance pending** |
| INC-009 | Filesystem identity and subvolume awareness | **Active — canonical cross-view identity, single-sample capacity, stacked-mount refusal, capacity-status propagation and analytics reporting verified on run 1020 (240 tests per Python version); mountinfo preservation, no-findmnt navigator roots (including unknown mounted filesystems), stacked-root refusal and capacity-status propagation passed run 1048 (245 tests on Python 3.10–3.13); live-host, terminal review and independent review outstanding** |
| INC-010 | Filesystem activity and growth monitoring | **Active — implementation and corrected Linux host acceptance delivered: run 1282 passed 279 tests across Python 3.10–3.13; live VFS attribution, five-run overhead measurement, direct-I/O/mmap, single-/multi-device Btrfs, same-device bind mount inside the selected root, 10,000-file scan and TUI lifecycle tests passed. Independent review, manual target-node review and inode-generation limitation remain open. A dedicated Ubuntu 22.04/24.04 host-acceptance matrix has been added. Run 1305 passed Btrfs and large-tree probes but exposed legacy bpftrace CLI incompatibility; a compatibility fallback is now under test** |

See the [roadmap](ROADMAP.md), [engineering audit](AUDIT-INC-001-005.md), and individual increment plans in this directory.

[INC-009 — Filesystem Identity and Subvolume Awareness](INC-009-filesystem-identity-subvolume-awareness.md) is the active scoped storage-model increment. It addresses canonical filesystem identity (including multi-device Btrfs), explicit mount/subvolume relationships, a filesystem-oriented navigation model, subvolume-aware usage-root selection, and correct capacity/accounting semantics. Implementation includes canonical UUID-based reconciliation, Btrfs subvolume metadata, a separate filesystem navigator and explicit usage-root selection. The earlier exact-commit run 906 passed the Python 3.10–3.13 matrix. Subsequent work moved capacity refresh to canonical filesystem records, hardened ambiguous source/UUID reconciliation, and invalidated stale capacity observations when statvfs sampling fails; the filesystem navigator now displays capacity-observation status, and canonical records retain the lsblk mount-point fallback when findmnt is unavailable and block membership is unambiguous. The cross-view identity, topology, visualisation and analytics changes passed the four-version 234-test matrix on run 989; the accompanying documentation passed run 992. The latest continuation removes duplicate statvfs sampling from legacy partition projection and refuses stacked mount targets during nested Btrfs scans; both changes passed the four-version 237-test matrix on run 997. Live single-/multi-device Btrfs validation, terminal visual review and independent review remain outstanding. Optional unmounted-subvolume discovery and filesystem-wide capacity semantics are implemented. INC-006 restores the original visual disk layout on the hardened storage model. [INC-007 — Terminal-native product polish](INC-007-terminal-product-polish.md) is the current scoped product-quality programme. It contributes directly to 1.0 workstream W2; no milestone or increment completion is claimed. [INC-008 — Read-only storage analytics](INC-008-read-only-storage-analytics.md) is the active follow-on capability increment. Its analytics engine, passive sysfs metrics, dedicated TUI screen and deterministic regression tests have been committed. It adds deltas, rates, ratios, acceleration and cautious capacity forecasts using bounded in-memory telemetry only. Exact-commit CI, resource profiling and live-host acceptance remain pending. It explicitly prohibits persistent analytics writes, benchmarks, directory crawling, analytics-triggered SMART/NVMe polling and feedback-triggered sampling. See its [implementation evidence packet](evidence/INC008-M1-M4-implementation.md) for criterion/source/test/CI traceability and outstanding host acceptance.

**Post-delivery audit:** The cross-increment findings AUD-001 through AUD-007 have been resolved and regression-tested. The INC-006 CI matrix passes 113 tests on Python 3.10–3.13, runs Ruff static checks, and builds/import-tests wheel and source distributions. Mount, unmount and power-off remain mocked in automated tests by design; no physical storage mutation is claimed. See the audit closure record for exact evidence and residual limitations.

## Evidence and quality assurance

All increments, milestones and sprints must follow the [Quality and completeness assurance protocol](../docs/QUALITY-ASSURANCE-PROTOCOL.md). A code change or passing CI run alone does not establish completeness. Completion claims require criterion-level traceability, exact commit identity, positive and negative tests, matching CI evidence, and genuine host acceptance where applicable.

## Working conventions

- Keep this index and the relevant increment document current as work proceeds.
- At sprint start, mark its status and record dependencies or scope changes.
- At completion, record implementation references, tests, outcomes, and known limitations.
- An increment is complete only when its acceptance criteria and milestone gate pass.
- Do not silently expand scope; place new work in a later sprint or record an explicit plan change.
- Prefer focused commits on the existing default branch unless a separate branch is explicitly authorised.

## Status vocabulary

- **Planned:** scoped but not started.
- **Active:** implementation underway.
- **Blocked:** waiting on a named dependency.
- **Complete:** acceptance criteria satisfied and evidence recorded.
- **Deferred:** intentionally moved out of the current sequence.

## INC-009 latest evidence

INC-009 now has CI-verified canonical cross-view identity, filesystem-wide capacity sampling, precise capacity-failure propagation, analytics deduplication and unavailable-capacity reporting. The scanner preserves mountinfo-derived Btrfs subvolume IDs, refuses ambiguous stacked mount targets (including the selected root), and the filesystem navigator retains `lsblk` mount roots when `findmnt` is unavailable, including unknown mounted block signatures.

Latest filesystem-usage implementation: `73af44f6d4d2af24e657d685a17f75f768cef017`. [CI run 1097](https://github.com/zharia/disk_view/actions/runs/52974719818) passed on Python 3.10–3.13, 252 tests per version, with static checks, compilation and package checks successful. The earlier host-evidence collector remains verified by run 1055.

Local host evidence can be collected with `python scripts/inc009_host_audit.py --output inc009-host-evidence.json`. The collector is read-only, writes locally with mode 0600 and never uploads. Its report contains device paths, mount paths, UUIDs and subvolume names; review/redact before sharing.

Still outstanding: actual single- and multi-device Btrfs host acceptance, terminal visual review, independent review and final criterion-ledger closure. INC-009 remains Active.

[INC-010 — Filesystem Activity and Growth Monitoring](INC-010-filesystem-activity-and-growth-monitoring.md) is the active observability increment. Initial code now supplies per-file size-growth sampling from live file-level I/O observation, defines filesystem-scoped file identity and Btrfs accounting constraints, and scopes opt-in bounded history, optional Linux eBPF observation, process attribution, rankings, trends and guarded capacity forecasts. Growth-only operation is deliberately useful without eBPF or elevated privileges; kernel-level activity observation remains optional and must report its semantics, limitations and overhead.

INC-010 implementation and Linux host acceptance are delivered, with remaining external gates recorded rather than misrepresented as complete. The usage-tree g action opens opt-in per-file growth history; s samples, p pauses/resumes sampling and a toggles filesystem-filtered bpftrace VFS observation after a complete inventory. Tracepoints are preferred with kprobe fallback; only selected-filesystem events are emitted, and the UI retains only inventoried file identities. The sampler excludes symlinks, nested mountpoints and nested Btrfs subvolume roots (inode 256), reports excluded subvolumes, deduplicates hard links and records only complete inventories. Monitoring history is memory-only and bounded. Exact-commit run 1282 passed 279 tests on Python 3.10–3.13. Corrected live host acceptance passed for VFS attribution, direct-I/O/mmap, single-/multi-device Btrfs, a same-device bind mount inside the selected root and repeated 10,000-file scans. Five-run buffered-I/O medians were 10.0 ms without tracing and 10.2 ms with tracing (ratio 1.019); the 10,000-file scan median was 52.9 ms. Independent review, manual target-node review and inode-generation handling remain open. A dedicated Ubuntu 22.04/24.04 host-acceptance matrix has been added. Run 1305 passed Btrfs and large-tree probes but exposed legacy bpftrace CLI incompatibility; a compatibility fallback is now under test. See [INC-010 section 12](INC-010-filesystem-activity-and-growth-monitoring.md#12-implementation-progress-2027-01-01).

The filesystem usage screen's fixed 50,000-entry ceiling has been removed. Directory enumeration streams and reports live counts and apparent/allocated byte totals; symlinks are visible but not followed; directory-tree branches are populated lazily. The responsive usage view surfaces final totals, elapsed time, excluded mountpoints, unreadable paths and partial-result status. Final usage implementation `73af44f6d4d2af24e657d685a17f75f768cef017` passed exact-commit CI run 1097: all 252 tests on Python 3.10–3.13, plus static checks, compilation and packaging. See [evidence section 12](evidence/INC009-implementation.md#12-filesystem-usage-scan-completeness-and-presentation).

A subsequent live terminal launch exposed a Textual structural tree-node payload being treated as a storage ID. The highlight handler, expanded-node restoration and tree-node ID map now reject non-string/unknown payloads through a shared validator. Regression coverage: `tests/test_tree_node_payloads.py`. Implementation `efbf0c7b442c64851cce1b2a975ee2ed5d72e1f0`; tests `3e34f06ebcdf1180c1247c050dcdd8e9108a7202`. Exact-commit CI is pending, and the interactive review must be repeated after installation.
