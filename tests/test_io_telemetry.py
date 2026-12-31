"""Tests for lightweight filesystem and block-I/O telemetry."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from disk_view.disk_tui import calculate_io_rates
from disk_view.disk_utils import DeviceManager
from disk_view.models import StorageNode


class IOTelemetryTests(unittest.TestCase):
    def test_rate_calculation_uses_elapsed_time_and_byte_deltas(self):
        rates = calculate_io_rates(
            {"disk": (1_000, 2_000)},
            {"disk": (3_000, 6_000)},
            2.0,
        )
        self.assertEqual(rates["disk"], (1_000.0, 2_000.0))

    def test_first_sample_and_counter_reset_are_unknown(self):
        first = calculate_io_rates({}, {"disk": (10_000, 20_000)}, 1.0)
        reset = calculate_io_rates(
            {"disk": (10_000, 20_000)},
            {"disk": (100, 200)},
            1.0,
        )
        self.assertEqual(first["disk"], (None, None))
        self.assertEqual(reset["disk"], (None, None))

    def test_disappeared_device_is_not_reported_as_zero(self):
        rates = calculate_io_rates(
            {"disk": (1_000, 2_000), "gone": (3_000, 4_000)},
            {"disk": (2_000, 4_000)},
            1.0,
        )
        self.assertEqual(set(rates), {"disk"})
        self.assertNotIn("gone", rates)

    def test_ascii_activity_trace_has_no_unicode_gap_glyphs(self):
        from unittest.mock import patch
        from disk_view.disk_tui import DiskTuiApp

        app = DiskTuiApp()
        app._io_history["disk"] = [(10.0, 20.0)] * 10 + [None] * 290
        with patch("disk_view.disk_tui.terminal_uses_ascii", return_value=True):
            trace = app._io_sparkline("disk", 0)
        self.assertEqual(len(trace), 30)
        self.assertNotIn("·", trace)
        self.assertNotIn("▁", trace)

    def test_ascii_terminal_detection_is_explicit_and_portable(self):
        from disk_view.disk_tui import terminal_uses_ascii

        self.assertTrue(terminal_uses_ascii("ascii", "xterm"))
        self.assertTrue(terminal_uses_ascii("utf-8", "dumb"))
        self.assertFalse(terminal_uses_ascii("utf-8", "xterm-256color"))

    def test_read_and_write_traces_are_separate_five_minute_windows(self):
        from disk_view.disk_tui import DiskTuiApp

        app = DiskTuiApp()
        app._io_history["disk"] = [(10.0, 0.0)] * 300
        read_trace = app._io_sparkline("disk", 0)
        write_trace = app._io_sparkline("disk", 1)
        self.assertEqual(len(read_trace), 30)
        self.assertNotEqual(read_trace, write_trace)
        self.assertEqual(write_trace, "idle")

    def test_sysfs_counter_reader_converts_sectors_to_bytes(self):
        manager = DeviceManager()
        node = StorageNode(
            id="disk:8:0", name="sda", kernel_name="sda",
            path="/dev/sda", node_type="disk",
        )
        manager._storage_nodes = {node.id: node}
        with tempfile.TemporaryDirectory() as directory:
            stat_file = Path(directory) / "sda" / "stat"
            stat_file.parent.mkdir()
            # sectors read is field 3; sectors written is field 7.
            stat_file.write_text("1 2 100 4 5 6 200 8 9 10 11", encoding="ascii")
            self.assertEqual(
                manager.read_io_counters(sysfs_root=directory),
                {node.id: (51_200, 102_400)},
            )

    def test_sysfs_metrics_include_operation_counts_and_busy_time(self):
        manager = DeviceManager()
        node = StorageNode(
            id="disk:8:0", name="sda", kernel_name="sda",
            path="/dev/sda", node_type="disk",
        )
        manager._storage_nodes = {node.id: node}
        with tempfile.TemporaryDirectory() as directory:
            stat_file = Path(directory) / "sda" / "stat"
            stat_file.parent.mkdir()
            # Reads completed, sectors read, writes completed, sectors written,
            # and I/O milliseconds are the documented Linux stat fields.
            stat_file.write_text("12 0 100 50 34 0 200 680 0 500 700", encoding="ascii")
            with patch.object(manager, "_runner") as runner:
                self.assertEqual(
                    manager.read_io_metrics(sysfs_root=directory),
                    {node.id: (51_200, 102_400, 12, 34, 50, 680, 500, 700)},
                )
                runner.assert_not_called()

    def test_filesystem_capacity_refresh_uses_statvfs(self):
        manager = DeviceManager()
        node = StorageNode(
            id="part:8:1", name="sda1", path="/dev/sda1",
            node_type="part", filesystem_type="ext4", mount_points=["/mnt/data"],
        )
        manager._storage_nodes = {node.id: node}
        manager._partitions = {}
        stats = SimpleNamespace(
            f_frsize=4096, f_bsize=4096, f_blocks=1000,
            f_bfree=100, f_bavail=70,
        )
        with patch("disk_view.disk_utils.os.statvfs", return_value=stats):
            self.assertEqual(manager.refresh_filesystem_capacity(), 1)
        self.assertEqual(node.filesystem_size, 4_096_000)
        self.assertEqual(node.filesystem_used, 3_686_400)
        self.assertEqual(node.filesystem_available, 286_720)
        self.assertAlmostEqual(node.filesystem_use_percent, 90.0)


if __name__ == "__main__":
    unittest.main()
