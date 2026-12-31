"""Filesystem growth and optional VFS activity screen."""
from __future__ import annotations

import os
from pathlib import Path
import threading

from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import Footer, Header, Static

from .file_monitor import BpftraceObserver, GrowthStore, sample_filesystem


class FileMonitorScreen(Screen):
    """Opt-in, bounded file-growth history with optional bpftrace observation."""

    BINDINGS = [
        Binding("escape", "app.pop_screen", "Back"),
        Binding("q", "app.pop_screen", "Back"),
        Binding("s", "sample_now", "Sample now"),
        Binding("p", "toggle_sampling", "Pause/resume"),
        Binding("a", "toggle_activity", "Toggle VFS activity"),
    ]

    def __init__(self, root: str, *, interval_seconds: int = 300,
                 max_files: int = 100_000):
        super().__init__()
        self.root = os.path.abspath(root)
        self.interval_seconds = interval_seconds
        self.max_files = max_files
        self._store = None
        self._timer = None
        self._sampling = True
        self._sample_worker = None
        self._observer = None
        self._observer_worker = None
        self._activity_lock = threading.Lock()
        self._activity: dict[tuple[int, int, str], list[int]] = {}

    def compose(self):
        yield Header()
        yield Static(f"FILESYSTEM INTELLIGENCE  ·  {self.root}", id="file-monitor-heading")
        yield Static("Initialising opt-in growth history…", id="file-monitor-status")
        yield Static("No samples yet.", id="file-monitor-growth")
        yield Static("VFS activity observer is off.", id="file-monitor-activity")
        yield Static(
            "s sample now  ·  p pause/resume  ·  a start/stop VFS observation  ·  q back",
            id="file-monitor-controls",
        )
        yield Footer()

    def on_mount(self):
        state_dir = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state"))
        store_path = state_dir / "disk_view" / "file-growth.sqlite3"
        self._store = GrowthStore(store_path)
        self._timer = self.set_interval(self.interval_seconds, self.action_sample_now)
        self.action_sample_now()

    def on_unmount(self):
        if self._timer:
            self._timer.stop()
        self._stop_observer()
        if self._store:
            self._store.close()
            self._store = None

    def action_sample_now(self):
        if not self._sampling or self._sample_worker and not self._sample_worker.is_finished:
            return
        self.query_one("#file-monitor-status", Static).update("Sampling file metadata…")
        self._sample_worker = self.run_worker(self._sample_and_record, thread=True, exclusive=False)

    def _sample_and_record(self):
        samples, status = sample_filesystem(self.root, max_files=self.max_files)
        store = GrowthStore(self._store_path)
        try:
            if status["complete"] and not status["truncated"]:
                store.record(self.root, samples)
            growth = store.growth(self.root, window_seconds=7 * 86400, limit=20)
        finally:
            store.close()
        paths = {item.identity.key: item.path for item in samples}
        self.app.call_from_thread(self._show_sample, status, len(samples), growth, paths)

    def _show_sample(self, status, count, growth):
        state = "COMPLETE" if status["complete"] and not status["truncated"] else "PARTIAL"
        self.query_one("#file-monitor-status", Static).update(
            f"{state}  ·  {count:,} files sampled  ·  {len(status['issues']):,} issues  ·  "
            f"history: {self._store.path}  ·  interval: {self.interval_seconds}s"
        )
        lines = ["FASTEST GROWING FILES  ·  apparent-size delta over up to 7 days"]
        if not growth:
            lines.append("No comparable historical samples yet. Growth rates appear after the next sample.")
        for item in growth:
            sign = "+" if item.delta_bytes >= 0 else ""
            rate = _format_rate(item.bytes_per_second)
            lines.append(
                f"{sign}{_format_bytes(item.delta_bytes):>10}  {rate:>12}/s  "
                f"{item.path}"
            )
        if status["issues"]:
            lines.append("")
            lines.append("Sampling issues (first five):")
            lines.extend(f"  {item['path']}: {item['error']}" for item in status["issues"][:5])
        if status["truncated"]:
            lines.append("FILE LIMIT REACHED — rankings represent a partial inventory.")
        if status["cancelled"]:
            lines.append("Sampling cancelled — inventory is incomplete.")
        self.query_one("#file-monitor-growth", Static).update("\n".join(lines))

    def action_toggle_sampling(self):
        self._sampling = not self._sampling
        if self._sampling:
            self.action_sample_now()
            state = "Sampling resumed."
        else:
            state = "Sampling paused; existing history retained."
        self.query_one("#file-monitor-status", Static).update(state)

    def action_toggle_activity(self):
        if self._observer is not None:
            self._stop_observer()
            self.query_one("#file-monitor-activity", Static).update("VFS activity observer stopped.")
            return
        try:
            self._observer = BpftraceObserver()
            process = self._observer.start()
        except (RuntimeError, OSError) as exc:
            self._observer = None
            self.query_one("#file-monitor-activity", Static).update(
                f"VFS activity unavailable: {exc}. Growth monitoring remains available."
            )
            return
        self.query_one("#file-monitor-activity", Static).update(
            "VFS observer active: requested VFS read/write bytes by device+inode and process. "
            "Not physical I/O; attribution may be incomplete."
        )
        self._observer_worker = self.run_worker(
            lambda: self._read_activity(process), thread=True, exclusive=False
        )

    def _read_activity(self, process):
        for line in iter(process.stdout.readline, ""):
            event = BpftraceObserver.parse_line(line)
            if event is None:
                continue
            key = (event.device, event.inode, event.operation)
            with self._activity_lock:
                values = self._activity.setdefault(key, [0, 0])
                values[0] += event.requested_bytes
                values[1] += 1
                snapshot = sorted(
                    ((dev, ino, op, value[0], value[1])
                     for (dev, ino, op), value in self._activity.items()),
                    key=lambda item: item[3], reverse=True,
                )[:12]
            try:
                self.app.call_from_thread(self._show_activity, snapshot)
            except RuntimeError:
                return
        error = process.stderr.read().strip() if process.stderr else ""
        if error:
            try:
                self.app.call_from_thread(
                    self.query_one("#file-monitor-activity", Static).update,
                    f"VFS observer stopped: {error}"
                )
            except RuntimeError:
                pass

    def _show_activity(self, snapshot):
        lines = ["LIVE VFS ACTIVITY  ·  requested bytes (not physical device traffic)"]
        if not snapshot:
            lines.append("Waiting for file operations…")
        for device, inode, operation, byte_count, count in snapshot:
            lines.append(
                f"{operation.upper():5}  dev={device:<12} inode={inode:<12} "
                f"{_format_bytes(byte_count):>10}  {count:,} events"
            )
        self.query_one("#file-monitor-activity", Static).update("\n".join(lines))

    def _stop_observer(self):
        observer, self._observer = self._observer, None
        if observer is not None:
            observer.stop()


def _format_bytes(value: int) -> str:
    amount = float(value)
    sign = "-" if amount < 0 else ""
    amount = abs(amount)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if amount < 1024 or unit == "TiB":
            return f"{sign}{amount:.1f} {unit}"
        amount /= 1024
    return f"{sign}{amount:.1f} TiB"


def _format_rate(value: float) -> str:
    return _format_bytes(round(value))
