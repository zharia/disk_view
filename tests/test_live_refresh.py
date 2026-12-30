"""Regression tests for automatic and manual live telemetry refresh."""
import unittest
from unittest.mock import patch

from textual.widgets import Static

from disk_view import disk_tui
from disk_view.models import StorageNode


class LiveTelemetryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.manager = disk_tui.device_manager
        self.original = (
            self.manager._storage_nodes, self.manager._roots,
            self.manager._mounts, self.manager._health_cache,
            self.manager._partitions,
        )
        disk = StorageNode(
            id="disk:8:0", name="sda", path="/dev/sda", node_type="disk",
            size=2_000_000, transport="sata", children=["part:8:1"],
        )
        part = StorageNode(
            id="part:8:1", name="sda1", path="/dev/sda1", node_type="part",
            size=2_000_000, parent_id=disk.id, filesystem_type="ext4",
            filesystem_size=1_000_000, filesystem_used=650_000,
            filesystem_available=350_000, filesystem_use_percent=65.0,
            mount_points=["/"],
        )
        self.manager._storage_nodes = {disk.id: disk, part.id: part}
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

    async def test_material_inventory_changes_are_classified_without_poll_noise(self):
        before = {
            "disk:a": ("/dev/sda", "disk", 1000, None, None, None, "unknown", ()),
            "part:a1": ("/dev/sda1", "part", 900, 100 * 1024**3, 40 * 1024**3, 50 * 1024**3, "ext4", ("/",)),
            "part:a2": ("/dev/sda2", "part", 100, 100, 20, 70, "ext4", ()),
        }
        after = {
            "disk:a": ("/dev/sda", "disk", 1000, None, None, None, "unknown", ()),
            "part:a1": ("/dev/sda1", "part", 900, 100 * 1024**3, 42 * 1024**3, 48 * 1024**3, "ext4", ("/data",)),
            "part:a3": ("/dev/sda3", "part", 100, 100, 20, 70, "ext4", ()),
        }
        changes = disk_tui.compare_inventory_snapshots(before, after)
        self.assertEqual(changes["added"], ["part:a3"])
        self.assertEqual(changes["removed"], ["part:a2"])
        self.assertEqual(changes["capacity"], ["part:a1"])
        self.assertEqual(changes["mounts"], ["part:a1"])
        self.assertFalse(any(disk_tui.compare_inventory_snapshots(after, after).values()))
        ordinary_write = dict(before)
        ordinary_write["part:a1"] = (
            "/dev/sda1", "part", 900, 100 * 1024**3,
            40 * 1024**3 + 1024**2, 50 * 1024**3 - 1024**2,
            "ext4", ("/",),
        )
        self.assertEqual(
            disk_tui.compare_inventory_snapshots(before, ordinary_write)["capacity"],
            [],
        )

    async def test_health_status_changes_are_reported_only_on_transitions(self):
        changes = disk_tui.compare_health_statuses(
            {"disk:a": "healthy", "disk:b": "warning", "disk:c": "unknown"},
            {"disk:a": "warning", "disk:b": "warning", "disk:c": "healthy", "disk:d": "healthy"},
        )
        self.assertEqual(changes, [
            ("disk:a", "healthy", "warning"),
            ("disk:c", "unknown", "healthy"),
        ])
        self.assertEqual(
            disk_tui.compare_health_statuses({"disk:a": "healthy"}, {"disk:a": "healthy"}),
            [],
        )

    async def test_inventory_and_fast_telemetry_use_separate_poll_intervals(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            self.assertEqual(app._refresh_interval_seconds, 30.0)
            self.assertEqual(app._filesystem_refresh_interval_seconds, 15.0)
        self.assertEqual(app._analytics_sample_interval_seconds, 5.0)
        self.assertEqual(app._io_refresh_interval_seconds, 1.0)
            self.assertEqual(app._io_refresh_interval_seconds, 1.0)
            self.assertIn("filesystem", app._refresh_status_text())

    async def test_visual_screen_r_triggers_real_shared_inventory_refresh(self):
        app = disk_tui.DiskTuiApp()
        with patch.object(self.manager, "refresh", return_value=True) as refresh, patch.object(app, "notify") as notify:
            async with app.run_test() as pilot:
                await pilot.pause()
                await pilot.press("v")
                await pilot.pause()
                visual_screen = app.screen
                binding = next(item for item in visual_screen.BINDINGS
                               if getattr(item, "key", None) == "r")
                self.assertEqual(binding.action, "refresh_inventory")
                visual_screen.action_refresh_inventory()
                await pilot.pause(0.2)
                self.assertGreaterEqual(refresh.call_count, 1)
                self.assertIsNotNone(app._last_refresh_at)
                notify.assert_not_called()
                status = app.screen.query_one("#visual-status", Static)
                self.assertIn("LIVE", str(status.render()))

    async def test_refresh_failure_marks_snapshot_stale_without_discarding_data(self):
        app = disk_tui.DiskTuiApp()
        with patch.object(self.manager, "refresh", return_value=False), patch.object(
            self.manager, "_last_error", "fixture refresh failure"
        ):
            async with app.run_test() as pilot:
                await pilot.pause()
                app._refresh_in_flight = True
                app._complete_inventory_refresh(False, "part:8:1")
                self.assertIn("STALE", app._refresh_status_text())
                self.assertIn("part:8:1", self.manager.storage_nodes)


if __name__ == "__main__":
    unittest.main()
