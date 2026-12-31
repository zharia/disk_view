# INC-007 M1 evidence — interface audit and semantic visual tokens

**Audit/implementation base:** `e3dfde42f6d1df3e0a8a07af40c3f01ab511a236`  
**Scope:** INC-007 M1, Sprints 1.1 and 1.2  
**Status:** Source audit recorded; shared token implementation committed; automated verification pending for this exact revision. No host acceptance claimed.

## 1. User-facing surface inventory (AC: INC007-M1-S1-AC01)

| Surface | Implementation | Interaction / state | Existing automated coverage |
|---|---|---|---|
| Storage topology and overview | `disk_view/disk_tui.py:DiskTuiApp` | Tree navigation, search, sort, details, health, refresh and guarded operation entry points | `tests/test_visual_layout.py`, `tests/test_live_refresh.py`, operation and inventory suites |
| Dedicated disk visualisation | `disk_view/disk_tui.py:DiskVisualisationScreen` | Independent filter/sort, scroll, refresh, return to topology | `tests/test_visual_layout.py`, `tests/test_live_refresh.py` |
| Directory usage | `disk_view/usage_tui.py:UsageScreen` | Asynchronous scan, progress, cancellation, rescan, tree expansion | `tests/test_usage.py` and usage-related UI coverage |
| Consequential-operation confirmation | `disk_view/operation_screens.py:ConfirmOperationScreen` | Confirm/Cancel buttons; Escape cancels | `tests/test_operation_ui.py`, `tests/test_operations.py` |
| Kernel diagnostics | `disk_view/operation_screens.py:DiagnosticsScreen` | Scrollable diagnostic output; Escape/q return | diagnostics and operation UI coverage |
| CLI / updater | `disk_view/cli.py`, `disk_view/updater.py` | Explicit version/check/update commands; separate from Textual screens | `tests/test_cli.py`, `tests/test_updater.py`, `tests/test_installer.py` |
| Application-wide help/footer | Textual `Header`/`Footer` on primary screens | Textual key hints and screen context | Indirect screen tests; visual/accuracy audit remains open |

## 2. Existing keyboard model (AC: INC007-M1-S1-AC02)

- **Topology:** `j/k` move; `h/left` parent/collapse; `l/right` expand; `/` search; `s` sort; `H` health; `u` usage; `v` visualisation; `c` copy identifiers; `o` open mount; `d` diagnostics; `e` safe eject; `m/M` mount/unmount; `r` refresh; `p` expand/collapse all; `i` details; `q` quit.
- **Visualisation:** `Esc/q` return; `r` refresh; `j/k`, PageUp/PageDown, Home/End scroll; search and sort controls.
- **Directory usage:** `Esc/q` return; `r` rescan; `c` cancel; `j/k` move; Enter toggle.
- **Diagnostics:** `Esc/q` return.
- **Confirmation modal:** Escape cancels; explicit Confirm and Cancel buttons.

No key-binding changes were made in this work. The palette and focus-order audit remains a later M4 deliverable.

## 3. Layout and style findings (AC: INC007-M1-S1-AC03)

1. The application had a single stylesheet but repeated literal palette values across screens and states. This made semantic changes vulnerable to inconsistent per-widget edits.
2. The stylesheet already distinguished root, header, overview, toolbar, panel, details, health, warning and critical surfaces, but those distinctions were encoded as repeated hex literals rather than named semantic tokens.
3. Topology and visualisation have separate responsive layout handlers; current tests cover 70→120 column visualisation resizing and 80→120 topology resizing. This is not yet a complete narrow/medium/wide plus small-height matrix.
4. Long identifiers, deep/broad topology, empty/partial inventory, monochrome and Unicode fallback coverage is incomplete and remains open.
5. Modal and diagnostics surfaces share the same stylesheet but do not yet have dedicated live visual acceptance captures.

## 4. M1 Sprint 1.2 implementation

The stylesheet `disk_view/disk_tui.tcss` now declares shared semantic variables for:
- root/header/overview/toolbar/panel/details/health/warning/critical surfaces;
- primary, high-emphasis, secondary, positive, warning and critical text;
- accent, selection, tree guides and status/dialog borders.

Existing widget rules consume these variables rather than repeating the palette values. No widget geometry, event binding, domain model, operation handler or storage behaviour was intentionally changed.

A regression test was added in `tests/test_visual_layout.py::VisualDiskLayoutTests.test_shared_visual_tokens_are_defined_and_used` to check that required tokens are declared and consumed by representative widget rules.

## 5. Criterion traceability

| Criterion | Implementation / evidence | Status |
|---|---|---|
| INC007-M1-S1-AC01 — inventory every screen and reusable surface | Sections 1–2; source modules listed above | Implemented (source audit) |
| INC007-M1-S1-AC02 — record key bindings and focus/interaction model | Section 2; source binding declarations | Implemented (source audit); focus traversal not yet fully exercised |
| INC007-M1-S1-AC03 — identify hierarchy/style duplication and terminal profiles | Section 3 | Partial; style audit recorded, terminal profile fixture matrix remains outstanding |
| INC007-M1-S2-AC01 — define shared semantic styles | `disk_view/disk_tui.tcss` token declarations | Implemented |
| INC007-M1-S2-AC02 — normalise shared surfaces and state colours | Stylesheet widget rules now consume shared tokens | Implemented; visual consistency not yet host accepted |
| INC007-M1-S2-AC03 — no colour-only meaning | Existing textual labels plus semantic styles; negative monochrome tests still needed | Not yet verified |
| INC007-M1-S2-AC04 — component regression coverage | `test_shared_visual_tokens_are_defined_and_used` | Implemented; CI pending |

## 6. Verification record

- Source identity: `e3dfde42f6d1df3e0a8a07af40c3f01ab511a236`.
- Added/changed paths: `disk_view/disk_tui.tcss`, `tests/test_visual_layout.py`.
- Automated test added: `VisualDiskLayoutTests.test_shared_visual_tokens_are_defined_and_used`.
- Local test execution: **not available in this execution context; not claimed**.
- CI for the exact source identity: **pending/not yet observed**.
- Genuine terminal screenshots and live-host observations: **not captured; not claimed**.
- Earlier baseline CI run #484 passed at `27179165f0185c6c45d38524daba50c8a4d4c98e`, before these implementation changes; it is not evidence for this work.

## 7. Outstanding M1 work

- Complete narrow/medium/wide and small-height fixture/interaction matrix.
- Exercise every screen and modal's focus order and keyboard-only operation.
- Add long-identifier, deep/broad topology and empty/partial inventory cases where missing.
- Add monochrome and reduced-Unicode tests.
- Review all screens for consistent hierarchy and inspect the actual rendered interface on a real terminal.
- Obtain exact-commit CI evidence and resolve any failure before advancing the claim level.
