"""Responsive smoke tests for the filesystem monitoring screen."""
import tempfile
import threading
import unittest
from unittest.mock import patch

from textual.app import App
from textual.widgets import Static

from disk_view.monitoring_tui import FileMonitorScreen


class MonitoringTestApp(App):
    def __init__(self, root):
        super().__init__()
        self.monitor = FileMonitorScreen(root, interval_seconds=3600, max_files=32)

    def on_mount(self):
        self.push_screen(self.monitor)


def _complete_empty_sample(_root, *, max_files, cancel_event):
    return [], {
        "complete": True,
        "cancelled": False,
        "truncated": False,
        "files_seen": 0,
        "issues": [],
        "excluded_subvolumes": 0,
    }


class MonitoringScreenTests(unittest.IsolatedAsyncioTestCase):
    async def test_screen_composes_and_exits_at_wide_and_narrow_sizes(self):
        for size in ((100, 30), (42, 14)):
            with self.subTest(size=size), tempfile.TemporaryDirectory() as root:
                app = MonitoringTestApp(root)
                with patch(
                    "disk_view.monitoring_tui.sample_filesystem",
                    side_effect=_complete_empty_sample,
                ):
                    async with app.run_test(size=size) as pilot:
                        await pilot.pause(0.1)
                        screen = app.monitor
                        self.assertIs(app.screen, screen)
                        for selector in (
                            "#file-monitor-heading",
                            "#file-monitor-status",
                            "#file-monitor-growth",
                            "#file-monitor-activity",
                            "#file-monitor-controls",
                        ):
                            widget = screen.query_one(selector, Static)
                            self.assertGreater(widget.region.width, 0, selector)
                        await pilot.press("q")
                        await pilot.pause(0.1)
                        self.assertTrue(screen._closed)
                        self.assertEqual(screen._store.growth(root), [])
                        self.assertEqual(screen._known_paths, {})
                        self.assertEqual(screen._activity, {})

    async def test_exit_stops_an_active_vfs_observer(self):
        stopped = threading.Event()

        class EmptyStream:
            def __init__(self):
                self.closed = threading.Event()

            def readline(self):
                self.closed.wait(timeout=5)
                return ""

        class FakeProcess:
            def __init__(self):
                self.stdout = EmptyStream()

            def poll(self):
                return -15 if self.stdout.closed.is_set() else None

        class FakeObserver:
            def __init__(self):
                self.process = None

            def start(self, *, device):
                self.process = FakeProcess()
                return self.process

            def stop(self):
                if self.process is not None:
                    self.process.stdout.closed.set()
                self.process = None
                stopped.set()

        with tempfile.TemporaryDirectory() as root:
            app = MonitoringTestApp(root)
            with patch(
                "disk_view.monitoring_tui.sample_filesystem",
                side_effect=_complete_empty_sample,
            ):
                with patch(
                    "disk_view.monitoring_tui.BpftraceObserver",
                    side_effect=FakeObserver,
                ):
                    async with app.run_test(size=(80, 24)) as pilot:
                        await pilot.pause(0.1)
                        screen = app.monitor
                        screen._monitored_identities.add("1:2")
                        await pilot.press("a")
                        for _ in range(40):
                            if screen._observer is not None:
                                break
                            await pilot.pause(0.025)
                        self.assertIsNotNone(screen._observer)
                        await pilot.press("q")
                        for _ in range(40):
                            if stopped.is_set():
                                break
                            await pilot.pause(0.025)
                        self.assertTrue(stopped.is_set())
                        self.assertTrue(screen._closed)

    async def test_exit_cancels_an_active_filesystem_scan(self):
        started = threading.Event()

        def blocking_sample(_root, *, max_files, cancel_event):
            started.set()
            cancel_event.wait(timeout=5)
            return [], {
                "complete": False,
                "cancelled": cancel_event.is_set(),
                "truncated": False,
                "files_seen": 0,
                "issues": [],
                "excluded_subvolumes": 0,
            }

        with tempfile.TemporaryDirectory() as root:
            app = MonitoringTestApp(root)
            with patch(
                "disk_view.monitoring_tui.sample_filesystem",
                side_effect=blocking_sample,
            ):
                async with app.run_test(size=(80, 24)) as pilot:
                    for _ in range(40):
                        if started.is_set():
                            break
                        await pilot.pause(0.025)
                    self.assertTrue(started.is_set(), "scan worker did not start")
                    screen = app.monitor
                    await pilot.press("q")
                    await pilot.pause(0.15)
                    self.assertTrue(screen._closed)
                    self.assertTrue(screen._sample_cancel.is_set())
                    self.assertTrue(screen._sample_worker.is_finished)
                    self.assertEqual(screen._store.growth(root), [])


if __name__ == "__main__":
    unittest.main()
