"""Filesystem usage scanner safety and accounting tests."""
import os
import stat
from types import SimpleNamespace
import tempfile
import threading
import unittest
from unittest.mock import patch
from pathlib import Path

from disk_view.usage import UsageEntry, scan_directory
from disk_view.usage_tui import UsageScreen, render_treemap
from disk_view.disk_tui import DiskTuiApp
from textual.widgets import Tree


class TreemapRenderingTests(unittest.TestCase):
    def test_nested_treemap_renders_directory_and_file_labels(self):
        nested = UsageEntry(
            name="large-directory", path="/root/large-directory",
            is_directory=True, allocated_bytes=8000, apparent_bytes=9000,
            children=[
                UsageEntry(
                    name="large-data.bin", path="/root/large-directory/large-data.bin",
                    is_directory=False, allocated_bytes=7000, apparent_bytes=7000,
                ),
                UsageEntry(
                    name="metadata.json", path="/root/large-directory/metadata.json",
                    is_directory=False, allocated_bytes=1000, apparent_bytes=1000,
                ),
            ],
        )
        small = UsageEntry(
            name="small.log", path="/root/small.log",
            is_directory=False, allocated_bytes=2000, apparent_bytes=2000,
        )
        rendered = render_treemap([nested, small], 100, 30)
        self.assertIn("large-directory", rendered.plain)
        self.assertIn("large-data.bin", rendered.plain)
        self.assertIn("small.log", rendered.plain)
        self.assertEqual(len(rendered.plain.splitlines()), 30)

    def test_treemap_handles_empty_and_zero_allocation_entries(self):
        empty = UsageEntry(name="empty", path="/root/empty", is_directory=True)
        zero = UsageEntry(name="zero", path="/root/zero", is_directory=False)
        rendered = render_treemap([empty, zero], 24, 8)
        self.assertIn("empty", rendered.plain)
        self.assertIn("zero", rendered.plain)


class UsageScannerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_aggregates_nested_files_and_orders_largest_first(self):
        (self.root / "small").write_bytes(b"x" * 10)
        (self.root / "large").write_bytes(b"x" * 100)
        child = self.root / "nested"
        child.mkdir()
        (child / "inside").write_bytes(b"x" * 50)
        result = scan_directory(self.root, mount_points=set())
        self.assertEqual(result.root.apparent_bytes, 160)
        self.assertEqual(result.root.file_count, 3)
        self.assertEqual(result.root.directory_count, 1)
        self.assertEqual(result.root.children[0].name, "large")
        nested = next(x for x in result.root.children if x.name == "nested")
        self.assertEqual(nested.apparent_bytes, 50)

    def test_symlinks_are_not_followed(self):
        outside = self.root.parent / (self.root.name + "-outside")
        outside.mkdir()
        try:
            (outside / "secret").write_bytes(b"x" * 4096)
            (self.root / "link").symlink_to(outside, target_is_directory=True)
            result = scan_directory(self.root, mount_points=set())
            self.assertEqual(result.root.apparent_bytes, 0)
            self.assertEqual(result.scanned_files, 0)
            self.assertEqual(result.symlink_count, 1)
            self.assertTrue(result.root.children[0].is_symlink)
        finally:
            import shutil
            shutil.rmtree(outside)

    def test_scan_refuses_selected_root_when_mount_target_is_stacked(self):
        mount_table = {
            10: {"major_minor": "0:42", "root": "/@", "target": str(self.root),
                 "filesystem_type": "btrfs", "source": "/dev/sda1",
                 "super_options": "rw,subvolid=256"},
            11: {"major_minor": "0:42", "root": "/@snapshots/test", "target": str(self.root),
                 "filesystem_type": "btrfs", "source": "/dev/sda1",
                 "super_options": "rw,subvolid=257"},
        }
        with patch("disk_view.usage._mount_table", return_value=mount_table), \
             patch("disk_view.usage._fd_mount_id", return_value=11):
            with self.assertRaisesRegex(ValueError, "Selected root is a stacked mount target"):
                scan_directory(self.root, mount_points=set())

    def test_nested_mount_boundary_is_skipped_even_on_same_device(self):
        nested = self.root / "nested-mount"
        nested.mkdir()
        (nested / "other").write_bytes(b"x" * 99)
        result = scan_directory(self.root, mount_points={str(nested)})
        self.assertEqual(result.root.apparent_bytes, 0)
        self.assertEqual(result.skipped_mounts, [str(nested)])

    def test_btrfs_subvolume_mount_is_scanned_with_parent_filesystem(self):
        nested = self.root / "home"
        nested.mkdir()
        (nested / "profile").write_bytes(b"x" * 123)
        mount_table = {
            10: {"major_minor": "0:42", "root": "/", "target": str(self.root),
                 "filesystem_type": "btrfs", "source": "/dev/mapper/system", "super_options": "rw,subvolid=5", "filesystem_uuid": "fs-uuid"},
            11: {"major_minor": "0:42", "root": "/@home", "target": str(nested),
                 "filesystem_type": "btrfs", "source": "/dev/mapper/system", "super_options": "rw,subvolid=256", "filesystem_uuid": "fs-uuid"},
        }
        with patch("disk_view.usage._mount_table", return_value=mount_table), patch("disk_view.usage._fd_mount_id", side_effect=[10, 11]):
            result = scan_directory(self.root, mount_points={str(nested)})
        self.assertEqual(result.root.apparent_bytes, 123)
        self.assertEqual(result.skipped_mounts, [])

    def test_btrfs_bind_mount_of_same_subvolume_remains_a_boundary(self):
        nested = self.root / "bind-view"
        nested.mkdir()
        (nested / "must-not-count").write_bytes(b"x" * 123)
        mount_table = {
            10: {"major_minor": "0:42", "root": "/@", "target": str(self.root),
                 "filesystem_type": "btrfs", "source": "/dev/mapper/system",
                 "super_options": "rw,subvolid=256", "filesystem_uuid": "fs-uuid"},
            11: {"major_minor": "0:42", "root": "/@/some-directory", "target": str(nested),
                 "filesystem_type": "btrfs", "source": "/dev/mapper/system",
                 "super_options": "rw,subvolid=256"},
        }
        with patch("disk_view.usage._mount_table", return_value=mount_table), patch("disk_view.usage._fd_mount_id", side_effect=[10, 11]):
            result = scan_directory(self.root, mount_points={str(nested)})
        self.assertEqual(result.root.apparent_bytes, 0)
        self.assertEqual(result.skipped_mounts, [str(nested)])

    def test_btrfs_mount_metadata_from_filesystem_inventory_enables_safe_subvolume_traversal(self):
        nested = self.root / "home"
        nested.mkdir()
        (nested / "profile").write_bytes(b"x" * 123)
        mount_table = {
            10: {"major_minor": "0:42", "root": "/", "target": str(self.root),
                 "filesystem_type": "btrfs", "source": "/dev/sda1", "super_options": "rw,subvolid=5"},
            11: {"major_minor": "0:43", "root": "/@home", "target": str(nested),
                 "filesystem_type": "btrfs", "source": "/dev/sdb1", "super_options": "rw,subvolid=256"},
        }
        metadata = {
            str(self.root): {"uuid": "shared-filesystem-uuid", "subvolume_id": 5},
            str(nested): {"uuid": "shared-filesystem-uuid", "subvolume_id": 256},
        }
        with patch("disk_view.usage._mount_table", return_value=mount_table), patch("disk_view.usage._fd_mount_id", side_effect=[10, 11]):
            result = scan_directory(self.root, mount_points={str(nested)}, mount_metadata=metadata)
        self.assertEqual(result.root.apparent_bytes, 123)
        self.assertEqual(result.skipped_mounts, [])

    def test_partial_inventory_metadata_preserves_mountinfo_subvolume_ids(self):
        nested = self.root / "home"
        nested.mkdir()
        (nested / "profile").write_bytes(b"x" * 123)
        mount_table = {
            10: {"major_minor": "0:42", "root": "/", "target": str(self.root),
                 "filesystem_type": "btrfs", "source": "/dev/sda1",
                 "super_options": "rw,subvolid=5"},
            11: {"major_minor": "0:42", "root": "/@home", "target": str(nested),
                 "filesystem_type": "btrfs", "source": "/dev/sda1",
                 "super_options": "rw,subvolid=256"},
        }
        metadata = {
            str(self.root): {"uuid": "fs-uuid"},
            str(nested): {"uuid": "fs-uuid"},
        }
        with patch("disk_view.usage._mount_table", return_value=mount_table), \
             patch("disk_view.usage._fd_mount_id", side_effect=[10, 11]):
            result = scan_directory(
                self.root, mount_points={str(nested)}, mount_metadata=metadata,
            )
        self.assertEqual(result.root.apparent_bytes, 123)
        self.assertEqual(result.skipped_mounts, [])

    def test_btrfs_inode_numbers_are_scoped_to_subvolume_for_hardlink_deduplication(self):
        nested = self.root / "home"
        nested.mkdir()
        (self.root / "root-file").write_bytes(b"root!")
        (nested / "home-file").write_bytes(b"home!")
        mount_table = {
            10: {"major_minor": "0:42", "root": "/", "target": str(self.root),
                 "filesystem_type": "btrfs", "source": "/dev/sda1",
                 "super_options": "rw,subvolid=5", "filesystem_uuid": "fs-uuid"},
            11: {"major_minor": "0:43", "root": "/@home", "target": str(nested),
                 "filesystem_type": "btrfs", "source": "/dev/sdb1",
                 "super_options": "rw,subvolid=256", "filesystem_uuid": "fs-uuid"},
        }
        original_stat = os.stat
        root_dev = os.stat(self.root).st_dev

        def colliding_stat(path, *args, **kwargs):
            if path in {"root-file", "home-file"}:
                return SimpleNamespace(
                    st_mode=stat.S_IFREG | 0o644, st_dev=root_dev,
                    st_ino=777, st_size=5, st_blocks=1,
                )
            return original_stat(path, *args, **kwargs)

        metadata = {
            str(self.root): {"uuid": "fs-uuid", "subvolume_id": 5},
            str(nested): {"uuid": "fs-uuid", "subvolume_id": 256},
        }
        with patch("disk_view.usage._mount_table", return_value=mount_table), \
             patch("disk_view.usage._fd_mount_id", side_effect=[10, 11]), \
             patch("disk_view.usage.os.stat", side_effect=colliding_stat):
            result = scan_directory(self.root, mount_points={str(nested)}, mount_metadata=metadata)
        self.assertEqual(result.root.file_count, 2)
        self.assertEqual(result.root.apparent_bytes, 10)

    def test_btrfs_mounts_with_only_matching_major_minor_are_not_assumed_same_filesystem(self):
        nested = self.root / "home"
        nested.mkdir()
        (nested / "must-not-count").write_bytes(b"x" * 123)
        mount_table = {
            10: {"major_minor": "0:42", "root": "/", "target": str(self.root),
                 "filesystem_type": "btrfs", "source": "/dev/sda1", "super_options": "rw,subvolid=5"},
            11: {"major_minor": "0:42", "root": "/@home", "target": str(nested),
                 "filesystem_type": "btrfs", "source": "/dev/sdb1", "super_options": "rw,subvolid=256"},
        }
        with patch("disk_view.usage._mount_table", return_value=mount_table), patch("disk_view.usage._fd_mount_id", side_effect=[10, 11]):
            result = scan_directory(self.root, mount_points={str(nested)})
        self.assertEqual(result.root.apparent_bytes, 0)
        self.assertEqual(result.skipped_mounts, [str(nested)])

    def test_stacked_mount_target_is_a_boundary_even_with_distinct_btrfs_candidate(self):
        nested = self.root / "stacked"
        nested.mkdir()
        (nested / "must-not-count").write_bytes(b"x" * 123)
        mount_table = {
            10: {"major_minor": "0:42", "root": "/", "target": str(self.root),
                 "filesystem_type": "btrfs", "source": "/dev/sda1",
                 "super_options": "rw,subvolid=5", "filesystem_uuid": "fs-uuid"},
            11: {"major_minor": "0:42", "root": "/@home", "target": str(nested),
                 "filesystem_type": "btrfs", "source": "/dev/sda1",
                 "super_options": "rw,subvolid=256", "filesystem_uuid": "fs-uuid"},
            12: {"major_minor": "0:42", "root": "/@other", "target": str(nested),
                 "filesystem_type": "btrfs", "source": "/dev/sda1",
                 "super_options": "rw,subvolid=257", "filesystem_uuid": "fs-uuid"},
        }
        with patch("disk_view.usage._mount_table", return_value=mount_table), \
             patch("disk_view.usage._fd_mount_id", side_effect=[10, 11]):
            result = scan_directory(self.root, mount_points={str(nested)})
        self.assertEqual(result.root.apparent_bytes, 0)
        self.assertEqual(result.skipped_mounts, [str(nested)])

    def test_nested_non_btrfs_mount_remains_a_boundary(self):
        nested = self.root / "other-filesystem"
        nested.mkdir()
        (nested / "must-not-count").write_bytes(b"x" * 123)
        mount_table = {
            10: {"major_minor": "0:42", "root": "/", "target": str(self.root),
                 "filesystem_type": "ext4", "source": "/dev/sda1"},
            11: {"major_minor": "0:43", "root": "/", "target": str(nested),
                 "filesystem_type": "ext4", "source": "/dev/sdb1"},
        }
        with patch("disk_view.usage._mount_table", return_value=mount_table), patch("disk_view.usage._fd_mount_id", side_effect=[10, 11]):
            result = scan_directory(self.root, mount_points={str(nested)})
        self.assertEqual(result.root.apparent_bytes, 0)
        self.assertEqual(result.skipped_mounts, [str(nested)])

    def test_hard_links_are_counted_once(self):
        first = self.root / "first"
        second = self.root / "second"
        first.write_bytes(b"x" * 123)
        os.link(first, second)
        result = scan_directory(self.root, mount_points=set())
        self.assertEqual(result.root.apparent_bytes, 123)
        self.assertEqual(result.scanned_files, 1)

    def test_sparse_file_distinguishes_apparent_and_allocated_size(self):
        path = self.root / "sparse"
        with path.open("wb") as stream:
            stream.seek(1024 * 1024)
            stream.write(b"x")
        result = scan_directory(self.root, mount_points=set())
        self.assertEqual(result.root.apparent_bytes, 1024 * 1024 + 1)
        self.assertLessEqual(result.root.allocated_bytes, result.root.apparent_bytes)

    def test_cancellation_is_reported(self):
        event = threading.Event()
        event.set()
        result = scan_directory(self.root, cancel_event=event, mount_points=set())
        self.assertTrue(result.cancelled)

    def test_entry_limit_marks_truncated(self):
        for index in range(5):
            (self.root / str(index)).touch()
        result = scan_directory(self.root, mount_points=set(), max_entries=2)
        self.assertTrue(result.truncated)

    def test_default_scan_has_no_arbitrary_entry_limit(self):
        for index in range(7):
            (self.root / str(index)).touch()
        result = scan_directory(self.root, mount_points=set())
        self.assertFalse(result.truncated)
        self.assertEqual(result.entries_seen, 7)
        self.assertEqual(result.scanned_files, 7)
        self.assertGreaterEqual(result.elapsed_seconds, 0)

    def test_detailed_progress_reports_counts_and_current_directory(self):
        for index in range(260):
            (self.root / str(index)).touch()
        updates = []
        result = scan_directory(
            self.root, mount_points=set(),
            progress_detail_callback=lambda files, dirs, entries, path, apparent, allocated:
                updates.append((files, dirs, entries, path, apparent, allocated)),
        )
        self.assertGreaterEqual(len(updates), 3)
        self.assertTrue(any(update[2] == 128 for update in updates))
        self.assertTrue(any(update[2] == 256 for update in updates))
        self.assertEqual(updates[-1][0], result.scanned_files)
        self.assertEqual(updates[-1][1], result.scanned_directories)
        self.assertEqual(updates[-1][2], result.entries_seen)
        self.assertEqual(updates[-1][3], str(self.root))
        self.assertEqual(updates[-1][4], result.root.apparent_bytes)
        self.assertEqual(updates[-1][5], result.root.allocated_bytes)

    def test_non_positive_explicit_entry_limit_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "max_entries must be positive"):
            scan_directory(self.root, mount_points=set(), max_entries=0)

    def test_worker_uses_the_cancellation_event_captured_for_its_scan(self):
        screen = UsageScreen("/tmp")
        worker_event = threading.Event()
        screen._cancel_event = threading.Event()
        with patch("disk_view.usage_tui.scan_directory") as scanner:
            screen._scan("/tmp", worker_event)
        self.assertIs(scanner.call_args.kwargs["cancel_event"], worker_event)
        self.assertNotIn("max_entries", scanner.call_args.kwargs)
        self.assertIn("progress_detail_callback", scanner.call_args.kwargs)

    def test_stale_worker_progress_is_ignored_after_rescan(self):
        screen = UsageScreen("/tmp")
        screen._cancel_event = threading.Event()
        stale_event = threading.Event()
        with patch.object(screen, "query_one") as query_one:
            screen._set_progress_detail(stale_event, 5, 2, 10, "/stale", 100, 50)
        query_one.assert_not_called()

    def test_missing_root_is_reported(self):
        with self.assertRaises(FileNotFoundError):
            scan_directory(self.root / "missing", mount_points=set())

    def test_permission_denied_directory_is_reported_and_siblings_continue(self):
        blocked = self.root / "blocked"
        blocked.mkdir()
        (self.root / "readable").write_text("visible")
        blocked_inode = blocked.stat().st_ino
        original_scandir = os.scandir

        def guarded_scandir(fd):
            if os.fstat(fd).st_ino == blocked_inode:
                raise PermissionError("permission denied")
            return original_scandir(fd)

        with patch("disk_view.usage.os.scandir", side_effect=guarded_scandir):
            result = scan_directory(self.root, mount_points=set())
        self.assertEqual(result.root.file_count, 1)
        self.assertTrue(any("permission denied" in issue.message for issue in result.issues))

    def test_disappearing_entry_is_reported_without_aborting_siblings(self):
        (self.root / "vanishing").write_text("temporary")
        (self.root / "survivor").write_text("still here")
        original_stat = os.stat

        def disappearing(path, *args, **kwargs):
            if path == "vanishing" and kwargs.get("dir_fd") is not None:
                raise FileNotFoundError("entry disappeared")
            return original_stat(path, *args, **kwargs)

        with patch("disk_view.usage.os.stat", side_effect=disappearing):
            result = scan_directory(self.root, mount_points=set())
        self.assertEqual(result.root.file_count, 1)
        self.assertTrue(any("entry disappeared" in issue.message for issue in result.issues))

    def test_directory_replaced_by_symlink_is_not_followed(self):
        victim = self.root / "victim"
        victim.mkdir()
        outside = self.root.parent / (self.root.name + "-outside-race")
        outside.mkdir()
        try:
            (outside / "secret").write_text("must not be read")
            original_open = os.open
            swapped = {"done": False}

            def swapping_open(path, flags, mode=0o777, *, dir_fd=None):
                if path == "victim" and dir_fd is not None and not swapped["done"]:
                    swapped["done"] = True
                    os.rmdir(victim)
                    os.symlink(outside, victim, target_is_directory=True)
                return original_open(path, flags, mode, dir_fd=dir_fd)

            with patch("disk_view.usage.os.open", side_effect=swapping_open):
                result = scan_directory(self.root, mount_points=set())
            self.assertTrue(swapped["done"])
            self.assertEqual(result.root.file_count, 0)
            self.assertTrue(any("victim" in issue.path for issue in result.issues))
        finally:
            import shutil
            shutil.rmtree(outside)


class UsageScreenLayoutTests(unittest.IsolatedAsyncioTestCase):
    async def test_usage_screen_remains_scrollable_at_narrow_and_wide_sizes(self):
        with tempfile.TemporaryDirectory() as directory:
            for index in range(30):
                (Path(directory) / f"fixture-file-{index}").write_text("usage fixture")
            nested = Path(directory) / "nested"
            nested.mkdir()
            (nested / "large-file").write_bytes(b"x" * 1000)
            for size in ((55, 15), (140, 40)):
                app = DiskTuiApp()
                async with app.run_test(size=size) as pilot:
                    app.push_screen(UsageScreen(directory))
                    await pilot.pause(0.5)
                    screen = app.screen
                    self.assertIsInstance(screen.query_one("#usage-tree", Tree), Tree)
                    self.assertIsNotNone(screen.query_one("#usage-map"))
                    tree = screen.query_one("#usage-tree", Tree)
                    self.assertGreater(tree.size.height, 0)
                    nested_node = next(
                        node for node in tree.root.children
                        if getattr(node.data, "name", None) == "nested"
                    )
                    self.assertEqual(len(nested_node.children), 0)
                    nested_node.expand()
                    await pilot.pause()
                    self.assertEqual(len(nested_node.children), 1)
                    self.assertEqual(app.focused.id, "usage-tree")
                    if size[0] < 60:
                        self.assertGreater(tree.max_scroll_y, 0)
                    await pilot.press("j")
                    await pilot.pause()
                    selected = tree.cursor_node
                    if getattr(selected.data, "is_directory", False) and selected.data.children:
                        was_expanded = selected.is_expanded
                        await pilot.press("enter")
                        await pilot.pause()
                        self.assertNotEqual(selected.is_expanded, was_expanded)
                    self.assertIn(directory, str(screen.query_one("#usage-heading").render()))



if __name__ == "__main__":
    unittest.main()
