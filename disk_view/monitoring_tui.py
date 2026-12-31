"""Filesystem growth and optional VFS activity screen."""
from __future__ import annotations

import os
import threading
import time

from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import Footer, Header, Static

from .file_monitor import BpftraceObserver, InMemoryGrowthStore, sample_filesystem


class FileMonitorScreen(Screen):
    """Session-only, bounded file-growth history with optional bpftrace observation."""

    BINDINGS = [
        Binding("escape", "app.pop_screen", "Back"),
        Binding("q", "app.pop_screen", "Back"),
        Binding("s", "sample_now", "Sample now"),
        Binding("c", "cancel_sample", "Cancel sample"),
        Binding("p", "toggle_sampling", "Pause/resume"),
        Binding("a", "toggle_activity", "Toggle VFS activity"),
        Binding("x", "clear_history", "Clear history"),
        Binding("[", "decrease_interval", "Slower sampling"),
        Binding("]", "increase_interval", "Faster sampling"),
        Binding("n", "decrease_scan_limit", "Lower scan limit"),
        Binding("shift+n", "increase_scan_limit", "Raise scan limit"),
        Binding("-", "decrease_growth_threshold", "Lower growth alert"),
        Binding("=", "increase_growth_threshold", "Raise growth alert"),
        Binding("h", "decrease_activity_threshold", "Lower activity alert"),
        Binding("l", "increase_activity_threshold", "Raise activity alert"),
        Binding("m", "cycle_memory_limit", "Adjust memory ceiling"),
        Binding("y", "acknowledge_alerts", "Acknowledge alerts"),
    ]

    def __init__(self, root: str, *, interval_seconds: int = 300,
                 max_files: int = 100_000, max_samples_per_file: int = 288,
                 max_total_samples: int = 100_000, max_roots: int = 16):
        super().__init__()
        if interval_seconds < 10 or max_files < 1:
            raise ValueError("interval must be >=10 seconds and max_files positive")
        self.root = os.path.abspath(root)
        self.interval_seconds = interval_seconds
        self.max_files = max_files
        self._store = InMemoryGrowthStore(
            max_samples_per_file=max_samples_per_file,
            max_total_samples=max_total_samples, max_roots=max_roots,
        )
        self._lifecycle_lock = threading.Lock()
        self._closed = False
        self._known_paths = {}
        self._timer = None
        self._activity_timer = None
        self._sampling = True
        self._sample_worker = None
        self._sample_cancel = threading.Event()
        self._observer = None
        self._observer_worker = None
        self._observer_starting = False
        self._observer_start_cancelled = False
        self._activity_lock = threading.Lock()
        self._activity = {}
        self._monitored_identities = set()
        self._activity_dropped = 0
        self._observer_lost_events = 0
        self._observer_diagnostics = []
        self._growth_alert_bytes_per_second = 100 * 1024 * 1024 / 3600
        self._activity_alert_bytes_per_second = 50 * 1024 * 1024
        self._memory_limits = tuple(sorted({25_000, 50_000, 100_000, 200_000, self._store.max_total_samples}))
        self._memory_limit_index = self._memory_limits.index(self._store.max_total_samples)
        self._growth_alert_acknowledged = False
        self._activity_alert_acknowledged = False

    def compose(self):
        yield Header()
        yield Static(f"FILESYSTEM INTELLIGENCE  ·  {self.root}", id="file-monitor-heading")
        yield Static("Initialising volatile, session-only monitoring…", id="file-monitor-status")
        yield Static("No samples yet.", id="file-monitor-growth")
        yield Static("VFS activity observer is off.", id="file-monitor-activity")
        yield Static(
            "s sample  ·  c cancel  ·  p pause  ·  a VFS  ·  x clear history  ·  [ ] interval  ·  n/N scan limit  ·  - = growth alert  ·  h/l activity alert  ·  m memory ceiling  ·  y acknowledge alerts  ·  q back",
            id="file-monitor-controls",
        )
        yield Footer()

    def on_mount(self):
        self._timer = self.set_interval(self.interval_seconds, self.action_sample_now)
        self._activity_timer = self.set_interval(1.0, self._refresh_activity)
        self.action_sample_now()

    def on_unmount(self):
        self._sample_cancel.set()
        with self._lifecycle_lock:
            self._closed = True
            self._store.clear()
        with self._activity_lock:
            self._activity.clear()
            self._monitored_identities.clear()
            self._activity_dropped = 0
        self._known_paths.clear()
        if self._timer:
            self._timer.stop()
        if self._activity_timer:
            self._activity_timer.stop()
        self._stop_observer()

    def action_sample_now(self):
        if not self._sampling or (
            self._sample_worker is not None and not self._sample_worker.is_finished
        ):
            return
        self._sample_cancel = threading.Event()
        self.query_one("#file-monitor-status", Static).update("Sampling file metadata…")
        self._sample_worker = self.run_worker(
            self._sample_and_record, thread=True, exclusive=False
        )

    def _sample_and_record(self):
        try:
            samples, status = sample_filesystem(
                self.root, max_files=self.max_files, cancel_event=self._sample_cancel
            )
            forecast = {"available": False, "reason": "inventory is incomplete"}
            with self._lifecycle_lock:
                if self._closed:
                    return
                if status["complete"] and not status["truncated"] and not status["issues"]:
                    capacity = os.statvfs(self.root)
                    block_size = capacity.f_frsize
                    total_bytes = capacity.f_blocks * block_size
                    used_bytes = (capacity.f_blocks - capacity.f_bfree) * block_size
                    available_bytes = capacity.f_bavail * block_size
                    sampled_at = samples[0].sampled_at if samples else time.time()
                    self._store.record(
                        self.root, samples,
                        capacity=(total_bytes, used_bytes, available_bytes),
                        sampled_at=sampled_at,
                    )
                    forecast = self._store.capacity_forecast(self.root)
                growth = self._store.growth(self.root, window_seconds=7 * 86400, limit=20)
            paths = {item.identity.key: item.path for item in samples}
            self.app.call_from_thread(
                self._show_sample, status, len(samples), growth, paths, forecast
            )
        except (OSError, ValueError, RuntimeError) as exc:
            try:
                self.app.call_from_thread(
                    self._set_monitor_error, f"Monitoring failed: {exc}"
                )
            except RuntimeError:
                pass

    def _show_sample(self, status, count, growth, paths, forecast):
        self._known_paths.update(paths)
        if status["complete"] and not status["truncated"] and not status["issues"]:
            with self._activity_lock:
                self._monitored_identities = set(paths)
                self._activity = {
                    key: value for key, value in self._activity.items()
                    if f"{key[0]}:{key[1]}" in self._monitored_identities
                }
        while len(self._known_paths) > 100_000:
            self._known_paths.pop(next(iter(self._known_paths)))
        state = "COMPLETE" if status["complete"] and not status["truncated"] else "PARTIAL"
        self.query_one("#file-monitor-status", Static).update(
            f"{state}  ·  {count:,} files sampled  ·  {len(status['issues']):,} issues  ·  "
            f"{status.get('excluded_subvolumes', 0):,} nested Btrfs subvolumes excluded  ·  "
            f"volatile session history  ·  interval: {self.interval_seconds}s  ·  "
            f"growth alert: {_format_bytes(round(self._growth_alert_bytes_per_second * 3600))}/h"
        )
        lines = ["FASTEST GROWING FILES  ·  apparent and allocated size"]
        positive = [item for item in growth if item.delta_bytes > 0]
        if not positive:
            lines.append("No positive growth measured yet. A second complete sample is required.")
        for item in positive:
            rate = _format_bytes(round(item.bytes_per_second))
            percentage = f"  {item.percentage:+.1f}%" if item.percentage is not None else ""
            allocated = f"  allocated {_format_bytes(item.allocated_delta_bytes)}"
            acceleration = (
                f"  accel={item.acceleration_bytes_per_second2:+.2f} B/s²"
                if item.acceleration_bytes_per_second2 is not None else ""
            )
            lines.append(
                f"+{_format_bytes(item.delta_bytes):>10}  {rate:>10}/s"
                f"{percentage}{allocated}{acceleration}  {item.path}"
            )
        alerts = [item for item in positive
                  if item.bytes_per_second >= self._growth_alert_bytes_per_second]
        if alerts and not self._growth_alert_acknowledged:
            lines.extend(["", "GROWTH ALERTS — threshold exceeded:"])
            lines.extend(f"  {_format_bytes(round(item.bytes_per_second * 3600))}/h  {item.path}"
                         for item in alerts)
        if not alerts:
            self._growth_alert_acknowledged = False
        if forecast["available"]:
            lines.extend([
                "",
                f"CAPACITY FORECAST  ·  {_format_duration(forecast['time_to_full_seconds'])} to full",
                f"Observed free-space decline: "
                f"{_format_bytes(round(forecast['consumption_bytes_per_second']))}/s",
                f"Confidence: {forecast['quality']}  ·  {forecast['sample_count']} samples",
            ])
        else:
            lines.extend(["", f"CAPACITY FORECAST  ·  unavailable: {forecast['reason']}"])
        if status["issues"]:
            lines.extend(["", "Sampling issues (first five):"])
            lines.extend(f"  {item['path']}: {item['error']}" for item in status["issues"][:5])
        if status["truncated"]:
            lines.append("FILE LIMIT REACHED — rankings represent a partial inventory.")
        if status["cancelled"]:
            lines.append("Sampling cancelled — inventory is incomplete.")
        self.query_one("#file-monitor-growth", Static).update("\n".join(lines))

    def _set_monitor_error(self, message):
        self.query_one("#file-monitor-status", Static).update(message)

    def _set_activity_error(self, message):
        self.query_one("#file-monitor-activity", Static).update(message)

    def action_acknowledge_alerts(self):
        self._growth_alert_acknowledged = True
        self._activity_alert_acknowledged = True
        self.query_one("#file-monitor-status", Static).update(
            "Current growth and activity alerts acknowledged; new threshold crossings will be shown."
        )

    def action_cycle_memory_limit(self):
        self._memory_limit_index = (self._memory_limit_index + 1) % len(self._memory_limits)
        limit = self._memory_limits[self._memory_limit_index]
        self._store.set_max_total_samples(limit)
        self.query_one("#file-monitor-status", Static).update(
            f"Volatile file-history ceiling: {limit:,} samples; oldest samples evicted as needed."
        )

    def action_decrease_growth_threshold(self):
        self._growth_alert_bytes_per_second = max(
            1024, self._growth_alert_bytes_per_second - 10 * 1024 * 1024 / 3600
        )
        self.query_one("#file-monitor-status", Static).update(
            f"Growth alert threshold: "
            f"{_format_bytes(round(self._growth_alert_bytes_per_second * 3600))}/hour"
        )

    def action_increase_growth_threshold(self):
        self._growth_alert_bytes_per_second = min(
            10 * 1024**4, self._growth_alert_bytes_per_second + 10 * 1024 * 1024 / 3600
        )
        self.query_one("#file-monitor-status", Static).update(
            f"Growth alert threshold: "
            f"{_format_bytes(round(self._growth_alert_bytes_per_second * 3600))}/hour"
        )

    def action_decrease_activity_threshold(self):
        self._activity_alert_bytes_per_second = max(
            1024, self._activity_alert_bytes_per_second - 5 * 1024 * 1024
        )
        self.query_one("#file-monitor-activity", Static).update(
            f"Activity alert threshold: "
            f"{_format_bytes(round(self._activity_alert_bytes_per_second))}/s"
        )

    def action_increase_activity_threshold(self):
        self._activity_alert_bytes_per_second = min(
            10 * 1024**4, self._activity_alert_bytes_per_second + 5 * 1024 * 1024
        )
        self.query_one("#file-monitor-activity", Static).update(
            f"Activity alert threshold: "
            f"{_format_bytes(round(self._activity_alert_bytes_per_second))}/s"
        )

    def action_clear_history(self):
        self._sample_cancel.set()
        with self._lifecycle_lock:
            self._store.clear()
        with self._activity_lock:
            self._activity.clear()
            self._monitored_identities.clear()
            self._activity_dropped = 0
        self._known_paths.clear()
        self.query_one("#file-monitor-growth", Static).update(
            "Session history cleared. A new complete sample is required."
        )
        self.query_one("#file-monitor-activity", Static).update(
            "VFS activity history cleared."
        )
        self.query_one("#file-monitor-status", Static).update(
            "Volatile monitoring history cleared; sampling remains " +
            ("enabled." if self._sampling else "paused.")
        )

    def action_decrease_interval(self):
        self.interval_seconds = min(3600, self.interval_seconds * 2)
        if self._timer:
            self._timer.stop()
            self._timer = self.set_interval(self.interval_seconds, self.action_sample_now)
        self.query_one("#file-monitor-status", Static).update(
            f"Sampling interval: {self.interval_seconds}s"
        )

    def action_increase_interval(self):
        self.interval_seconds = max(10, self.interval_seconds // 2)
        if self._timer:
            self._timer.stop()
            self._timer = self.set_interval(self.interval_seconds, self.action_sample_now)
        self.query_one("#file-monitor-status", Static).update(
            f"Sampling interval: {self.interval_seconds}s"
        )

    def action_decrease_scan_limit(self):
        self.max_files = max(1_000, self.max_files - 10_000)
        self.query_one("#file-monitor-status", Static).update(
            f"Maximum scanned files: {self.max_files:,}; applies to the next sample."
        )

    def action_increase_scan_limit(self):
        self.max_files = min(1_000_000, self.max_files + 10_000)
        self.query_one("#file-monitor-status", Static).update(
            f"Maximum scanned files: {self.max_files:,}; applies to the next sample."
        )

    def action_cancel_sample(self):
        self._sample_cancel.set()
        self.query_one("#file-monitor-status", Static).update("Cancellation requested…")

    def action_toggle_sampling(self):
        self._sampling = not self._sampling
        if self._sampling:
            self.action_sample_now()
            state = "Sampling resumed."
        else:
            state = "Sampling paused; in-memory session history retained."
        self.query_one("#file-monitor-status", Static).update(state)

    def action_toggle_activity(self):
        if self._observer_starting:
            self._observer_start_cancelled = True
            self.query_one("#file-monitor-activity", Static).update(
                "Observer startup cancellation requested…"
            )
            return
        if self._observer is not None:
            observer, self._observer = self._observer, None
            self.query_one("#file-monitor-activity", Static).update(
                "VFS activity observer stopping…"
            )
            self.run_worker(lambda: self._stop_observer_worker(observer),
                            thread=True, exclusive=False)
            return
        if not self._monitored_identities:
            self.query_one("#file-monitor-activity", Static).update(
                "Take a complete sample before starting VFS activity observation."
            )
            return
        self._observer_starting = True
        self._observer_start_cancelled = False
        self.query_one("#file-monitor-activity", Static).update(
            "Checking bpftrace support and attaching filesystem-filtered probes…"
        )
        self.run_worker(self._start_observer, thread=True, exclusive=False)

    def _stop_observer_worker(self, observer):
        observer.stop()
        try:
            self.app.call_from_thread(self._show_observer_stopped)
        except RuntimeError:
            pass

    def _show_observer_stopped(self):
        if not self._closed:
            self.query_one("#file-monitor-activity", Static).update(
                "VFS activity observer stopped."
            )

    def _start_observer(self):
        observer = None
        try:
            observer = BpftraceObserver()
            process = observer.start(device=os.stat(self.root).st_dev)
            self.app.call_from_thread(self._observer_started, observer, process)
        except (RuntimeError, OSError) as exc:
            if observer is not None:
                observer.stop()
            try:
                self.app.call_from_thread(self._observer_start_failed, str(exc))
            except RuntimeError:
                pass

    def _observer_started(self, observer, process):
        if self._closed or self._observer_start_cancelled:
            self._observer_starting = False
            threading.Thread(target=observer.stop, daemon=True).start()
            if not self._closed:
                self.query_one("#file-monitor-activity", Static).update(
                    "VFS observer startup cancelled."
                )
            return
        self._observer_starting = False
        self._observer = observer
        self.query_one("#file-monitor-activity", Static).update(
            "VFS observer active: requested VFS bytes for files in the selected root, by process. "
            "New files appear after a complete sample; not physical I/O."
        )
        self._observer_worker = self.run_worker(
            lambda: self._read_activity(process, observer), thread=True, exclusive=False
        )

    def _observer_start_failed(self, message):
        self._observer_starting = False
        if self._closed:
            return
        self.query_one("#file-monitor-activity", Static).update(
            f"VFS activity unavailable: {message}. Growth monitoring remains available."
        )

    def _read_activity(self, process, observer):
        for line in iter(process.stdout.readline, ""):
            event = BpftraceObserver.parse_line(line)
            if event is None:
                diagnostic = BpftraceObserver.parse_diagnostic_line(line)
                if diagnostic is not None:
                    with self._activity_lock:
                        self._observer_lost_events += diagnostic["lost_events"]
                        if diagnostic["message"] not in self._observer_diagnostics:
                            self._observer_diagnostics.append(diagnostic["message"])
                            self._observer_diagnostics = self._observer_diagnostics[-5:]
                continue
            key = (event.device, event.inode, event.operation, event.pid, event.comm)
            with self._activity_lock:
                if f"{event.device}:{event.inode}" not in self._monitored_identities:
                    continue
                if key not in self._activity and len(self._activity) >= 2048:
                    self._activity_dropped += 1
                    continue
                values = self._activity.setdefault(
                    key, [0, 0, event.pid, event.comm, event.timestamp, event.timestamp, 0, time.monotonic(), 0]
                )
                values[0] += event.requested_bytes
                values[1] += 1
                values[2:6] = [event.pid, event.comm, values[4], event.timestamp]
                values[6] += event.requested_bytes
                values[8] += 1
        try:
            self.app.call_from_thread(
                self._observer_exited, observer, process.poll()
            )
        except RuntimeError:
            pass

    def _observer_exited(self, observer, returncode):
        if self._observer is not observer or self._closed:
            return
        self._observer = None
        self.query_one("#file-monitor-activity", Static).update(
            f"VFS observer exited (status {returncode}); growth monitoring remains available."
        )

    def _refresh_activity(self):
        now = time.monotonic()
        with self._activity_lock:
            all_activity = []
            for (dev, ino, op, pid, comm), value in self._activity.items():
                elapsed = max(0.001, now - value[7])
                rate = _bytes_per_second(value[6], elapsed)
                operations_rate = _bytes_per_second(value[8], elapsed)
                value[6] = 0
                value[7] = now
                value[8] = 0
                all_activity.append(
                    (dev, ino, op, value[0], value[1], pid, comm, rate, operations_rate)
                )
            dropped = self._activity_dropped
            lost_events = self._observer_lost_events
            diagnostics = list(self._observer_diagnostics)
        snapshot = []
        for operation in ("read", "write"):
            snapshot.extend(sorted(
                (item for item in all_activity if item[2] == operation),
                key=lambda item: item[7], reverse=True,
            )[:6])
        if snapshot or self._observer is not None or dropped or lost_events or diagnostics:
            self._show_activity(snapshot, dropped, lost_events, diagnostics)

    def _show_activity(self, snapshot, dropped, lost_events=0, diagnostics=None):
        lines = ["LIVE VFS ACTIVITY  ·  requested VFS bytes, not physical device traffic"]
        if not snapshot:
            lines.append("Waiting for file operations…")
        if dropped:
            lines.append(f"Aggregation key cap reached; {dropped:,} events not retained.")
        if lost_events:
            lines.append(f"Kernel/bpftrace reported {lost_events:,} lost events; rates are incomplete.")
        for diagnostic in (diagnostics or [])[-3:]:
            lines.append(f"Observer diagnostic: {diagnostic}")
        alerts = [item for item in snapshot if item[7] >= self._activity_alert_bytes_per_second]
        if alerts and not self._activity_alert_acknowledged:
            lines.append("ACTIVITY ALERTS — rate threshold exceeded:")
            lines.extend(f"  {item[2]} {_format_bytes(round(item[7]))}/s  dev={item[0]} inode={item[1]}"
                         for item in alerts)
        if not alerts:
            self._activity_alert_acknowledged = False
        for operation in ("read", "write"):
            lines.append(f"TOP {operation.upper()} FILES")
            selected = [item for item in snapshot if item[2] == operation]
            if not selected:
                lines.append("  No activity observed.")
            for device, inode, _, byte_count, count, pid, comm, rate, operations_rate in selected:
                path = self._known_paths.get(
                    f"{device}:{inode}", f"dev={device} inode={inode}"
                )
                lines.append(
                    f"  {_format_bytes(round(rate))}/s  {operations_rate:.1f} ops/s  "
                    f"{_format_bytes(byte_count):>10} total  {count:,} events  "
                    f"pid={pid} {comm}  {path}"
                )
        self.query_one("#file-monitor-activity", Static).update("\n".join(lines))

    def _stop_observer(self):
        observer, self._observer = self._observer, None
        if observer is not None:
            threading.Thread(target=observer.stop, daemon=True).start()


def _bytes_per_second(byte_count: int, elapsed_seconds: float) -> float:
    """Return a non-negative-window byte rate, avoiding division by zero."""
    if elapsed_seconds <= 0:
        return 0.0
    return byte_count / elapsed_seconds


def _format_bytes(value: int) -> str:
    amount = float(value)
    sign = "-" if amount < 0 else ""
    amount = abs(amount)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if amount < 1024 or unit == "TiB":
            return f"{sign}{amount:.1f} {unit}"
        amount /= 1024
    return f"{sign}{amount:.1f} TiB"


def _format_duration(seconds: float) -> str:
    seconds = max(0, int(seconds))
    days, remainder = divmod(seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes = remainder // 60
    if days:
        return f"{days}d {hours}h"
    if hours:
        return f"{hours}h {minutes}m"
    return f"{minutes}m"
