"""Volatile per-file growth history and optional Linux VFS activity observation.

Growth sampling is read-only and does not require elevated privileges beyond
ordinary traversal permissions. Activity observation is optional and uses
bpftrace VFS probes when available; its byte counters represent requested VFS
operation sizes, not physical media traffic or guaranteed completed bytes.
"""
from __future__ import annotations

from dataclasses import dataclass
import os
import re
from pathlib import Path
import shutil
from statistics import median
import subprocess
import threading
import time
from typing import Iterable


@dataclass(frozen=True)
class FileIdentity:
    device: int
    inode: int

    @property
    def key(self) -> str:
        return f"{self.device}:{self.inode}"


@dataclass(frozen=True)
class FileSample:
    identity: FileIdentity
    path: str
    sampled_at: float
    apparent_bytes: int
    allocated_bytes: int
    mtime_ns: int


@dataclass(frozen=True)
class GrowthRecord:
    identity: str
    path: str
    first_size: int
    latest_size: int
    delta_bytes: int
    bytes_per_second: float
    percentage: float | None
    acceleration_bytes_per_second2: float | None
    elapsed_seconds: float
    allocated_delta_bytes: int = 0
    allocated_bytes_per_second: float = 0.0


@dataclass(frozen=True)
class ActivityRecord:
    timestamp: float
    operation: str
    device: int
    inode: int
    pid: int
    comm: str
    requested_bytes: int


def sample_filesystem(root: str | os.PathLike, *, max_files: int = 250_000,
                      cancel_event: threading.Event | None = None) -> tuple[list[FileSample], dict]:
    """Take a bounded, no-follow inventory of regular files below root."""
    if isinstance(max_files, bool) or max_files < 1:
        raise ValueError("max_files must be a positive integer")
    cancel_event = cancel_event or threading.Event()
    root_path = Path(os.path.abspath(os.fspath(root)))
    root_stat = os.lstat(root_path)
    import stat
    if stat.S_ISLNK(root_stat.st_mode):
        raise ValueError("Monitoring a symlink target is not supported")
    root_is_file = stat.S_ISREG(root_stat.st_mode)
    if not root_is_file and not stat.S_ISDIR(root_stat.st_mode):
        raise ValueError("Monitoring root must be a regular file or directory")
    root_dev = root_stat.st_dev
    nested_mountpoints = _nested_mountpoints(root_path)
    root_filesystem_type = _filesystem_type_for_path(root_path)
    excluded_subvolumes = 0
    samples: list[FileSample] = []
    sample_time = time.time()
    seen_identities: set[str] = set()
    issues: list[dict[str, str]] = []
    seen = 0
    if root_is_file:
        identity = FileIdentity(root_stat.st_dev, root_stat.st_ino)
        samples.append(FileSample(identity, str(root_path), sample_time,
            root_stat.st_size, root_stat.st_blocks * 512, root_stat.st_mtime_ns))
        seen = 1
    for current, dirs, files in (() if root_is_file else os.walk(
        root_path, topdown=True, followlinks=False,
        onerror=lambda exc: issues.append({
            "path": exc.filename or str(root_path), "error": str(exc)
        }),
    )):
        if cancel_event.is_set():
            break
        kept_dirs = []
        for name in dirs:
            path = os.path.join(current, name)
            try:
                info = os.lstat(path)
                if os.path.islink(path):
                    continue
                # Check Btrfs identity before device and generic mount pruning:
                # subvolume-local inode 256 is the boundary even if the kernel
                # reports a distinct device identity for the mounted root.
                if root_filesystem_type == "btrfs" and info.st_ino == 256:
                    excluded_subvolumes += 1
                    continue
                if info.st_dev != root_dev:
                    continue
                if path in nested_mountpoints or os.path.ismount(path):
                    continue
                kept_dirs.append(name)
            except OSError as exc:
                issues.append({"path": path, "error": str(exc)})
        dirs[:] = kept_dirs
        for name in files:
            if cancel_event.is_set():
                break
            path = os.path.join(current, name)
            try:
                info = os.lstat(path)
            except OSError as exc:
                issues.append({"path": path, "error": str(exc)})
                continue
            if not stat.S_ISREG(info.st_mode):
                continue
            if info.st_dev != root_dev or path in nested_mountpoints:
                continue
            seen += 1
            if seen > max_files:
                return samples, {"complete": False, "cancelled": False,
                                 "truncated": True, "files_seen": seen,
                                 "issues": issues, "excluded_subvolumes": excluded_subvolumes}
            identity = FileIdentity(info.st_dev, info.st_ino)
            if identity.key in seen_identities:
                continue
            seen_identities.add(identity.key)
            samples.append(FileSample(identity, path, sample_time,
                info.st_size, info.st_blocks * 512, info.st_mtime_ns))
    return samples, {
        "complete": not cancel_event.is_set() and not issues, "cancelled": cancel_event.is_set(),
        "truncated": False, "files_seen": seen, "issues": issues,
        "excluded_subvolumes": excluded_subvolumes,
    }


class InMemoryGrowthStore:
    """Bounded, process-local monitoring history. Never reads or writes storage."""

    def __init__(self, *, max_samples_per_file: int = 288,
                 max_total_samples: int = 100_000, max_roots: int = 16):
        if isinstance(max_samples_per_file, bool) or max_samples_per_file < 2:
            raise ValueError("max_samples_per_file must be at least 2")
        if isinstance(max_total_samples, bool) or max_total_samples < 2:
            raise ValueError("max_total_samples must be at least 2")
        if isinstance(max_roots, bool) or max_roots < 1:
            raise ValueError("max_roots must be positive")
        self.max_samples_per_file = int(max_samples_per_file)
        self.max_total_samples = int(max_total_samples)
        self.max_roots = int(max_roots)
        self._lock = threading.RLock()
        self._files: dict[str, dict[str, list[FileSample]]] = {}
        self._capacity: dict[str, list[tuple[float, int, int, int]]] = {}

    def record(self, root: str, samples: Iterable[FileSample], *,
               capacity: tuple[int, int, int] | None = None,
               sampled_at: float | None = None):
        now = time.time() if sampled_at is None else sampled_at
        with self._lock:
            if root not in self._files and len(self._files) >= self.max_roots:
                oldest = min(
                    self._files,
                    key=lambda key: max(
                        (point.sampled_at for values in self._files[key].values()
                         for point in values), default=0.0
                    ),
                )
                del self._files[oldest]
                self._capacity.pop(oldest, None)
            root_files = self._files.setdefault(root, {})
            for item in samples:
                history = root_files.setdefault(item.identity.key, [])
                history.append(item)
                if len(history) > self.max_samples_per_file:
                    del history[:-self.max_samples_per_file]
            if capacity is not None:
                total, used, available = capacity
                history = self._capacity.setdefault(root, [])
                history.append((now, total, used, available))
                if len(history) > 288:
                    del history[:-288]
            self._enforce_global_limit()

    def _enforce_global_limit(self):
        total = sum(len(history) for files in self._files.values()
                    for history in files.values())
        while total > self.max_total_samples:
            oldest_root = oldest_identity = None
            oldest_time = float("inf")
            for root, files in self._files.items():
                for identity, history in files.items():
                    if history and history[0].sampled_at < oldest_time:
                        oldest_root, oldest_identity = root, identity
                        oldest_time = history[0].sampled_at
            if oldest_root is None:
                break
            history = self._files[oldest_root][oldest_identity]
            history.pop(0)
            total -= 1
            if not history:
                del self._files[oldest_root][oldest_identity]

    def growth(self, root: str, *, window_seconds: float = 3600,
               limit: int = 50) -> list[GrowthRecord]:
        if window_seconds <= 0 or limit < 1:
            raise ValueError("window_seconds and limit must be positive")
        with self._lock:
            grouped = {identity: list(points)
                       for identity, points in self._files.get(root, {}).items()}
        output = []
        for identity, points in grouped.items():
            points.sort(key=lambda item: item.sampled_at)
            latest = points[-1]
            eligible = [p for p in points
                        if latest.sampled_at - p.sampled_at <= window_seconds]
            if len(eligible) < 2:
                continue
            first = eligible[0]
            elapsed = latest.sampled_at - first.sampled_at
            if elapsed <= 0:
                continue
            delta = latest.apparent_bytes - first.apparent_bytes
            allocated_delta = latest.allocated_bytes - first.allocated_bytes
            rate = delta / elapsed
            allocated_rate = allocated_delta / elapsed
            percentage = (delta * 100 / first.apparent_bytes
                          if first.apparent_bytes > 0 else None)
            acceleration = None
            if len(eligible) >= 3:
                midpoint = len(eligible) // 2
                first_point, middle_point, last_point = (
                    eligible[0], eligible[midpoint], eligible[-1]
                )
                first_rate = (
                    (middle_point.apparent_bytes - first_point.apparent_bytes) /
                    (middle_point.sampled_at - first_point.sampled_at)
                    if middle_point.sampled_at > first_point.sampled_at else None
                )
                second_rate = (
                    (last_point.apparent_bytes - middle_point.apparent_bytes) /
                    (last_point.sampled_at - middle_point.sampled_at)
                    if last_point.sampled_at > middle_point.sampled_at else None
                )
                if first_rate is not None and second_rate is not None:
                    acceleration = (second_rate - first_rate) / max(
                        1.0, (last_point.sampled_at - first_point.sampled_at) / 2
                    )
            output.append(GrowthRecord(
                identity, latest.path, first.apparent_bytes, latest.apparent_bytes,
                delta, rate, percentage, acceleration, elapsed,
                allocated_delta, allocated_rate,
            ))
        return sorted(output, key=lambda item: item.bytes_per_second,
                      reverse=True)[:limit]

    def history(self, root: str, identity: str) -> list[dict]:
        with self._lock:
            points = list(self._files.get(root, {}).get(identity, []))
        return [dict(path=p.path, timestamp=p.sampled_at,
                     apparent_bytes=p.apparent_bytes,
                     allocated_bytes=p.allocated_bytes, mtime_ns=p.mtime_ns)
                for p in points]

    def capacity_forecast(self, root: str, *, window_seconds: float = 86400) -> dict:
        if window_seconds <= 0:
            raise ValueError("window_seconds must be positive")
        with self._lock:
            rows = list(self._capacity.get(root, []))
        if len(rows) < 3:
            return {"available": False,
                    "reason": "at least three in-session capacity samples are required"}
        latest = rows[-1]
        eligible = [row for row in rows if latest[0] - row[0] <= window_seconds]
        if len(eligible) < 3:
            return {"available": False,
                    "reason": "insufficient in-session samples in the selected window"}
        if any(row[1] != latest[1] for row in eligible):
            return {"available": False,
                    "reason": "filesystem capacity changed during observation"}
        rates = [(first[3] - last[3]) / (last[0] - first[0])
                 for first, last in zip(eligible, eligible[1:])
                 if last[0] > first[0]]
        rate = median(rates) if rates else 0
        duration = latest[0] - eligible[0][0]
        if rate <= 0:
            return {"available": False,
                    "reason": "no sustained decline in available space"}
        if duration < 900:
            return {"available": False,
                    "reason": "at least 15 minutes of in-session observations are required"}
        quality = "high" if duration >= 3600 and len(eligible) >= 6 else "medium"
        return {
            "available": True, "free_bytes": latest[3],
            "consumption_bytes_per_second": rate,
            "time_to_full_seconds": latest[3] / rate,
            "quality": quality, "sample_count": len(eligible),
            "window_seconds": duration,
        }

    def set_max_total_samples(self, value: int):
        """Adjust the volatile global history ceiling and evict oldest samples."""
        if isinstance(value, bool) or value < 2:
            raise ValueError("max_total_samples must be at least 2")
        with self._lock:
            self.max_total_samples = int(value)
            self._enforce_global_limit()

    def clear(self):
        """Discard all volatile monitoring history."""
        with self._lock:
            self._files.clear()
            self._capacity.clear()


def _kernel_dev_to_st_dev(device: int) -> int:
    """Convert the kernel internal major<<20|minor dev_t to Python st_dev."""
    major = (device >> 20) & 0xFFF
    minor = device & 0xFFFFF
    return os.makedev(major, minor)


def _st_dev_to_kernel_dev(device: int) -> int:
    """Convert Python st_dev to the kernel's internal major<<20|minor dev_t."""
    return (os.major(device) << 20) | os.minor(device)


def _parse_mountinfo_mountpoints(lines: Iterable[str]) -> set[str]:
    """Return decoded mountpoint paths from Linux /proc/self/mountinfo."""
    mountpoints = set()
    escapes = {"040": " ", "011": "\t", "012": "\n", "134": "\\"}
    for line in lines:
        fields = line.split()
        if len(fields) < 6:
            continue
        path = fields[4]
        for encoded, decoded in escapes.items():
            path = path.replace("\\" + encoded, decoded)
        if os.path.isabs(path):
            mountpoints.add(os.path.normpath(path))
    return mountpoints


def _filesystem_type_for_path(path: Path) -> str | None:
    """Resolve the filesystem type of the deepest mount containing path."""
    target = os.path.normpath(str(path))
    try:
        with open("/proc/self/mountinfo", encoding="utf-8") as stream:
            lines = stream.readlines()
    except OSError:
        return None
    matches = []
    escapes = {"040": " ", "011": "\t", "012": "\n", "134": "\\"}
    for line in lines:
        before, separator, after = line.partition(" - ")
        fields, filesystem = before.split(), after.split()
        if not separator or len(fields) < 6 or not filesystem:
            continue
        mountpoint = fields[4]
        for encoded, decoded in escapes.items():
            mountpoint = mountpoint.replace("\\" + encoded, decoded)
        mountpoint = os.path.normpath(mountpoint)
        try:
            if os.path.commonpath((mountpoint, target)) == mountpoint:
                matches.append((len(mountpoint), filesystem[0]))
        except ValueError:
            continue
    return max(matches, default=(0, None))[1]


def _nested_mountpoints(root: Path) -> set[str]:
    """Find mountpoints strictly below root, including same-device Btrfs subvolumes."""
    root_text = os.path.normpath(str(root))
    try:
        with open("/proc/self/mountinfo", encoding="utf-8") as stream:
            mountpoints = _parse_mountinfo_mountpoints(stream)
    except OSError:
        return set()
    nested = set()
    for mountpoint in mountpoints:
        if mountpoint == root_text:
            continue
        try:
            if os.path.commonpath((root_text, mountpoint)) == root_text:
                nested.add(mountpoint)
        except ValueError:
            continue
    return nested


class BpftraceObserver:
    """Optional VFS-level observer; reports requested bytes, not device traffic."""

    SCRIPT = r'''
tracepoint:vfs:vfs_read
{
  $f = (struct file *)args.file;
  if (__DEVICE_PREDICATE__) {
    printf("READ,%llu,%d,%s,%llu,%llu,%llu\n", nsecs, pid, comm,
           $f->f_inode->i_sb->s_dev, $f->f_inode->i_ino, args.count);
  }
}
tracepoint:vfs:vfs_write
{
  $f = (struct file *)args.file;
  if (__DEVICE_PREDICATE__) {
    printf("WRITE,%llu,%d,%s,%llu,%llu,%llu\n", nsecs, pid, comm,
           $f->f_inode->i_sb->s_dev, $f->f_inode->i_ino, args.count);
  }
}
'''

    KPROBE_SCRIPT = r'''
kprobe:vfs_read
{
  $f = (struct file *)arg0;
  if (__DEVICE_PREDICATE__) {
    printf("READ,%llu,%d,%s,%llu,%llu,%llu\n", nsecs, pid, comm,
           $f->f_inode->i_sb->s_dev, $f->f_inode->i_ino, arg2);
  }
}
kprobe:vfs_write
{
  $f = (struct file *)arg0;
  if (__DEVICE_PREDICATE__) {
    printf("WRITE,%llu,%d,%s,%llu,%llu,%llu\n", nsecs, pid, comm,
           $f->f_inode->i_sb->s_dev, $f->f_inode->i_ino, arg2);
  }
}
'''

    @staticmethod
    def availability() -> dict:
        executable = shutil.which("bpftrace")
        if not executable:
            return {"available": False, "reason": "bpftrace is not installed"}
        try:
            result = subprocess.run([executable, "--version"], capture_output=True,
                                    text=True, timeout=10, check=False)
            return {"available": result.returncode == 0, "executable": executable,
                    "version": (result.stdout or result.stderr).strip(),
                    "reason": None if result.returncode == 0 else "bpftrace version check failed"}
        except (OSError, subprocess.TimeoutExpired) as exc:
            return {"available": False, "reason": str(exc)}

    def __init__(self):
        status = self.availability()
        if not status["available"]:
            raise RuntimeError(status["reason"])
        self.executable = status["executable"]
        self.process = None

    def start(self, *, device: int | None = None):
        if self.process is not None:
            raise RuntimeError("observer is already running")
        predicate = "1"
        if device is not None:
            predicate = f"$f->f_inode->i_sb->s_dev == {_st_dev_to_kernel_dev(device)}"
        failures = []
        # Restrict kernel output to the selected filesystem. Prefer tracepoints
        # where available; older/minimal kernels fall back to VFS kprobes.
        for backend, template in (
            ("tracepoint", self.SCRIPT), ("kprobe", self.KPROBE_SCRIPT)
        ):
            script = template.replace("__DEVICE_PREDICATE__", predicate)
            try:
                check = subprocess.run(
                    [self.executable, "--dry-run", "-e", script],
                    capture_output=True, text=True, timeout=10, check=False,
                )
                detail = "\n".join(
                    part for part in (check.stderr, check.stdout) if part
                ).strip()
                # --dry-run was introduced in bpftrace 0.22. Older distro
                # packages print their usage text for this unknown option.
                # Their legacy -d mode still parses/compiles the script, while
                # the real observer launch below remains responsible for
                # confirming that the kernel can attach the selected probes.
                if (
                    check.returncode != 0
                    and "usage:" in detail.lower()
                    and "examples:" in detail.lower()
                ):
                    check = subprocess.run(
                        [self.executable, "-d", "-e", script],
                        capture_output=True, text=True, timeout=10, check=False,
                    )
            except (OSError, subprocess.TimeoutExpired) as exc:
                failures.append(str(exc))
                continue
            if check.returncode == 0:
                self.backend = backend
                self.script = script
                break
            detail = (check.stderr or check.stdout or "unknown preflight error").strip()
            failures.append(detail[-500:])
        else:
            raise RuntimeError(
                "bpftrace probe preflight failed: " + " | ".join(failures)
            )
        # Merge diagnostics into the event stream. A separately piped stderr
        # that is not drained can fill and deadlock the observer under warnings.
        self.process = subprocess.Popen(
            [self.executable, "-q", "-e", self.script],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        return self.process

    def stop(self):
        if self.process is None:
            return
        if self.process.poll() is None:
            self.process.terminate()
        try:
            self.process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=3)
        self.process = None

    @staticmethod
    def parse_diagnostic_line(line: str) -> dict | None:
        """Recognise bounded bpftrace warnings and explicit lost-event reports."""
        message = "".join(
            character if character.isprintable() else "?"
            for character in line.strip()
        )
        if not message:
            return None
        lost = re.search(r"\b(?:lost|dropped)\s+(\d+)\s+events?\b",
                         message, flags=re.IGNORECASE)
        if lost is None:
            lost = re.search(r"\b(\d+)\s+events?\s+(?:lost|dropped)\b",
                             message, flags=re.IGNORECASE)
        if lost:
            return {"lost_events": int(lost.group(1)), "message": message[:240]}
        if re.search(r"\b(error|warning|failed|denied|unsupported)\b",
                     message, flags=re.IGNORECASE):
            return {"lost_events": 0, "message": message[:240]}
        return None

    @staticmethod
    def parse_line(line: str) -> ActivityRecord | None:
        fields = line.strip().split(",")
        if len(fields) < 7 or fields[0] not in {"READ", "WRITE"}:
            return None
        try:
            comm = ",".join(fields[3:-3])
            comm = "".join(character if character.isprintable() else "?" for character in comm)
            return ActivityRecord(
                int(fields[1]) / 1_000_000_000, fields[0].lower(),
                _kernel_dev_to_st_dev(int(fields[-3])), int(fields[-2]),
                int(fields[2]), comm, int(fields[-1]),
            )
        except ValueError:
            return None
