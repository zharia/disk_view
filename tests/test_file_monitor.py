"""Tests for opt-in per-file growth monitoring and VFS event parsing."""
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from disk_view import file_monitor
from unittest.mock import patch

from disk_view.file_monitor import (
    BpftraceObserver, FileIdentity, FileSample, InMemoryGrowthStore,
    _kernel_dev_to_st_dev, _parse_mountinfo_mountpoints,
    sample_filesystem,
)
from disk_view.monitoring_tui import _bytes_per_second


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

    def test_in_memory_growth_reports_positive_and_negative_growth(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = InMemoryGrowthStore()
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
                store.clear()

    def test_zero_baseline_does_not_invent_percentage(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = InMemoryGrowthStore()
            try:
                from disk_view.file_monitor import FileIdentity, FileSample
                ident = FileIdentity(1, 99)
                base = time.time()
                store.record(tmp, [FileSample(ident, "/x/new", base, 0, 0, 0)])
                store.record(tmp, [FileSample(ident, "/x/new", base + 1, 10, 8, 1)])
                self.assertIsNone(store.growth(tmp, window_seconds=10)[0].percentage)
            finally:
                store.clear()

    def test_capacity_forecast_requires_sustained_in_session_free_space_decline(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = InMemoryGrowthStore()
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
                store.clear()

    def test_history_is_bounded_and_volatile(self):
        from disk_view.file_monitor import FileIdentity, FileSample
        store = InMemoryGrowthStore(max_samples_per_file=2, max_total_samples=3)
        base = time.time()
        first = FileIdentity(1, 7)
        second = FileIdentity(1, 8)
        for offset in range(4):
            store.record("/root", [
                FileSample(first, "/root/a", base + offset, offset, offset, offset),
                FileSample(second, "/root/b", base + offset, offset, offset, offset),
            ])
        self.assertLessEqual(
            sum(len(store.history("/root", key)) for key in (first.key, second.key)), 3
        )
        self.assertFalse(hasattr(store, "path"))
        self.assertFalse(hasattr(store, "_connection"))
        store.set_max_total_samples(2)
        self.assertLessEqual(
            sum(len(store.history("/root", key)) for key in (first.key, second.key)), 2
        )
        store.clear()
        self.assertEqual(store.history("/root", first.key), [])

    def test_monitoring_modules_have_no_sqlite_or_state_directory_path(self):
        import inspect
        import disk_view.file_monitor as file_monitor
        import disk_view.monitoring_tui as monitoring_tui
        for module in (file_monitor, monitoring_tui):
            source = inspect.getsource(module)
            self.assertNotIn("sqlite", source.lower())
            self.assertNotIn("file-growth.sqlite3", source)
            self.assertNotIn("XDG_STATE_HOME", source)


    def test_live_activity_rate_uses_elapsed_monotonic_seconds(self):
        self.assertEqual(_bytes_per_second(4096, 2.0), 2048.0)
        self.assertEqual(_bytes_per_second(4096, 0.0), 0.0)
        self.assertEqual(_bytes_per_second(4096, -1.0), 0.0)

    def test_store_evicts_oldest_root_when_root_budget_is_exceeded(self):
        store = InMemoryGrowthStore(max_roots=1)
        first = FileIdentity(1, 1)
        second = FileIdentity(1, 2)
        now = time.time()
        store.record("/first", [FileSample(first, "/first/a", now, 1, 1, 1)])
        store.record("/second", [FileSample(second, "/second/b", now + 1, 2, 2, 2)])
        self.assertEqual(store.history("/first", first.key), [])
        self.assertEqual(len(store.history("/second", second.key)), 1)
        store.clear()

    def test_rename_with_stable_identity_uses_latest_path(self):
        store = InMemoryGrowthStore()
        identity = FileIdentity(1, 77)
        now = time.time()
        store.record("/root", [FileSample(identity, "/root/old", now, 10, 8, 1)])
        store.record("/root", [FileSample(identity, "/root/new", now + 10, 20, 16, 2)])
        result = store.growth("/root", window_seconds=60)
        self.assertEqual(result[0].path, "/root/new")
        self.assertEqual(result[0].delta_bytes, 10)
        store.clear()




    def test_rename_preserves_file_identity_and_replacement_changes_it(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original_path = root / "before.bin"
            original_path.write_bytes(b"original")
            first, first_status = sample_filesystem(root)
            self.assertTrue(first_status["complete"])
            original_identity = first[0].identity

            renamed_path = root / "after.bin"
            original_path.rename(renamed_path)
            renamed, renamed_status = sample_filesystem(root)
            self.assertTrue(renamed_status["complete"])
            self.assertEqual(renamed[0].identity, original_identity)
            self.assertEqual(renamed[0].path, str(renamed_path))

            replacement_path = root / "replacement.tmp"
            replacement_path.write_bytes(b"replacement")
            os.replace(replacement_path, renamed_path)
            replaced, replaced_status = sample_filesystem(root)
            self.assertTrue(replaced_status["complete"])
            self.assertNotEqual(replaced[0].identity, original_identity)

    def test_sampler_excludes_same_device_nested_mount_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ordinary").write_text("inside")
            mounted = root / "mounted"
            mounted.mkdir()
            (mounted / "foreign").write_text("mounted filesystem")
            with patch("disk_view.file_monitor._nested_mountpoints",
                       return_value={str(mounted)}):
                samples, status = sample_filesystem(root)
            self.assertTrue(status["complete"])
            self.assertEqual([Path(item.path).name for item in samples], ["ordinary"])

    def test_filesystem_type_resolver_selects_deepest_mount(self):
        lines = [
            "36 25 8:1 / / rw,relatime - ext4 /dev/sda1 rw",
            "37 25 0:42 / /mnt/data\\040sets rw,relatime - btrfs /dev/loop0 rw",
        ]
        with patch("builtins.open", return_value=__import__("io").StringIO("\n".join(lines))):
            self.assertEqual(
                file_monitor._filesystem_type_for_path(Path("/mnt/data sets/subdir")), "btrfs"
            )

    def test_sampler_excludes_nested_btrfs_subvolume_inode_256(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            nested = root / "nested-subvolume"
            nested.mkdir()
            (nested / "foreign.bin").write_bytes(b"not part of this subvolume")
            (root / "local.bin").write_bytes(b"local")
            real_lstat = os.lstat
            real_ismount = os.path.ismount

            def fake_lstat(path):
                result = real_lstat(path)
                if os.fspath(path) == str(nested):
                    return SimpleNamespace(
                        st_mode=result.st_mode, st_dev=result.st_dev + 1, st_ino=256,
                        st_size=result.st_size, st_blocks=result.st_blocks,
                        st_mtime_ns=result.st_mtime_ns,
                    )
                return result

            def fake_ismount(path):
                if os.fspath(path) == str(nested):
                    return True
                return real_ismount(path)

            with patch("disk_view.file_monitor._filesystem_type_for_path",
                       return_value="btrfs"):
                with patch("disk_view.file_monitor.os.lstat", side_effect=fake_lstat):
                    with patch("disk_view.file_monitor.os.path.ismount",
                               side_effect=fake_ismount):
                        samples, status = sample_filesystem(root)
            self.assertTrue(status["complete"])
            self.assertEqual(status["excluded_subvolumes"], 1)
            self.assertEqual([Path(item.path).name for item in samples], ["local.bin"])

    def test_mountinfo_parser_decodes_mountpoint_escapes(self):
        lines = [
            "36 25 8:1 / /mnt/data\\040sets rw,relatime - ext4 /dev/sda1 rw",
            "37 25 8:1 / /mnt/other\\134path rw,relatime - ext4 /dev/sda1 rw",
        ]
        self.assertEqual(
            _parse_mountinfo_mountpoints(lines),
            {"/mnt/data sets", "/mnt/other\\path"},
        )

    def test_kernel_device_number_is_normalized_to_python_stat_encoding(self):
        major, minor = 0xABC, 0x54321
        encoded = (major << 20) | minor
        normalized = _kernel_dev_to_st_dev(encoded)
        self.assertEqual(os.major(normalized), major)
        self.assertEqual(os.minor(normalized), minor)


    def test_bpftrace_probe_compile_failure_prevents_observer_start(self):
        observer = BpftraceObserver.__new__(BpftraceObserver)
        observer.executable = "/usr/bin/bpftrace"
        observer.process = None
        failed = subprocess.CompletedProcess(
            args=[], returncode=1, stdout="", stderr="unknown tracepoint"
        )
        with patch("disk_view.file_monitor.subprocess.run", return_value=failed) as run:
            with patch("disk_view.file_monitor.subprocess.Popen") as popen:
                with self.assertRaisesRegex(RuntimeError, "probe preflight failed"):
                    observer.start()
                popen.assert_not_called()
                self.assertIn("--dry-run", run.call_args.args[0])

    def test_bpftrace_legacy_cli_uses_debug_compile_preflight(self):
        observer = BpftraceObserver.__new__(BpftraceObserver)
        observer.executable = "/usr/bin/bpftrace"
        observer.process = None
        unsupported = subprocess.CompletedProcess(
            args=[], returncode=1, stdout="USAGE: bpftrace [options]\nEXAMPLES: bpftrace -l",
            stderr="unknown option --dry-run",
        )
        compiled = subprocess.CompletedProcess(
            args=[], returncode=0, stdout="compiled", stderr=""
        )
        process = object()
        with patch("disk_view.file_monitor.subprocess.run",
                   side_effect=[unsupported, compiled]) as run:
            with patch("disk_view.file_monitor.subprocess.Popen",
                       return_value=process) as popen:
                self.assertIs(observer.start(), process)
        self.assertEqual(run.call_count, 2)
        self.assertIn("--dry-run", run.call_args_list[0].args[0])
        self.assertEqual(run.call_args_list[1].args[0][1:3], ["-d", "-e"])
        self.assertEqual(popen.call_args.args[0][0], observer.executable)

    def test_bpftrace_falls_back_to_kprobes_when_vfs_tracepoints_are_missing(self):
        observer = BpftraceObserver.__new__(BpftraceObserver)
        observer.executable = "/usr/bin/bpftrace"
        observer.process = None
        missing = subprocess.CompletedProcess(
            args=[], returncode=1, stdout="", stderr="No matches for tracepoint vfs:vfs_read"
        )
        compiled = subprocess.CompletedProcess(
            args=[], returncode=0, stdout="attached", stderr=""
        )
        with patch("disk_view.file_monitor.subprocess.run",
                   side_effect=[missing, compiled]) as run:
            with patch("disk_view.file_monitor.subprocess.Popen", return_value=object()) as popen:
                observer.start()
                self.assertEqual(observer.backend, "kprobe")
                self.assertIn("kprobe:vfs_read", observer.script)
                self.assertIn("if (1)", observer.script)
                self.assertEqual(run.call_count, 2)
                self.assertEqual(popen.call_args.args[0][-1], observer.script)

    def test_bpftrace_script_filters_to_selected_filesystem_device(self):
        observer = BpftraceObserver.__new__(BpftraceObserver)
        observer.executable = "/usr/bin/bpftrace"
        observer.process = None
        device = os.makedev(8, 12345)
        expected = (os.major(device) << 20) | os.minor(device)
        compiled = subprocess.CompletedProcess(
            args=[], returncode=0, stdout="attached", stderr=""
        )
        with patch("disk_view.file_monitor.subprocess.run", return_value=compiled):
            with patch("disk_view.file_monitor.subprocess.Popen", return_value=object()) as popen:
                observer.start(device=device)
                self.assertIn(f"s_dev == {expected}", observer.script)
                self.assertNotIn("__DEVICE_PREDICATE__", observer.script)
                self.assertEqual(popen.call_args.args[0][-1], observer.script)

    def test_bpftrace_probe_compile_success_starts_observer(self):
        observer = BpftraceObserver.__new__(BpftraceObserver)
        observer.executable = "/usr/bin/bpftrace"
        observer.process = None
        compiled = subprocess.CompletedProcess(
            args=[], returncode=0, stdout="compiled", stderr=""
        )
        process = object()
        with patch("disk_view.file_monitor.subprocess.run", return_value=compiled):
            with patch("disk_view.file_monitor.subprocess.Popen", return_value=process) as popen:
                self.assertIs(observer.start(), process)
                popen.assert_called_once()
                self.assertIs(popen.call_args.kwargs["stderr"], subprocess.STDOUT)

    def test_bpftrace_diagnostic_parser_reports_lost_events_and_errors(self):
        lost = BpftraceObserver.parse_diagnostic_line("WARNING: Lost 37 events")
        self.assertEqual(lost["lost_events"], 37)
        self.assertIn("Lost 37 events", lost["message"])
        reversed_order = BpftraceObserver.parse_diagnostic_line("WARNING: 12 events lost")
        self.assertEqual(reversed_order["lost_events"], 12)
        denied = BpftraceObserver.parse_diagnostic_line("ERROR: Permission denied")
        self.assertEqual(denied["lost_events"], 0)
        self.assertIsNone(BpftraceObserver.parse_diagnostic_line("ordinary status"))


    def test_bpftrace_parser_preserves_commas_and_sanitizes_controls(self):
        event = BpftraceObserver.parse_line(
            "READ,1000000000,123,proc,name" + chr(27) + ",2049,77,4096"
        )
        self.assertEqual(event.comm, "proc,name?")

    def test_bpftrace_parser_preserves_requested_io_semantics(self):
        event = BpftraceObserver.parse_line("WRITE,1000000000,123,python,8388609,77,4096")
        self.assertEqual(event.operation, "write")
        self.assertEqual(event.pid, 123)
        self.assertEqual(event.device, 2049)
        self.assertEqual(event.inode, 77)
        self.assertEqual(event.requested_bytes, 4096)
        self.assertIsNone(BpftraceObserver.parse_line("not-an-event"))


if __name__ == "__main__":
    unittest.main()
