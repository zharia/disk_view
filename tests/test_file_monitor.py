"""Tests for opt-in per-file growth monitoring and VFS event parsing."""
import tempfile
import time
import unittest
from pathlib import Path

from disk_view.file_monitor import BpftraceObserver, GrowthStore, sample_filesystem


class FileGrowthMonitorTests(unittest.TestCase):
    def test_sampler_records_regular_files_and_does_not_follow_symlinks(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            root = Path(tmp)
            (root / "data").write_bytes(b"hello")
            (Path(outside) / "secret").write_bytes(b"secret")
            (root / "link").symlink_to(Path(outside), target_is_directory=True)
            samples, status = sample_filesystem(root)
            self.assertTrue(status["complete"])
            self.assertEqual([Path(item.path).name for item in samples], ["data"])
            self.assertEqual(samples[0].apparent_bytes, 5)
            self.assertGreaterEqual(samples[0].allocated_bytes, 0)

    def test_sampler_accepts_a_single_regular_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "one.bin"
            path.write_bytes(b"1234")
            samples, status = sample_filesystem(path)
            self.assertTrue(status["complete"])
            self.assertEqual(len(samples), 1)
            self.assertEqual(samples[0].apparent_bytes, 4)

    def test_sampler_enforces_entry_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("a", "b", "c"):
                (Path(tmp) / name).write_text(name)
            samples, status = sample_filesystem(tmp, max_files=2)
            self.assertTrue(status["truncated"])
            self.assertEqual(len(samples), 2)

    def test_growth_store_reports_positive_and_negative_growth(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GrowthStore(Path(tmp) / "history.sqlite3")
            try:
                from disk_view.file_monitor import FileIdentity, FileSample
                ident = FileIdentity(1, 42)
                base = time.time()
                store.record(tmp, [
                    FileSample(ident, "/x/file", base, 100, 80, 1),
                ])
                store.record(tmp, [
                    FileSample(ident, "/x/file", base + 10, 300, 240, 2),
                ])
                result = store.growth(tmp, window_seconds=60)
                self.assertEqual(len(result), 1)
                self.assertEqual(result[0].delta_bytes, 200)
                self.assertEqual(result[0].bytes_per_second, 20)
                self.assertEqual(result[0].percentage, 200)
                self.assertEqual(result[0].allocated_delta_bytes, 160)
                self.assertEqual(result[0].allocated_bytes_per_second, 16)
                self.assertEqual(len(store.history(tmp, ident.key)), 2)
            finally:
                store.close()

    def test_zero_baseline_does_not_invent_percentage(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GrowthStore(Path(tmp) / "history.sqlite3")
            try:
                from disk_view.file_monitor import FileIdentity, FileSample
                ident = FileIdentity(1, 99)
                base = time.time()
                store.record(tmp, [FileSample(ident, "/x/new", base, 0, 0, 0)])
                store.record(tmp, [FileSample(ident, "/x/new", base + 1, 10, 8, 1)])
                self.assertIsNone(store.growth(tmp, window_seconds=10)[0].percentage)
            finally:
                store.close()

    def test_capacity_forecast_requires_sustained_free_space_decline(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GrowthStore(Path(tmp) / "history.sqlite3")
            try:
                base = time.time() - 1200
                for timestamp, free in ((0, 9000), (600, 8000), (1200, 7000)):
                    store.record(tmp, [], capacity=(10000, 10000 - free, free),
                                 sampled_at=base + timestamp)
                result = store.capacity_forecast(tmp)
                self.assertTrue(result["available"])
                self.assertEqual(result["quality"], "medium")
                self.assertAlmostEqual(result["consumption_bytes_per_second"], 1000 / 600)
                self.assertAlmostEqual(result["time_to_full_seconds"], 7000 / (1000 / 600))
            finally:
                store.close()

    def test_bpftrace_parser_preserves_requested_io_semantics(self):
        event = BpftraceObserver.parse_line("WRITE,1000000000,123,python,2049,77,4096")
        self.assertEqual(event.operation, "write")
        self.assertEqual(event.pid, 123)
        self.assertEqual(event.device, 2049)
        self.assertEqual(event.inode, 77)
        self.assertEqual(event.requested_bytes, 4096)
        self.assertIsNone(BpftraceObserver.parse_line("not-an-event"))


if __name__ == "__main__":
    unittest.main()
