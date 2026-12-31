# INC-007 implementation evidence — M1 through M5 progress

**Implementation source verified:** `685b2a47fe9c348793835ebce5905240b7c1c890`  
**Latest programme documentation before this packet update:** `955e0c099100d12527d9358dd8009b76bd07c099`  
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

| Stable criterion IDs | Implementation evidence | Regression / execution evidence | Disposition |
|---|---|---|---|
| `INC007-M1-S1.1-AC01–AC03` | `INC007-M1-interface-audit.md`; screen inventory, key-binding map and source audit | Existing screen/operation tests; `test_topology_focus_order_is_keyboard_reachable` | Partial; full modal and terminal-profile matrix remains open |
| `INC007-M1-S1.2-AC01–AC04` | Semantic tokens and focus/disabled states in `disk_view/disk_tui.tcss` | `test_shared_visual_tokens_are_defined_and_used`; ASCII/label regressions | Implemented and CI verified; full monochrome/light-theme and host contrast acceptance open |
| `INC007-M1-S1.3-AC01–AC03` | Grouped details and shared visual hierarchy | Long-value and small-terminal tests; topology/visualisation resize tests | Partial; full cross-screen spacing and live typography review open |
| `INC007-M2-S2.1-AC01–AC04` | `_node_label`, `_show_node_details`, relationship model; serial, partition UUID/type/table, backing and holder fields | Existing topology tests; long-identifier and multiple-mount/layer/unknown-type details regressions | Partial; layered topology, multiple-mount and unfamiliar-type acceptance open |
| `INC007-M2-S2.2-AC01–AC04` | Grouped Device Identity, Block Capacity & Activity, Filesystem & Partition, and Topology details | Long path/serial/filesystem UUID/partition UUID regression; selection/detail tests | Implemented in source; complete missing/not-applicable/stale-field matrix open |
| `INC007-M2-S2.3-AC01–AC05` | `_render_visual_overview`, capacity validation, independent visualisation state and ASCII graph fallback | Contradictory-capacity, available-space, whole-device and ASCII rendering tests | Implemented baseline; precision and real-terminal acceptance open |
| `INC007-M3-S3.1-AC01–AC04` | `_io_sparkline` and I/O sampling; distinct 5-minute read/write traces | `test_read_and_write_traces_are_separate_five_minute_windows`; ASCII-gap and existing reset/missing-counter tests | Implemented and CI verified |
| `INC007-M3-S3.2-AC01–AC04` | `_refresh_status_text`, source-specific timestamps, stale snapshot handling and `compare_health_statuses` | `test_refresh_failure_marks_snapshot_stale_without_discarding_data`; health-transition regression | Partial; complete source/error taxonomy and live hardware/tool acceptance open |
| `INC007-M3-S3.3-AC01–AC03` | `inventory_snapshot`, `compare_inventory_snapshots`, material capacity threshold and health transitions | `test_material_inventory_changes_are_classified_without_poll_noise`; health-transition test | Implemented and CI verified; long-session notification behaviour open |
| `INC007-M4-S4.1-AC01–AC04` | App/screen bindings, help, stable previous-selection navigation and Cancel-first confirmations | Topology/visualisation/usage focus, previous-selection, help, and `test_confirmation_defaults_to_cancel_for_keyboard_safety` | Partial; complete cross-screen/modal focus and collision matrix open |
| `INC007-M4-S4.2-AC01–AC05` | `CommandPaletteScreen`, `action_command_palette`, contextual command availability and existing-handler dispatch | Palette filter/dispatch, cancellation, context-availability and guarded-operation tests | Implemented and CI verified; constrained-width/live focus acceptance open |
| `INC007-M4-S4.3-AC01–AC04` | Actual search-match count, stable-ID previous-selection stack, independent visualisation state | Search/no-match recovery, previous-selection and 410-node two-second rebuild tests | Partial; full large-inventory navigation/search/sort budget and long-session acceptance open |
| `INC007-M4-S4.4-AC01–AC03` | `HelpScreen`, README, CLI reference and manual page | Help accuracy, palette and Cancel-first documentation regressions | Partial; troubleshooting and first-use discovery review open |
| `INC007-M5-S5.1-AC01–AC04` | Topology/visualisation resize handlers; usage-screen layout styles | Narrow/small-height topology, visualisation filter/sort focus and resize, and narrow/wide usage focus/scroll tests | Partial; full dialog/secondary-screen minimum-size matrix open |
| `INC007-M5-S5.2-AC01–AC03` | `terminal_uses_ascii`, ASCII graph/trace gaps and Rich panel borders; explicit text labels | ASCII detection, graph and trace fallback tests | Partial; monochrome, light-theme and genuine SSH/emulator acceptance open |
| `INC007-M5-S5.3-AC01–AC04` | 410-node topology rebuild/search budget; existing worker/cancellation/shutdown controls | Two-second large-inventory regression plus existing refresh, cancellation and worker tests | Partial; flicker, repeated screen switching, long-session profiling and host measurements open |
| `INC007-M5-S5.4-AC01–AC03` | No-match recovery, stale snapshot retention, usage scan failure/cancellation and bounded error presentation | No-match recovery; permission-denied, disappearing-entry, symlink-race, cancellation, entry-limit and refresh-failure tests | Partial; timeout and complete device-disappearance UI matrix open |
| `INC007-M5-S5.5-AC01–AC04` | No live-host implementation evidence yet | No genuine host screenshots or distro/terminal evidence | Outstanding; cannot be claimed from hosted CI or Textual fixtures |

## Verification status

- Exact implementation commits are on `master`; no branch or pull request was created.
- The CI workflow includes Python 3.10, 3.11, 3.12 and 3.13, compile, Ruff, distribution build, wheel smoke test, install/upgrade/removal checks, pipx smoke test, dependency audit and regression tests.
- Earlier intermediate CI runs failed. Their logs identified syntax errors and Ruff findings introduced during implementation; those defects were corrected in subsequent commits. Those failed runs are retained as evidence and are not represented as passes.
- CI run [#633](https://github.com/zharia/disk_view/actions/runs/52712863375) passed against implementation/test commit `685b2a47fe9c348793835ebce5905240b7c1c890`: Python 3.10, 3.11, 3.12 and 3.13 all passed, with 171 regression tests on each version. Compile, Ruff, build, wheel smoke tests, virtual-environment install/upgrade/removal, pipx installation and runtime dependency audit all passed (the install/upgrade/pipx/audit gates run on Python 3.12).
- Earlier [#615](https://github.com/zharia/disk_view/actions/runs/52711799835) passed the preceding 170-test implementation; [#604](https://github.com/zharia/disk_view/actions/runs/52710825833) passed the preceding 169-test revision.
- The programme index, roadmap and 1.0 W2 status updates passed the latest documentation-head CI run [#637](https://github.com/zharia/disk_view/actions/runs/52713339932) at `85f89f9b1d072beeae3ad7d23a16bb877d3ca7a0`.
- Local test execution is not claimed.
- No live terminal, distro, SSH, monochrome or hardware acceptance is claimed.
- No destructive storage operation was performed.

## Outstanding work (bounded by the approved INC-007 scope)

1. Complete the M1 narrow/medium/wide and small-height fixture/focus matrix.
2. Complete M2 layered topology, multiple-mount, unfamiliar-type and missing/not-applicable field presentation review.
3. Complete M3 health-source taxonomy, stale-state and long-session interaction checks.
4. Complete M4 cross-screen/dialog focus traversal, command-collision review and remaining discoverability acceptance.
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


## Layered storage and multi-mount presentation follow-up

- Added a rendered-details regression for an unfamiliar filesystem type, multiple mount targets, multiple backing devices, holder relationships, and separate block/filesystem capacities.
- The storage inventory suite already exercises NVMe, USB, mapper, LVM, RAID, nested partitions, shared filesystem UUIDs, multiple mount instances, unknown node types and incomplete sysfs relationships. The new UI test proves those relationship fields remain visible in the details presentation.
- Full real-inventory visual acceptance of deep layer trees and multiple mounts remains open.


## Secondary-screen keyboard follow-up

- The disk visualisation `/` and `s` shortcuts now focus its filter and sort controls, matching the in-app help.
- The directory-usage screen regression now verifies that the tree receives focus after scanning, remains scrollable at narrow width, and supports keyboard directory expansion.
- Added a visualisation shortcut-focus regression. The remaining focus review is limited to diagnostics, all dialog paths and the full terminal-size/focus matrix.


## Final secondary-screen verification

CI #633 confirms the visualisation filter/sort shortcuts, unfocused initial visualisation state, and usage-tree keyboard focus/expansion regressions across all four supported Python versions. The implementation-side adversarial review remains distinct from independent second-party approval.

## Additional secondary-screen and confirmation keyboard regressions

- Test commit: `9bdc9720f691ff5d5a3b50d536b66ac4ac1142ae`.
- `test_diagnostics_screen_scrolls_and_returns_to_topology` exercises a long diagnostic payload, verifies the diagnostics viewport is scrollable, checks PageDown movement and verifies Escape returns to the topology screen.
- `test_confirmation_dialog_focus_and_escape_are_non_affirmative` verifies Cancel receives initial focus, Tab reaches Confirm, Shift+Tab returns to Cancel, and Escape resolves the dialog as `False` without affirmative dispatch.
- These close two previously identified automated keyboard-path gaps. They do not constitute the complete binding-collision matrix, host acceptance or independent review.
- CI for this test commit and the subsequent documentation head is pending at the time of this evidence update; no CI pass is claimed until the exact-head run is inspected.
