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


class DeviceLocalReferenceTests(unittest.TestCase):
    def test_each_device_uses_its_own_preceding_rate_distribution(self):
        from disk_view import disk_tui

        app = disk_tui.DiskTuiApp()
        for second in range(0, 601, 5):
            app._analytics.record(
                "disk-a", float(second),
                read_bytes=(second // 5) * 1_000 if second <= 300 else 60_000 + ((second - 300) // 5) * 2_000,
                write_bytes=(second // 5) * 500 if second <= 300 else 30_000 + ((second - 300) // 5) * 2_500,
            )
            app._analytics.record(
                "disk-b", float(second),
                read_bytes=(second // 5) * 2_000 if second <= 300 else 120_000 + ((second - 300) // 5) * 1_000,
                write_bytes=(second // 5) * 750 if second <= 300 else 45_000 + ((second - 300) // 5) * 1_500,
            )

        reference_a = app._analytics_local_reference("disk-a", "read_bytes", 300)
        reference_b = app._analytics_local_reference("disk-b", "read_bytes", 300)
        self.assertTrue(reference_a["available"])
        self.assertTrue(reference_b["available"])
        self.assertEqual(reference_a["median"], 200)
        self.assertEqual(reference_a["p95"], 200)
        self.assertEqual(reference_a["current"], 400)
        self.assertAlmostEqual(reference_a["change_percent"], 100)
        self.assertEqual(reference_b["median"], 400)
        self.assertEqual(reference_b["current"], 200)
        self.assertAlmostEqual(reference_b["change_percent"], -50)
        self.assertEqual(reference_a["window_seconds"], 295)

    def test_reference_stays_unavailable_until_a_prior_window_exists(self):
        from disk_view import disk_tui

        app = disk_tui.DiskTuiApp()
        for second in range(0, 301, 5):
            app._analytics.record(
                "disk", float(second),
                read_bytes=second * 100,
            )
        reference = app._analytics_local_reference("disk", "read_bytes", 300)
        self.assertFalse(reference["available"])


class AnalyticsSamplingIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_filesystem_growth_is_sampled_without_block_io_counters(self):
        from unittest.mock import patch
        import time
        from disk_view import disk_tui
        from disk_view.models import StorageNode

        manager = disk_tui.device_manager
        original = (
            manager._storage_nodes, manager._roots, manager._partitions,
            manager._mounts, manager._health_cache, manager._filesystems,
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
        manager._filesystems = []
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
                manager._mounts, manager._health_cache, manager._filesystems,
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
            manager._mounts, manager._health_cache, manager._filesystems,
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
        manager._filesystems = []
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
                manager._mounts, manager._health_cache, manager._filesystems,
            ) = original


class SystemAnalyticsOverviewTests(unittest.IsolatedAsyncioTestCase):
    async def test_system_overview_aggregates_disks_and_deduplicates_filesystems(self):
        from rich.console import Console
        import time
        from disk_view import disk_tui
        from disk_view.models import FilesystemInfo, StorageNode

        manager = disk_tui.device_manager
        original = (
            manager._storage_nodes, manager._roots, manager._partitions,
            manager._mounts, manager._health_cache, manager._filesystems,
        )
        disk_a = StorageNode(
            id="dev:259:0", name="nvme0n1", path="/dev/nvme0n1",
            node_type="disk", model="NVMe fixture", serial="disk-a",
            size=1_000_000_000, transport="nvme",
        )
        disk_b = StorageNode(
            id="dev:8:0", name="sda", path="/dev/sda",
            node_type="disk", model="SATA fixture", serial="disk-b",
            size=500_000_000, transport="sata",
        )
        partition = StorageNode(
            id="dev:259:1", name="nvme0n1p1", path="/dev/nvme0n1p1",
            node_type="part", parent_id=disk_a.id, parent_name=disk_a.name,
            serial="disk-a", filesystem_uuid="fs-root", filesystem_type="ext4",
            mount_points=["/"], filesystem_size=1_000_000,
            filesystem_used=700_000, filesystem_available=200_000,
            filesystem_use_percent=70.0,
        )
        duplicate_mount = StorageNode(
            id="dev:259:2", name="nvme0n1p2", path="/dev/nvme0n1p2",
            node_type="part", parent_id=disk_a.id, parent_name=disk_a.name,
            serial="disk-a", filesystem_uuid="fs-root", filesystem_type="ext4",
            mount_points=["/bind"], filesystem_size=1_000_000,
            filesystem_used=700_000, filesystem_available=200_000,
            filesystem_use_percent=70.0,
        )
        loop = StorageNode(
            id="dev:7:0", name="loop0", path="/dev/loop0",
            node_type="loop", size=10_000,
        )
        manager._storage_nodes = {
            node.id: node for node in (disk_a, disk_b, partition, duplicate_mount, loop)
        }
        manager._roots = [disk_a.id, disk_b.id, loop.id]
        manager._partitions = {}
        manager._mounts = []
        manager._health_cache = {}
        manager._filesystems = [FilesystemInfo(
            identity="uuid:fs-root", uuid="fs-root", filesystem_type="ext4",
            member_node_ids=[partition.id, duplicate_mount.id],
            mount_targets=["/", "/bind"], size=1_000_000,
            used=700_000, available=200_000,
        )]
        app = disk_tui.DiskTuiApp()
        try:
            sample_at = time.monotonic() + 1_000.0
            for node, read, write in (
                (disk_a, 1_000_000, 2_000_000),
                (disk_b, 3_000_000, 1_000_000),
                (partition, 99_000_000, 99_000_000),
                (loop, 88_000_000, 88_000_000),
            ):
                identity = app._analytics_identity(node)
                app._analytics.record(
                    identity, sample_at,
                    read_bytes=0, write_bytes=0, read_ops=0, write_ops=0,
                    fs_total=node.filesystem_size, fs_used=node.filesystem_used,
                    fs_available=node.filesystem_available,
                )
                app._analytics.record(
                    identity, sample_at + 10,
                    read_bytes=read, write_bytes=write,
                    read_ops=10, write_ops=20,
                    fs_total=node.filesystem_size, fs_used=node.filesystem_used,
                    fs_available=node.filesystem_available,
                )
            rendered = app._render_system_analytics(300)
            for width in (72, 100, 120):
                console = Console(width=width, record=True, color_system=None)
                console.print(rendered)
                output = console.export_text()
                self.assertIn("nvme0n1", output)
                self.assertIn("sda", output)
                self.assertIn("390.6 KiB/s", output)
                self.assertIn("293.0 KiB/s", output)
                self.assertIn("Unique mounted filesystems", output)
                self.assertIn("1 identities", output)
                self.assertIn("No universal drive score", output)
                # Rich wraps panel text with border glyphs between visual lines.
                # Remove those glyphs before checking the semantic sentence.
                normalized_output = " ".join(
                    output.replace("│", " ").split()
                )
                self.assertIn(
                    "IOPS means completed operations per second",
                    normalized_output,
                )
                self.assertIn(
                    "average number of outstanding requests",
                    normalized_output,
                )
                self.assertNotIn("loop0", output)
                self.assertLessEqual(
                    max(len(line) for line in output.splitlines()), width,
                    f"system overview exceeded {width} columns",
                )
        finally:
            (
                manager._storage_nodes, manager._roots, manager._partitions,
                manager._mounts, manager._health_cache, manager._filesystems,
            ) = original

    async def test_missing_counters_keep_independent_coverage_and_no_share(self):
        import time
        from rich.console import Console
        from disk_view import disk_tui
        from disk_view.models import StorageNode

        manager = disk_tui.device_manager
        original = (
            manager._storage_nodes, manager._roots, manager._partitions,
            manager._mounts, manager._health_cache, manager._filesystems,
        )
        read_only = StorageNode(
            id="dev:8:0", name="sda", path="/dev/sda",
            node_type="disk", serial="read-only", size=1_000_000,
        )
        write_only = StorageNode(
            id="dev:8:16", name="sdb", path="/dev/sdb",
            node_type="disk", serial="write-only", size=1_000_000,
        )
        manager._storage_nodes = {
            read_only.id: read_only, write_only.id: write_only,
        }
        manager._roots = [read_only.id, write_only.id]
        manager._partitions = {}
        manager._mounts = []
        manager._health_cache = {}
        manager._filesystems = []
        app = disk_tui.DiskTuiApp()
        try:
            start = time.monotonic() + 1_000.0
            app._analytics.record(
                "dev:8:0|read-only|", start, read_bytes=0, read_ops=0,
            )
            app._analytics.record(
                "dev:8:0|read-only|", start + 5, read_bytes=1_000, read_ops=10,
            )
            app._analytics.record(
                "dev:8:16|write-only|", start, write_bytes=0, write_ops=0,
            )
            app._analytics.record(
                "dev:8:16|write-only|", start + 5, write_bytes=2_000, write_ops=20,
            )
            console = Console(width=120, record=True, color_system=None)
            console.print(app._render_system_analytics(300))
            output = console.export_text()
            self.assertIn("R 2.0 ops/s  (1/2 disks)", output)
            self.assertIn("W 4.0 ops/s  (1/2 disks)", output)
            self.assertIn("traffic share unavailable; both counters required", output)
            self.assertNotIn("Combined read + write IOPS", output)
        finally:
            (
                manager._storage_nodes, manager._roots, manager._partitions,
                manager._mounts, manager._health_cache, manager._filesystems,
            ) = original

    async def test_system_overview_navigation_opens_device_detail(self):
        from unittest.mock import patch
        from disk_view import disk_tui
        from disk_view.models import StorageNode

        manager = disk_tui.device_manager
        original = (
            manager._storage_nodes, manager._roots, manager._partitions,
            manager._mounts, manager._health_cache, manager._filesystems,
        )
        node = StorageNode(
            id="dev:8:0", name="sda", path="/dev/sda",
            node_type="disk", serial="fixture-disk", size=1_000_000,
        )
        manager._storage_nodes = {node.id: node}
        manager._roots = [node.id]
        manager._partitions = {}
        manager._mounts = []
        manager._health_cache = {}
        manager._filesystems = []
        try:
            app = disk_tui.DiskTuiApp()
            with patch.object(manager, "read_io_metrics", return_value={}), patch.object(
                manager, "refresh_filesystem_capacity", return_value=0
            ):
                async with app.run_test() as pilot:
                    await pilot.pause()
                    await pilot.press("A")
                    await pilot.pause()
                    self.assertEqual(app.screen.__class__.__name__, "SystemAnalyticsScreen")
                    await pilot.press("d")
                    await pilot.pause()
                    self.assertEqual(app.screen.__class__.__name__, "AnalyticsScreen")
                    await pilot.press("escape")
                    await pilot.pause()
                    self.assertEqual(app.screen.__class__.__name__, "SystemAnalyticsScreen")
                    await pilot.press("escape")
                    await pilot.pause()
                    self.assertEqual(app.screen, app._topology_screen)
        finally:
            (
                manager._storage_nodes, manager._roots, manager._partitions,
                manager._mounts, manager._health_cache, manager._filesystems,
            ) = original


if __name__ == "__main__":
    unittest.main()


class CanonicalFilesystemAnalyticsTests(unittest.TestCase):
    def setUp(self):
        from disk_view import disk_tui
        self.disk_tui = disk_tui
        self.manager = disk_tui.device_manager
        self.original = (
            self.manager._storage_nodes, self.manager._filesystems,
        )

    def tearDown(self):
        self.manager._storage_nodes, self.manager._filesystems = self.original

    def test_mount_only_filesystem_is_included_in_aggregate_capacity(self):
        from disk_view.models import FilesystemInfo
        self.manager._storage_nodes = {}
        self.manager._filesystems = [FilesystemInfo(
            identity="uuid:remote-fs", identity_source="uuid",
            uuid="remote-fs", filesystem_type="nfs4",
            source="server:/export", mount_targets=["/srv/data"],
            size=1_000_000, used=400_000, available=500_000,
        )]
        app = self.disk_tui.DiskTuiApp()

        result = app._analytics_unique_mounted_filesystems()

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].id, "filesystem:uuid:remote-fs")
        self.assertEqual(result[0].filesystem_size, 1_000_000)
        self.assertEqual(result[0].filesystem_used, 400_000)
        self.assertEqual(result[0].filesystem_available, 500_000)
        self.assertEqual(result[0].mount_points, ["/srv/data"])
        self.assertEqual(result[0].filesystem_type, "nfs4")

    def test_canonical_member_is_retained_without_node_mountpoint_projection(self):
        from disk_view.models import FilesystemInfo, StorageNode
        member = StorageNode(
            id="dev:8:1", name="sda1", path="/dev/sda1",
            node_type="part", filesystem_uuid="",
        )
        self.manager._storage_nodes = {member.id: member}
        self.manager._filesystems = [FilesystemInfo(
            identity="source:/dev/sda1", identity_source="source",
            source="/dev/sda1", member_node_ids=[member.id],
            filesystem_type="ext4", mount_targets=["/data"],
            size=2_000_000, used=1_000_000, available=900_000,
        )]
        app = self.disk_tui.DiskTuiApp()

        result = app._analytics_unique_mounted_filesystems()

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].id, "filesystem:source:/dev/sda1")
        self.assertEqual(result[0].filesystem_size, 2_000_000)
        self.assertEqual(result[0].mount_points, ["/data"])


    def test_ambiguous_member_produces_distinct_canonical_analytics_records(self):
        from disk_view.models import FilesystemInfo, StorageNode
        member = StorageNode(
            id="dev:8:1", name="sda1", path="/dev/sda1", node_type="part",
            filesystem_size=None, filesystem_used=None, filesystem_available=None,
        )
        self.manager._storage_nodes = {member.id: member}
        self.manager._filesystems = [
            FilesystemInfo(
                identity="uuid:first", uuid="first", filesystem_type="ext4",
                member_node_ids=[member.id], mount_targets=["/first"],
                capacity_issue="Capacity unavailable: permission denied.",
            ),
            FilesystemInfo(
                identity="uuid:second", uuid="second", filesystem_type="xfs",
                member_node_ids=[member.id], mount_targets=["/second"],
                size=2_000_000, used=1_000_000, available=900_000,
            ),
        ]
        app = self.disk_tui.DiskTuiApp()

        result = app._analytics_unique_mounted_filesystems()

        self.assertEqual({item.id for item in result}, {
            "filesystem:uuid:first", "filesystem:uuid:second",
        })
        by_id = {item.id: item for item in result}
        self.assertIn("permission denied", by_id["filesystem:uuid:first"].capacity_issue)
        self.assertEqual(by_id["filesystem:uuid:first"].filesystem_size, None)
        self.assertEqual(by_id["filesystem:uuid:second"].filesystem_size, 2_000_000)


    def test_analytics_rejects_numeric_capacity_when_observation_is_marked_invalid(self):
        from disk_view.models import StorageNode
        node = StorageNode(
            id="filesystem:uuid:stale", name="stale", node_type="filesystem",
            filesystem_size=1_000_000, filesystem_used=400_000,
            filesystem_available=500_000,
            capacity_issue="Capacity unavailable; mount target failed.",
        )
        self.assertFalse(
            self.disk_tui.DiskTuiApp._analytics_filesystem_capacity_valid(node)
        )
        node.capacity_issue = ""
        self.assertTrue(
            self.disk_tui.DiskTuiApp._analytics_filesystem_capacity_valid(node)
        )


    def test_system_analytics_displays_capacity_observation_failure_reason(self):
        from rich.console import Console
        from disk_view.models import FilesystemInfo
        self.manager._storage_nodes = {}
        self.manager._filesystems = [FilesystemInfo(
            identity="source:server:/export", identity_source="source",
            source="server:/export", filesystem_type="nfs",
            mount_targets=["/mnt/remote"],
            capacity_issue="Capacity unavailable; permission denied.",
        )]
        app = self.disk_tui.DiskTuiApp()
        console = Console(width=140, record=True, color_system=None)
        console.print(app._render_system_analytics())
        rendered = console.export_text()
        self.assertIn("Unavailable observations", rendered)
        self.assertIn("Capacity unavailable; permission denied.", rendered)
