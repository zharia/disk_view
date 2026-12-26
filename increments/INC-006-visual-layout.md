# INC-006 — Restore the visual disk layout

**Status:** Reworked to the required dedicated visualisation screen; CI verification pending; live-terminal review and screenshot remain open
**Depends on:** INC-002 / M1, INC-003 / M2, post-audit hardening

## Objective

Restore the original visual disk/partition overview on its **own dedicated screen**, separate from the topology tree. The visualisation must show physical disks, partitions and explicit graphs of used and free filesystem space. The topology explorer remains its own screen with its existing navigation behaviour.

## Product decisions

- Physical disks are represented by independent visual panels, with model, path, capacity and transport.
- Partition and meaningful layered/filesystem nodes are represented as cards beneath the owning physical disk.
- The topology tree and disk visualisation are separate screens; the visualisation is opened with `v` and exited with `Esc` or `q`.
- The topology tree retains its established keyboard navigation and expansion behaviour.
- The visualisation has its own filter and sort controls over the shared inventory.
- Each filesystem card shows used capacity and a separate free-space graph based on available-to-user capacity; reserved/unavailable capacity is not misrepresented as free.
- Graphs are rendered only when total, used, available and utilisation measurements are internally consistent. The reported percentage must agree with used / total within one percentage point.
- Each screen uses the available terminal area independently; the visualisation is not squeezed beside the tree.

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
- [x] Keep visualisation and topology on separate screens.
- [x] Preserve shared details, filtering and sorting.

## Sprint 2 — Interaction and verification

- [x] Preserve topology navigation and expansion shortcuts.
- [x] Synchronise selected topology node with the visual representation and details.
- [x] Add regression tests for screen separation, return navigation, free-space graph output, j / k / h / l / Enter / Space / p semantics, responsive topology layout, contradictory capacity data, and whole-device filesystems.
- [x] Implement responsive three-pane sizing for narrow and wide terminals.
- [ ] Run the full test suite, Ruff checks and packaging/CI matrix against the dedicated-screen implementation.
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
