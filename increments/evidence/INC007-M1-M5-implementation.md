# INC-007 implementation evidence — M1 through M5 progress

**Implementation source verified:** `baa406c6ee55f293c128dab8e4a828fe799e53d0`  
**Latest programme documentation before this packet update:** `7f2ae6fa2c91a29c773ec4e783e076d3ca93750e`  
**Programme:** INC-007, Terminal-native Product Polish  
**Disposition:** Implementation is in progress across all five milestones. No milestone is accepted or complete. Exact-commit CI and live-host evidence are required before any higher claim.

## Implemented changes

### M1 — Visual system
- `disk_view/disk_tui.tcss`: central semantic tokens for application surfaces, text hierarchy, accents, selection, status borders and dialog emphasis.
- Existing topology, visualisation, details, health, dialog and diagnostics rules now consume shared tokens.
- Added regression coverage for token declaration and use.
- Source-level interface/screen and keyboard inventory is recorded in `INC007-M1-interface-audit.md`.

### M2 — Storage information
- Retained the existing topology relationship model and separate identity/filesystem/capacity/mount/topology detail sections.
- Retained truthful capacity semantics: filesystem available-to-user capacity remains distinct from reserved/unavailable remainder; contradictory or incomplete measurements do not produce a valid graph.
- Terminal-width and typography acceptance remains open; no M2 completion claim is made.

### M3 — Telemetry
- `DiskTuiApp._io_sparkline(identity, direction)` now produces separate read and write traces from a 300-sample history, rendered as 30 ten-second buckets. The five-minute window and read/write attribution are explicit in the visualisation subtitle.
- History preserves unknown gaps and does not convert first samples or counter resets into zero.
- `inventory_snapshot` and `compare_inventory_snapshots` classify device additions/removals, capacity changes and mount changes. A concise notification is emitted only when a successful inventory refresh detects a material difference; identical consecutive snapshots produce no event.
- Existing inventory/filesystem/I/O/health refresh timestamps and stale-snapshot reporting remain separate.

### M4 — Keyboard interaction
- `Ctrl+P` opens a searchable terminal-native command palette.
- Palette entries dispatch to the existing `action_*` handlers. Mount, unmount and safe eject therefore retain existing confirmation, revalidation and verification paths; the palette contains no direct storage-operation implementation.
- `?` opens contextual keyboard help. Help documents navigation, inspection, refresh and guarded operations.
- Topology root reports the number of actual matching nodes (not ancestor context nodes) when search is active.
- README keyboard controls and usage narrative updated.

### M5 — Resilience and terminal fallback
- `terminal_uses_ascii` detects a dumb terminal or an encoding unable to represent the graph glyphs.
- Disk capacity graphs and read/write traces use ASCII alternatives when required; Rich disk panels use ASCII borders in the same mode.
- Directory-usage screen receives explicit heading, status and scrollable tree styles.
- Full terminal profile, monochrome, light-theme, redraw profiling, degraded-state and live-host acceptance remain open.

## Criterion-to-evidence map

| Sprint / criterion group | Implementation evidence | Regression evidence | Disposition |
|---|---|---|---|
| 1.1 inventory | `INC007-M1-interface-audit.md` | Existing screen tests | Partial; focus and profile matrix open |
| 1.2 tokens | `disk_view/disk_tui.tcss` | `test_shared_visual_tokens_are_defined_and_used` | Implemented; CI pending |
| 1.3 hierarchy | Existing detail groups and audit findings | Existing visual/layout tests | Partial |
| 2.1–2.2 identity/details | `_node_label`, `_show_node_details`, relationship model | Existing topology/details tests | Existing behaviour retained; complete review open |
| 2.3 capacity | `_render_visual_overview`, `filesystem_capacity_validation_error` | Capacity contradiction and free-space tests; ASCII detection test | Implemented baseline plus fallback; full acceptance open |
| 3.1 activity | `_io_sparkline`, `_complete_io_sample` | `test_read_and_write_traces_are_separate_five_minute_windows` | Implemented; exact CI pending |
| 3.2 freshness | `_refresh_status_text`, refresh completion paths | `test_refresh_failure_marks_snapshot_stale_without_discarding_data` | Existing implementation retained; source taxonomy review open |
| 3.3 change awareness | `inventory_snapshot`, `compare_inventory_snapshots`, `_complete_inventory_refresh` | `test_material_inventory_changes_are_classified_without_poll_noise` | Implemented; exact CI pending |
| 4.1 keyboard | App/screen bindings and help screen | Existing keyboard tests plus help regression | Partial; complete focus matrix open |
| 4.2 palette | `CommandPaletteScreen`, `action_command_palette`, `_run_palette_command` | `test_command_palette_filters_and_dispatches_existing_action` | Implemented; exact CI pending |
| 4.3 search | `_rebuild_topology` actual match count | `test_search_root_reports_match_count` | Implemented; history feature open |
| 4.4 help | `HelpScreen`, README | `test_help_screen_is_keyboard_accessible_and_describes_guarded_operations` | Partial; man/troubleshooting alignment open |
| 5.1 responsive | Existing resize handlers; usage CSS | Existing topology/visualisation resize tests | Partial; full matrix open |
| 5.2 fallback | `terminal_uses_ascii`, ASCII graph/trace and Rich panel selection | `test_ascii_terminal_detection_is_explicit_and_portable` | Implemented; real emulator/monochrome tests open |
| 5.3 performance | No new performance claim | No profiling evidence yet | Outstanding |
| 5.4 degraded states | Existing stale and failure presentation | Existing refresh-failure regression | Partial; complete matrix open |
| 5.5 host acceptance | None | None | Outstanding; no screenshots or host claim |

## Verification status

- Exact implementation commits are on `master`; no branch or pull request was created.
- The CI workflow includes Python 3.10, 3.11, 3.12 and 3.13, compile, Ruff, distribution build, wheel smoke test, install/upgrade/removal checks, pipx smoke test, dependency audit and regression tests.
- Earlier intermediate CI runs failed. Their logs identified syntax errors and Ruff findings introduced during implementation; those defects were corrected in subsequent commits. Those failed runs are retained as evidence and are not represented as passes.
- CI run [#604](https://github.com/zharia/disk_view/actions/runs/52710825833) passed against the current implementation commit `baa406c6ee55f293c128dab8e4a828fe799e53d0`: Python 3.10, 3.11, 3.12 and 3.13 all passed, with 169 regression tests on each version. Compile, Ruff, build, wheel smoke tests, virtual-environment install/upgrade/removal, pipx installation and runtime dependency audit all passed (the install/upgrade/pipx/audit gates run on Python 3.12).
- The earlier [#584](https://github.com/zharia/disk_view/actions/runs/52709931456) and [#586](https://github.com/zharia/disk_view/actions/runs/52709973231) runs also passed their respective implementation and documentation revisions.
- Local test execution is not claimed.
- No live terminal, distro, SSH, monochrome or hardware acceptance is claimed.
- No destructive storage operation was performed.

## Outstanding work (bounded by the approved INC-007 scope)

1. Complete the M1 narrow/medium/wide and small-height fixture/focus matrix.
2. Complete M2 long identifiers, layered topology, multiple mount and missing-field presentation review.
3. Complete M3 health-source taxonomy, stale-state and long-session interaction checks.
4. Complete M4 cross-screen and dialog focus traversal, command collision review and remaining discoverability acceptance.
5. Complete M5 host performance profiling, repeated long-session refresh/resize/screen-switch/cancellation checks, and the remaining permission/timeout/device-disappearance acceptance matrix.
6. Run live-host acceptance on a real Linux terminal at narrow, medium and wide sizes, including constrained/SSH-style and limited-colour/ASCII conditions. Capture genuine screenshots and record environment metadata.
7. Reconcile README, CLI reference, manual page, troubleshooting guide and 1.0 plan against the accepted implementation.
8. Close each criterion only with exact commit, test output, matching CI head SHA, and host evidence where the criterion requires it.

**Acceptance decision:** INC-007 remains open. This packet records implemented work and outstanding gates; it is not a completion certificate.


## Follow-on implementation update

- Palette availability is now scoped to the topology screen and to the selected node. Health and eject commands are offered only for physical disks with the required removable/USB classification; usage/open-mount commands require observed mount targets; mount/unmount commands require a resolved partition and use the existing mounted-state checks.
- Keyboard help now includes Enter/Space and the visualisation/usage screen navigation bindings.
- CLI reference and manual page now document Ctrl+P, contextual help, Enter and Space. README describes the read/write trace and terminal fallback.
- ASCII activity traces now render unknown gaps with ASCII punctuation as well as ASCII bars and borders.
- Additional regressions cover contextual palette availability, ASCII graph rendering, ASCII trace gaps and small terminal height.
- These additions are implementation/test work only; exact-commit CI and host acceptance remain required.


## Further implementation update

- Added semantic focus, disabled-control and high-contrast selected-text tokens; Input, Select and Button focus states now share the semantic focus treatment.
- Added stable-identity previous-selection navigation on the topology screen (`b`), exposed it in the command palette and documented it in README, CLI reference, manual page and in-app help. History skips identities that are no longer present or visible.
- Added regressions for long device paths/UUIDs in the details panel, no-match and filter-clear recovery, and previous-selection behaviour.
- Added a 410-node topology fixture with a two-second rebuild budget to exercise the representative large-inventory path.
- These tests establish bounded automated criteria; they do not replace host performance profiling or live terminal acceptance.


## Keyboard traversal follow-up

- Added a direct keyboard focus-order regression for search → sort → topology → details.
- Added command-palette cancellation coverage proving Escape returns to the topology screen with the current stable selection intact.
- The focus matrix now has concrete coverage for the primary topology controls and palette lifecycle; other screens and dialogs still require full traversal review and live acceptance.


## Health and command-availability follow-up

- Health polling now compares the last known status with the newly sampled status and reports only material transitions. Unchanged health samples do not generate notifications; warnings/unavailable/unknown transitions receive warning severity.
- The command palette hides previous-selection navigation when there is no history, in addition to the existing selection-specific availability rules.
- Added a pure regression for health transition classification and expanded keyboard focus/palette cancellation tests.
- Source-level health transitions do not establish SMART/NVMe hardware acceptance; unavailable utilities and devices remain outside the tested hardware evidence.


## Storage detail and usage-layout follow-up

- The details panel now separates Device Identity, Block Capacity & Activity, Filesystem & Partition, and Topology groups. It exposes device serial, partition UUID/type/table metadata alongside filesystem identity and capacity, with unknown values stated explicitly.
- Added a regression ensuring long paths, serials, filesystem UUIDs and partition UUIDs remain present in the rendered details.
- Added a narrow/wide directory-usage screen fixture with a populated inventory and a scroll assertion at narrow width.
- These are source/test acceptance improvements; live terminal typography and clipping review remain open.


## Confirmation keyboard safety

- Consequential-operation confirmation dialogs now focus **Cancel** on mount, never the affirmative button.
- Added a regression that presses Enter immediately after opening a mount confirmation and proves the operation is not invoked.
- In-app help, CLI reference and manual page explain the Cancel-first default and Tab navigation to Confirm.
- This strengthens the existing confirmation/revalidation/verification path without adding or changing any storage operation.


## Material change-notification threshold

Inventory capacity notifications deliberately suppress routine write churn. A change is material when block/filesystem total capacity changes, a measurement moves between unknown and known, or used/available capacity shifts by at least the greater of 64 MiB and 1% of filesystem total. Smaller changes still appear in the live capacity data but do not generate an inventory-change notification. The regression verifies both a material multi-gigabyte change and suppression of a small write delta.


## Adversarial source review

Reviewed the implementation diff against the approved INC-007 boundary and existing storage-operation handlers:

- The palette dispatches to existing `action_*` handlers; it introduces no direct mount, unmount, eject or device mutation implementation.
- Guarded confirmation still routes through `ConfirmOperationScreen`; Cancel receives initial focus, and Enter on the default focus is regression-tested as non-operative.
- Previous-selection navigation uses stable node IDs, rejects vanished/filtered entries and is disabled outside the topology screen.
- Inventory notifications compare snapshots and suppress routine write churn below the documented threshold; unchanged snapshots produce no notification.
- Telemetry preserves unknown samples and separates read/write history; ASCII fallback includes missing-sample glyphs as well as bars and borders.
- No new storage capability, destructive operation, dependency or programme scope was introduced.

This is an implementation-side adversarial review, not an independent second-party sign-off. The protocol's independent reviewer and live-host acceptance gates remain open.
