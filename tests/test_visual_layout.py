"""Regression coverage for the restored, additive visual disk overview."""
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from rich.console import Console
from textual.widgets import Tree
from textual.containers import VerticalScroll

from disk_view import disk_tui
from disk_view.models import StorageNode


class VisualDiskLayoutTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.manager = disk_tui.device_manager
        self.original = (
            self.manager._storage_nodes, self.manager._roots,
            self.manager._mounts, self.manager._health_cache,
            self.manager._partitions, self.manager._filesystems,
        )
        disk = StorageNode(
            id="disk:8:0", name="sda", path="/dev/sda", node_type="disk",
            size=2_000_000, model="Fixture SSD", transport="sata",
            children=["part:8:1"],
        )
        partition = StorageNode(
            id="part:8:1", name="sda1", path="/dev/sda1", node_type="part",
            size=2_000_000, parent_id=disk.id, parent_name="sda",
            filesystem_type="ext4", filesystem_label="system",
            filesystem_size=1_000_000, filesystem_used=650_000,
            filesystem_available=350_000, filesystem_use_percent=65.0,
            mount_points=["/"],
        )
        self.manager._storage_nodes = {disk.id: disk, partition.id: partition}
        self.manager._roots = [disk.id]
        self.manager._mounts = []
        self.manager._health_cache = {}
        self.manager._partitions = {}
        self.manager._filesystems = []

    def tearDown(self):
        (
            self.manager._storage_nodes, self.manager._roots,
            self.manager._mounts, self.manager._health_cache,
            self.manager._partitions, self.manager._filesystems,
        ) = self.original

    def test_shared_visual_tokens_are_defined_and_used(self):
        stylesheet = Path(disk_tui.__file__).with_name("disk_tui.tcss").read_text(
            encoding="utf-8"
        )
        required_tokens = (
            "$surface-root", "$surface-header", "$surface-overview",
            "$surface-toolbar", "$surface-panel", "$surface-details",
            "$text-primary", "$text-secondary", "$accent",
            "$critical-border", "$warning-border", "$focus-border",
            "$text-on-accent", "$text-disabled",
        )
        for token in required_tokens:
            with self.subTest(token=token):
                self.assertGreaterEqual(stylesheet.count(token), 2)
        # Widget rules consume semantic tokens rather than duplicating raw
        # palette values; the literal values live only in the token block.
        self.assertIn("Screen {\n    background: $surface-root;", stylesheet)
        self.assertIn("#topology {\n    width: 62%;\n    height: 1fr;\n    border: round $accent;", stylesheet)

    async def test_topology_focus_order_is_keyboard_reachable(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("/")
            await pilot.pause()
            self.assertEqual(app.focused.id, "search")
            await pilot.press("tab")
            self.assertEqual(app.focused.id, "sort")
            await pilot.press("tab")
            self.assertEqual(app.focused.id, "topology")
            await pilot.press("tab")
            self.assertEqual(app.focused.id, "details")

    async def test_command_palette_filters_and_dispatches_existing_action(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("ctrl+p")
            await pilot.pause()
            palette = app.screen
            self.assertEqual(palette.__class__.__name__, "CommandPaletteScreen")
            search = palette.query_one("#palette-search")
            search.value = "visual"
            await pilot.pause()
            self.assertEqual(len(palette.filtered), 1)
            self.assertEqual(palette.filtered[0][1], "show_visualisation")
            await pilot.press("enter")
            await pilot.pause()
            self.assertEqual(app.screen.__class__.__name__, "DiskVisualisationScreen")

    async def test_palette_hides_commands_unavailable_for_selected_object(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            app.selected_node_id = "part:8:1"
            app.action_command_palette()
            await pilot.pause()
            actions = {item[1] for item in app.screen.commands}
            self.assertIn("usage_analysis", actions)
            self.assertIn("open_mount_point", actions)
            self.assertNotIn("check_health", actions)
            self.assertNotIn("eject_device", actions)
            self.assertNotIn("previous_selection", actions)
            self.assertNotIn("mount_partition", actions)
            self.assertNotIn("umount_partition", actions)

    async def test_ascii_capacity_graph_uses_only_ascii_segments_and_borders(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            with patch.object(disk_tui, "terminal_uses_ascii", return_value=True):
                console = Console(width=120, record=True)
                console.print(app._render_visual_overview())
                rendered = console.export_text()
            self.assertIn("##################", rendered)
            self.assertIn("++++++++++", rendered)
            self.assertNotIn("█", rendered)
            self.assertNotIn("░", rendered)

    async def test_large_inventory_rebuild_and_search_meet_two_second_budget(self):
        nodes = {}
        roots = []
        for disk_index in range(10):
            disk_id = f"disk:240:{disk_index * 64}"
            child_ids = []
            for part_index in range(40):
                part_id = f"part:240:{disk_index * 64 + part_index + 1}"
                child_ids.append(part_id)
                nodes[part_id] = StorageNode(
                    id=part_id, name=f"fixture{disk_index}p{part_index}",
                    path=f"/dev/fixture{disk_index}p{part_index}", node_type="part",
                    size=10_000_000, parent_id=disk_id,
                    filesystem_type="ext4", filesystem_size=10_000_000,
                    filesystem_used=4_000_000, filesystem_available=5_000_000,
                    filesystem_use_percent=40.0,
                    mount_points=[f"/mnt/fixture{disk_index}/{part_index}"],
                )
            nodes[disk_id] = StorageNode(
                id=disk_id, name=f"fixture{disk_index}", path=f"/dev/fixture{disk_index}",
                node_type="disk", size=400_000_000, model="Performance fixture",
                children=child_ids,
            )
            roots.append(disk_id)
        self.manager._storage_nodes = nodes
        self.manager._roots = roots
        app = disk_tui.DiskTuiApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.search_query = "fixture"
            app.sort_mode = "capacity"
            started = time.perf_counter()
            app._rebuild_topology()
            elapsed = time.perf_counter() - started
            self.assertEqual(len(app._node_tree), 410)
            self.assertLess(elapsed, 2.0, f"large-inventory rebuild took {elapsed:.3f}s")

    async def test_topology_remains_composed_at_small_terminal_height(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test(size=(55, 15)) as pilot:
            await pilot.pause()
            self.assertEqual(str(app.query_one("#toolbar").styles.layout).strip("<>"), "vertical")
            self.assertEqual(str(app.query_one("#workspace").styles.layout).strip("<>"), "vertical")
            self.assertIsNotNone(app.query_one("#topology", Tree))
            self.assertIsNotNone(app.query_one("#details"))

    async def test_command_palette_cancellation_returns_to_topology(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("ctrl+p")
            await pilot.pause()
            self.assertEqual(app.focused.id, "palette-search")
            await pilot.press("escape")
            await pilot.pause()
            self.assertEqual(app.screen.query_one("#topology", Tree).id, "topology")
            tree = app.screen.query_one("#topology", Tree)
            self.assertIsNotNone(app.selected_node_id)
            self.assertEqual(tree.cursor_node.data, app.selected_node_id)

    async def test_help_screen_is_keyboard_accessible_and_describes_guarded_operations(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            app.action_show_help()
            await pilot.pause()
            help_text = str(app.screen.query_one("#help-content").render())
            self.assertIn("GUARDED OPERATIONS", help_text)
            self.assertIn("confirmation required", help_text)
            self.assertIn("focus Cancel by default", help_text)
            self.assertIn("Ctrl+P", help_text)
            await pilot.press("escape")
            await pilot.pause()
            self.assertEqual(app.screen.query_one("#topology", Tree).id, "topology")

    async def test_no_search_matches_are_explicit_and_reversible(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            search = app.query_one("#search")
            search.value = "no-such-storage-object"
            await pilot.pause()
            tree = app.query_one("#topology", Tree)
            self.assertIn("0 matching", str(tree.root.label))
            self.assertEqual(len(tree.root.children), 0)
            self.assertIn("no matches", str(app.query_one("#details").render()).casefold())
            search.value = ""
            await pilot.pause()
            self.assertGreater(len(tree.root.children), 0)

    async def test_details_preserve_multiple_mounts_layer_links_and_unknown_types(self):
        node = self.manager._storage_nodes["part:8:1"]
        node.filesystem_type = "vendor_fs_unknown"
        node.mount_points = ["/", "/srv/data"]
        node.backing_devices = ["/dev/sda1", "/dev/dm-0"]
        node.holders = ["/dev/mapper/crypt-root"]
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            app._show_node_details(node.id)
            rendered = str(app.query_one("#details").render())
            self.assertIn("vendor_fs_unknown", rendered)
            self.assertIn("/, /srv/data", rendered)
            self.assertIn("/dev/sda1, /dev/dm-0", rendered)
            self.assertIn("/dev/mapper/crypt-root", rendered)
            self.assertIn("BLOCK CAPACITY", rendered)
            self.assertIn("FILESYSTEM CAPACITY", rendered)

    async def test_long_device_path_and_uuid_remain_inspectable_in_details(self):
        node = self.manager._storage_nodes["part:8:1"]
        node.path = "/dev/mapper/" + "storage-layer-" * 8
        node.filesystem_uuid = "12345678-" + "abcdef12-" * 3 + "abcdef123456"
        node.serial = "SERIAL-" + "X" * 40
        node.partition_uuid = "PARTITION-" + "Y" * 40
        app = disk_tui.DiskTuiApp()
        async with app.run_test(size=(70, 24)) as pilot:
            await pilot.pause()
            app._show_node_details(node.id)
            rendered = str(app.query_one("#details").render())
            self.assertIn(node.path, rendered)
            self.assertIn(node.filesystem_uuid, rendered)
            self.assertIn(node.serial, rendered)
            self.assertIn(node.partition_uuid, rendered)
            self.assertIn("DEVICE IDENTITY", rendered)
            self.assertIn("FILESYSTEM & PARTITION", rendered)

    async def test_previous_selection_uses_stable_node_identity(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            tree = app.query_one("#topology", Tree)
            await pilot.press("j")
            await pilot.pause()
            self.assertEqual(app.selected_node_id, "part:8:1")
            await pilot.press("b")
            await pilot.pause()
            self.assertEqual(app.selected_node_id, "disk:8:0")
            self.assertEqual(tree.cursor_node.data, "disk:8:0")
            await pilot.press("b")
            await pilot.pause()
            self.assertEqual(app.selected_node_id, "disk:8:0")

    async def test_search_root_reports_match_count(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            search = app.query_one("#search")
            search.value = "Fixture SSD"
            await pilot.pause()
            root_label = app.query_one("#topology", Tree).root.label
            self.assertIn("matching", str(root_label).casefold())
            self.assertIn("1 matching", str(root_label))

    async def test_visualisation_is_a_separate_screen(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            self.assertEqual(app.screen.query_one("#topology", Tree).id, "topology")
            self.assertEqual(len(app.screen.query("#visual")), 0)
            await pilot.press("v")
            await pilot.pause()
            visual_screen = app.screen
            self.assertEqual(len(visual_screen.query("#visual")), 1)
            self.assertIsInstance(visual_screen.query_one("#visual-scroll"), VerticalScroll)
            self.assertEqual(len(visual_screen.query("#topology")), 0)
            self.assertEqual(app._visual_node_ids, ["part:8:1"])
            await pilot.press("b")
            await pilot.pause()
            self.assertIsInstance(app.screen, disk_tui.DiskVisualisationScreen)
            await pilot.press("escape")
            await pilot.pause()
            self.assertEqual(len(app.screen.query("#topology")), 1)
            self.assertEqual(len(app.screen.query("#visual")), 0)


    async def test_visualisation_filter_and_sort_shortcuts_focus_controls(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("v")
            await pilot.pause()
            await pilot.press("/")
            await pilot.pause()
            self.assertEqual(app.focused.id, "visual-search")
            await pilot.press("escape")
            await pilot.pause()

        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("v")
            await pilot.pause()
            self.assertIsNone(app.focused)
            await pilot.press("s")
            await pilot.pause()
            self.assertEqual(app.focused.id, "visual-sort")

    async def test_visualisation_scrolls_through_multiple_disks(self):
        nodes = {}
        roots = []
        for index in range(8):
            disk_id = f"disk:8:{index * 16}"
            part_id = f"part:8:{index * 16 + 1}"
            disk = StorageNode(
                id=disk_id, name=f"sd{chr(97 + index)}", path=f"/dev/sd{chr(97 + index)}",
                node_type="disk", size=2_000_000, model=f"Fixture SSD {index}",
                transport="sata", children=[part_id],
            )
            part = StorageNode(
                id=part_id, name=f"sd{chr(97 + index)}1", path=f"/dev/sd{chr(97 + index)}1",
                node_type="part", size=2_000_000, parent_id=disk_id,
                filesystem_type="ext4", filesystem_size=1_000_000,
                filesystem_used=650_000, filesystem_available=350_000,
                filesystem_use_percent=65.0, mount_points=[f"/mnt/disk{index}"],
            )
            nodes[disk_id] = disk
            nodes[part_id] = part
            roots.append(disk_id)
        self.manager._storage_nodes = nodes
        self.manager._roots = roots
        app = disk_tui.DiskTuiApp()
        async with app.run_test(size=(100, 24)) as pilot:
            await pilot.pause()
            await pilot.press("v")
            await pilot.pause()
            scroll = app.screen.query_one("#visual-scroll", VerticalScroll)
            self.assertGreater(scroll.max_scroll_y, 0)
            initial_scroll = scroll.scroll_y
            await pilot.press("pagedown")
            await pilot.pause()
            self.assertGreater(scroll.scroll_y, initial_scroll)
            self.assertIn("part:8:113", app._visual_node_ids)

    async def test_visualisation_filter_state_does_not_mutate_topology_filter(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            original_query = app.search_query
            await pilot.press("v")
            await pilot.pause()
            visual_screen = app.screen
            visual_screen.search_query = "system"
            visual_screen.refresh_visualisation()
            self.assertEqual(app.search_query, original_query)
            await pilot.press("escape")
            await pilot.pause()
            self.assertEqual(app.query_one("#search").value, original_query)

    async def test_visualisation_has_explicit_free_filesystem_space_graph(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            console = Console(width=120, record=True)
            console.print(app._render_visual_overview())
            rendered = console.export_text()
            self.assertIn("USED", rendered)
            self.assertIn("FREE", rendered)
            self.assertIn("341.8 KiB available", rendered)

    async def test_whole_device_filesystem_gets_a_visual_card(self):
        disk = self.manager._storage_nodes["disk:8:0"]
        self.manager._storage_nodes.pop("part:8:1")
        disk.children = []
        disk.filesystem_type = "ext4"
        disk.filesystem_label = "portable"
        disk.filesystem_size = 2_000_000
        disk.filesystem_used = 1_000_000
        disk.filesystem_available = 1_000_000
        disk.filesystem_use_percent = 50.0
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("v")
            await pilot.pause()
            self.assertEqual(app._visual_node_ids, [disk.id])
            self.assertEqual(disk_tui.validated_usage_percent(disk), 50.0)

    async def test_j_k_and_h_l_remain_tree_navigation_bindings(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            tree = app.query_one("#topology", Tree)
            self.assertEqual(tree.cursor_node.data, "disk:8:0")
            await pilot.press("h")
            await pilot.pause()
            self.assertTrue(tree.cursor_node.is_collapsed)
            await pilot.press("l")
            await pilot.pause()
            self.assertTrue(tree.cursor_node.is_expanded)
            await pilot.press("j")
            await pilot.pause()
            self.assertEqual(tree.cursor_node.data, "part:8:1")
            self.assertEqual(app.selected_node_id, "part:8:1")
            await pilot.press("k")
            await pilot.pause()
            self.assertEqual(tree.cursor_node.data, "disk:8:0")
            await pilot.press("h")
            await pilot.pause()
            self.assertTrue(tree.cursor_node.is_collapsed)

    async def test_expand_all_preserves_topology_tree_semantics(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("p")
            await pilot.pause()
            self.assertEqual(app.screen.query_one("#topology", Tree).id, "topology")
            self.assertEqual(len(app.screen.query("#visual")), 0)

    async def test_invalid_or_contradictory_capacity_does_not_produce_usage_bar(self):
        node = self.manager._storage_nodes["part:8:1"]
        self.assertEqual(disk_tui.validated_usage_percent(node), 65.0)
        node.filesystem_use_percent = 42.0
        self.assertIsNone(disk_tui.validated_usage_percent(node))
        node.filesystem_use_percent = 65.0
        node.filesystem_used = 1_500_000
        self.assertIsNone(disk_tui.validated_usage_percent(node))
        node.filesystem_used = 650_000
        node.filesystem_available = 500_000
        self.assertIsNone(disk_tui.validated_usage_percent(node))
        node.filesystem_available = 350_000
        self.assertEqual(disk_tui.validated_usage_percent(node), 65.0)

    async def test_tree_label_suppresses_inconsistent_reported_utilisation(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            node = self.manager._storage_nodes["part:8:1"]
            node.filesystem_use_percent = 42.0
            label = app._node_label(node).plain
            self.assertNotIn("42% used", label)
            node.filesystem_use_percent = 65.0
            self.assertIn("65% used", app._node_label(node).plain)

    async def test_missing_percentage_does_not_hide_invalid_capacity_inputs(self):
        node = self.manager._storage_nodes["part:8:1"]
        node.filesystem_use_percent = None
        node.filesystem_used = 1_500_000
        self.assertEqual(
            disk_tui.filesystem_capacity_validation_error(node),
            "Filesystem used capacity is missing or outside total capacity.",
        )

    async def test_details_suppress_inconsistent_reported_utilisation(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            node = self.manager._storage_nodes["part:8:1"]
            node.filesystem_use_percent = 42.0
            app._show_node_details(node.id)
            details = str(app.query_one("#details").render())
            self.assertIn("UTILISATION         Unknown", details)
            self.assertIn("Reported utilisation disagrees with used / total capacity.", details)
            self.assertIsNone(disk_tui.validated_usage_percent(node))

    async def test_enter_and_space_keep_native_tree_semantics(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            tree = app.query_one("#topology", Tree)
            self.assertEqual(tree.cursor_node.data, "disk:8:0")
            self.assertTrue(tree.cursor_node.is_expanded)
            await pilot.press("space")
            await pilot.pause()
            self.assertTrue(tree.cursor_node.is_collapsed)
            await pilot.press("space")
            await pilot.pause()
            self.assertTrue(tree.cursor_node.is_expanded)
            await pilot.press("enter")
            await pilot.pause()
            self.assertEqual(tree.cursor_node.data, "disk:8:0")
            self.assertEqual(app.selected_node_id, "disk:8:0")

    async def test_visualisation_screen_resizes_its_own_toolbar(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test(size=(70, 40)) as pilot:
            await pilot.pause()
            await pilot.press("v")
            await pilot.pause()
            toolbar = app.screen.query_one("#visual-toolbar")
            self.assertEqual(str(toolbar.styles.layout).strip("<>"), "vertical")
            await pilot.resize_terminal(120, 40)
            await pilot.pause()
            self.assertEqual(str(toolbar.styles.layout).strip("<>"), "horizontal")
            self.assertEqual(len(app.screen.query("#topology")), 0)
            self.assertEqual(len(app.screen.query("#visual")), 1)
            self.assertIsInstance(app.screen.query_one("#visual-scroll"), VerticalScroll)

    async def test_topology_screen_resizes_without_visualisation_pane(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test(size=(80, 40)) as pilot:
            await pilot.pause()
            workspace = app.query_one("#workspace")
            self.assertEqual(str(workspace.styles.layout).strip("<>"), "vertical")
            await pilot.resize_terminal(120, 40)
            await pilot.pause()
            self.assertEqual(str(workspace.styles.layout).strip("<>"), "horizontal")
            self.assertEqual(len(app.screen.query("#visual")), 0)
            self.assertEqual(len(app.screen.query("#topology")), 1)


if __name__ == "__main__":
    unittest.main()

    async def test_diagnostics_screen_scrolls_and_returns_to_topology(self):
        app = disk_tui.DiskTuiApp()
        content = "\\n".join(f"kernel diagnostic line {index}" for index in range(120))
        async with app.run_test(size=(80, 20)) as pilot:
            await pilot.pause()
            app._show_diagnostics(content, "fixture")
            await pilot.pause()
            self.assertEqual(app.screen.__class__.__name__, "DiagnosticsScreen")
            scroll = app.screen.query_one("#diagnostics-scroll", VerticalScroll)
            self.assertGreater(scroll.max_scroll_y, 0)
            await pilot.press("pagedown")
            await pilot.pause()
            self.assertGreater(scroll.scroll_y, 0)
            await pilot.press("escape")
            await pilot.pause()
            self.assertEqual(app.screen.query_one("#topology", Tree).id, "topology")

    async def test_confirmation_dialog_focus_and_escape_are_non_affirmative(self):
        app = disk_tui.DiskTuiApp()
        results = []
        async with app.run_test() as pilot:
            await pilot.pause()
            app.push_screen(
                disk_tui.ConfirmOperationScreen("Confirm fixture action", "No operation is run."),
                results.append,
            )
            await pilot.pause()
            self.assertEqual(app.focused.id, "cancel")
            await pilot.press("tab")
            await pilot.pause()
            self.assertEqual(app.focused.id, "confirm")
            await pilot.press("shift+tab")
            await pilot.pause()
            self.assertEqual(app.focused.id, "cancel")
            await pilot.press("escape")
            await pilot.pause()
            self.assertEqual(results, [False])
            self.assertEqual(app.screen.query_one("#topology", Tree).id, "topology")


    async def test_visual_overview_deduplicates_by_fallback_canonical_identity(self):
        from disk_view.models import FilesystemInfo
        second = StorageNode(
            id="part:8:2", name="sda2", path="/dev/sda2", node_type="part",
            size=1_000_000, parent_id="disk:8:0", parent_name="sda",
            filesystem_type="ext4", filesystem_size=1_000_000,
            filesystem_used=650_000, filesystem_available=350_000,
            mount_points=["/bind"],
        )
        self.manager._storage_nodes[second.id] = second
        self.manager._storage_nodes["disk:8:0"].children = ["part:8:1", second.id]
        self.manager._filesystems = [FilesystemInfo(
            identity="source:/dev/shared", identity_source="source",
            source="/dev/shared", filesystem_type="ext4",
            member_node_ids=["part:8:1", second.id],
            mount_targets=["/", "/bind"], size=1_000_000,
            used=650_000, available=350_000,
        )]
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            console = Console(width=120, record=True, color_system=None)
            console.print(app._render_visual_overview())
            rendered = console.export_text()
            self.assertIn("Member of filesystem source:/dev/shared", rendered)
            self.assertIn("Filesystem capacity is shown with /dev/sda1", rendered)
