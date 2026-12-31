# INC-009 — Implementation evidence packet

**Evidence status:** Cross-view implementation and regression matrix passed on commit 8d0fb658ebb19909b8bbcbe81029a81db88f96d4; live-host acceptance outstanding  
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
| INC009-M5-AC01 | Refresh filesystem capacity once as a shared filesystem-wide value and invalidate stale observations — `DeviceManager.refresh_filesystem_capacity`; `FilesystemInfo.capacity_issue`; filesystem navigator capacity status | `test_filesystem_capacity_is_refreshed_once_as_a_shared_filesystem_value`; `test_mount_only_filesystem_capacity_is_sampled_without_block_members`; `test_conflicting_mount_identities_remain_unlinked_and_capacity_separate`; `test_failed_capacity_refresh_invalidates_stale_filesystem_and_member_values` | Implemented; latest exact-commit CI pending |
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

## 3. Latest implementation delta — exact-commit CI pending

Capacity refresh uses canonical filesystem records as its primary identity source. It samples each mounted filesystem once, including mount-only records without resolved block members, and propagates a shared observation to member nodes and legacy partition views.

The latest changes close two correctness gaps:

1. **Identity reconciliation:** `_reconcile_mounts` now builds source-to-node identity evidence across the complete mount snapshot before mutating block records. Conflicting aliases cannot enrich an unlabelled block node with whichever UUID happens to be encountered first. UUID-confirmed relationships remain independently usable. An end-to-end regression exercises reconciliation followed by filesystem construction with `/dev/sda2` and `sda2` aliases.
2. **Capacity freshness:** `FilesystemInfo.capacity_issue` now records why a current capacity observation is unavailable. Every refresh invalidates previous filesystem and member-node values before sampling. Missing mount targets, `statvfs` errors and inconsistent counters leave capacity unavailable instead of retaining stale figures. The filesystem navigator displays the observation status. The legacy fallback path also clears stale node/partition projections before sampling. If `findmnt` is unavailable but a canonical filesystem is backed by one unambiguous block node, its `lsblk` mount points remain eligible capacity targets; block nodes appearing in multiple filesystem records are treated as ambiguous even if one record lacks mount metadata.

New regression coverage includes:
- `test_discovery_does_not_enrich_block_node_from_conflicting_source_aliases`
- `test_failed_capacity_refresh_invalidates_stale_filesystem_and_member_values`
- `test_mount_only_filesystem_capacity_is_sampled_without_block_members`
- `test_canonical_filesystem_uses_lsblk_mountpoint_when_findmnt_is_absent`
- `test_conflicting_mount_identities_remain_unlinked_and_capacity_separate`

Relevant implementation commits include `f96590f`, `c57900c`, `f66af58`, `b447b4c`, `28f6ada`, `9ca0cd4`, `efc81f5`, `2b69aaa`, `ef37963`, `085b46f` and `b68e91d`. The latest implementation commit is `746236e132a3619187693d979106928b9ccdcdc2`. [Workflow run 976](https://github.com/zharia/disk_view/actions/runs/52954651939) was queued against that exact code commit when last checked. No passing claim is made until all four Python jobs, lint and packaging steps complete successfully.

## 4. Cross-view reconciliation delta — exact-commit CI pending

A further cross-view audit found two gaps after the capacity and identity fixes:

1. **Topology detail association:** the block-node detail panel previously located its filesystem relationship only by filesystem UUID. That omitted fallback-identity filesystems even when the canonical FilesystemInfo.member_node_ids explicitly contained the selected block node. It now resolves by canonical membership first, using UUID only as a unique compatibility fallback; ambiguous duplicate UUID records are not arbitrarily selected.
2. **Visualisation identity:** the visual overview previously deduplicated shared capacity by the block node's UUID projection. It now builds an unambiguous node-to-filesystem relationship from canonical member_node_ids, with UUID used only as a unique fallback. Fallback identities are therefore deduplicated correctly, while ambiguous memberships are deliberately not guessed.\n3. **Mount-only analytics:** aggregate capacity previously skipped a mounted canonical filesystem when it had no resolved block members. This incorrectly excluded valid remote, virtual or mount-only filesystem records from host capacity totals. Analytics now emits one synthetic filesystem view for such records, preserving the canonical identity and filesystem-wide capacity; records with block members use those members even when their legacy node-level mount_points projection is absent.

New regression tests in tests/test_analytics.py:
- test_mount_only_filesystem_is_included_in_aggregate_capacity
- test_canonical_member_is_retained_without_node_mountpoint_projection\n- test_visual_overview_deduplicates_by_fallback_canonical_identity

Implementation commit: e403c2171231b04825b016e8c5462ad1c28c802b. Regression-test commit: a7e9237003f2aab8d9e591f76b001b9f2f0dae04. CI for these commits and the updated evidence packet is not yet verified.
CI correction: run 984 exposed the stale fixture in test_disk_visualisation_does_not_duplicate_multi_device_filesystem_cards. The fixture now supplies a canonical FilesystemInfo record with both member IDs; the original one-card expectation remains unchanged. The updated fixture is included in commit 04ab20bb8a2ada07fe199fc01477cfd0fa992dae.\n\n## 5. Automated verification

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

The current cross-view implementation and regression suite were verified by [Tests — run 989](https://github.com/zharia/disk_view/actions/runs/52955981719), against commit `8d0fb658ebb19909b8bbcbe81029a81db88f96d4`. All four Python jobs passed, each running 234 tests. YAML validation, compilation, Ruff/static quality checks, distribution builds and the applicable install/dependency smoke checks also passed. This is automated evidence only; live-host and terminal acceptance remain outstanding. Run 990 is checking the subsequent evidence-document update.

## 5. Visual and host acceptance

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
