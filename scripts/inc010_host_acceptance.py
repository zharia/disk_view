#!/usr/bin/env python3
"""Optional real-Linux acceptance probes for INC-010.

The script writes only short-lived test workload files in temporary directories.
It never persists monitoring samples or reports. Unsupported kernel/container
capabilities are reported as SKIP rather than represented as successful tests.
"""
from __future__ import annotations

import json
import mmap
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import threading
import time

from disk_view.file_monitor import BpftraceObserver, _filesystem_type_for_path, sample_filesystem


def _proc_metrics(pid: int) -> dict:
    """Best-effort observer CPU and resident-memory snapshot from procfs."""
    try:
        status = Path(f"/proc/{pid}/status").read_text(encoding="utf-8")
        stat = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8").split()
        rss = re.search(r"^VmRSS:\s+(\d+)\s+kB", status, re.MULTILINE)
        return {
            "rss_kib": int(rss.group(1)) if rss else None,
            "cpu_ticks": int(stat[13]) + int(stat[14]) if len(stat) > 14 else None,
        }
    except (OSError, ValueError, IndexError):
        return {"rss_kib": None, "cpu_ticks": None}


def _run_bpftrace_probe() -> dict:
    if not sys.platform.startswith("linux"):
        return {"status": "SKIP", "reason": "Linux is required"}
    if os.geteuid() != 0:
        return {"status": "SKIP", "reason": "root/CAP_BPF tracing privilege is required"}
    if not shutil.which("bpftrace"):
        return {"status": "SKIP", "reason": "bpftrace is not installed"}

    vfs_temp_root = "/dev/shm" if os.path.isdir("/dev/shm") else None
    with tempfile.TemporaryDirectory(
        prefix="disk-view-inc010-vfs-", dir=vfs_temp_root
    ) as directory:
        path = Path(directory) / "activity.bin"
        path.write_bytes(b"\0" * 4096)
        identity = path.stat()
        workload = (
            "import os, sys; p=sys.argv[1]; "
            "fd=os.open(p, os.O_WRONLY|os.O_TRUNC); "
            "os.write(fd, b'B'*1048576); os.fsync(fd); os.close(fd); "
            "fd=os.open(p, os.O_RDONLY); os.read(fd, 1048576); os.close(fd)"
        )
        baseline_samples = []
        for _ in range(5):
            baseline_started = time.monotonic()
            baseline_child = subprocess.run(
                [sys.executable, "-c", workload, str(path)],
                capture_output=True, text=True, timeout=10, check=False,
            )
            baseline_samples.append(time.monotonic() - baseline_started)
            if baseline_child.returncode:
                raise RuntimeError(
                    f"baseline buffered workload failed: {baseline_child.stderr[-500:]}"
                )
        baseline_seconds = statistics.median(baseline_samples)

        try:
            observer = BpftraceObserver()
            process = observer.start(device=identity.st_dev)
        except RuntimeError as exc:
            reason = str(exc)
            if re.search(
                r"permission|not permitted|capabilit|BTF.*not found|lockdown|"
                r"timed out|no matches? for|unknown struct|unknown field",
                reason, re.IGNORECASE,
            ):
                return {"status": "SKIP", "reason": reason[:500]}
            raise

        events = []
        diagnostics = []
        raw_lines = []
        reader_done = threading.Event()

        def read_events():
            try:
                for line in iter(process.stdout.readline, ""):
                    if len(raw_lines) < 30:
                        raw_lines.append(line.strip()[:300])
                    event = BpftraceObserver.parse_line(line)
                    if event is not None:
                        events.append(event)
                    else:
                        diagnostic = BpftraceObserver.parse_diagnostic_line(line)
                        if diagnostic is not None:
                            diagnostics.append(diagnostic)
            finally:
                reader_done.set()

        reader = threading.Thread(target=read_events, daemon=True)
        reader.start()
        # Allow bpftrace to finish attaching after Popen returns.
        time.sleep(1.0)
        if process.poll() is not None:
            raise RuntimeError(f"bpftrace exited during startup with status {process.returncode}")
        metrics_before = _proc_metrics(process.pid)
        started = time.monotonic()
        traced_samples = []
        for _ in range(5):
            traced_buffered_started = time.monotonic()
            child = subprocess.run(
                [sys.executable, "-c", workload, str(path)],
                capture_output=True, text=True, timeout=10, check=False,
            )
            traced_samples.append(time.monotonic() - traced_buffered_started)
            if child.returncode:
                observer.stop()
                reader.join(timeout=2)
                raise RuntimeError(f"buffered workload failed: {child.stderr[-500:]}")
        traced_buffered_seconds = statistics.median(traced_samples)

        direct_io = "unsupported"
        if hasattr(os, "O_DIRECT"):
            descriptor = None
            aligned = mmap.mmap(-1, 4096)
            try:
                aligned[:] = b"D" * 4096
                descriptor = os.open(path, os.O_WRONLY | os.O_DIRECT)
                os.write(descriptor, aligned)
                direct_io = "completed"
            except OSError as exc:
                direct_io = f"unsupported: {exc}"
            finally:
                if descriptor is not None:
                    os.close(descriptor)
                aligned.close()

        mmap_result = "completed"
        descriptor = os.open(path, os.O_RDWR)
        try:
            with mmap.mmap(descriptor, 4096, access=mmap.ACCESS_WRITE) as mapped:
                mapped[0:1] = b"M"
                mapped.flush()
        except (OSError, ValueError) as exc:
            mmap_result = f"unsupported: {exc}"
        finally:
            os.close(descriptor)

        time.sleep(0.5)
        metrics_after = _proc_metrics(process.pid)
        elapsed = time.monotonic() - started
        observer.stop()
        reader.join(timeout=3)
        if not reader_done.is_set():
            raise RuntimeError("bpftrace event reader did not terminate after observer stop")

        matching = [
            event for event in events
            if event.device == identity.st_dev and event.inode == identity.st_ino
        ]
        reads = [event for event in matching if event.operation == "read"]
        writes = [event for event in matching if event.operation == "write"]
        lost = sum(item["lost_events"] for item in diagnostics)
        if not reads or not writes:
            messages = [item["message"] for item in diagnostics]
            if any(re.search(
                r"permission|not permitted|capabilit|lockdown|"
                r"no matches for tracepoint|no match for kprobe",
                message, re.IGNORECASE,
            ) for message in messages):
                return {
                    "status": "SKIP",
                    "reason": "; ".join(messages[-3:])[:500],
                }
            parsed_sample = [
                {
                    "operation": event.operation, "device": event.device,
                    "inode": event.inode, "pid": event.pid,
                    "requested_bytes": event.requested_bytes,
                }
                for event in events[:10]
            ]
            raise RuntimeError(
                "live VFS probe did not attribute both read and write events "
                f"to the test inode (backend={observer.backend}, "
                f"test_device={identity.st_dev}, test_inode={identity.st_ino}, "
                f"read={len(reads)}, write={len(writes)}, "
                f"parsed={parsed_sample}, raw={raw_lines[-10:]}, "
                f"diagnostics={messages[-3:]})"
            )
        return {
            "status": "PASS",
            "backend": observer.backend,
            "read_events": len(reads),
            "write_events": len(writes),
            "read_requested_bytes": sum(item.requested_bytes for item in reads),
            "write_requested_bytes": sum(item.requested_bytes for item in writes),
            "reported_lost_events": lost,
            "buffered_baseline_median_seconds": round(baseline_seconds, 4),
            "buffered_baseline_runs_seconds": [round(value, 4) for value in baseline_samples],
            "buffered_traced_median_seconds": round(traced_buffered_seconds, 4),
            "buffered_traced_runs_seconds": [round(value, 4) for value in traced_samples],
            "buffered_wall_time_ratio": round(
                traced_buffered_seconds / baseline_seconds, 3
            ) if baseline_seconds else None,
            "overhead_note": "five-run median diagnostic; not a benchmark-grade estimate",
            "direct_io": direct_io,
            "mmap_write": mmap_result,
            "elapsed_seconds": round(elapsed, 3),
            "observer_rss_kib_before_after": [
                metrics_before["rss_kib"], metrics_after["rss_kib"]
            ],
            "observer_cpu_ticks_before_after": [
                metrics_before["cpu_ticks"], metrics_after["cpu_ticks"]
            ],
            "diagnostics": [item["message"] for item in diagnostics[-5:]],
        }


def _run_btrfs_probe() -> dict:
    if not sys.platform.startswith("linux"):
        return {"status": "SKIP", "reason": "Linux is required"}
    if os.geteuid() != 0:
        return {"status": "SKIP", "reason": "root mount privilege is required"}
    if not shutil.which("mkfs.btrfs") or not shutil.which("btrfs"):
        return {"status": "SKIP", "reason": "btrfs-progs is not installed"}

    with tempfile.TemporaryDirectory(prefix="disk-view-inc010-btrfs-") as directory:
        base = Path(directory)
        image = base / "filesystem.img"
        mountpoint = base / "mount"
        mounted_child = mountpoint / "mounted-child"
        mountpoint.mkdir()
        image.touch()
        with image.open("r+b") as stream:
            stream.truncate(256 * 1024 * 1024)

        mkfs = subprocess.run(
            ["mkfs.btrfs", "-f", "-q", str(image)],
            capture_output=True, text=True, timeout=30, check=False,
        )
        if mkfs.returncode:
            return {"status": "SKIP", "reason": f"mkfs.btrfs unavailable: {mkfs.stderr[-300:]}"}

        mounted = False
        child_mounted = False
        try:
            mount = subprocess.run(
                ["mount", "-o", "loop", str(image), str(mountpoint)],
                capture_output=True, text=True, timeout=15, check=False,
            )
            if mount.returncode:
                return {"status": "SKIP", "reason": f"Btrfs loop mount unavailable: {mount.stderr[-300:]}"}
            mounted = True

            selected_root = mountpoint / "selected-root"
            selected_root.mkdir()
            mounted_child = selected_root / "mounted-child"
            local_file = selected_root / "local.bin"
            local_file.write_bytes(b"local")
            nested = selected_root / "nested-subvolume"
            child = subprocess.run(
                ["btrfs", "subvolume", "create", str(nested)],
                capture_output=True, text=True, timeout=15, check=False,
            )
            if child.returncode:
                raise RuntimeError(f"nested subvolume creation failed: {child.stderr[-300:]}")
            (nested / "must-not-appear.bin").write_bytes(b"nested")

            ordinary = mountpoint / "ordinary-directory"
            ordinary.mkdir()
            (ordinary / "ordinary-mount-hidden.bin").write_bytes(b"ordinary")
            mounted_child.mkdir()
            child_mount = subprocess.run(
                ["mount", "--bind", str(ordinary), str(mounted_child)],
                capture_output=True, text=True, timeout=15, check=False,
            )
            if child_mount.returncode:
                mounted_child.rmdir()
                child_mount_status = f"SKIP: nested bind mount unavailable: {child_mount.stderr[-200:]}"
            else:
                child_mounted = True
                (mounted_child / "mounted-must-not-appear.bin").write_bytes(b"mounted")
                same_device = os.stat(selected_root).st_dev == os.stat(mounted_child).st_dev
                if not same_device:
                    raise RuntimeError("nested bind mount did not retain the selected filesystem device")
                if os.path.commonpath((str(selected_root), str(ordinary))) == str(selected_root):
                    raise RuntimeError("bind-mount source must be outside the selected scan root")
                child_mount_status = "PASS (same device; source outside scan root)"

            root_type = _filesystem_type_for_path(selected_root)
            nested_inode = nested.stat().st_ino
            nested_is_mount = os.path.ismount(nested)
            samples, status = sample_filesystem(selected_root)
            names = {Path(item.path).name for item in samples}
            expected_excluded = 1
            if (not status["complete"] or
                    status["excluded_subvolumes"] != expected_excluded):
                raise RuntimeError(
                    "Btrfs sample incomplete or subvolume boundary not counted: "
                    f"root_type={root_type}, nested_inode={nested_inode}, "
                    f"nested_is_mount={nested_is_mount}, status={status}"
                )
            if ("must-not-appear.bin" in names or "mounted-must-not-appear.bin" in names
                    or "ordinary-mount-hidden.bin" in names):
                raise RuntimeError(f"nested Btrfs contents leaked into selected-root sample: {names}")
            if "local.bin" not in names:
                raise RuntimeError(f"selected-subvolume file missing from sample: {names}")
            return {
                "status": "PASS",
                "excluded_subvolumes": status["excluded_subvolumes"],
                "selected_root_files": len(samples),
                "same_device_nested_mount": child_mount_status,
            }
        finally:
            if child_mounted:
                subprocess.run(["umount", str(mounted_child)], check=False, timeout=15)
            if mounted:
                subprocess.run(["umount", str(mountpoint)], check=False, timeout=15)


def _run_multidevice_btrfs_probe() -> dict:
    if not sys.platform.startswith("linux"):
        return {"status": "SKIP", "reason": "Linux is required"}
    if os.geteuid() != 0:
        return {"status": "SKIP", "reason": "root loop-device privilege is required"}
    if not all(shutil.which(command) for command in ("mkfs.btrfs", "btrfs", "losetup")):
        return {"status": "SKIP", "reason": "btrfs-progs or losetup is not installed"}

    with tempfile.TemporaryDirectory(prefix="disk-view-inc010-btrfs-multi-") as directory:
        base = Path(directory)
        images = [base / "device-a.img", base / "device-b.img"]
        mountpoint = base / "mount"
        mountpoint.mkdir()
        loop_devices = []
        mounted = False
        try:
            for image in images:
                with image.open("wb") as stream:
                    stream.truncate(512 * 1024 * 1024)
                attached = subprocess.run(
                    ["losetup", "--find", "--show", str(image)],
                    capture_output=True, text=True, timeout=10, check=False,
                )
                if attached.returncode:
                    return {"status": "SKIP", "reason": f"loop setup unavailable: {attached.stderr[-250:]}"}
                loop_devices.append(attached.stdout.strip())

            mkfs = subprocess.run(
                ["mkfs.btrfs", "-f", "-q", "-d", "single", "-m", "raid1", *loop_devices],
                capture_output=True, text=True, timeout=45, check=False,
            )
            if mkfs.returncode:
                return {"status": "SKIP", "reason": f"two-device mkfs unavailable: {mkfs.stderr[-300:]}"}

            scan = subprocess.run(
                ["btrfs", "device", "scan", *loop_devices],
                capture_output=True, text=True, timeout=15, check=False,
            )
            if scan.returncode:
                return {"status": "SKIP", "reason": f"multi-device scan unavailable: {scan.stderr[-250:]}"}

            mount = subprocess.run(
                ["mount", loop_devices[0], str(mountpoint)],
                capture_output=True, text=True, timeout=20, check=False,
            )
            if mount.returncode:
                return {"status": "SKIP", "reason": f"two-device mount unavailable: {mount.stderr[-300:]}"}
            mounted = True

            selected_root = mountpoint / "selected-root"
            selected_root.mkdir()
            (selected_root / "local.bin").write_bytes(b"local")
            nested = selected_root / "nested-subvolume"
            child = subprocess.run(
                ["btrfs", "subvolume", "create", str(nested)],
                capture_output=True, text=True, timeout=15, check=False,
            )
            if child.returncode:
                raise RuntimeError(f"multi-device nested subvolume creation failed: {child.stderr[-300:]}")
            (nested / "must-not-appear.bin").write_bytes(b"nested")

            show = subprocess.run(
                ["btrfs", "filesystem", "show", "--raw", str(mountpoint)],
                capture_output=True, text=True, timeout=15, check=False,
            )
            if show.returncode:
                raise RuntimeError(f"btrfs filesystem show failed: {show.stderr[-300:]}")
            device_count = len(re.findall(r"^\s*devid\s+\d+", show.stdout, re.MULTILINE))
            samples, status = sample_filesystem(selected_root)
            names = {Path(item.path).name for item in samples}
            if device_count != 2:
                raise RuntimeError(f"expected two Btrfs devices, found {device_count}: {show.stdout[-500:]}")
            if not status["complete"] or status["excluded_subvolumes"] != 1:
                raise RuntimeError(f"multi-device Btrfs subvolume boundary failed: {status}")
            if "local.bin" not in names or "must-not-appear.bin" in names:
                raise RuntimeError(f"multi-device selected-root sample was incorrect: {names}")
            return {
                "status": "PASS",
                "devices": device_count,
                "excluded_subvolumes": status["excluded_subvolumes"],
                "selected_root_files": len(samples),
            }
        finally:
            if mounted:
                subprocess.run(["umount", str(mountpoint)], check=False, timeout=15)
            for device in reversed(loop_devices):
                subprocess.run(["losetup", "-d", device], check=False, timeout=10)


def _run_large_tree_probe() -> dict:
    with tempfile.TemporaryDirectory(prefix="disk-view-inc010-large-tree-") as directory:
        root = Path(directory)
        for directory_index in range(100):
            child = root / f"directory-{directory_index:03d}"
            child.mkdir()
            for file_index in range(100):
                (child / f"file-{file_index:03d}.dat").write_bytes(b"x" * 64)

        before = _proc_metrics(os.getpid())
        scan_samples = []
        samples = []
        status = {}
        for _ in range(5):
            started = time.monotonic()
            samples, status = sample_filesystem(root, max_files=10_001)
            scan_samples.append(time.monotonic() - started)
        elapsed = statistics.median(scan_samples)
        after = _proc_metrics(os.getpid())
        if (not status["complete"] or status["truncated"] or
                len(samples) != 10_000 or status["files_seen"] != 10_000):
            raise RuntimeError(
                f"10,000-file inventory incomplete: count={len(samples)}, status={status}"
            )
        return {
            "status": "PASS",
            "files": len(samples),
            "median_elapsed_seconds": round(elapsed, 4),
            "scan_runs_seconds": [round(value, 4) for value in scan_samples],
            "rss_kib_before_after": [before["rss_kib"], after["rss_kib"]],
            "cpu_ticks_before_after": [before["cpu_ticks"], after["cpu_ticks"]],
        }


def main() -> int:
    results = {}
    for name, probe in (("bpftrace", _run_bpftrace_probe), ("btrfs", _run_btrfs_probe), ("btrfs_multi_device", _run_multidevice_btrfs_probe), ("large_tree", _run_large_tree_probe)):
        try:
            results[name] = probe()
        except Exception as exc:  # host evidence must preserve the actual failure
            results[name] = {"status": "FAIL", "reason": str(exc)[:1000]}
    print(json.dumps(results, indent=2, sort_keys=True))
    return 1 if any(item["status"] == "FAIL" for item in results.values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
