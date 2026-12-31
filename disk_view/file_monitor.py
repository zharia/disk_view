"""Per-file growth history and optional Linux VFS activity observation.

Growth sampling is read-only and does not require elevated privileges beyond
ordinary traversal permissions. Activity observation is optional and uses
bpftrace VFS probes when available; its byte counters represent requested VFS
operation sizes, not physical media traffic or guaranteed completed bytes.
"""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import shutil
from statistics import median
import sqlite3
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
                if os.path.islink(path) or info.st_dev != root_dev or os.path.ismount(path):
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
            if info.st_dev != root_dev:
                continue
            seen += 1
            if seen > max_files:
                return samples, {"complete": False, "cancelled": False,
                                 "truncated": True, "files_seen": seen,
                                 "issues": issues}
            identity = FileIdentity(info.st_dev, info.st_ino)
            if identity.key in seen_identities:
                continue
            seen_identities.add(identity.key)
            samples.append(FileSample(identity, path, sample_time,
                info.st_size, info.st_blocks * 512, info.st_mtime_ns))
    return samples, {
        "complete": not cancel_event.is_set(), "cancelled": cancel_event.is_set(),
        "truncated": False, "files_seen": seen, "issues": issues,
    }


class GrowthStore:
    """Bounded SQLite history for file samples; writes only when explicitly used."""

    def __init__(self, path: str | os.PathLike, *, max_samples_per_file: int = 288,
                 max_total_samples: int = 1_000_000):
        if isinstance(max_samples_per_file, bool) or max_samples_per_file < 2:
            raise ValueError("max_samples_per_file must be at least 2")
        self.path = os.fspath(path)
        if isinstance(max_total_samples, bool) or max_total_samples < 2:
            raise ValueError("max_total_samples must be at least 2")
        self.max_samples_per_file = int(max_samples_per_file)
        self.max_total_samples = int(max_total_samples)
        self._lock = threading.RLock()
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), mode=0o700, exist_ok=True)
        self._connection = sqlite3.connect(self.path, timeout=10, check_same_thread=False)
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass
        self._connection.execute("PRAGMA journal_mode=WAL")
        self._connection.execute("PRAGMA foreign_keys=ON")
        self._connection.executescript("""
            CREATE TABLE IF NOT EXISTS file_samples (
                id INTEGER PRIMARY KEY,
                root TEXT NOT NULL,
                identity TEXT NOT NULL,
                path TEXT NOT NULL,
                sampled_at REAL NOT NULL,
                apparent_bytes INTEGER NOT NULL,
                allocated_bytes INTEGER NOT NULL,
                mtime_ns INTEGER NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_file_samples_identity_time
                ON file_samples(root, identity, sampled_at);
            CREATE INDEX IF NOT EXISTS idx_file_samples_root_time
                ON file_samples(root, sampled_at);
            CREATE TABLE IF NOT EXISTS capacity_samples (
                id INTEGER PRIMARY KEY,
                root TEXT NOT NULL,
                sampled_at REAL NOT NULL,
                total_bytes INTEGER NOT NULL,
                used_bytes INTEGER NOT NULL,
                free_bytes INTEGER NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_capacity_root_time
                ON capacity_samples(root, sampled_at);
            PRAGMA user_version=2;
        """)
        self._connection.commit()

    def close(self):
        self._connection.close()

    def record(self, root: str, samples: Iterable[FileSample], *, retention_days: int = 30,\n               capacity: tuple[int, int, int] | None = None, sampled_at: float | None = None):
        if retention_days < 1:
            raise ValueError("retention_days must be positive")
        now = time.time()
        sampled_at = now if sampled_at is None else sampled_at
        rows = [(root, item.identity.key, item.path, item.sampled_at,
                 item.apparent_bytes, item.allocated_bytes, item.mtime_ns)
                for item in samples]
        with self._lock, self._connection:
            self._connection.executemany(
                """INSERT INTO file_samples
                (root,identity,path,sampled_at,apparent_bytes,allocated_bytes,mtime_ns)
                VALUES (?,?,?,?,?,?,?)""", rows)
            self._connection.execute(
                "DELETE FROM file_samples WHERE root=? AND sampled_at < ?",
                (root, now - retention_days * 86400))
            self._connection.execute(
                "DELETE FROM capacity_samples WHERE root=? AND sampled_at < ?",
                (root, now - retention_days * 86400),
            )
            if capacity is not None:
                total, used, free = capacity
                self._connection.execute(
                    """INSERT INTO capacity_samples
                    (root,sampled_at,total_bytes,used_bytes,free_bytes)
                    VALUES (?,?,?,?,?)""",
                    (root, sampled_at, total, used, free),
                )
                self._connection.execute(
                    """DELETE FROM capacity_samples WHERE id IN (
                        SELECT id FROM capacity_samples WHERE root=?
                        ORDER BY sampled_at DESC LIMIT -1 OFFSET 288
                    )""", (root,),
                )
            self._connection.execute("""
                DELETE FROM file_samples WHERE id IN (
                    SELECT id FROM (
                        SELECT id, ROW_NUMBER() OVER (
                            PARTITION BY root, identity ORDER BY sampled_at DESC
                        ) AS rank FROM file_samples WHERE root=?
                    ) WHERE rank > ?
                )
            """, (root, self.max_samples_per_file))
            count = self._connection.execute("SELECT COUNT(*) FROM file_samples").fetchone()[0]
            excess = count - self.max_total_samples
            if excess > 0:
                self._connection.execute(
                    "DELETE FROM file_samples WHERE id IN "
                    "(SELECT id FROM file_samples ORDER BY sampled_at ASC LIMIT ?)",
                    (excess,),
                )
            count = self._connection.execute("SELECT COUNT(*) FROM file_samples").fetchone()[0]
            excess = count - self.max_total_samples
            if excess > 0:
                self._connection.execute(
                    "DELETE FROM file_samples WHERE id IN "
                    "(SELECT id FROM file_samples ORDER BY sampled_at ASC LIMIT ?)",
                    (excess,),
                )


    def growth(self, root: str, *, window_seconds: float = 3600,
               limit: int = 50) -> list[GrowthRecord]:
        if window_seconds <= 0 or limit < 1:
            raise ValueError("window_seconds and limit must be positive")
        with self._lock:
            rows = self._connection.execute(
                """SELECT identity, path, sampled_at, apparent_bytes, allocated_bytes
                   FROM file_samples WHERE root=? ORDER BY identity, sampled_at""",
                (root,),
            ).fetchall()
        grouped: dict[str, list[tuple[str, float, int, int]]] = {}
        for identity, path, timestamp, size, allocated in rows:
            grouped.setdefault(identity, []).append((path, timestamp, size, allocated))
        output = []
        for identity, points in grouped.items():
            latest_path, latest_time, latest_size, latest_allocated = points[-1]
            eligible = [p for p in points if latest_time - p[1] <= window_seconds]
            eligible = list({point[1]: point for point in eligible}.values())
            eligible.sort(key=lambda point: point[1])
            if len(eligible) < 2:
                continue
            first_size, first_allocated, first_time = eligible[0][2], eligible[0][3], eligible[0][1]
            elapsed = latest_time - first_time
            if elapsed <= 0:
                continue
            delta = latest_size - first_size
            allocated_delta = latest_allocated - first_allocated
            rate = delta / elapsed
            allocated_rate = allocated_delta / elapsed
            percentage = delta * 100 / first_size if first_size > 0 else None
            acceleration = None
            if len(eligible) >= 3:
                midpoint = len(eligible) // 2
                a, b, d = eligible[0], eligible[midpoint], eligible[-1]
                first_rate = (b[2] - a[2]) / (b[1] - a[1]) if b[1] > a[1] else None
                second_rate = (d[2] - b[2]) / (d[1] - b[1]) if d[1] > b[1] else None
                if first_rate is not None and second_rate is not None:
                    acceleration = (second_rate - first_rate) / max(1.0, (d[1] - a[1]) / 2)
            output.append(GrowthRecord(identity, latest_path, first_size,
                latest_size, delta, rate, percentage, acceleration, elapsed,
                allocated_delta, allocated_rate))
        return sorted(output, key=lambda item: item.bytes_per_second, reverse=True)[:limit]

    def history(self, root: str, identity: str) -> list[dict]:
        with self._lock:
            rows = self._connection.execute("""
                SELECT path,sampled_at,apparent_bytes,allocated_bytes,mtime_ns
                FROM file_samples WHERE root=? AND identity=? ORDER BY sampled_at
            """, (root, identity)).fetchall()
        return [dict(path=r[0], timestamp=r[1], apparent_bytes=r[2],
                     allocated_bytes=r[3], mtime_ns=r[4]) for r in rows]

    def capacity_forecast(self, root: str, *, window_seconds: float = 86400) -> dict:
        """Forecast filesystem exhaustion from sustained free-space decline."""
        if window_seconds <= 0:
            raise ValueError("window_seconds must be positive")
        with self._lock:
            rows = self._connection.execute(
                """SELECT sampled_at,total_bytes,used_bytes,free_bytes
                   FROM capacity_samples WHERE root=? ORDER BY sampled_at""",
                (root,),
            ).fetchall()
        if len(rows) < 3:
            return {"available": False, "reason": "at least three capacity samples are required"}
        latest = rows[-1]
        eligible = [row for row in rows if latest[0] - row[0] <= window_seconds]
        if len(eligible) < 3:
            return {"available": False, "reason": "insufficient samples in the selected window"}
        if any(row[1] != latest[1] for row in eligible):
            return {"available": False, "reason": "filesystem capacity changed during observation"}
        rates = [
            (first[3] - last[3]) / (last[0] - first[0])
            for first, last in zip(eligible, eligible[1:])
            if last[0] > first[0]
        ]
        rate = median(rates) if rates else 0
        duration = latest[0] - eligible[0][0]
        if rate <= 0:
            return {"available": False, "reason": "no sustained decline in available space"}
        if duration < 900:
            return {"available": False, "reason": "at least 15 minutes of sustained observations are required"}
        quality = "high" if duration >= 3600 and len(eligible) >= 6 else "medium"
        return {
            "available": True, "free_bytes": latest[3],
            "consumption_bytes_per_second": rate,
            "time_to_full_seconds": latest[3] / rate,
            "quality": quality, "sample_count": len(eligible),
            "window_seconds": duration,
        }

    def prune(self, *, retention_days: int = 30):
        if retention_days < 1:
            raise ValueError("retention_days must be positive")
        with self._lock, self._connection:
            self._connection.execute("DELETE FROM file_samples WHERE sampled_at < ?",
                                     (time.time() - retention_days * 86400,))


class BpftraceObserver:
    """Optional VFS-level observer; reports requested bytes, not device traffic."""

    SCRIPT = r'''
tracepoint:vfs:vfs_read
{
  $f = (struct file *)args.file;
  printf("READ,%llu,%d,%s,%llu,%llu,%llu\n", nsecs, pid, comm,
         $f->f_inode->i_sb->s_dev, $f->f_inode->i_ino, args.count);
}
tracepoint:vfs:vfs_write
{
  $f = (struct file *)args.file;
  printf("WRITE,%llu,%d,%s,%llu,%llu,%llu\n", nsecs, pid, comm,
         $f->f_inode->i_sb->s_dev, $f->f_inode->i_ino, args.count);
}
'''

    @staticmethod
    def availability() -> dict:
        executable = shutil.which("bpftrace")
        if not executable:
            return {"available": False, "reason": "bpftrace is not installed"}
        try:
            result = subprocess.run([executable, "--version"], capture_output=True,
                                    text=True, timeout=3, check=False)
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

    def start(self):
        if self.process is not None:
            raise RuntimeError("observer is already running")
        self.process = subprocess.Popen(
            [self.executable, "-q", "-e", self.SCRIPT],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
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
    def parse_line(line: str) -> ActivityRecord | None:
        fields = line.strip().split(",", 6)
        if len(fields) != 7 or fields[0] not in {"READ", "WRITE"}:
            return None
        try:
            return ActivityRecord(int(fields[1]) / 1_000_000_000,
                fields[0].lower(), int(fields[4]), int(fields[5]),
                int(fields[2]), fields[3], int(fields[6]))
        except ValueError:
            return None
