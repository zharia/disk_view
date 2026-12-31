# INC-009 — Filesystem Identity and Subvolume Awareness

**Status:** Implementation in progress; canonical cross-view, capacity freshness, stacked-mount refusal, no-findmnt fallback and capacity-status propagation are CI-verified through run 1048; usage scan completeness and responsive screen improvements are CI-verified through run 1097 (252 tests on Python 3.10–3.13); live-host, terminal and independent review acceptance outstanding  
**Depends on:** INC-002 (storage inventory and filesystem reconciliation); INC-004 (filesystem usage scanner); INC-008 (analytics semantics)  
**Priority:** Correctness and storage-model integrity  
**Scope owner:** Disk View storage model

## 1. Objective

Make Disk View represent filesystems, their constituent storage devices, subvolumes, and Linux mount instances accurately and independently of the block-device tree.

The immediate motivating case is Btrfs: a single filesystem can span multiple block devices, contain many subvolumes, and expose those subvolumes through distinct mount instances (for example, `/`, `/home`, and snapshots). These are not separate partitions or independent filesystems. Conversely, a mount point is not itself a filesystem identity, and a filesystem's capacity is not a per-subvolume usage measurement.

This increment establishes a coherent filesystem identity model and carries that distinction through discovery, navigation, usage analysis, capacity reporting and analytics. It must improve Btrfs support without degrading ext4, XFS, F2FS, device-mapper, LVM, RAID, removable storage or unfamiliar filesystem handling.

## 2. Problem statement

The existing application has useful but incomplete distinctions between `StorageNode`, `FilesystemInfo` and `MountInstance`. The current reconciliation and usage paths nevertheless leave several gaps:

- Btrfs filesystem identity can be inferred from mount `major:minor`, which is not a canonical identity for a multi-device filesystem.
- A filesystem may be backed by multiple block-device members; it must not be duplicated or fragmented merely because it has multiple sources.
- A filesystem may have many subvolumes and many mount instances. These relationships are not represented as a first-class navigable filesystem hierarchy.
- The usage explorer chooses a mounted root from a selected storage node. It does not let the user choose among distinct subvolume mount roots when several belong to the same filesystem.
- Filesystem-wide capacity, directory/subvolume apparent and allocated sizes, and physical device consumption are different measurements. They must not be presented as interchangeable.
- Snapshots, reflinks and copy-on-write sharing can make the sum of per-subvolume allocated sizes exceed unique physical consumption.

INC-009 resolves these model and presentation ambiguities. It is not a general filesystem maintenance increment.

## 3. Core domain model and invariants

The implementation must preserve the following entities and relationships.

| Entity | Meaning | Identity / cardinality |
|---|---|---|
| Storage node | A physical or virtual block-layer object discovered through the existing block inventory | Existing block identity; may back zero or more filesystems |
| Filesystem | A mounted or discovered filesystem instance with its own filesystem identity and capacity | Canonical filesystem UUID where available; explicit non-UUID fallback with provenance |
| Filesystem member | A block-device/source relationship contributing to a filesystem | Many-to-many; one Btrfs filesystem may have multiple members |
| Subvolume | A filesystem-internal Btrfs namespace/root | Filesystem identity + subvolume ID; not a block device or partition |
| Mount instance | A Linux mount-table entry exposing a filesystem root at a target path | Mount namespace observation; may expose a subvolume |
| Directory | A path within a mounted root | Scoped to the selected mount/subvolume scan |

### Required invariants

1. **No category conflation.** Subvolumes and mount instances must never be represented as partitions or physical/virtual block-device nodes.
2. **Canonical identity first.** Filesystem UUID is the preferred stable identity when available. Source path, device number and mount target are fallback evidence, not silently equivalent identities.
3. **Identity provenance.** The model must distinguish confirmed UUID identity from inferred or unresolved identity. Unknown identity must remain unknown rather than being fabricated.
4. **Multi-device integrity.** Multiple member devices and source paths belonging to one filesystem resolve to one filesystem record, with all known member relationships retained.
5. **Mount multiplicity.** Multiple mount instances of one filesystem do not create duplicate filesystem capacity totals.
6. **Subvolume identity.** A Btrfs subvolume is identified within its filesystem by its subvolume ID. Its mount target and mount root are separate attributes.
7. **No false physical accounting.** Summed directory or subvolume allocated bytes must not be labelled unique physical bytes consumed.
8. **Graceful degradation.** Missing utilities, permissions, unsupported filesystem features and incomplete metadata produce explicit unavailable/partial states; basic inventory remains usable.
9. **Read-only discovery.** Discovery and browsing must not mount, unmount, create, delete, snapshot, balance, scrub or otherwise mutate filesystems.
10. **Existing topology remains valid.** The block-device topology continues to describe block layers. Filesystem relationships are linked to it, not forced into it.

## 4. Scope

### In scope

- Canonical filesystem identity and identity provenance, with explicit support for multi-device Btrfs.
- Reconciliation of filesystem records, member devices, subvolumes and mount instances.
- A distinct filesystem/subvolume hierarchy or equivalent clearly separated navigation surface linked to the existing block topology.
- Explicit selection of a mounted Btrfs subvolume as the root of a directory-usage scan.
- Filesystem-wide capacity deduplication and clearly labelled directory/subvolume measurements.
- Consistent semantics in overview, visualisation and analytics views.
- Deterministic fixture-based tests, including positive and negative cases for Btrfs and non-Btrfs filesystems.
- Documentation of limitations, identity confidence and measurement semantics.

### Out of scope

- Creating, deleting, renaming, nesting, snapshotting or restoring Btrfs subvolumes.
- Mounting or unmounting individual subvolumes as a new operational feature.
- Btrfs quota-group (qgroup) configuration or quota management.
- Claiming exact unique physical extent consumption per subvolume.
- Filesystem repair, scrub, balance, defragmentation, compression changes or other maintenance operations.
- Partitioning, formatting, RAID reconfiguration or device replacement.
- A general rewrite of the block-device topology or a new storage backend.
- Persistent telemetry, directory-scan history or background crawling.
- Mandatory dependency on the `btrfs` command for ordinary storage inventory.

## 5. Milestones and sprints

Milestones are sequential quality gates. Sprint labels indicate order, not calendar duration. A milestone is not complete merely because its code has been committed; its acceptance evidence must be recorded.

### M1 — Canonical filesystem identity

**Outcome:** A filesystem is represented once by its best available identity, even when it has multiple member devices or mount sources.

**Sprint 1.1 — Identity-source audit**
- Audit existing `lsblk`, `blkid`, `findmnt`, sysfs and mountinfo collection paths.
- Record which sources provide filesystem UUID, filesystem type, source/member paths, mount target, mount root, mount options and Btrfs metadata on supported util-linux versions.
- Define precedence, conflict handling and provenance for each identity field.
- Confirm behaviour where tools are absent, return partial output, or report conflicting values.

**Sprint 1.2 — Filesystem identity model**
- Introduce or refine a typed filesystem identity representation.
- Prefer canonical filesystem UUID; retain a typed fallback identity and its evidence when UUID is unavailable.
- Avoid treating `major:minor`, source path, label or mount target alone as a globally canonical identity.
- Preserve all known source/member relationships.
- Ensure filesystem records remain distinct from `StorageNode` records.

**Sprint 1.3 — Multi-device reconciliation**
- Reconcile multiple Btrfs member devices and source aliases to one filesystem record when supported evidence confirms common identity.
- Detect and surface contradictory UUID/type/source evidence rather than silently merging unrelated filesystems.
- Deduplicate filesystem-wide capacity by canonical identity.
- Preserve existing non-Btrfs reconciliation behaviour.

**M1 acceptance gate**
- [ ] One multi-device Btrfs filesystem resolves to one filesystem identity with all discovered members retained.
- [ ] Distinct filesystems remain distinct even when labels or mount targets are similar.
- [ ] UUID-confirmed and fallback/inferred identities are distinguishable.
- [ ] Conflicting or missing identity evidence is represented explicitly.
- [ ] Existing ext4/XFS and block-topology fixtures remain correct.
- [ ] Tests cover missing `blkid`, partial `findmnt`, aliases and reordered discovery output.

### M2 — Mount and subvolume reconciliation

**Outcome:** Every mount instance is represented explicitly and, where evidence permits, associated with its filesystem and Btrfs subvolume.

**Sprint 2.1 — Mount-instance metadata**
- Model filesystem UUID/identity reference, source/member evidence, filesystem type, target, mount root, mount options and mount ID separately.
- Parse mountinfo escaping correctly and retain namespace-specific mount identity.
- Keep the mount target distinct from the filesystem's source and internal root.

**Sprint 2.2 — Btrfs subvolume metadata**
- Parse `subvolid` and `subvol` mount metadata without assuming either is always present.
- Associate subvolume IDs with their parent filesystem identity.
- Treat subvolume IDs as filesystem-scoped identifiers.
- Do not infer that different mount IDs imply different filesystems or that equal device numbers prove filesystem identity.

**Sprint 2.3 — Optional subvolume discovery**
- Evaluate a read-only `btrfs subvolume list` integration for discovering unmounted subvolumes.
- Keep this capability optional and independently reportable; ordinary inventory must work when the utility is absent or access is denied.
- Clearly distinguish discovered-but-unmounted subvolumes from currently mounted subvolume instances.
- Bound command execution and parse failures; do not run privileged commands or mutate state.

**M2 acceptance gate**
- [ ] Multiple mount instances of one filesystem remain separate mount records.
- [ ] Btrfs mount instances are associated with the correct filesystem and subvolume when metadata is available.
- [ ] A subvolume ID is never treated as globally unique outside its filesystem.
- [ ] Bind mounts and repeated mounts do not create duplicate filesystem or subvolume identities.
- [ ] Missing or malformed metadata degrades explicitly without breaking inventory.
- [ ] Optional unmounted-subvolume discovery is covered by fixtures and can be unavailable without failing core discovery.

### M3 — Filesystem hierarchy and topology integration

**Outcome:** Users can understand filesystem structure without confusing it with block topology.

**Sprint 3.1 — Relationship model**
- Link filesystem records to all known backing/member `StorageNode` identifiers.
- Link mount instances and subvolumes to their filesystem record.
- Represent unresolved backing relationships explicitly.
- Preserve the existing block topology as the authoritative view of block-layer parent/child relationships.

**Sprint 3.2 — Filesystem navigation**
- Add a filesystem-oriented view or clearly separated section that groups mount instances and Btrfs subvolumes under their filesystem.
- Expose backing-device relationships without duplicating block nodes as filesystem children.
- Make mounted, unmounted, unresolved and partially discovered states visually distinct.
- Preserve keyboard navigation conventions and responsive terminal layouts.

**Sprint 3.3 — Cross-navigation**
- Allow navigation from a filesystem/member relationship to the corresponding existing block node, and from a block node to associated filesystem records.
- Ensure multiple filesystems on one block node and one filesystem across multiple block nodes are both representable.
- Keep selection and detail semantics unambiguous.

**M3 acceptance gate**
- [ ] Filesystems are not represented as partitions or block nodes.
- [ ] A multi-device filesystem links to every known member without duplicating the filesystem.
- [ ] Conflicting filesystem UUIDs on one block node are not merged into a guessed relationship; the unresolved mount remains separately represented and a discovery warning is surfaced.
- [ ] Mount instances and subvolumes are navigable under the correct filesystem.
- [ ] Existing topology navigation and keybindings remain intact.
- [ ] Unresolved relationships are visible as unresolved, not guessed.
- [ ] A filesystem with multiple backing devices requires explicit member selection for cross-navigation; no arbitrary first member is chosen.

### M4 — Subvolume-aware usage explorer

**Outcome:** Users can select the intended mounted subvolume root before scanning its directory contents.

**Sprint 4.1 — Root selection**
- Replace the ambiguous shallowest-mount selection with explicit filesystem/mount/subvolume resolution.
- Where a selected storage node maps to multiple mount instances or subvolumes, present a deterministic selection path rather than silently choosing an arbitrary root. Stacked mount instances sharing one target remain visible but cannot be scanned individually through a path; refuse the ambiguous scan.
- Preserve the current one-action workflow when there is exactly one eligible root.

**Sprint 4.2 — Scanner boundary correctness**
- Use canonical filesystem identity and subvolume identity where available to decide whether a nested mount belongs to the same filesystem and whether it is a duplicate root.
- Retain safe descriptor-relative traversal, no-follow symlink behaviour, hard-link handling, cancellation and entry limits.
- Do not rely solely on mount `major:minor` as proof that two Btrfs mounts belong to one filesystem.
- Do not traverse a repeated mount of the same subvolume more than once.

**Sprint 4.3 — Usage presentation**
- Identify the scanned filesystem and mount target/subvolume in the usage screen.
- Keep apparent bytes and allocated bytes distinct.
- Label results as a directory-tree observation, not unique physical extent usage.
- Clearly identify partial, cancelled and permission-limited scans.

**M4 acceptance gate**
- [ ] A user can choose the intended mounted subvolume when multiple eligible roots exist.
- [ ] A single eligible root remains a direct, uncomplicated action.
- [ ] Stacked mount instances sharing one target are represented separately and path-based scans are refused rather than misattributed.
- [ ] Different subvolumes can be scanned independently.
- [ ] Repeated mounts of the same subvolume are not double-counted within a scan.
- [ ] Unrelated filesystems and bind mounts remain traversal boundaries.
- [ ] Existing scanner safety and bounded-work tests continue to pass.

### M5 — Capacity and analytics semantics

**Outcome:** Every storage measurement is attached to the correct entity and is labelled according to what it actually measures.

**Sprint 5.1 — Filesystem capacity**
- Report total, used and available-to-user capacity once per filesystem identity.
- Do not sum multiple mount instances or member devices as though they were independent capacities.
- Use a valid mounted instance to obtain filesystem-wide `statvfs` observations; expose unavailable/stale states where no trustworthy observation exists.

**Sprint 5.2 — Subvolume usage semantics**
- Report directory-scan totals per selected mounted root/subvolume.
- Explain that Btrfs snapshots, reflinks and copy-on-write sharing can share extents.
- Do not label the sum of `st_blocks` as unique physical bytes or infer a per-subvolume free-space figure from filesystem-wide `statvfs`.
- If qgroup data is ever considered, treat it as a separate future capability with its own availability and semantics; it is not required for INC-009.

**Sprint 5.3 — Visualisation and analytics integration**
- Ensure aggregate capacity deduplicates by filesystem identity, not mount count or member count.
- Keep I/O throughput, IOPS, queue depth and latency attached to physical block devices.
- Keep SMART/NVMe health attached to physical devices.
- Where filesystem growth is derived from `statvfs`, identify it as filesystem-wide and do not attribute it to a particular subvolume.
- Update labels, explanatory text and detail panels consistently.

**M5 acceptance gate**
- [ ] A filesystem's capacity is counted once regardless of member-device or mount-instance count.
- [ ] Subvolume directory usage is not presented as filesystem capacity or unique physical consumption.
- [ ] Filesystem-wide growth is not attributed to individual subvolumes.
- [ ] Device I/O and health remain associated with physical/block devices.
- [ ] Missing, stale and contradictory observations remain explicit.
- [ ] Aggregate and detailed views use consistent entity and measurement semantics.

### M6 — Verification and acceptance

**Outcome:** The identity model and its user-visible consequences are proven by deterministic regression evidence and live-host review.

**Sprint 6.1 — Synthetic regression matrix**
- Add fixtures for single-device and multi-device Btrfs, multiple subvolumes, snapshots, multiple mount targets, bind mounts, duplicate subvolume mounts, missing UUIDs and conflicting metadata.
- Retain positive and negative fixtures for ext4, XFS, device mapper, LVM, RAID and unfamiliar filesystem types.
- Test discovery ordering, partial command output, absent utilities and permission failures.
- Verify no filesystem or subvolume is duplicated in aggregate capacity.

**Sprint 6.2 — Cross-view regression**
- Verify topology, filesystem navigation, usage explorer, visualisation and analytics against the same fixture inventory.
- Verify keyboard navigation, selection persistence, refresh and disappearing-mount behaviour.
- Run the supported Python CI matrix, Ruff, packaging and import checks.

**Sprint 6.3 — Live-host acceptance**
- Review a real single-device Btrfs host with separately mounted root and home subvolumes.
- Where available, review a multi-device Btrfs host and a host with snapshots/reflinks.
- Compare reported filesystem UUID, members, mount targets and subvolume IDs with read-only system tools.
- Confirm the application makes no mount or filesystem mutations.
- Record unavailable environments and limitations; do not claim multi-device live acceptance without a suitable host.

**Read-only live-host comparison procedure**

On a Btrfs host, capture the following from a mounted Btrfs target (for example `/`):

```bash
findmnt --json --list --output SOURCE,SOURCES,FSTYPE,TARGET,OPTIONS,FS-OPTIONS,UUID,FSROOT,ID,MAJ:MIN
btrfs filesystem show --raw /
btrfs subvolume list -a /
```

Then open Disk View's filesystem navigator with `f`. Compare the canonical UUID, member devices, mount IDs/targets, subvolume IDs/paths and filesystem-wide capacity. Select each mounted subvolume and run `u`; confirm the displayed root matches the selected mount. Check that a repeated mount of the same subvolume is not counted twice, and that stacked mounts sharing a target are shown separately but refused for path-based scanning. Do not run mount, unmount, delete, snapshot, balance, scrub or repair operations as part of this acceptance procedure.

**M6 acceptance gate**
- [ ] Synthetic tests cover the identity, mount, subvolume and accounting cases listed above.
- [ ] Existing non-Btrfs behaviour and all current regression tests pass.
- [ ] Exact-commit CI passes across the supported Python matrix, including lint and package checks.
- [ ] Live-host evidence is recorded for the environments actually tested.
- [ ] Documentation, screenshots/help text where applicable, and increment index agree with delivered behaviour.
- [ ] Every limitation and unverified environment is stated; no unsupported physical-accounting claim is made.

## 6. Measurement and identity reference

| Measurement / identifier | Correct scope | Must not be interpreted as |
|---|---|---|
| Filesystem UUID | Filesystem identity | A physical device identity |
| Btrfs subvolume ID | Subvolume within one filesystem | Globally unique ID or partition number |
| Mount ID | One mount instance in a mount namespace | Filesystem identity |
| Mount target | Path where a filesystem root is exposed | Filesystem source or subvolume identity |
| `statvfs` capacity | Filesystem-wide capacity as observed through a mount | Per-subvolume quota or free space |
| `st_size` aggregate | Apparent directory-tree file length | Allocated or physical storage |
| `st_blocks × 512` aggregate | Filesystem-reported allocated blocks encountered by the scan | Unique physical extents consumed |
| sysfs block counters | Block-device I/O activity | Per-subvolume or per-filesystem I/O |
| SMART/NVMe telemetry | Physical device health | Filesystem or subvolume health |

## 7. Dependencies and implementation constraints

- Continue using the existing Linux discovery tools and typed storage abstractions where they are sufficient.
- `blkid`, `findmnt`, `lsblk`, `/proc/self/mountinfo` and sysfs outputs must be parsed defensively; command output is host data, not a trusted schema.
- Optional Btrfs-specific discovery must not become a mandatory dependency for basic inventory.
- No new third-party Python dependency is presumed. Any proposed dependency must be justified and separately approved through the normal project process.
- Keep system-command boundaries mockable and tests independent of root privileges, real disks and destructive operations.
- Preserve the current bounded, on-demand usage scan. Do not introduce background directory crawling.
- Do not silently broaden INC-009 into filesystem maintenance or general storage-backend redesign.

## 8. Delivery record

Implementation remains in progress. The latest capacity-freshness and identity-reconciliation corrections await exact-commit CI completion; live-host and independent review acceptance also remain outstanding. See the [INC-009 implementation evidence packet](evidence/INC009-implementation.md) for criterion-to-source/test/CI traceability. See the [INC-009 implementation evidence packet](evidence/INC009-implementation.md) for criterion-to-source/test/CI traceability.

| Milestone | Status | Evidence / outstanding work |
|---|---|---|
| M1 — Canonical filesystem identity | Implemented; latest exact-commit verification pending; host acceptance pending | UUID-prefixed filesystem identities, explicit `lsblk`/`blkid`/`findmnt` provenance, member-node relationships, mount UUID reconciliation including missing block-signature UUIDs, and multi-device aggregation implemented. Exact-commit Python matrix verification pending; conflicting-identity and fallback-provenance fixtures are present. |
| M2 — Mount and subvolume reconciliation | Implemented; latest exact-commit verification pending | Mount records now retain UUID, mount ID, major:minor, filesystem root, Btrfs subvolume ID/path and source aliases. Repeated mounts group under one filesystem/subvolume. Optional read-only `btrfs subvolume list -a` discovery is implemented lazily when the filesystem navigator opens, with a bounded timeout and graceful absence/failure handling; base inventory does not invoke it. |
| M3 — Filesystem hierarchy and topology integration | UI delivered; latest exact-commit verification pending; live terminal review pending | New `f` filesystem navigator separates filesystem/subvolume/mount hierarchy from block topology, exposes backing-node navigation, supports Vim-style navigation and refresh, and suppresses kernel pseudo-filesystems from the storage list. Cross-navigation from the selected block node to its filesystem and back to an explicitly selected backing block node is covered by Textual tests; live terminal layout/refresh review remains outstanding. |
| M4 — Subvolume-aware usage explorer | Integration delivered; latest exact-commit verification pending; live-host acceptance pending | Ambiguous roots no longer silently select the shallowest mount; filesystem navigator selects the intended mount/subvolume. Usage scanner requires matching canonical filesystem UUID plus distinct subvolume IDs before traversing nested Btrfs mounts; hard-link deduplication is scoped to subvolume IDs to avoid inode-number collisions between subvolumes. |
| M5 — Capacity and analytics semantics | Implemented; latest exact-commit verification pending; live presentation review pending | Filesystem capacity is sampled once per canonical identity. Failed or invalid statvfs observations now invalidate prior filesystem and member-node capacity rather than leaving stale figures visible; the filesystem navigator displays the observation status. If findmnt is absent, a canonical filesystem may still use lsblk mount points when its block membership is unambiguous; nodes shared by conflicting filesystem records are never used as a guessed fallback. Aggregate capacity deduplicates UUIDs case-insensitively and multi-device visualisation avoids duplicate capacity cards. Focused stale-observation regression added; exact-commit CI and live presentation review remain outstanding. |
| M6 — Verification and acceptance | Active | Focused identity, mount, capacity, navigator and scanner fixtures have been added. Full matrix/Ruff/package verification and live-host evidence remain outstanding. |

### Implementation record

- Added typed filesystem identity provenance (`lsblk`, `blkid`, `findmnt` or explicit fallback), member-node links, mount-instance metadata (including mount ID, filesystem root and filesystem-specific options) and filesystem-scoped Btrfs subvolume records in `disk_view/models.py`.
- Updated `DeviceManager` to prefer filesystem UUID identity, merge multi-device members where UUID evidence agrees, preserve mount aliases, reconcile mount UUIDs when block signature enrichment is incomplete, and optionally list unmounted subvolumes through the read-only Btrfs CLI with a short timeout.
- Added the filesystem-first navigator in `disk_view/filesystem_tui.py`, exposed by `f`, with subvolume/mount selection for usage scans, optional unmounted-subvolume discovery, visible discovery warnings, filesystem-wide capacity and a route back to a known backing block node.
- Updated usage-root selection to avoid silently choosing an arbitrary mount when several are available; exact mount IDs are passed to the scanner to disambiguate mount instances sharing a target.
- Passed filesystem UUID/subvolume metadata into the usage scanner. A shared `major:minor` value alone no longer proves that two Btrfs mounts belong to the same filesystem; duplicate subvolume roots are tracked by subvolume ID, and hard-link keys include subvolume identity.
- Updated INC-004 and README semantics accordingly.
- Added focused model/discovery/capacity/pseudo-filesystem/navigator fixtures in `tests/test_inc009.py` and stricter scanner boundary plus cross-subvolume inode-collision coverage in `tests/test_usage.py`.

Capacity freshness was tightened after the reconciliation correction: `FilesystemInfo.capacity_issue` records why a current observation is unavailable; each refresh clears the prior filesystem and member-node values before sampling; missing targets, statvfs errors and inconsistent counters leave values unavailable rather than stale. The filesystem navigator now displays this status. The fallback path for mounted nodes without a canonical filesystem record also clears stale member/partition projections before sampling. Regression coverage asserts that a failed permission-limited refresh clears old values and reports the failure. Latest implementation commit: `746236e132a3619187693d979106928b9ccdcdc2`; workflow [run 976](https://github.com/zharia/disk_view/actions/runs/52954651939) is queued against this exact code commit. Earlier runs 894/906 verify earlier milestones only; runs 948 and 962 are not evidence for the latest capacity-freshness changes. Outstanding: completed exact-commit CI, real single-device and multi-device Btrfs host acceptance, independent review, terminal visual review and final criterion-level milestone closure.

## 9. Change control

Any newly discovered requirement that changes the scope above must be recorded as a proposed plan amendment or a later increment. Do not add subvolume mutation, qgroup management, unique physical extent accounting or filesystem maintenance under this increment without an explicit scope decision.

## 10. Definition of complete

INC-009 is complete only when all six milestone gates pass, the implementation is traceable to the acceptance criteria, exact-commit automated evidence is recorded, and live-host acceptance limitations are documented. A passing unit-test suite alone is insufficient.
## 11. Progress and verification

Latest cross-view audit and implementation:

- The topology detail panel now resolves filesystem relationships through canonical member_node_ids first. UUID matching is retained only as a unique compatibility fallback, preventing fallback-identity records from disappearing and avoiding arbitrary selection where UUID matches are ambiguous.
- Host analytics now includes mounted canonical filesystem records even when no block-device member was resolved. Such remote, virtual or mount-only filesystems receive one synthetic display record keyed by the canonical filesystem identity, so their filesystem-wide capacity is not omitted.
- Canonical members remain eligible for aggregate capacity when the older node-level mount-point projection is absent; FilesystemInfo.mount_targets is authoritative for the displayed targets.
- The visual overview now deduplicates shared filesystem capacity through canonical member relationships, including fallback identities; UUID is used only where it identifies exactly one canonical filesystem. Ambiguous membership is left unmerged rather than guessed.
- Added regression tests: test_mount_only_filesystem_is_included_in_aggregate_capacity, test_canonical_member_is_retained_without_node_mountpoint_projection and test_visual_overview_deduplicates_by_fallback_canonical_identity.

Implementation commits: e403c2171231b04825b016e8c5462ad1c28c802b and bdc29ba1c46e2e099353bd511977929b1fb72d44. Regression-test commits: a7e9237003f2aab8d9e591f76b001b9f2f0dae04 and 73d1f5165586770df45e51187a71078904cb728a. The implementation, visual regression fixture and increment documentation passed [Tests — run 989](https://github.com/zharia/disk_view/actions/runs/52955981719): all four Python versions, 234 tests each, plus static checks and packaging. The later evidence-packet-only commit is being checked separately; live Btrfs host and terminal acceptance remain outstanding.

The first CI execution after the visual overview change exposed an obsolete regression fixture that patched block nodes but omitted the canonical FilesystemInfo inventory. The new visual logic correctly relies on canonical membership; the fixture now supplies the multi-device filesystem and its two member IDs, preserving the intended assertion against the current data contract. This is a test-fixture correction, not a relaxation of the implementation.


Latest implementation continuation:

- Removed the independent `statvfs` call from `DeviceManager._partition_from_node`. Inventory construction now projects the last `lsblk` observation, while the canonical filesystem refresh is the sole live capacity sampler and updates member/partition projections. This prevents multiple legacy partition records from sampling the same filesystem independently or selecting the first of several mount targets.
- Hardened `scan_directory` against stacked mount targets. If a nested target has anything other than exactly one mount record, it remains a boundary even when one candidate appears to be a distinct Btrfs subvolume. The path cannot identify a hidden lower mount.
- Added regressions `test_partition_projection_does_not_resample_filesystem_capacity`, `test_stacked_mount_target_is_a_boundary_even_with_distinct_btrfs_candidate`, and `test_path_scan_refuses_stacked_mounts_within_one_filesystem`.

Implementation commits: `a51fe1fd287cd1656efc15b1fd573168bc6b04b9`, `0890239b57ab64e51cee52564c149a5b5940437b`. Test commits: `834b5f8e576f03853220abd1e267cb63d99d4c84`, `13e12b0ffdf442d4c156af2510a32e96172159de`, `e7b7411e4cb9155d795145dc0f7770ef8a1fd5df`. The latest implementation and regression suite passed [run 997](https://github.com/zharia/disk_view/actions/runs/52957018729): all four Python versions, 237 tests each, with Ruff and package checks passing. Live-host and terminal acceptance remain outstanding.

Latest cross-view continuation (CI pending):

- Capacity observation failures now propagate the same reason through canonical filesystem, block-node and legacy partition projections; successful refresh clears the issue. The topology detail view therefore reports the actual failed observation rather than only a generic missing-capacity warning.
- Analytics projections are now uniquely keyed by canonical filesystem identity even when one block node appears in multiple filesystem records. The aggregate capacity panel explicitly counts unavailable observations and displays representative failure reasons.
- Added regression coverage for ambiguous-member analytics projection and exact capacity-failure propagation.
- Current commits: `c99aeeebb0a466025438e87462ac0bde8d429e01`, `98925546343ad37584b25ff24ea1f462bca2938f`, `9eadf5259594a88fa83b4df317c9480a633feeb4`, `1b76ea0e16b2e3916d9b623b85d24273f6ee7d81`, `e2dd43d343eea59f67ab392b7c118085a23bb9cd`, `2d1a9e378c7b0088a7a533c64e71b369d73ea25e`. These changes passed run 1037 on Python 3.10–3.13 (244 tests per version), with Ruff and package checks successful.


CI findings and corrections for the capacity-status propagation pass:

- Runs 1004–1012 exposed that `StorageNode.capacity_issue` had been used by the new projection logic before the field was added to the model. The field is now explicit on `StorageNode` (commit `3c0c721d523b9760851d879e2b45d495e18cbf98`).
- Run 1013 then exposed an older assertion that expected the analytics projection ID to be a block-node ID. Analytics now deliberately keys the projection by canonical filesystem identity; the stale assertion was updated to `filesystem:uuid:abc-uuid` (commit `faef10a44aa46f3320f62e6bb005995bddb47447`).
- The analytics capacity-validity check now excludes numeric values whenever an explicit capacity observation issue exists, and has a direct regression test (`test_analytics_rejects_numeric_capacity_when_observation_is_marked_invalid`).
- These corrections are awaiting the next exact-commit CI result; earlier passing runs do not cover them.

The analytics projection now uses `filesystem:<canonical identity>` as its record ID, rather than borrowing the representative block node ID. CI exposed stale expectations for all three fixture identities; these assertions were corrected in commits `faef10a44aa46f3320f62e6bb005995bddb47447` and `80c0651a3282b02e646a647f58402b5592bc843c`. The canonical analytics capacity-validity check also refuses numeric values carrying an explicit observation issue. The latest implementation/test commit `80c0651a3282b02e646a647f58402b5592bc843c` passed [run 1020](https://github.com/zharia/disk_view/actions/runs/52958875815), all four Python versions with 240 tests each, including Ruff and packaging checks. Documentation updates are being verified separately.

Latest mount/scanner continuation (CI pending):

- Partial inventory enrichment no longer overwrites subvolume IDs already parsed from `/proc/self/mountinfo` when the higher-level metadata supplies only a filesystem UUID.
- If `findmnt` is unavailable but `lsblk` supplies mount points, canonical filesystem records now expose conservative fallback mount instances so the navigator retains selectable roots. Missing mount/subvolume IDs are not fabricated; the scanner obtains them from mountinfo where possible.
- `scan_directory` now refuses a selected root whose target has multiple mount records, complementing the existing nested stacked-target boundary. This closes the top-level case where the navigator cannot distinguish hidden lower mounts from a path alone.
- Regressions: `test_partial_inventory_metadata_preserves_mountinfo_subvolume_ids`, `test_lsblk_mount_points_remain_navigable_when_findmnt_is_unavailable`, `test_scan_refuses_selected_root_when_mount_target_is_stacked`.
- Commits: `0f8c0e0a09e0c661e597091db5f578f3d3237845`, `43de5f13824d06c3879407526655f302cb945f61`, `e46bf0ab488bafb1e5a5934b24ce4a0b085d2428`, `908a9969a3529b1ff65e6618a2a2d04f7e26f739`, `469d9f5fa26a0cb40d0761b373320a5a307d6b4b`, `86ba60104ce00911c8168af6eaeeeec76e58c3eb`. The unknown-mounted-filesystem fallback also passed [run 1048](https://github.com/zharia/disk_view/actions/runs/52960709586), with all four Python versions and 245 tests each.


The latest presentation pass also wires `StorageNode.capacity_issue` into the shared `filesystem_capacity_validation_error` path. The topology detail panel and visual usage validation now show the exact observation failure instead of replacing it with a generic missing-capacity message. The failed-refresh regression additionally asserts that the same reason reaches `PartitionInfo`. Tests: `test_capacity_validation_prefers_explicit_observation_failure` and the extended `test_failed_capacity_refresh_invalidates_stale_filesystem_and_member_values`. Commits: `4d77f7d84c5ca5bf752dd0aa38f40bfde9973cc5`, `8e09de36b551b54f2d3d5b546fbd3fbbd2060c9e`, `3d5e650e30bda8751c834f064cb341729713c3c9`. The host evidence collector passed run 1055 on Python 3.10–3.13 (245 tests per version), with Ruff and package checks successful.

The mountinfo metadata-preservation, lsblk-only navigator-root fallback, stacked-root refusal, and exact capacity-status propagation changes passed run 1037 on Python 3.10–3.13 (244 tests per version). Live-host and terminal acceptance remain outstanding.

The no-`findmnt` fallback now also retains a mounted block node whose filesystem type and UUID are both unknown. Its source path becomes an explicitly inferred identity; the navigator shows the mount root as unknown rather than dropping the mounted filesystem. Regression: `test_unknown_mounted_block_signature_remains_navigable_without_findmnt`. Commits: `e68e65ec28a10093b4b266afe903af1fef0bb09e`, `c23886e3ebf2d7d6b4b1578c98f0864c7db569a5`. The host evidence collector and unknown-mounted-filesystem fallback passed run 1055 on Python 3.10–3.13 (245 tests per version), with Ruff, compilation and package checks successful.


A local read-only host evidence collector has been added at `scripts/inc009_host_audit.py` (commit `63a97011ccb3c453b3e0284e96fbede6eda41f7d`). Run it from the repository root with `python scripts/inc009_host_audit.py --output inc009-host-evidence.json`. It captures `lsblk`, `findmnt`, `/proc/self/mountinfo`, the application's canonical filesystem/member/capacity records, and read-only Btrfs filesystem/subvolume listings. It performs no mount or filesystem mutation, does not collect device serial numbers, writes the report with mode 0600, and never uploads it. The report still contains device paths, mount paths, UUIDs and subvolume names; review/redact before sharing. This automates evidence collection, not the interactive terminal review or acceptance decision. The collector passed run 1055 (245 tests per Python version, Ruff and packaging checks).


## Live terminal defect — tree-node payload validation

A live `disk-view` launch exposed a Textual structural-node payload (dictionary) being used as a storage-inventory dictionary key during highlight handling. The same unsafe assumption was present in expanded-node restoration and tree-node ID mapping. All three consumers now pass payloads through `storage_identity_from_tree_data`, which accepts only known string storage IDs. Regression coverage is in `tests/test_tree_node_payloads.py`.

Implementation: `efbf0c7b442c64851cce1b2a975ee2ed5d72e1f0`.
Regression tests: `3e34f06ebcdf1180c1247c050dcdd8e9108a7202`.
Evidence record: [INC-009 implementation evidence](evidence/INC009-implementation.md), section 11.

Exact-commit CI verification for this terminal defect fix is pending. Re-run the interactive terminal review after installing the updated build; this incident does not close the outstanding host/visual acceptance gate.

## Filesystem usage completeness and responsive presentation

The live usage screen's fixed `max_entries=50000` call has been removed. The scanner defaults to a complete traversal without an arbitrary entry ceiling; an explicit positive limit remains available to callers that intentionally request one. Cancellation remains supported, and any explicit limit reached is still reported as a truncated/partial result.

Directory entries are now consumed directly from `os.scandir`, so progress is emitted during enumeration rather than after first building and sorting an entire directory listing. Live metrics include entries examined, files and directories counted, current path, and accumulated apparent/allocated bytes. Final results include elapsed time and make inaccessible paths and excluded nested mountpoints visible.

The usage screen now presents a responsive space-map/directory-breakdown layout, compacting to a stacked arrangement on narrow terminals. It distinguishes apparent size from allocated blocks, displays live and final totals, and explicitly identifies complete versus partial/review-required results. This does not claim Btrfs allocated bytes are unique physical extent consumption. Symlinks are shown as entries but never followed. Directory tree branches are materialised lazily as the user expands them, avoiding the cost of constructing the entire Textual tree immediately after a large scan.

Evidence and regression tests are recorded in [INC-009 implementation evidence, section 12](evidence/INC009-implementation.md#12-filesystem-usage-scan-completeness-and-presentation). The final usage implementation is commit `73af44f6d4d2af24e657d685a17f75f768cef017`; exact-commit CI run 1097 passed all 252 tests on Python 3.10–3.13, including static checks, compilation and packaging. Compact mode prioritises the directory tree at small terminal sizes, while wide mode restores the map and diagnostic detail. Host validation and terminal visual review remain outstanding.

