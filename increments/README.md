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
| INC-006 | Restore and extend the visual disk layout | **Active — dedicated visualisation screen restored with free-space graphs; live visual review outstanding** |
| INC-007 | Terminal-native product polish | **In progress — implementation across all five milestones; 171 tests pass on Python 3.10–3.13; independent review and live-host acceptance outstanding** |
| INC-008 | Read-only storage analytics | **Active — implementation and 195-test Python 3.10–3.13 CI matrix verified; sustained resource profiling and live-host acceptance pending** |
| INC-009 | Filesystem identity and subvolume awareness | **Active — canonical cross-view identity, single-sample capacity, stacked-mount refusal, capacity-status propagation and analytics reporting verified on run 1020 (240 tests per Python version); mountinfo preservation, no-findmnt navigator roots (including unknown mounted filesystems), stacked-root refusal and capacity-status propagation passed run 1048 (245 tests on Python 3.10–3.13); live-host, terminal review and independent review outstanding** |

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

The latest INC-009 continuation propagates capacity failure reasons to block-node and partition views, gives every analytics filesystem projection its own canonical identity, and surfaces unavailable-capacity counts/reasons in the aggregate analytics panel. These changes passed [run 1020](https://github.com/zharia/disk_view/actions/runs/52958875815), with 240 tests on each of Python 3.10–3.13 and Ruff/compile/package checks passing. Live-host and terminal acceptance remain outstanding.

Latest INC-009 work also preserves mountinfo-derived Btrfs subvolume IDs when inventory metadata is partial, exposes `lsblk` mount points as conservative navigator roots when `findmnt` is unavailable, refuses scans rooted at stacked mount targets, and propagates precise capacity failures through topology and partition views. These changes passed run 1037, with 244 tests on each Python 3.10–3.13.

The latest cross-view refinement propagates the exact capacity observation failure through canonical filesystem, block-node and partition records; topology validation now displays the same reason. It also preserves mountinfo-derived subvolume IDs when inventory metadata is partial, retains `lsblk` mount roots when `findmnt` is unavailable, and refuses scans rooted at stacked mount targets. These final additions passed [run 1037](https://github.com/zharia/disk_view/actions/runs/52959987305), with 244 tests on each Python version.

The no-`findmnt` fallback now also retains a mounted block node whose filesystem type and UUID are both unknown. Its source path becomes an explicitly inferred identity; the navigator shows the mount root as unknown rather than dropping the mounted filesystem. Regression: `test_unknown_mounted_block_signature_remains_navigable_without_findmnt`. Commits: `e68e65ec28a10093b4b266afe903af1fef0bb09e`, `c23886e3ebf2d7d6b4b1578c98f0864c7db569a5`. The unknown-mounted-filesystem fallback passed run 1048, with 245 tests on each Python version.


A local read-only host evidence collector has been added at `scripts/inc009_host_audit.py` (commit `63a97011ccb3c453b3e0284e96fbede6eda41f7d`). Run it from the repository root with `python scripts/inc009_host_audit.py --output inc009-host-evidence.json`. It captures `lsblk`, `findmnt`, `/proc/self/mountinfo`, the application's canonical filesystem/member/capacity records, and read-only Btrfs filesystem/subvolume listings. It performs no mount or filesystem mutation, does not collect device serial numbers, writes the report with mode 0600, and never uploads it. The report still contains device paths, mount paths, UUIDs and subvolume names; review/redact before sharing. This automates evidence collection, not the interactive terminal review or acceptance decision. Exact-commit CI pending.
