"""Deterministic tests for passive, bounded storage analytics."""
import math
import unittest

from disk_view.analytics import AnalyticsEngine


class AnalyticsEngineTests(unittest.TestCase):
    def test_history_is_bounded_and_volatile(self):
        engine = AnalyticsEngine(max_samples=3)
        for second in range(5):
            engine.record("disk", float(second), read_bytes=second * 100,
                          write_bytes=second * 200)
        self.assertEqual(engine.memory_sample_count(), 3)
        self.assertEqual(engine.summary("disk")["sample_count"], 3)
        engine.clear()
        self.assertEqual(engine.memory_sample_count(), 0)

    def test_rejects_non_monotonic_timestamps(self):
        engine = AnalyticsEngine()
        self.assertTrue(engine.record("disk", 2.0, read_bytes=100, write_bytes=200))
        self.assertFalse(engine.record("disk", 2.0, read_bytes=200, write_bytes=300))
        self.assertFalse(engine.record("disk", 1.0, read_bytes=300, write_bytes=400))
        self.assertEqual(engine.summary("disk")["sample_count"], 1)

    def test_throughput_iops_and_read_write_ratio(self):
        engine = AnalyticsEngine()
        engine.record("disk", 0.0, read_bytes=0, write_bytes=0, read_ops=0, write_ops=0)
        engine.record("disk", 10.0, read_bytes=10_000, write_bytes=30_000,
                      read_ops=100, write_ops=300)
        result = engine.summary("disk", 60)
        self.assertEqual(result["read_bytes_per_second"], 1000)
        self.assertEqual(result["write_bytes_per_second"], 3000)
        self.assertEqual(result["read_iops"], 10)
        self.assertEqual(result["write_iops"], 30)
        self.assertAlmostEqual(result["read_write_ratio"], 0.25)
        self.assertEqual(result["latest_sample_timestamp"], 10.0)

    def test_missing_io_interval_breaks_rate_without_losing_capacity_sample(self):
        engine = AnalyticsEngine()
        engine.record("fs", 0, read_bytes=0, fs_total=10_000, fs_used=5_000)
        engine.record(
            "fs", 5, fs_total=10_000, fs_used=5_100, io_discontinuity=True
        )
        engine.record("fs", 10, read_bytes=100, fs_total=10_000, fs_used=5_200)
        engine.record("fs", 15, read_bytes=200, fs_total=10_000, fs_used=5_300)
        result = engine.summary("fs", 60)
        self.assertEqual(result["read_bytes_per_second"], 20)
        self.assertEqual(result["filesystem_growth_bytes_per_second"], 20)

    def test_counter_reset_starts_a_new_valid_interval(self):
        engine = AnalyticsEngine()
        engine.record("disk", 0, read_bytes=10_000, write_bytes=20_000)
        engine.record("disk", 10, read_bytes=100, write_bytes=200)
        engine.record("disk", 20, read_bytes=1_100, write_bytes=2_200)
        result = engine.summary("disk", 60)
        self.assertEqual(result["read_bytes_per_second"], 100)
        self.assertEqual(result["write_bytes_per_second"], 200)

    def test_filesystem_growth_and_time_to_full(self):
        engine = AnalyticsEngine()
        engine.record("fs", 0, write_bytes=0, fs_total=10_000, fs_used=5_000, fs_available=5_000)
        engine.record("fs", 100, write_bytes=2_000, fs_total=10_000, fs_used=6_000, fs_available=4_000)
        result = engine.summary("fs", 300)
        self.assertEqual(result["filesystem_growth_bytes_per_second"], 10)
        self.assertEqual(result["time_to_full_seconds"], 400)
        self.assertEqual(result["forecast_quality"], "low")

    def test_no_forecast_for_zero_or_negative_growth(self):
        for final_used in (5_000, 4_000):
            engine = AnalyticsEngine()
            engine.record("fs", 0, fs_total=10_000, fs_used=5_000, fs_available=5_000)
            engine.record("fs", 100, fs_total=10_000, fs_used=final_used, fs_available=5_000)
            self.assertIsNone(engine.summary("fs", 300)["time_to_full_seconds"])

    def test_capacity_change_breaks_capacity_derivative_history(self):
        engine = AnalyticsEngine()
        engine.record("fs", 0, fs_total=10_000, fs_used=5_000, fs_available=5_000)
        engine.record("fs", 10, fs_total=20_000, fs_used=10_000, fs_available=10_000)
        engine.record("fs", 20, fs_total=20_000, fs_used=10_500, fs_available=9_500)
        result = engine.summary("fs", 60)
        self.assertEqual(result["filesystem_growth_bytes_per_second"], 50)

    def test_median_rate_suppresses_an_isolated_spike(self):
        engine = AnalyticsEngine()
        for timestamp, value in ((0, 0), (10, 100), (20, 200),
                                 (30, 1_200), (40, 1_300)):
            engine.record("disk", timestamp, read_bytes=value)
        self.assertEqual(engine.summary("disk", 60)["read_bytes_per_second"], 10)

    def test_capacity_change_is_detected_across_non_capacity_samples(self):
        engine = AnalyticsEngine()
        engine.record("fs", 0, fs_total=10_000, fs_used=5_000)
        engine.record("fs", 5, read_bytes=100)
        engine.record("fs", 10, fs_total=20_000, fs_used=10_000)
        engine.record("fs", 20, fs_total=20_000, fs_used=10_500)
        self.assertEqual(
            engine.summary("fs", 60)["filesystem_growth_bytes_per_second"], 50
        )

    def test_acceleration_detects_sustained_increasing_growth(self):
        engine = AnalyticsEngine()
        for second in range(0, 301, 30):
            # Growth rate rises by 1 byte/s every 30 seconds.
            used = 1_000 + (second * second) / 60
            engine.record("fs", float(second), fs_total=100_000,
                          fs_used=int(used), fs_available=100_000 - int(used))
        result = engine.summary("fs", 600)
        self.assertIsNotNone(result["filesystem_acceleration_bytes_per_second_squared"])
        self.assertGreater(result["filesystem_acceleration_bytes_per_second_squared"], 0)

    def test_write_to_net_growth_ratio_is_descriptive(self):
        engine = AnalyticsEngine()
        engine.record("fs", 0, write_bytes=0, fs_total=10_000,
                      fs_used=5_000, fs_available=5_000)
        engine.record("fs", 10, write_bytes=4_000, fs_total=10_000,
                      fs_used=6_000, fs_available=4_000)
        self.assertEqual(engine.summary("fs", 60)["write_to_net_growth_ratio"], 4.0)

    def test_average_latency_and_queue_depth(self):
        engine = AnalyticsEngine()
        engine.record(
            "disk", 0, read_ops=0, write_ops=0, read_ms=0, write_ms=0,
            busy_ms=0, weighted_io_ms=0,
        )
        engine.record(
            "disk", 10, read_ops=10, write_ops=20, read_ms=100,
            write_ms=400, busy_ms=5_000, weighted_io_ms=20_000,
        )
        result = engine.summary("disk", 60)
        self.assertEqual(result["average_read_latency_ms"], 10)
        self.assertEqual(result["average_write_latency_ms"], 20)
        self.assertEqual(result["average_queue_depth"], 2)
        self.assertEqual(result["device_busy_percent"], 50)

    def test_device_busy_percentage_is_clamped_and_finite(self):
        engine = AnalyticsEngine()
        engine.record("disk", 0, busy_ms=0)
        engine.record("disk", 10, busy_ms=5_000)
        result = engine.summary("disk", 60)
        self.assertEqual(result["device_busy_percent"], 50.0)
        self.assertTrue(math.isfinite(result["device_busy_percent"]))

    def test_total_identity_history_is_bounded_with_recent_use_eviction(self):
        engine = AnalyticsEngine(max_samples=3, max_identities=2)
        engine.record("one", 0, read_bytes=0)
        engine.record("two", 0, read_bytes=0)
        engine.record("one", 1, read_bytes=1)
        engine.record("three", 0, read_bytes=0)
        self.assertEqual(engine.identities(), ("one", "three"))
        self.assertEqual(engine.memory_sample_count(), 3)

    def test_identity_retention_discards_removed_devices(self):
        engine = AnalyticsEngine()
        engine.record("one", 0, read_bytes=0)
        engine.record("two", 0, read_bytes=0)
        engine.retain({"two"})
        self.assertEqual(engine.identities(), ("two",))

    def test_analytics_calculation_never_opens_files(self):
        from unittest.mock import patch

        engine = AnalyticsEngine()
        with patch("builtins.open", side_effect=AssertionError("unexpected file access")):
            engine.record("disk", 0, read_bytes=0, write_bytes=0)
            engine.record("disk", 10, read_bytes=100, write_bytes=200)
            self.assertEqual(engine.summary("disk", 60)["read_bytes_per_second"], 10)

    def test_sustained_write_intensity_change_is_classified_without_action(self):
        engine = AnalyticsEngine()
        written = 0
        for index in range(9):
            if index <= 5:
                written += 5_000
            else:
                written += 50_000
            engine.record("disk", float(index * 5), write_bytes=written)
        self.assertEqual(
            engine.summary("disk", 300)["write_activity_change"],
            "sustained increase",
        )

    def test_rate_series_returns_windowed_throughput(self):
        engine = AnalyticsEngine()
        engine.record("disk", 0, read_bytes=0, write_bytes=0)
        engine.record("disk", 5, read_bytes=5_000, write_bytes=10_000)
        engine.record("disk", 10, read_bytes=15_000, write_bytes=20_000)
        self.assertEqual(
            engine.rate_series("disk", "read_bytes", 300),
            ((5, 1_000.0), (10, 2_000.0)),
        )

    def test_series_respects_requested_window(self):
        engine = AnalyticsEngine()
        engine.record("fs", 0, fs_total=10_000, fs_used=1_000)
        engine.record("fs", 100, fs_total=10_000, fs_used=2_000)
        engine.record("fs", 500, fs_total=10_000, fs_used=3_000)
        self.assertEqual(
            engine.series("fs", "fs_used", 300),
            ((500, 3_000),),
        )

    def test_invalid_window_is_rejected(self):
        engine = AnalyticsEngine()
        for value in (0, -1, math.inf, math.nan):
            with self.subTest(value=value), self.assertRaises(ValueError):
                engine.summary("disk", value)


class AnalyticsSamplingIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_filesystem_growth_is_sampled_without_block_io_counters(self):
        from unittest.mock import patch
        import time
        from disk_view import disk_tui
        from disk_view.models import StorageNode

        manager = disk_tui.device_manager
        original = (
            manager._storage_nodes, manager._roots, manager._partitions,
            manager._mounts, manager._health_cache,
        )
        node = StorageNode(
            id="fs:fixture", name="fixturefs", path="/dev/fixturefs",
            node_type="part", serial="fixturefs-serial",
            filesystem_uuid="fixturefs-uuid", mount_points=["/fixture"],
            filesystem_size=10_000, filesystem_used=5_000,
            filesystem_available=5_000,
        )
        manager._storage_nodes = {node.id: node}
        manager._roots = [node.id]
        manager._partitions = {}
        manager._mounts = []
        manager._health_cache = {}
        app = disk_tui.DiskTuiApp()
        try:
            with patch.object(manager, "read_io_metrics", return_value={}), patch.object(
                manager, "refresh_filesystem_capacity", return_value=0
            ):
                async with app.run_test() as pilot:
                    await pilot.pause()
                    sample_start = time.monotonic() + 1_000.0
                    app._complete_io_sample({}, sample_start)
                    node.filesystem_used = 5_300
                    node.filesystem_available = 4_700
                    app._complete_io_sample({}, sample_start + 15.0)
                    result = app._analytics.summary(app._analytics_identity(node), 300)
                    self.assertEqual(result["filesystem_growth_bytes_per_second"], 20)
                    self.assertIsNone(result["read_bytes_per_second"])
        finally:
            (
                manager._storage_nodes, manager._roots, manager._partitions,
                manager._mounts, manager._health_cache,
            ) = original


class AnalyticsScreenTests(unittest.IsolatedAsyncioTestCase):
    async def test_analytics_screen_opens_for_selected_node_and_returns(self):
        from unittest.mock import patch
        import time
        from disk_view import disk_tui
        from disk_view.models import StorageNode

        manager = disk_tui.device_manager
        original = (
            manager._storage_nodes, manager._roots, manager._partitions,
            manager._mounts, manager._health_cache,
        )
        node = StorageNode(
            id="part:8:99", name="fixture1", path="/dev/fixture1",
            node_type="part", serial="fixture-serial", filesystem_uuid="fixture-fs",
            filesystem_type="ext4", mount_points=["/fixture"],
            filesystem_size=10_000, filesystem_used=5_000,
            filesystem_available=5_000, filesystem_use_percent=50.0,
        )
        manager._storage_nodes = {node.id: node}
        manager._roots = [node.id]
        manager._partitions = {}
        manager._mounts = []
        manager._health_cache = {}
        try:
            app = disk_tui.DiskTuiApp()
            with patch.object(manager, "read_io_metrics", return_value={}), patch.object(
                manager, "refresh_filesystem_capacity", return_value=0
            ):
                async with app.run_test() as pilot:
                    await pilot.pause()
                    app.selected_node_id = node.id
                    identity = app._analytics_identity(node)
                    sample_start = time.monotonic() + 1_000.0
                    app._analytics.record(
                        identity, sample_start, read_bytes=1_000, write_bytes=2_000,
                        read_ops=10, write_ops=20, fs_total=10_000,
                        fs_used=5_000, fs_available=5_000,
                    )
                    app._analytics.record(
                        identity, sample_start + 10.0, read_bytes=3_000, write_bytes=6_000,
                        read_ops=30, write_ops=60, fs_total=10_000,
                        fs_used=6_000, fs_available=4_000,
                    )
                    await pilot.press("a")
                    await pilot.pause()
                    self.assertEqual(app.screen.__class__.__name__, "AnalyticsScreen")
                    self.assertIn("STORAGE ANALYTICS", str(app.screen.query_one("#analytics-heading").render()))
                    from rich.console import Console
                    content = app._render_analytics(identity, 300)
                    for width in (72, 120):
                        console = Console(
                            width=width, record=True, color_system=None,
                            force_terminal=False,
                        )
                        console.print(content)
                        rendered = console.export_text()
                        self.assertIn("Read throughput", rendered)
                        self.assertIn("Write throughput", rendered)
                        self.assertIn("FILESYSTEM CAPACITY", rendered)
                        self.assertIn("DEVICE RESPONSE", rendered)
                        self.assertIn("CAPACITY OUTLOOK", rendered)
                        self.assertLessEqual(
                            max(len(line) for line in rendered.splitlines()), width,
                            f"analytics layout exceeded {width} columns",
                        )
                    window_select = app.screen.query_one("#analytics-window")
                    window_select.value = 3600
                    await pilot.pause()
                    console = Console(width=100, record=True, color_system=None)
                    console.print(app._render_analytics(identity, 3600))
                    rendered = console.export_text()
                    self.assertIn("OBSERVATION  1 hour", rendered)
                    self.assertIn("Growth rate", rendered)
                    await pilot.press("escape")
                    await pilot.pause()
                    self.assertEqual(app.screen, app._topology_screen)
        finally:
            (
                manager._storage_nodes, manager._roots, manager._partitions,
                manager._mounts, manager._health_cache,
            ) = original


if __name__ == "__main__":
    unittest.main()
