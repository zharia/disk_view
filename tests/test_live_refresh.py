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

    async def test_inventory_and_fast_telemetry_use_separate_poll_intervals(self):
        app = disk_tui.DiskTuiApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            self.assertEqual(app._refresh_interval_seconds, 30.0)
            self.assertEqual(app._filesystem_refresh_interval_seconds, 2.0)
            self.assertEqual(app._io_refresh_interval_seconds, 1.0)
            self.assertIn("filesystem", app._refresh_status_text())

    async def test_visual_screen_r_triggers_real_shared_inventory_refresh(self):
        app = disk_tui.DiskTuiApp()
        with patch.object(self.manager, "refresh", return_value=True) as refresh:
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
                self.assertFalse(any("refreshed" in str(message).lower() for message in app._notifications))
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
