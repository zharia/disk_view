# INC-006 — Restore the visual disk layout

**Status:** Corrective implementation and 110-test CI matrix passed on Python 3.10–3.13; live-terminal review and screenshot remain open
**Depends on:** INC-002 / M1, INC-003 / M2, post-audit hardening

## Objective

Restore the original visual disk/partition overview **alongside** the existing storage topology tree. The two representations are complementary views of one inventory and must remain visible together. Neither may replace, hide, or disable the other.

## Product decisions

- Physical disks are represented by independent visual panels, with model, path, capacity and transport.
- Partition and meaningful layered/filesystem nodes are represented as cards beneath the owning physical disk.
- The topology tree remains present and retains its established keyboard navigation and expansion behaviour.
- Selecting a node in the tree updates the shared detail and health panels and highlights the corresponding visual card.
- Search and sorting operate on the shared inventory and update both representations.
- Filesystem utilisation bars are rendered only when percentage, total and used capacity are present, in range, and mutually consistent. The percentage must agree with used / total within one percentage point.
- Both representations and the detail pane adapt to terminal width. Narrow terminals stack the panes vertically rather than hiding one.

## Corrective implementation

The initial implementation incorrectly made the visual panel and topology tree mutually exclusive and repurposed tree-navigation shortcuts for visual-card navigation. That contradicted the additive requirement. The corrective implementation:

- keeps the visual panel and topology tree visible simultaneously;
- restores j / k, h / l, Enter, Space, and p to the topology tree;
- removes the visual/topology mode toggle and prevents p from changing views;
- synchronises tree selection, details, health information and visual highlighting;
- gives all three workspace panes responsive widths/heights;
- rejects percentages that contradict used / total capacity.

## Sprint 1 — Visual overview

- [x] Restore independent physical-disk panels.
- [x] Render partition/layer cards with labels, paths, filesystem type, capacity and mount state.
- [x] Render proportional used/free bars only for validated filesystem measurements.
- [x] Retain layered-device links in card context.
- [x] Keep visual and topology representations visible together.
- [x] Preserve shared details, filtering and sorting.

## Sprint 2 — Interaction and verification

- [x] Preserve topology navigation and expansion shortcuts.
- [x] Synchronise selected topology node with the visual representation and details.
- [x] Add regression tests for simultaneous visibility, j / k / h / l / Enter / Space / p semantics, responsive resizing, and contradictory capacity data across the visual cards, topology labels and details pane, plus whole-device filesystems.
- [x] Implement responsive three-pane sizing for narrow and wide terminals.
- [x] Run the full test suite, Ruff checks and packaging/CI matrix on commit `88bceba` — [CI run 51939503626](https://github.com/zharia/disk_view/actions/runs/51939503626) passed all 110 tests on Python 3.10–3.13, plus static checks and wheel/sdist build/import smoke tests.
- [ ] Verify the actual rendering against a live Linux inventory at narrow, medium and wide terminal sizes.
- [ ] Replace or recapture the README screenshot from the corrected interface.

## Safety invariants

- No storage operation is implemented in the visual widgets. Existing confirmation, identity revalidation and post-operation verification remain authoritative.
- The visualisation is a presentation of the current inventory snapshot, not a new discovery source.
- Device capacity and filesystem capacity remain distinct.
- Missing or invalid capacity telemetry is never converted into a plausible-looking percentage.
- Layered devices remain inspectable in the topology tree even when a concise visual card cannot express every relationship.

## Completion gate

INC-006 is complete only when the corrected UI regression tests and full CI matrix pass, live terminal layouts have been reviewed, and the README screenshot represents the corrected simultaneous-view interface.
