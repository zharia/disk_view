"""Regression coverage for the restored, additive visual disk overview."""
import unittest

from textual.widgets import Tree

from disk_view import disk_tui
from disk_view.models import StorageNode


class VisualDiskLayoutTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.manager = disk_tui.device_manager
        self.original = (
            self.manager._storage_nodes, self.manager._roots,
            self.manager._mounts, self.manager._health_cache,
            self.manager._partitions,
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

    def tearDown(self):
        (
            self.manager._storage_nodes, self.manager._roots,
            self.manager._mounts, self.manager._health_cache,
            self.manager._partitions,
        ) = self.original

    async def test_visual_and_tree_are_present_together(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            visual = app.query_one("#visual")
            tree = app.query_one("#topology", Tree)
            self.assertNotEqual(visual.styles.display, "none")
            self.assertNotEqual(tree.styles.display, "none")
            self.assertEqual(app.selected_node_id, "disk:8:0")
            self.assertEqual(app._visual_node_ids, ["part:8:1"])

    async def test_whole_device_filesystem_gets_a_visual_card(self):
        disk = self.manager._storage_nodes["disk:8:0"]
        partition = self.manager._storage_nodes.pop("part:8:1")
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
            self.assertEqual(app._visual_node_ids, [disk.id])
            rendered = str(app.query_one("#visual").render())
            self.assertIn("portable", rendered)
            self.assertIn("50.0% used", rendered)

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

    async def test_expand_all_does_not_change_or_hide_views(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("p")
            await pilot.pause()
            self.assertNotEqual(app.query_one("#visual").styles.display, "none")
            self.assertNotEqual(app.query_one("#topology").styles.display, "none")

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

    async def test_workspace_switches_layout_at_narrow_terminal_width(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test(size=(80, 40)) as pilot:
            await pilot.pause()
            workspace = app.query_one("#workspace")
            self.assertEqual(str(workspace.styles.layout).strip("<>"), "vertical")
            await pilot.resize_terminal(120, 40)
            await pilot.pause()
            self.assertEqual(str(workspace.styles.layout).strip("<>"), "horizontal")
            self.assertNotEqual(app.query_one("#visual").styles.display, "none")
            self.assertNotEqual(app.query_one("#topology", Tree).styles.display, "none")


if __name__ == "__main__":
    unittest.main()
