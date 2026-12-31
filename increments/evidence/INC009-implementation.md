# INC-009 — Implementation evidence packet

**Evidence status:** Earlier baseline passed; latest identity-reconciliation changes await exact-commit automated verification; live-host acceptance outstanding  
**Verified implementation commit:** `a74635d0503c2e54bd12424fea73345329952c31`  
**CI run:** [Tests — run 894](https://github.com/zharia/disk_view/actions/runs/52951834297) — all four Python jobs passed  
**Scope:** INC-009 only. No subvolume mutation, qgroup management, filesystem maintenance or unique physical-extent accounting was introduced.

This packet distinguishes implemented code from verified behaviour. A green result from an earlier commit is not evidence for the implementation commit named above.

## 1. Requirement traceability

| Criterion ID | Requirement / implementation | Positive and negative evidence | Current disposition |
|---|---|---|---|
| INC009-M1-AC01 | Canonical UUID identity and multi-device member aggregation — `disk_view/models.py:FilesystemInfo`; `disk_view/disk_utils.py:DeviceManager._build_filesystems` | `test_multidevice_btrfs_is_one_filesystem_with_all_members_and_subvolumes`; `test_distinct_filesystem_uuids_are_not_merged`; `test_conflicting_mount_and_block_uuids_are_not_reconciled` | Multi-device membership and contradictory-identity separation implemented; latest exact-commit CI pending |
| INC009-M1-AC02 | Preserve UUID provenance from lsblk, blkid and findmnt — `StorageNode.filesystem_uuid_source`; `FilesystemInfo.identity_sources` | `test_duplicate_block_rows_merge_late_filesystem_uuid_evidence`; `test_blkid_uuid_is_recorded_as_identity_provenance`; `test_mount_uuid_enriches_block_node_when_blkid_uuid_is_missing` | Implemented; exact-commit CI passed (run 894) |
| INC009-M1-AC03 | Reject contradictory UUID evidence rather than merging — `DeviceManager._reconcile_mounts` | `test_conflicting_mount_and_block_uuids_are_not_reconciled`; `test_missing_uuid_uses_explicit_source_fallback_identity` | Implemented; exact-commit CI passed (run 894) |
| INC009-M2-AC01 | Preserve mount instances, mount IDs, roots, UUIDs, filesystem options and Btrfs subvolume metadata — `MountInstance`; `DeviceManager._read_mounts` | `test_findmnt_metadata_populates_mount_and_subvolume_identity` | Implemented; exact-commit CI passed (run 894) |
| INC009-M2-AC02 | Keep repeated mounts under one filesystem/subvolume identity — `DeviceManager._build_filesystems` | `test_repeated_mounts_of_same_subvolume_share_one_subvolume_record`; navigator repeated-mount test | Implemented; exact-commit CI passed (run 894) |
| INC009-M2-AC03 | Optional unmounted-subvolume discovery, without making btrfs-progs mandatory — `DeviceManager.discover_filesystem_subvolumes`; `_discover_btrfs_subvolumes` | `test_optional_btrfs_list_adds_unmounted_subvolumes`; `test_optional_btrfs_list_failure_does_not_break_inventory` | Implemented; exact-commit CI passed (run 894) |
| INC009-M2-AC04 | Reconcile CLI-discovered subvolume IDs with already mounted roots by path — `_discover_btrfs_subvolumes` | Optional discovery fixture includes a mounted root with missing ID and checks it is enriched, not duplicated | Implemented; exact-commit CI passed (run 894) |
| INC009-M3-AC01 | Keep filesystem/subvolume hierarchy separate from block topology — `disk_view/filesystem_tui.py:FilesystemScreen` | `test_filesystem_navigator_separates_filesystem_subvolume_and_mount_nodes` | Implemented; automated UI tests passed (run 894); live terminal review outstanding |
| INC009-M3-AC02 | Navigate from a block node to its filesystem and back to a backing block node — `DiskTuiApp.action_show_filesystems`; `FilesystemScreen.action_backing_device` | UI integration and automated selection/return tests passed; real-terminal review remains outstanding | Implemented; automated regression verified; live-host/visual acceptance outstanding |
| INC009-M4-AC01 | Require explicit mount/subvolume selection when a filesystem has multiple roots — `DiskTuiApp.action_usage_analysis`; `FilesystemScreen.action_usage` | Navigator exposes each mount instance separately; repeated same-target mounts are refused for path-based scanning | Implemented; automated UI tests passed (run 894); live terminal review outstanding |
| INC009-M4-AC02 | Traverse nested Btrfs subvolumes only with matching canonical UUID and distinct subvolume IDs — `disk_view/usage.py:_is_distinct_btrfs_subvolume` | `test_btrfs_subvolume_mount_is_scanned_with_parent_filesystem`; `test_btrfs_bind_mount_of_same_subvolume_remains_a_boundary`; `test_btrfs_mounts_with_only_matching_major_minor_are_not_assumed_same_filesystem`; `test_btrfs_mount_metadata_from_filesystem_inventory_enables_safe_subvolume_traversal` | Implemented; exact-commit CI passed (run 894) |
| INC009-M4-AC03 | Scope hard-link de-duplication to Btrfs subvolume identity — `scan_directory.walk` | `test_btrfs_inode_numbers_are_scoped_to_subvolume_for_hardlink_deduplication` | Implemented; exact-commit CI passed (run 894) |
| INC009-M5-AC01 | Refresh filesystem capacity once as a shared filesystem-wide value — `DeviceManager.refresh_filesystem_capacity` samples canonical `FilesystemInfo` records first, then updates member nodes and partition views; `test_filesystem_capacity_is_refreshed_once_as_a_shared_filesystem_value`; `test_mount_only_filesystem_capacity_is_sampled_without_block_members`; `test_conflicting_mount_identities_remain_unlinked_and_capacity_separate` | Implemented; new mount-only case awaits exact-commit CI |
| INC009-M5-AC02 | Deduplicate aggregate capacity by canonical UUID; retain physical-device I/O and health semantics — `DiskTuiApp._analytics_unique_mounted_filesystems` now builds one aggregate view per `FilesystemInfo.identity`; visualisation shared-member reference cards | Cross-view aggregation assertions passed in the exact-commit regression matrix; live-host review remains outstanding | Implemented; automated regression verified; live-host/visual acceptance outstanding |
| INC009-M5-AC03 | Exclude kernel pseudo-filesystems from the storage navigator while retaining remote filesystems — `DeviceManager.NON_STORAGE_MOUNT_TYPES` | `test_filesystem_inventory_excludes_kernel_pseudo_mounts_but_keeps_network_filesystems` | Implemented; exact-commit CI passed (run 894) |

## 2. Scanner regression tests

The INC-004 scanner boundary suite remains part of the full regression run. INC-009 adds:
- canonical-UUID inclusion across Btrfs subvolume mounts;
- same-subvolume bind/repeated-mount exclusion;
- same-major:minor but different/unknown UUID exclusion;
- explicit mount metadata enrichment;
- inode-number collision protection across subvolumes.

Existing symlink, descriptor-relative traversal, cancellation, entry-bound, permission/race, sparse-file and hard-link tests remain required regressions.

Additional UI/identity tests include explicit fallback identity, blkid provenance, backing-member selection for multi-device filesystems, and refusal of stacked mount targets spanning different filesystem identities.

## 3. Latest implementation delta (pending CI)\n\nCapacity refresh now uses canonical filesystem records as its primary source, rather than reconstructing filesystem identity from block-node UUIDs. This covers mounted records without a resolved block-device member (including remote filesystems) and preserves one `statvfs` sample per filesystem record. Member nodes and legacy partition views are updated from the shared sample. A regression test verifies capacity reporting for a mount-only filesystem.\n\nImplementation commits: `c0b88e6`, `240f31d`, `5393dea`, `5906b9e`, `de8257a`, `a3fa3d0`, `7df66d3`, `243e2e5`, `7608091`, `32fd4a1`, `14482cc`. Capacity is sampled from canonical filesystem records, including mount-only records. When multiple mount records for one source assert different filesystem identities, the block node is left unresolved rather than attached to a guessed filesystem; each mount-confirmed filesystem remains separately represented. Conflicting block UUID and mount UUID evidence is likewise kept separate. The latest implementation/test commit is `14482ccc997b9aecc0ef339d144a1134ad95158c`. Exact-commit CI run 948 is queued against this commit. Run 919 tested the earlier `6f18253` commit and failed on analytics helpers subsequently restored in `c7706bd`, as well as the earlier conflicting-identity fixture. Run 936 was queued for an earlier documentation commit and does not verify the latest code.\n\n## 3A. Reconciliation correction after run 948 was queued

A second-pass audit found that the builder's ambiguity guard could be bypassed earlier in the discovery pipeline: _reconcile_mounts enriched an unlabelled block node from the first mount UUID before _build_filesystems evaluated conflicting aliases. The reconciliation pass now computes source-to-node identity evidence across the complete mount snapshot before mutating nodes. Where aliases of one node assert multiple filesystem identities, source-based enrichment and mount-point attachment are withheld; UUID-confirmed matching remains independent. A regression now exercises _reconcile_mounts followed by _build_filesystems using /dev/sda2 and sda2 aliases and asserts that neither mount is attached to the ambiguous block node.

Implementation commits: f96590f, c57900c, f66af58, b447b4c, 28f6ada. These commits supersede the earlier run-948 candidate for the reconciliation path. The new commits have not yet been verified by a completed CI run; no passing claim is made for them.

## 4. Automated verification

| Check | Exact commit | Result |
|---|---|---|
| Python 3.10 regression matrix | `a74635d0503c2e54bd12424fea73345329952c31` | Passed — 225 tests |
| Python 3.11 regression matrix | same | Passed — 225 tests |
| Python 3.12 regression matrix | same | Passed — 225 tests |
| Python 3.13 regression matrix | same | Passed — 225 tests |
| Ruff static checks | same | Passed |
| Workflow YAML validation and compile checks | same | Passed |
| Wheel and source-distribution build/import smoke tests | same | Passed |
| Installation/upgrade/removal smoke tests where enabled | same | Passed |

The authoritative exact-commit execution is [Tests — run 894](https://github.com/zharia/disk_view/actions/runs/52951834297). All four matrix jobs completed successfully; each ran 225 tests. This establishes automated regression and packaging evidence, not live-host acceptance.

## 4. Visual and host acceptance

**Not accepted.** Automated Textual tests do not prove terminal presentation or live Btrfs behaviour.

Outstanding real-host scenarios:
1. Single-device Btrfs with separately mounted root and home subvolumes.
2. Multi-device Btrfs with all member devices visible and one filesystem capacity identity.
3. Repeated mount instances and a stacked-target case, confirming ambiguous path-based scans are refused.
4. Snapshots/reflinks, confirming directory allocation is not described as unique physical extent consumption.
5. Missing `btrfs` utility or denied read-only listing, confirming ordinary inventory remains usable and the navigator reports the limitation.
6. Real terminal review at narrow, medium and wide dimensions, including keyboard-only navigation and refresh/return transitions.

No real Btrfs host or terminal capture was available to this implementation session. These scenarios remain **Host acceptance outstanding**, not passed.

## 6. Review and limitations

- A second-pass source review was performed against the INC-009 criteria and the relevant discovery, model, navigator, usage and analytics paths.
- An independent reviewer was not available; independent review remains outstanding.
- No destructive operation or privileged filesystem mutation was used.
- `statvfs` remains filesystem-wide; no per-subvolume free-space or quota figure is claimed.
- `st_blocks` remains reported allocation, not unique physical extents; Btrfs snapshots/reflinks may share storage.
- Optional unmounted-subvolume discovery is best-effort and depends on read-only `btrfs subvolume list -a` support and permissions.
- A stacked mount target cannot address a hidden lower mount through a normal path; Disk View displays the instances but refuses the ambiguous path-based scan.

## 7. Closure rule

INC-009 must not be marked Complete until the exact-commit CI matrix passes, the remaining cross-view/UI assertions are resolved, the live-host scenarios are recorded on an actual Btrfs host, and the final criterion ledger is reviewed. Any unavailable host scenario must remain an explicit blocker or approved deferral; it must not be silently treated as passed.
