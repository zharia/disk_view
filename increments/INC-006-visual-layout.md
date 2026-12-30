# INC-006 — Restore the visual disk layout

**Status:** Dedicated visualisation screen, independently scrollable disk list, quiet background inventory polling, low-overhead filesystem telemetry and live block I/O display implemented; automated CI verification recorded in the 1.0 programme. Live-host validation and screenshot refresh remain outstanding. See [1.0 Golden Path](../docs/RELEASE-1.0-PLAN.md), W2.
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

The previous correction incorrectly placed the visualisation beside the topology tree. The required design is two distinct screens. The revised implementation:

- removes the visual panel from the topology workspace entirely;
- adds a dedicated full-screen visualisation, opened with `v` and dismissed with `Esc` or `q`;
- retains the topology tree and its existing navigation keys on the topology screen;
- adds separate used and free-space graphs to each filesystem card, with reserved/unavailable capacity distinguished;
- provides independent filter and sort controls plus a redraw shortcut on the visualisation screen;
- scopes topology navigation and storage-operation shortcuts to the topology screen;
- validates capacity inputs before drawing either graph.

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
- [x] Add regression tests for screen separation, return navigation, free-space graph output, independent visualisation filtering, j / k / h / l / Enter / Space / p semantics, responsive layouts, contradictory capacity data, and whole-device filesystems.
- [x] Implement responsive sizing independently for the topology and visualisation screens.
- [x] Put the full disk-panel list inside its own vertically scrollable viewport; keep the heading, legend, status and filter/sort controls fixed above it.
- [x] Suppress success notifications for routine and manually requested inventory refreshes; preserve failure notifications and stale-state reporting.
- [x] Run the full test suite, Ruff checks and packaging/CI matrix — the original INC-006 baseline [CI run 51941186999](https://github.com/zharia/disk_view/actions/runs/51941186999) passed all 113 tests on Python 3.10–3.13. Subsequent updater and release-workflow changes also passed the full four-version matrix; latest verified run: [CI run 52593285925](https://github.com/zharia/disk_view/actions/runs/52593285925), including compilation, Ruff, wheel/sdist builds and smoke tests, and regression tests.
- [ ] Verify the actual rendering against a live Linux inventory at narrow, medium and wide terminal sizes.
- [ ] Replace or recapture the README screenshot from the corrected interface.

## Live telemetry

- [x] Refresh mounted filesystem total/used/available capacity every 2 seconds through `statvfs`, without invoking a full device discovery scan.
- [x] Make `r` trigger a real shared inventory refresh from either screen.
- [x] Refresh full block topology, partition and mount inventory every 30 seconds; `r` still forces an immediate full refresh.
- [x] Sample Linux sysfs block read/write sector counters every second and calculate per-device byte rates from monotonic-time deltas.
- [x] Display per-device read/write throughput and a bounded rolling activity trace on the visualisation screen; show selected-node rates in topology details.
- [x] Treat first samples, counter resets and disappearing devices as unknown rather than zero activity.
- [x] Refresh optional SMART/NVMe device-health telemetry independently every 60 seconds.
- [x] Display live/stale state and the last successful inventory and health update times.
- [x] Preserve the selected node and expanded topology branches when inventory is rebuilt.
- [ ] Verify polling and live rendering against a real Linux host with changing filesystem usage, active block I/O and SMART-capable devices.

## Safety invariants

- No storage operation is implemented in the visual widgets. Existing confirmation, identity revalidation and post-operation verification remain authoritative.
- The visualisation is a presentation of the current inventory snapshot, not a new discovery source.
- Device capacity and filesystem capacity remain distinct.
- Missing or invalid capacity telemetry is never converted into a plausible-looking percentage.
- Layered devices remain inspectable in the topology tree even when a concise visual card cannot express every relationship.

## Completion gate

INC-006 remains open until the corrected UI has been reviewed against a live Linux inventory at narrow, medium and wide terminal sizes, live filesystem/I/O/health polling has been observed on a host with suitable activity and hardware, and the README screenshot has been recaptured from the corrected dedicated visualisation screen. Automated regression and CI gates have passed; they do not substitute for these host-level acceptance checks.
