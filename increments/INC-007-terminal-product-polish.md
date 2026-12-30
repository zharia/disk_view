# INC-007 — Terminal-native product polish

**Status:** In progress — implementation across all five milestones; automated regression and packaging evidence recorded; independent review and live-host acceptance remain open  
**Priority:** 1.0 product-quality work; contributes directly to W2 (TUI polish and live-host acceptance)  
**Depends on:** INC-003, INC-004, INC-005 and INC-006; W1 correctness findings take precedence in affected areas  
**Current evidence:** [Cross-milestone implementation and verification packet](evidence/INC007-M1-M5-implementation.md).
**Constraint:** Remain a terminal application. Refine the existing Textual interface; do not imitate a desktop application or expand storage-mutation scope.

## 1. Objective

Elevate Disk View from a capable terminal utility into a coherent, legible, polished storage instrument. The interface should feel deliberate under sustained use: information is hierarchically organised, important state is immediately recognisable, navigation is predictable, telemetry is honest, and the application remains useful on small terminals and over SSH.

The programme has five milestones, each divided into bounded sprints with implementation outputs and testable acceptance criteria. Sprint labels express sequence, not calendar duration. No sprint or milestone is complete until its criteria are verified and evidence is recorded.

## 2. Product principles and invariants

1. **Terminal-native, not a desktop imitation.** Use Textual's layout, widgets, keyboard model and terminal capabilities. Do not make mouse use essential.
2. **Information before decoration.** Colour, borders, glyphs and motion must encode useful distinctions. Avoid ornamental clutter and dashboard noise.
3. **Truthful state.** Unknown, unavailable, stale, reserved and zero are distinct. Never fill gaps with plausible-looking values.
4. **Stable interaction.** Selection, focus, scroll position, filters and sorting must not jump or reset during routine polling or redraw.
5. **Safe by construction.** Palette and contextual actions may expose existing operations but must not bypass confirmations, identity revalidation, permission boundaries or post-operation verification.
6. **Progressive density.** Show the most useful information first while retaining access to deeper technical detail.
7. **Accessible in constrained terminals.** Essential meaning must survive monochrome/no-colour terminals, reduced Unicode support, narrow dimensions and SSH latency.
8. **Measured performance.** Avoid full-screen flicker, excessive widget reconstruction, blocking I/O and redraw work unrelated to changed state.

## 3. Visual language

Use a restrained semantic palette. This is a design direction, not permission to hard-code colours where Textual themes or terminal capability should govern rendering.

| Role | Intended treatment | Semantic use |
|---|---|---|
| Primary surface | Deep graphite / near-black | Main work areas and panels |
| Primary accent | Restrained cyan / steel blue | Selection, focus, navigation and primary information |
| Positive | Muted green | Available, healthy or confirmed state |
| Caution | Amber | Warning, degraded or stale state requiring attention |
| Critical | Red | Errors, critical health and consequential-operation warnings |
| Secondary | Neutral grey | Metadata, subdued labels and unavailable context |
| High emphasis | Terminal default/high-contrast foreground | Values and headings requiring immediate legibility |

Colour must never be the sole carrier of meaning: pair it with labels, symbols or explicit text. Preserve contrast in light and dark terminal themes where feasible. Prefer theme-aware semantic styles over scattered literal colour values.

## 4. Milestone plan

### M1 — Establish a coherent visual system

**Outcome:** Every screen looks and behaves as part of one application, with consistent hierarchy, spacing and state semantics.

#### Sprint 1.1 — Interface inventory and design audit
- [ ] Inventory every screen and reusable surface: topology, overview, details, disk visualisation, directory usage, dialogs, confirmations, help, empty states and error states.
- [ ] Record current widget/layout ownership, duplicated styles, inconsistent spacing, ambiguous labels and colour misuse.
- [ ] Define each screen's information hierarchy: title, section heading, primary value, secondary metadata, status and contextual hint.
- [ ] Establish narrow, medium and wide terminal profiles and representative fixture inventories: empty, single disk, many disks, deep layered topology, long identifiers and missing telemetry.
- [ ] Record existing key bindings and focus order; identify collisions and inaccessible controls.

**Acceptance**
- [ ] **INC007-M1-S1.1-AC01** — Audit covers every user-facing screen and modal, not merely the primary screens.
- [ ] **INC007-M1-S1.1-AC02** — Component/style inventory identifies reusable tokens and hierarchy.
- [ ] **INC007-M1-S1.1-AC03** — No safety-critical control or key binding is silently removed.

#### Sprint 1.2 — Shared visual tokens and component consistency
- [ ] Define reusable semantic styles for surfaces, borders, headings, selected/focused items, positive/warning/critical states, disabled controls and secondary metadata.
- [ ] Normalise panel borders, padding, spacing, alignment, section headings, separators and status presentation.
- [ ] Standardise selection and focus indicators across tree rows, tables, cards, filters, dialogs and buttons.
- [ ] Standardise terminology for device, partition, filesystem, mount, capacity, health, activity and freshness.
- [ ] Remove decoration that consumes scarce terminal width without conveying information.
- [ ] Ensure colour is backed by text/symbol semantics; test with colour disabled or limited.

**Acceptance**
- [ ] **INC007-M1-S1.2-AC01** — Shared components use consistent semantic styles and interaction states.
- [ ] **INC007-M1-S1.2-AC02** — No screen relies on colour alone to communicate warning, health, selection or availability.
- [ ] **INC007-M1-S1.2-AC03** — Styling changes do not alter domain data, operation semantics or storage safety.
- [ ] **INC007-M1-S1.2-AC04** — Component-level regression/snapshot coverage exists where the test harness supports stable assertions.

#### Sprint 1.3 — Layout rhythm and typographic hierarchy
- [ ] Align labels and values consistently; use stable columns for units, rates and capacities.
- [ ] Distinguish headings, primary values, secondary descriptions and tertiary metadata without excessive borders or all-caps text.
- [ ] Use whitespace and grouping to communicate relationships; avoid unnecessary nested boxes.
- [ ] Establish truncation/expansion rules for long paths, model names, UUIDs and mount points; preserve access to the full value.
- [ ] Apply consistent spacing, wording and severity conventions to dialogs and notifications.

**Acceptance**
- [ ] **INC007-M1-S1.3-AC01** — Related screens use consistent spacing and alignment.
- [ ] **INC007-M1-S1.3-AC02** — Long values remain inspectable and are never silently mistaken for complete values when truncated.
- [ ] **INC007-M1-S1.3-AC03** — Layout remains understandable at all documented test widths.

**M1 exit gate:** A documented visual system is applied consistently across all screens. No essential meaning depends on colour or decoration.

### M2 — Make storage information immediately legible

**Outcome:** Users can understand what a device is, how it relates to other storage layers, where capacity is going and what state it is in without hunting through disconnected panels.

#### Sprint 2.1 — Storage topology and identity presentation
- [ ] Refine the topology tree's visual grammar so physical devices, partitions, mapper/device-mapper layers, filesystems and mount instances are distinguishable.
- [ ] Make parent/child and backing relationships apparent without falsifying or flattening the storage model.
- [ ] Present device identity consistently: path/name, model/description, transport/type, capacity and relevant state.
- [ ] Present filesystem identity separately: type/version, label, UUID, mount target(s) and mount state.
- [ ] Use concise badges/symbols only for meaningful, consistently defined states.
- [ ] Keep unfamiliar device and filesystem types visible; unknown must not look like a known type.

**Acceptance**
- [ ] **INC007-M2-S2.1-AC01** — Device, partition/block-layer and filesystem capacities are distinguishable.
- [ ] **INC007-M2-S2.1-AC02** — Multiple mounts and layered relationships remain inspectable and are not misrepresented as one-to-one relationships.
- [ ] **INC007-M2-S2.1-AC03** — Unknown types remain visible and explicitly identified as unknown/unclassified.
- [ ] **INC007-M2-S2.1-AC04** — Existing topology navigation, selection and expansion semantics remain intact.

#### Sprint 2.2 — Details panel and information architecture
- [ ] Reorganise details into predictable groups: identity, topology/relationships, filesystem and mounts, capacity, performance/activity, health and operational state.
- [ ] Show decision-relevant fields first; place low-frequency technical identifiers in a secondary/detail region without hiding them.
- [ ] Use consistent labels, units, alignment and missing-value language.
- [ ] Avoid redundant repetition unless it supports navigation or comparison.
- [ ] Keep details correctly scoped to the selected object and make that object's identity unambiguous.

**Acceptance**
- [ ] **INC007-M2-S2.2-AC01** — The same field has the same label, unit and meaning across screens.
- [ ] **INC007-M2-S2.2-AC02** — Filesystem properties are never implied to belong to a physical disk, or vice versa.
- [ ] **INC007-M2-S2.2-AC03** — Missing, unsupported and not-applicable fields are differentiated where the model supports that distinction.
- [ ] **INC007-M2-S2.2-AC04** — Selection changes cannot leave stale values from the previous object.

#### Sprint 2.3 — Capacity visualisation and comparison
- [ ] Refine capacity bars and legends in topology summaries and the dedicated disk visualisation.
- [ ] Present total, used, available-to-user and reserved/unavailable capacity as distinct quantities where source data supports them.
- [ ] Align numeric values and percentages; apply a consistent IEC unit policy (KiB, MiB, GiB, TiB) and scale-appropriate precision.
- [ ] Make active sorting and filtering visible, including sort key and direction.
- [ ] Keep visualisation filter/sort state independent from the topology tree.
- [ ] Clearly represent whole-device filesystems, partitions, layered filesystems and unmounted filesystems.

**Acceptance**
- [ ] **INC007-M2-S2.3-AC01** — Every graph segment is explained; reserved/unavailable capacity is never labelled free.
- [ ] **INC007-M2-S2.3-AC02** — Filesystem free capacity uses available-to-user measurements, not merely total minus used.
- [ ] **INC007-M2-S2.3-AC03** — Unknown or contradictory measurements suppress affected values/graphs rather than generating plausible false displays.
- [ ] **INC007-M2-S2.3-AC04** — Units and rounding are consistent; precision loss does not change apparent meaning.
- [ ] **INC007-M2-S2.3-AC05** — Existing independent-screen and independent-filter behaviour is preserved.

**M2 exit gate:** A user can identify the selected storage object, understand its place in the storage stack and interpret its capacity without conflating device, partition and filesystem measurements.

### M3 — Turn telemetry into useful, honest signal

**Outcome:** Live activity and health are informative at a glance, without noisy updates or false certainty.

#### Sprint 3.1 — Activity and performance presentation
- [ ] Refine read/write throughput with aligned values, explicit units and clear per-device attribution.
- [ ] Make the rolling activity trace legible at narrow and wide widths; label its time window and distinguish read from write activity.
- [ ] Present idle, active, unknown and unavailable states distinctly.
- [ ] Keep throughput and filesystem-capacity concepts separate.
- [ ] Use restrained change emphasis only for material changes; do not animate every polling tick.

**Acceptance**
- [ ] **INC007-M3-S3.1-AC01** — Rates have explicit units and correspond to the correct device.
- [ ] **INC007-M3-S3.1-AC02** — First sample, counter reset, missing counter and disappearing device remain unknown rather than zero.
- [ ] **INC007-M3-S3.1-AC03** — Trace time window and series meaning are visible without relying on colour perception.
- [ ] **INC007-M3-S3.1-AC04** — Routine polling does not disrupt focus, selection, scroll or layout.

#### Sprint 3.2 — Health, freshness and source confidence
- [ ] Present health separately from filesystem utilisation and I/O activity.
- [ ] Distinguish last successful inventory refresh, filesystem-capacity sample, I/O sample and health sample where useful.
- [ ] Make stale data visually and textually explicit; retain the last good snapshot on failure while identifying it as stale.
- [ ] Distinguish unavailable hardware/tooling, permission-denied telemetry, unsupported attributes and actual reported warnings.
- [ ] Ensure health summaries do not overstate SMART/NVMe data or imply that absence of a warning proves health.

**Acceptance**
- [ ] **INC007-M3-S3.2-AC01** — Every freshness indicator identifies the data source/sample it describes.
- [ ] **INC007-M3-S3.2-AC02** — Stale values cannot be mistaken for current values.
- [ ] **INC007-M3-S3.2-AC03** — Unsupported/unavailable health data is not presented as healthy.
- [ ] **INC007-M3-S3.2-AC04** — Failed refresh does not erase last-known-good inventory or silently relabel it current.

#### Sprint 3.3 — Change awareness without dashboard noise
- [ ] Add restrained indicators for meaningful changes in capacity, mount state, device presence and health where reliable comparison is possible.
- [ ] Avoid duplicate notifications for routine background polling and manually requested refreshes.
- [ ] Make warnings actionable: identify affected object, condition and whether state is current or stale.
- [ ] Keep transient events bounded so they cannot obscure the workspace.
- [ ] Standardise notification severity and wording.

**Acceptance**
- [ ] **INC007-M3-S3.3-AC01** — Material changes are discoverable without a stream of low-value notifications.
- [ ] **INC007-M3-S3.3-AC02** — Warnings identify their subject and never imply an action occurred when it did not.
- [ ] **INC007-M3-S3.3-AC03** — Event presentation remains bounded during long-running sessions.

**M3 exit gate:** Live telemetry is readable, attributable and honest about freshness and uncertainty. It adds signal rather than visual noise.

### M4 — Make keyboard interaction discoverable and efficient

**Outcome:** Users reach common tasks quickly while retaining predictable, keyboard-first control.

#### Sprint 4.1 — Keyboard model and persistent affordances
- [ ] Audit/rationalise shortcuts across every screen and modal; resolve collisions and document context-sensitive bindings.
- [ ] Provide concise persistent key hints for actions relevant to the current screen and focus context.
- [ ] Ensure focus is visible and keyboard traversal reaches every interactive control.
- [ ] Standardise Escape/back/quit semantics; prevent accidental exit when a modal or secondary screen should consume the key.
- [ ] Preserve established navigation shortcuts unless a documented compatibility decision is made.

**Acceptance**
- [ ] **INC007-M4-S4.1-AC01** — Every interactive feature is reachable and operable without a mouse.
- [ ] **INC007-M4-S4.1-AC02** — Key hints accurately reflect current context and do not advertise unavailable actions.
- [ ] **INC007-M4-S4.1-AC03** — Escape/back/quit behaviour is consistent, tested and safe.
- [ ] **INC007-M4-S4.1-AC04** — No shortcut bypasses confirmation or silently changes an existing navigation key's meaning.

#### Sprint 4.2 — Command palette and contextual actions
- [ ] Implement a terminal-native command palette; Ctrl+P is the candidate shortcut, subject to the binding audit. Retain / for search unless a better non-conflicting mapping is demonstrated.
- [ ] Provide searchable commands with concise descriptions and visible shortcuts.
- [ ] Scope commands to current screen, selected object, permissions and application state.
- [ ] Expose existing safe navigation, refresh, search, sort, copy, details, usage analysis, help and existing guarded operations where contextually valid.
- [ ] Route mount, unmount and power-off through the existing confirmation and verification workflow; no faster unsafe path may be introduced.
- [ ] Add contextual actions for the selected object without obscuring primary details or topology.

**Acceptance**
- [ ] **INC007-M4-S4.2-AC01** — Palette commands invoke the same underlying handlers as existing controls; no duplicate implementation changes semantics.
- [ ] **INC007-M4-S4.2-AC02** — Unavailable commands are hidden or clearly disabled with a useful explanation.
- [ ] **INC007-M4-S4.2-AC03** — State-changing actions retain every existing safety check and confirmation.
- [ ] **INC007-M4-S4.2-AC04** — Palette open, search, selection, cancellation and execution are keyboard-testable.
- [ ] **INC007-M4-S4.2-AC05** — Palette works at constrained widths and does not trap focus.

#### Sprint 4.3 — Search, sorting and navigation history
- [ ] Improve quick-search feedback: active query, match count where available, clear/reset affordance and no-results state.
- [ ] Make active sort key and direction visible and easy to change.
- [ ] Provide a predictable way to revisit previous selection/context where this can be done without stale-object ambiguity.
- [ ] Preserve independent state between topology and disk visualisation screens.
- [ ] Keep search and sorting responsive for large inventories.

**Acceptance**
- [ ] **INC007-M4-S4.3-AC01** — Search, sorting and navigation state are visible and reversible.
- [ ] **INC007-M4-S4.3-AC02** — Returning to prior context never selects a different object merely because list order changed; use stable identity and safe fallback when the object disappeared.
- [ ] **INC007-M4-S4.3-AC03** — Screen-local state remains isolated.
- [ ] **INC007-M4-S4.3-AC04** — Large-inventory interaction meets the agreed responsiveness budget.

#### Sprint 4.4 — Help and command discoverability
- [ ] Provide concise, searchable or clearly grouped help for global and context-sensitive controls.
- [ ] Group help by navigation, inspection, filtering/sorting, telemetry and guarded operations.
- [ ] Keep README, CLI reference, manual page and in-app help aligned.
- [ ] Explain optional utilities and permissions when a user encounters an unavailable feature, without flooding normal use with warnings.

**Acceptance**
- [ ] **INC007-M4-S4.4-AC01** — Help reflects actual bindings and current behaviour.
- [ ] **INC007-M4-S4.4-AC02** — No stale or undocumented shortcut remains in user-facing documentation.
- [ ] **INC007-M4-S4.4-AC03** — A first-time user can discover core workflows without reading source code.

**M4 exit gate:** Core workflows are discoverable and operable entirely from the keyboard; palette/context actions reuse established safe handlers.

### M5 — Resilience, accessibility and final finish

**Outcome:** The interface remains composed and dependable across real terminals, changing inventories and long-running sessions.

#### Sprint 5.1 — Responsive terminal behaviour
- [ ] Define/test narrow, medium and wide breakpoints for topology, details, disk visualisation, directory usage and dialogs.
- [ ] Reflow or collapse secondary information before essential values or controls become unusable.
- [ ] Handle long device names, paths, UUIDs, many partitions, deep topology and large inventories.
- [ ] Verify resize while focused in each screen/modal; preserve selection, focus and sensible scroll position.
- [ ] Ensure fixed headers, legends and controls do not consume the viewport at small heights.

**Acceptance**
- [ ] **INC007-M5-S5.1-AC01** — Each screen remains operable at documented minimum terminal dimensions.
- [ ] **INC007-M5-S5.1-AC02** — Resizing does not lose selected object, corrupt filters or strand focus.
- [ ] **INC007-M5-S5.1-AC03** — Essential actions/status remain visible or reachable at narrow sizes.
- [ ] **INC007-M5-S5.1-AC04** — Overflow is deliberate and scrollable, not invisibly clipped.

#### Sprint 5.2 — Terminal capability and accessibility fallback
- [ ] Test full-colour, limited-colour and monochrome terminals.
- [ ] Provide ASCII/low-Unicode fallbacks for graphs, borders, arrows and status symbols where needed.
- [ ] Avoid ambiguous glyphs with inconsistent display widths; verify alignment in representative terminal emulators.
- [ ] Convey status through text as well as colour, shape or symbol.
- [ ] Check contrast and legibility in light and dark terminal themes.

**Acceptance**
- [ ] **INC007-M5-S5.2-AC01** — Essential information survives loss of colour or selected Unicode glyphs.
- [ ] **INC007-M5-S5.2-AC02** — Tables and graphs remain aligned with fallback glyphs.
- [ ] **INC007-M5-S5.2-AC03** — Interface remains usable over conventional SSH terminals without mouse support.

#### Sprint 5.3 — Redraw performance and long-running stability
- [ ] Profile polling/redraw paths; update only widgets whose displayed data changed.
- [ ] Avoid full-screen flicker, unnecessary widget recreation and repeated layout recalculation.
- [ ] Verify slow discovery/health commands never block keyboard interaction or shutdown.
- [ ] Exercise repeated resize, refresh, screen switching, cancellation and device disappearance/reappearance.
- [ ] Verify worker cancellation, task cleanup and shutdown leave no orphaned subprocesses or noisy traceback.
- [ ] Define measurable responsiveness budgets for navigation, palette opening, search and redraw on a representative large inventory.

**Acceptance**
- [ ] **INC007-M5-S5.3-AC01** — Routine telemetry updates cause no visible flicker or interaction jumps.
- [ ] **INC007-M5-S5.3-AC02** — Navigation and palette response meet documented budgets on the reference inventory.
- [ ] **INC007-M5-S5.3-AC03** — Repeated screen switching/refresh does not leak workers, tasks or stale UI state.
- [ ] **INC007-M5-S5.3-AC04** — Shutdown remains prompt and clean during active polling or cancellable work.

#### Sprint 5.4 — Empty, error, warning and recovery states
- [ ] Review empty inventory, no search matches, missing utility, permission denial, unsupported hardware, stale telemetry, partial inventory, command timeout and device disappearance.
- [ ] Ensure errors identify failed operation/data source and offer a safe next step where one exists.
- [ ] Distinguish recoverable warnings from fatal application errors.
- [ ] Preserve last-known-good data on refresh failure and make recovery status explicit.
- [ ] Remove generic success messages where they add no information.

**Acceptance**
- [ ] **INC007-M5-S5.4-AC01** — Every expected degraded state has a deliberate presentation and regression coverage.
- [ ] **INC007-M5-S5.4-AC02** — Error states do not hide the rest of the usable application.
- [ ] **INC007-M5-S5.4-AC03** — Recovery does not require restart unless the underlying system condition genuinely requires it.

#### Sprint 5.5 — Live-host visual acceptance and release artefacts
- [ ] Run the complete UI acceptance matrix on a real Linux host with representative inventory.
- [ ] Capture genuine screenshots of topology, details, disk visualisation, directory usage, command palette/help and at least one meaningful warning/stale state.
- [ ] Record terminal emulator, dimensions, host/distro/kernel, Python and Disk View versions for each acceptance session.
- [ ] Review screenshots for visual regressions; refresh README imagery only from the accepted implementation.
- [ ] Reconcile README, in-app help, CLI reference, man page, troubleshooting guide, INC-006 and 1.0 golden path.
- [ ] Record limitations explicitly; do not claim hardware or terminal combinations that were not tested.

**Acceptance**
- [ ] **INC007-M5-S5.5-AC01** — Live acceptance covers narrow, medium and wide dimensions and at least one constrained/SSH-style terminal profile.
- [ ] **INC007-M5-S5.5-AC02** — Screenshots are genuine captures from the tested application and match committed code.
- [ ] **INC007-M5-S5.5-AC03** — Critical visual/interaction defects are resolved and regression-tested.
- [ ] **INC007-M5-S5.5-AC04** — Documentation and screenshots describe the actual interface.

**M5 exit gate:** Responsive layout, terminal fallbacks, redraw performance, degraded states and live-host acceptance are demonstrated with reproducible evidence.

## 5. Cross-milestone quality gates

Every sprint must preserve these invariants:
- [ ] No regression in topology, visualisation, usage-analysis or guarded-operation workflows.
- [ ] No UI operation blocks the event loop with discovery, health commands or filesystem scans.
- [ ] Polling/redraw does not change selection, focus, filter, sort or scroll state without explicit user action or documented object-disappearance fallback.
- [ ] Unknown, stale, unavailable or contradictory values are never rendered as valid zero or healthy state.
- [ ] No colour-only status semantics; keyboard-only use remains complete.
- [ ] No new destructive storage capability is introduced by this increment.
- [ ] Existing confirmations, revalidation, privilege boundaries and post-operation verification remain authoritative.
- [ ] Automated tests use fixtures and mocked system boundaries; host acceptance is separately controlled.
- [ ] Performance is measured on a representative large inventory, not asserted from code inspection.

## 6. Test and acceptance strategy

### Automated regression
- Textual screen tests for affected screens, modals, focus paths and key bindings.
- Stable snapshot/render tests where meaningful; avoid brittle snapshots of incidental widget internals.
- Narrow/medium/wide dimensions, small terminal height, long identifiers, deep trees, large inventories and missing-value tests.
- Tests proving polling does not reset selection, focus, scroll, filters, sort or active screen.
- Palette filtering, contextual command availability, cancellation and dispatch-to-existing-handler tests.
- Safety tests proving palette/context dispatch cannot bypass confirmation, revalidation or verification.
- Unicode/ASCII fallback and colour-independent label tests.
- Performance tests or repeatable profiling scripts for redraw, navigation, search and palette response.
- Full existing suite, Ruff, compilation, wheel/sdist build and installed-package smoke tests.

### Live-host acceptance
Record Linux distribution, kernel, Python and Disk View versions; terminal emulator, dimensions, colour/Unicode capability and local/SSH status; inventory shape and scenario; expected/observed behaviour; genuine screenshot/recording where appropriate; defects, fixes, commit and retest evidence.

Automated tests do not replace visual acceptance. Do not claim SMART/NVMe acceptance on unavailable hardware. Do not perform destructive storage operations merely to create screenshots or test data.

## 7. Delivery sequence and dependencies

1. M1 establishes shared visual language before individual screens are restyled.
2. M2 applies it to storage identity, details and capacity presentation.
3. M3 refines telemetry after its data semantics and freshness guarantees are verified.
4. M4 improves discoverability while reusing existing safe action handlers.
5. M5 hardens responsive behaviour, accessibility, performance and degraded states, then completes live acceptance.

Sprints may overlap where safe, but dependent acceptance gates may not be skipped. W1 correctness defects take precedence over cosmetic work in the affected area.

## 8. Status ledger

| Milestone | Status | Evidence / outstanding work |
|---|---|---|
| M1 — Visual system | Active | Screen inventory and keyboard map recorded; semantic stylesheet tokens and a regression guard implemented. Layout/focus/terminal-profile coverage and live visual review remain open. |
| M2 — Storage information | Active | Existing topology, grouped detail fields and truthful capacity graphs audited; remaining identity/hierarchy and terminal-width review is open. |
| M3 — Telemetry signal | Active | Separate five-minute read/write traces and material inventory-change classification implemented with regression tests. Freshness display exists; health-source distinctions and long-session behaviour still need acceptance. |
| M4 — Keyboard interaction | Active | Searchable Ctrl+P palette dispatches through existing handlers; contextual help and exact search-match count implemented. Full focus traversal and large-inventory responsiveness remain open. |
| M5 — Resilience and finish | Active | ASCII graph/trace and Rich panel-border fallback implemented; directory-usage layout styles added. Full terminal matrix, redraw profiling, degraded-state matrix and live-host acceptance remain open. |

[Cross-milestone implementation evidence](evidence/INC007-M1-M5-implementation.md) records the current source-level changes, regression criteria and remaining acceptance gates.

### Sprint status
- **1.1 — Interface inventory and design audit:** source audit recorded; responsive fixture matrix and complete focus-order exercise remain outstanding. Partial; not accepted.
- **1.2 — Shared visual tokens and component consistency:** semantic tokens and regression guard implemented; exact-commit CI passed on the 170-test four-version matrix; live visual review pending. Partial; not accepted.
- **1.3 — Layout rhythm and typographic hierarchy:** details reorganised into explicit identity, capacity/activity, filesystem/partition and topology groups; shared text/focus tokens and long-value regressions added. Cross-screen spacing/typography review and live acceptance remain open.
- **2.1 — Storage topology and identity:** details expose serial, partition UUID/type/table and backing/holder relationships; rendered regression covers multiple mounts, multiple backing devices, unknown filesystem type and separate block/filesystem capacities. Live deep-layer tree review remains open.
- **2.2 — Details panel:** grouped Device Identity, Block Capacity & Activity, Filesystem & Partition, and Topology sections implemented; long path/serial/filesystem UUID/partition UUID and multiple-mount/layer regressions added and CI verified; full missing-value and stale-selection matrix outstanding.
- **2.3 — Capacity visualisation:** existing used/available/reserved graph semantics retained; ASCII rendering fallback added; capacity/contradiction/available-space tests pass CI; precision/terminal acceptance outstanding.
- **3.1 — Activity and performance:** distinct read/write five-minute traces implemented (30 ten-second buckets each); automated regression added and CI verified.
- **3.2 — Health, freshness and source confidence:** independent inventory/filesystem/I/O/health refresh status remains exposed; material health-status transitions are now detected and reported once; full source/error taxonomy review outstanding.
- **3.3 — Change awareness:** added/removed devices, mount changes and health-status transitions are reported once; capacity notifications suppress routine churn and require a total-size/unknown-state change or a delta of at least max(64 MiB, 1% of filesystem total). Regressions cover material changes and small-write suppression; CI verified.
- **4.1 — Keyboard model and persistent affordances:** existing bindings documented in the in-app help; primary topology focus traversal, visualisation filter/sort focus, usage-tree focus and previous-selection binding covered by tests; full dialog/cross-screen focus/collision matrix outstanding; guarded-operation confirmations now default focus to Cancel with Enter/Tab regression coverage; primary keyboard tests pass CI.
- **4.2 — Command palette:** searchable Ctrl+P palette dispatches to existing application handlers, including guarded operation paths; contextual availability, filter/dispatch, cancellation and guarded-operation regressions pass CI.
- **4.3 — Search, sorting and navigation history:** exact matching-node count appears in the topology root label; `b` returns to the previous still-visible node by stable identity, with regression coverage. The 410-node rebuild budget passes CI; broader search/sort responsiveness acceptance remains open.
- **4.4 — Help and discoverability:** contextual help, README, CLI reference and manual page now document palette, navigation, secondary screens and Cancel-first confirmations; troubleshooting alignment remains outstanding.
- **5.1 — Responsive terminal behaviour:** existing topology/visualisation resize logic retained; directory-usage styles and narrow/wide scroll-layout regression added. Narrow/wide usage focus/scroll, topology small-height, long-identifier and visualisation resize/focus tests pass CI; full screen/modal size matrix outstanding.
- **5.2 — Terminal capability and accessibility:** ASCII detection, ASCII capacity graph/trace glyphs and ASCII Rich panel borders implemented; ASCII detection/graph/trace regressions pass CI; monochrome/light-theme and real-emulator acceptance outstanding.
- **5.3 — Redraw performance and stability:** added a 410-node topology rebuild/search regression with a two-second budget; automated CI verified; repeated refresh/resize/screen-switch and long-session profiling remain outstanding.
- **5.4 — Degraded states and recovery:** no-match/filter-clear recovery added; existing stale-snapshot retention, permission-denied, disappearing-entry, symlink-race, cancellation and entry-limit handling are covered by regression tests. Timeout and complete device-disappearance UI acceptance remain outstanding; current degraded-state regressions pass CI.
- **5.5 — Live-host acceptance:** outstanding; no genuine host screenshots or distro/terminal acceptance claimed.



## 9. Evidence and acceptance discipline

INC-007 is governed by the mandatory [Quality and completeness assurance protocol](../docs/QUALITY-ASSURANCE-PROTOCOL.md). Every one of the eighteen sprints must have stable criterion IDs and a requirement-to-evidence traceability record. For each criterion, record the implementation symbol/path and full commit SHA, positive and negative tests, regression scope, exact execution evidence, CI run with matching head SHA, and genuine host evidence where required.

A sprint cannot be closed by a code diff or green CI alone. Its delivery packet must state which criteria are implemented, locally verified, CI verified, behaviour verified and host accepted; include exact commands and outcomes; disclose mocked/unavailable cases; and link defects, fixes and retests. Milestone acceptance requires an evidence-led independent review and no unresolved blocking defect. Do not weaken or silently defer criteria to manufacture a pass.

## 10. Completion definition

INC-007 is complete only when every sprint criterion is satisfied or an explicit approved deferral is recorded; all five milestone gates pass; automated regression, static checks and packaging checks pass on the supported Python matrix; live-host acceptance is recorded with genuine screenshots and terminal/environment details; W2 status/evidence is updated accurately; user documentation matches implementation; and no safety, correctness or performance regression remains unresolved.

A visually attractive screenshot, passing unit tests, or implementation without live-terminal review is not sufficient for completion.
