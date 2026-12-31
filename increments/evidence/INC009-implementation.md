# INC-009 — Implementation evidence packet

**Evidence status:** Capacity propagation, canonical analytics identity and unavailable-capacity presentation passed on commit `80c0651a3282b02e646a647f58402b5592bc843c` (run 1020; 240 tests on each Python version). Mountinfo/fallback-root hardening and topology/partition capacity-status propagation passed run 1037 (244 tests on each Python version). The additional unknown-mounted-filesystem fallback passed run 1048 (245 tests on each Python version). Live-host and terminal acceptance remain outstanding.  
**Last fully verified implementation/test commit:** `63a97011ccb3c453b3e0284e96fbede6eda41f7d`  
**CI run:** [Tests — run 1055](https://github.com/zharia/disk_view/actions/runs/52961425773) — all four Python jobs passed, 245 tests per job; Ruff, compile and package checks passed  \n**Documentation verification:** evidence packet run 1059, increment plan run 1060, and index run 1061 all passed across Python 3.10–3.13.
**Scope:** INC-009 only. No subvolume mutation, qgroup management, filesystem maintenance or unique physical-extent accounting was introduced.

This packet distinguishes implemented code from verified behaviour. A green result is evidence only for the exact commit named in its CI record. Later changes are tracked separately below.

## 1. Requirement traceability

| Criterion ID | Requirement / implementation | Positive and negative evidence | Current disposition |
|---|---|---|---|
| INC009-M1-AC01 | Canonical UUID identity and multi-device member aggregation — `disk_view/models.py:FilesystemInfo`; `disk_view/disk_utils.py:DeviceManager._build_filesystems` | `test_multidevice_btrfs_is_one_filesystem_with_all_members_and_subvolumes`; `test_distinct_filesystem_uuids_are_not_merged`; `test_conflicting_mount_and_block_uuids_are_not_reconciled` | Multi-device membership and contradictory-identity separation implemented; verified by run 989 and run 992 |
| INC009-M1-AC02 | Preserve UUID provenance from lsblk, blkid and findmnt — `StorageNode.filesystem_uuid_source`; `FilesystemInfo.identity_sources` | `test_duplicate_block_rows_merge_late_filesystem_uuid_evidence`; `test_blkid_uuid_is_recorded_as_identity_provenance`; `test_mount_uuid_enriches_block_node_when_blkid_uuid_is_missing` | Implemented; exact-commit CI passed (run 997) |
| INC009-M1-AC03 | Reject contradictory UUID evidence rather than merging — `DeviceManager._reconcile_mounts` | `test_conflicting_mount_and_block_uuids_are_not_reconciled`; `test_missing_uuid_uses_explicit_source_fallback_identity` | Implemented; exact-commit CI passed (run 992) |
| INC009-M2-AC01 | Preserve mount instances, mount IDs, roots, UUIDs, filesystem options and Btrfs subvolume metadata — `MountInstance`; `DeviceManager._read_mounts` | `test_findmnt_metadata_populates_mount_and_subvolume_identity` | Implemented; exact-commit CI passed (run 1037) |
| INC009-M2-AC02 | Keep repeated mounts under one filesystem/subvolume identity — `DeviceManager._build_filesystems` | `test_repeated_mounts_of_same_subvolume_share_one_subvolume_record`; navigator repeated-mount test | Implemented; exact-commit CI passed (run 1037) |
| INC009-M2-AC03 | Optional unmounted-subvolume discovery, without making btrfs-progs mandatory — `DeviceManager.discover_filesystem_subvolumes`; `_discover_btrfs_subvolumes` | `test_optional_btrfs_list_adds_unmounted_subvolumes`; `test_optional_btrfs_list_failure_does_not_break_inventory` | Implemented; exact-commit CI passed (run 894) |
| INC009-M2-AC04 | Reconcile CLI-discovered subvolume IDs with already mounted roots by path — `_discover_btrfs_subvolumes` | Optional discovery fixture includes a mounted root with missing ID and checks it is enriched, not duplicated | Implemented; exact-commit CI passed (run 894) |
| INC009-M3-AC01 | Keep filesystem/subvolume hierarchy separate from block topology — `disk_view/filesystem_tui.py:FilesystemScreen` | `test_filesystem_navigator_separates_filesystem_subvolume_and_mount_nodes` | Implemented; automated UI tests passed (run 992); live terminal review outstanding |
| INC009-M3-AC02 | Navigate from a block node to its filesystem and back to a backing block node — `DiskTuiApp.action_show_filesystems`; `FilesystemScreen.action_backing_device` | UI integration and automated selection/return tests passed; real-terminal review remains outstanding | Implemented; automated regression verified; live-host/visual acceptance outstanding |
| INC009-M4-AC01 | Require explicit mount/subvolume selection when a filesystem has multiple roots — `DiskTuiApp.action_usage_analysis`; `FilesystemScreen.action_usage` | Navigator exposes each mount instance separately; repeated same-target mounts are refused for path-based scanning | Implemented; automated UI tests passed (run 1037); live terminal review outstanding |
| INC009-M4-AC02 | Traverse nested Btrfs subvolumes only with matching canonical UUID and distinct subvolume IDs — `disk_view/usage.py:_is_distinct_btrfs_subvolume` | `test_btrfs_subvolume_mount_is_scanned_with_parent_filesystem`; `test_btrfs_bind_mount_of_same_subvolume_remains_a_boundary`; `test_btrfs_mounts_with_only_matching_major_minor_are_not_assumed_same_filesystem`; `test_btrfs_mount_metadata_from_filesystem_inventory_enables_safe_subvolume_traversal` | Implemented; exact-commit CI passed (run 894) |
| INC009-M4-AC03 | Scope hard-link de-duplication to Btrfs subvolume identity — `scan_directory.walk` | `test_btrfs_inode_numbers_are_scoped_to_subvolume_for_hardlink_deduplication` | Implemented; exact-commit CI passed (run 894) |
| INC009-M5-AC01 | Refresh filesystem capacity once as a shared filesystem-wide value and invalidate stale observations — `DeviceManager.refresh_filesystem_capacity`; `FilesystemInfo.capacity_issue`; filesystem navigator capacity status | `test_filesystem_capacity_is_refreshed_once_as_a_shared_filesystem_value`; `test_mount_only_filesystem_capacity_is_sampled_without_block_members`; `test_conflicting_mount_identities_remain_unlinked_and_capacity_separate`; `test_failed_capacity_refresh_invalidates_stale_filesystem_and_member_values` | Implemented; exact-commit CI passed (run 997) |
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

## 3. Earlier implementation delta — verified by subsequent cross-view CI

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

## 4. Cross-view reconciliation delta — verified by run 989 and run 992

A further cross-view audit found two gaps after the capacity and identity fixes:

1. **Topology detail association:** the block-node detail panel previously located its filesystem relationship only by filesystem UUID. That omitted fallback-identity filesystems even when the canonical FilesystemInfo.member_node_ids explicitly contained the selected block node. It now resolves by canonical membership first, using UUID only as a unique compatibility fallback; ambiguous duplicate UUID records are not arbitrarily selected.
2. **Visualisation identity:** the visual overview previously deduplicated shared capacity by the block node's UUID projection. It now builds an unambiguous node-to-filesystem relationship from canonical member_node_ids, with UUID used only as a unique fallback. Fallback identities are therefore deduplicated correctly, while ambiguous memberships are deliberately not guessed.
3. **Mount-only analytics:** aggregate capacity previously skipped a mounted canonical filesystem when it had no resolved block members. This incorrectly excluded valid remote, virtual or mount-only filesystem records from host capacity totals. Analytics now emits one synthetic filesystem view for such records, preserving the canonical identity and filesystem-wide capacity; records with block members use those members even when their legacy node-level mount_points projection is absent.

New regression tests in tests/test_analytics.py:
- test_mount_only_filesystem_is_included_in_aggregate_capacity
- test_canonical_member_is_retained_without_node_mountpoint_projection
- test_visual_overview_deduplicates_by_fallback_canonical_identity

Implementation commit: e403c2171231b04825b016e8c5462ad1c28c802b. Regression-test commit: a7e9237003f2aab8d9e591f76b001b9f2f0dae04. These cross-view changes were subsequently verified by run 989 and the increment/evidence documentation by run 992.
CI correction: run 984 exposed the stale fixture in test_disk_visualisation_does_not_duplicate_multi_device_filesystem_cards. The fixture now supplies a canonical FilesystemInfo record with both member IDs; the original one-card expectation remains unchanged. The updated fixture is included in commit 04ab20bb8a2ada07fe199fc01477cfd0fa992dae.

## 5. Automated verification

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

The cross-view implementation was verified by [Tests — run 989](https://github.com/zharia/disk_view/actions/runs/52955981719), against commit `8d0fb658ebb19909b8bbcbe81029a81db88f96d4`; all four Python jobs passed, each running 234 tests. The increment/evidence documentation was then verified by [Tests — run 992](https://github.com/zharia/disk_view/actions/runs/52956254997), against commit `5d07fa8a3175758d7c945cf6d2069ce6e9091e45`; all four Python jobs passed, each running 234 tests. This confirms YAML validation, compilation, Ruff/static quality checks, distribution builds and regression tests for those commits. The capacity-projection and stacked-mount scanner changes recorded below were subsequently verified by run 997.


## 5. New implementation delta — verified by run 997

Two additional correctness issues were found in the next cross-view pass:

1. **Duplicate capacity sampling in legacy partition projections:** `DeviceManager._partition_from_node` independently called `statvfs` for the first mount point while constructing each `PartitionInfo`. This bypassed the canonical filesystem observation path, could sample the same filesystem repeatedly, and could choose an arbitrary mount target for stacked/repeated mounts. The method now projects the capacity already present on the `StorageNode`; `DeviceManager.refresh_filesystem_capacity` remains the sole `statvfs` sampler and propagates the shared filesystem-wide result to member nodes and partition projections. Regression: `test_partition_projection_does_not_resample_filesystem_capacity`.
2. **Stacked Btrfs target ambiguity in directory traversal:** boundary construction previously allowed a target whenever any mount record at that path looked like a distinct Btrfs subvolume. A path cannot select among stacked mount instances. The scanner now treats any nested target with zero or multiple mount records as a boundary, regardless of whether one candidate appears traversable. Regression: `test_stacked_mount_target_is_a_boundary_even_with_distinct_btrfs_candidate`.
3. **Same-filesystem stacked mount selection:** the navigator's existing guard was extended by regression coverage for multiple subvolume mount instances from one canonical filesystem sharing a target. Regression: `test_path_scan_refuses_stacked_mounts_within_one_filesystem`.

Implementation commits: `a51fe1fd287cd1656efc15b1fd573168bc6b04b9` and `0890239b57ab64e51cee52564c149a5b5940437b`. Regression-test commits: `834b5f8e576f03853220abd1e267cb63d99d4c84` and `13e12b0ffdf442d4c156af2510a32e96172159de` and `e7b7411e4cb9155d795145dc0f7770ef8a1fd5df`. These implementation and test changes passed [Tests — run 997](https://github.com/zharia/disk_view/actions/runs/52957018729): all four Python jobs, 237 tests each, with Ruff and package build/install checks successful.


## 6. Capacity-status propagation and analytics identity — verified by run 1020

The next audit found that a failed canonical `statvfs` observation was recorded on `FilesystemInfo` and the filesystem navigator, but not consistently propagated to block-node and partition detail projections. Capacity refresh now copies the precise observation issue to member `StorageNode.capacity_issue` and matching `PartitionInfo.capacity_issue`; successful refresh clears it. `_partition_from_node` carries an existing node issue into the partition projection.

System analytics now preserves each canonical filesystem identity as its own analytics projection, even when a single block node is linked to more than one filesystem record. This avoids collisions in the unavailable-capacity set and prevents one ambiguous member's record from masking another. The aggregate capacity panel now counts unavailable observations and shows a bounded set of reasons rather than merely omitting incomplete capacity.

New regression coverage: `test_ambiguous_member_produces_distinct_canonical_analytics_records`; the failed-capacity test now also asserts the precise reason reaches the block-node projection.

Implementation commits: `c99aeeebb0a466025438e87462ac0bde8d429e01`, `98925546343ad37584b25ff24ea1f462bca2938f`, `9eadf5259594a88fa83b4df317c9480a633feeb4`, `1b76ea0e16b2e3916d9b623b85d24273f6ee7d81`. Test commits: `e2dd43d343eea59f67ab392b7c118085a23bb9cd`, `2d1a9e378c7b0088a7a533c64e71b369d73ea25e`. These changes passed [Tests — run 1020](https://github.com/zharia/disk_view/actions/runs/52958875815): all four Python jobs, 240 tests each, with Ruff, compilation and package checks successful.

CI findings and corrections for the capacity-status propagation pass:

- Runs 1004–1012 exposed that `StorageNode.capacity_issue` had been used by the new projection logic before the field was added to the model. The field is now explicit on `StorageNode` (commit `3c0c721d523b9760851d879e2b45d495e18cbf98`).
- Run 1013 then exposed an older assertion that expected the analytics projection ID to be a block-node ID. Analytics now deliberately keys the projection by canonical filesystem identity; the first stale assertion was updated to `filesystem:uuid:abc-uuid` (commit `faef10a44aa46f3320f62e6bb005995bddb47447`). Run 1016 exposed two further assertions for other filesystem identities, now updated to their canonical IDs in commit `80c0651a3282b02e646a647f58402b5592bc843c`.
- The analytics capacity-validity check now excludes numeric values whenever an explicit capacity observation issue exists, and has a direct regression test (`test_analytics_rejects_numeric_capacity_when_observation_is_marked_invalid`).
- These corrections are awaiting the next exact-commit CI result; earlier passing runs do not cover them.

## 7. Partial mount metadata and no-findmnt navigator fallback — verified by run 1048

A further scanner audit found that inventory metadata with a UUID but no subvolume ID overwrote a valid `subvolid` parsed directly from `/proc/self/mountinfo` with `None`. Metadata enrichment now fills only values that are actually supplied; kernel mountinfo subvolume identity remains authoritative when the higher-level inventory is partial. Regression: `test_partial_inventory_metadata_preserves_mountinfo_subvolume_ids`.

When `findmnt` is unavailable and `lsblk` still supplies mount points, `_build_filesystems` now synthesises conservative `MountInstance` records from those targets. These records intentionally omit mount IDs and subvolume IDs, but preserve the canonical filesystem identity and make roots visible/selectable in the filesystem navigator. The scanner then enriches from mountinfo and keeps boundaries if subvolume identity cannot be proven. Regression: `test_lsblk_mount_points_remain_navigable_when_findmnt_is_unavailable`.

Stacked mount protection now also applies to the selected scan root, not only nested mount targets. If `/proc/self/mountinfo` reports multiple instances at the selected path, `scan_directory` rejects the scan with an explicit error rather than silently scanning the visible top mount. Regression: `test_scan_refuses_selected_root_when_mount_target_is_stacked`.

Implementation commits: `0f8c0e0a09e0c661e597091db5f578f3d3237845`, `43de5f13824d06c3879407526655f302cb945f61`, `e46bf0ab488bafb1e5a5934b24ce4a0b085d2428`. Test commits: `908a9969a3529b1ff65e6618a2a2d04f7e26f739`, `469d9f5fa26a0cb40d0761b373320a5a307d6b4b`, `86ba60104ce00911c8168af6eaeeeec76e58c3eb`. These implementation and regression changes passed [Tests — run 1037](https://github.com/zharia/disk_view/actions/runs/52959987305): all four Python jobs, 244 tests each, with Ruff and packaging checks successful.

The latest presentation pass also wires `StorageNode.capacity_issue` into the shared `filesystem_capacity_validation_error` path. The topology detail panel and visual usage validation now show the exact observation failure instead of replacing it with a generic missing-capacity message. The failed-refresh regression additionally asserts that the same reason reaches `PartitionInfo`. Tests: `test_capacity_validation_prefers_explicit_observation_failure` and the extended `test_failed_capacity_refresh_invalidates_stale_filesystem_and_member_values`. Commits: `4d77f7d84c5ca5bf752dd0aa38f40bfde9973cc5`, `8e09de36b551b54f2d3d5b546fbd3fbbd2060c9e`, `3d5e650e30bda8751c834f064cb341729713c3c9`. These changes passed [Tests — run 1048](https://github.com/zharia/disk_view/actions/runs/52960709586): all four Python jobs, 245 tests each, with Ruff, compilation and package checks successful.

The no-`findmnt` fallback now also retains a mounted block node whose filesystem type and UUID are both unknown. Its source path becomes an explicitly inferred identity; the navigator shows the mount root as unknown rather than dropping the mounted filesystem. Regression: `test_unknown_mounted_block_signature_remains_navigable_without_findmnt`. Commits: `e68e65ec28a10093b4b266afe903af1fef0bb09e`, `c23886e3ebf2d7d6b4b1578c98f0864c7db569a5`. The host evidence collector passed [Tests — run 1055](https://github.com/zharia/disk_view/actions/runs/52961425773), all four Python versions with 245 tests each and Ruff/package checks successful.

A local read-only host evidence collector has been added at `scripts/inc009_host_audit.py` (commit `63a97011ccb3c453b3e0284e96fbede6eda41f7d`). Run it from the repository root with `python scripts/inc009_host_audit.py --output inc009-host-evidence.json`. It captures `lsblk`, `findmnt`, `/proc/self/mountinfo`, the application's canonical filesystem/member/capacity records, and read-only Btrfs filesystem/subvolume listings. It performs no mount or filesystem mutation, does not collect device serial numbers, writes the report with mode 0600, and never uploads it. The report still contains device paths, mount paths, UUIDs and subvolume names; review/redact before sharing. This automates evidence collection, not the interactive terminal review or acceptance decision. The collector passed run 1055 (245 tests per Python version, Ruff and packaging checks).
## 8. Visual and host acceptance

**Not accepted.** Automated Textual tests do not prove terminal presentation or live Btrfs behaviour.

Outstanding real-host scenarios:
1. Single-device Btrfs with separately mounted root and home subvolumes.
2. Multi-device Btrfs with all member devices visible and one filesystem capacity identity.
3. Repeated mount instances and a stacked-target case, confirming ambiguous path-based scans are refused.
4. Snapshots/reflinks, confirming directory allocation is not described as unique physical extent consumption.
5. Missing `btrfs` utility or denied read-only listing, confirming ordinary inventory remains usable and the navigator reports the limitation.
6. Real terminal review at narrow, medium and wide dimensions, including keyboard-only navigation and refresh/return transitions.

No real Btrfs host or terminal capture was available to this implementation session. These scenarios remain **Host acceptance outstanding**, not passed.

## 9. Review and limitations

- A second-pass source review was performed against the INC-009 criteria and the relevant discovery, model, navigator, usage and analytics paths.
- An independent reviewer was not available; independent review remains outstanding.
- No destructive operation or privileged filesystem mutation was used.
- `statvfs` remains filesystem-wide; no per-subvolume free-space or quota figure is claimed.
- `st_blocks` remains reported allocation, not unique physical extents; Btrfs snapshots/reflinks may share storage.
- Optional unmounted-subvolume discovery is best-effort and depends on read-only `btrfs subvolume list -a` support and permissions.
- A stacked mount target cannot address a hidden lower mount through a normal path; Disk View displays the instances but refuses the ambiguous path-based scan.

## 10. Closure rule

INC-009 must not be marked Complete until the latest exact-commit CI matrix passes, live-host scenarios are recorded on an actual Btrfs host, terminal visual acceptance is completed, independent review is recorded, and the final criterion ledger is reviewed. Any unavailable host scenario must remain an explicit blocker or approved deferral; it must not be silently treated as passed.

## 11. Live terminal review — structural tree payload crash

A real terminal launch exposed a crash in `DiskTuiApp.on_tree_node_highlighted`: Textual emitted a highlight event for a structural tree node whose `data` payload was a dictionary, while the handler attempted to use that value as a key in `device_manager.storage_nodes`. The same assumption also existed in expanded-node restoration and the stable-ID-to-TreeNode lookup.

The application now centralises payload validation in `storage_identity_from_tree_data`. It accepts only string IDs present in the current canonical storage inventory and ignores structural dictionaries, null payloads and unknown strings. All three tree-data consumers use this guard, preventing the crash and avoiding structural nodes being mistaken for storage identities.

Regression coverage: `tests/test_tree_node_payloads.py` exercises valid IDs, dictionary structural payloads, unknown IDs and null payloads.

Implementation commit: `efbf0c7b442c64851cce1b2a975ee2ed5d72e1f0`.
Test commit: `3e34f06ebcdf1180c1247c050dcdd8e9108a7202`.

**Verification pending:** the exact-commit CI workflow result has not yet been returned. This fix is not recorded as CI-verified until that result is available. The live terminal review should be repeated after installing the updated package.

## 12. Filesystem usage scan completeness and presentation

A live Btrfs subvolume usage review exposed that the usage screen called `scan_directory(..., max_entries=50000)`. This was an application-imposed ceiling, not a Btrfs limitation. The scanner's default is now unbounded; callers may still supply a positive explicit `max_entries` limit when they deliberately need one. Zero and negative explicit limits are rejected. Cancellation and explicit truncated-result reporting remain in place.

Directory enumeration now streams directly from `os.scandir` rather than first materialising and sorting every name in a directory. This permits progress callbacks while a large directory is being enumerated instead of appearing idle until enumeration and sorting finish. Progress events report entries examined, regular files counted, directories visited, current directory, and accumulated apparent/allocated bytes. The scan result records total entries examined and elapsed time.

The usage explorer has been redesigned as a responsive two-pane view: a space map and directory breakdown at wider terminal widths, and a compact stacked layout at narrow widths. The screen displays the selected mount and filesystem/subvolume identity, live scan counters and byte totals, final apparent versus allocated usage, file/directory counts, elapsed time, and explicit completeness status. Unreadable/changed paths and excluded nested mountpoints are listed rather than buried in a generic status line. Cancelled or explicitly truncated results are labelled incomplete; results with scan issues or excluded mountpoints are labelled partial/requires review. Btrfs allocated usage remains clearly distinguished from unique physical extent consumption.

Regression coverage added for default unbounded scans, explicit invalid limits, detailed progress callbacks during large-directory enumeration, live byte totals, and the screen's scan invocation. Existing explicit-limit truncation and cancellation tests remain. Symlinks are now represented in the directory tree and counted, but are never followed. Tree branches are populated lazily on expansion so the UI does not instantiate every descendant Textual node at once. Symlink entries are shown with an explicit not-followed marker and counted separately from regular files.

Implementation commits:
- `f722aaf776be95acef825383a55e58910a1fc898` — remove the default 50,000-entry ceiling.
- `92d92de1cafd46123afde20141b38da233b299a0` — stream directory enumeration and emit progress while traversing.
- `31e42546521e713fa69fb4917240b0237ffa5611` / `5e03cbd733ff5df661a35fe2caea2101c9551072` — accumulate and report live byte totals correctly.
- `ce9b1c090b2ebb89180dba7d18b14b4dfb121ca3` / `2e3eda90aa9ae7446dd394408fd45c3b8e20dcf8` — responsive two-pane/compact layout and scan-result presentation.
- `d1b303726771f7c026d127d60df19b5aa38909f2` / `89c9d475ddb2a5bbd602c9084138ecb790422661` / `06c8648c2dfe87bc5cab12e16fcb06ebbecc78e5` — scanner and progress regression tests.

Exact-commit CI: run 1082 is in progress. Do not treat this change as CI-verified until the run completes successfully. A real Btrfs host scan and terminal visual review are still required to establish host-specific completeness and usability.



The first layout CI attempt (run 1082) caught a zero-height directory tree at narrow terminal dimensions. The compact breakpoint was corrected to prioritise the directory tree and hide the map pane when width is constrained; the map and tree return side-by-side at wider widths. Run 1089 passed all 252 tests on Python 3.10–3.13, with static checks, compilation and packaging checks successful. The first lazy-tree materialisation run (1091) exposed a stale test assumption about whether a selected branch was initially collapsed; the test was corrected to assert a state transition from either state. A further compact-layout test showed that explanatory rows still consumed the entire 55×15 viewport even with the map hidden. Compact mode now hides secondary detail rows, preserving the navigable tree and live summary; widening the terminal restores the map and diagnostic detail. The final implementation is commit `73af44f6d4d2af24e657d685a17f75f768cef017`. Exact-commit CI run 1097 passed all 252 tests on Python 3.10, 3.11, 3.12 and 3.13, including static checks, compilation and package checks.
