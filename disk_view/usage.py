"""Safe, cancellable directory-usage scanning for mounted Linux filesystems.

Apparent size is the sum of regular-file st_size values. Allocated size is
st_blocks * 512 (Linux stat semantics). Symlinks are reported but never followed.
Unrelated nested filesystems and bind mounts remain boundaries. Btrfs
subvolume mounts are included only when canonical filesystem UUID and distinct
subvolume IDs confirm their relationship; repeated subvolume roots are excluded.
"""
from __future__ import annotations

import os
import re
import stat
import threading
import time
from dataclasses import dataclass, field
from typing import Callable, Optional


class ScanCancelled(Exception):
    """Raised when a caller cancels a directory scan."""


@dataclass
class UsageEntry:
    name: str
    path: str
    is_directory: bool
    apparent_bytes: int = 0
    allocated_bytes: int = 0
    file_count: int = 0
    directory_count: int = 0
    children: list["UsageEntry"] = field(default_factory=list)
    is_symlink: bool = False


@dataclass
class ScanIssue:
    path: str
    message: str


@dataclass
class UsageScanResult:
    root: UsageEntry
    scanned_files: int
    scanned_directories: int
    skipped_mounts: list[str]
    issues: list[ScanIssue]
    cancelled: bool = False
    truncated: bool = False
    entries_seen: int = 0
    elapsed_seconds: float = 0.0
    symlink_count: int = 0


def _decode_mount_field(value: str) -> str:
    """Decode the octal escapes used by /proc/self/mountinfo."""
    return re.sub(r"\\([0-7]{3})", lambda match: chr(int(match.group(1), 8)), value)


def _mount_table():
    """Return mount metadata indexed by mount ID."""
    mounts = {}
    try:
        with open("/proc/self/mountinfo", encoding="utf-8") as stream:
            for line in stream:
                fields = line.rstrip("\n").split()
                try:
                    separator = fields.index("-")
                    if separator < 6 or len(fields) < separator + 3:
                        continue
                    mount_id = int(fields[0])
                    mounts[mount_id] = {
                        "mount_id": mount_id,
                        "major_minor": fields[2],
                        "root": _decode_mount_field(fields[3]),
                        "target": _decode_mount_field(fields[4]),
                        "filesystem_type": fields[separator + 1],
                        "source": _decode_mount_field(fields[separator + 2]),
                        "super_options": fields[separator + 3] if len(fields) > separator + 3 else "",
                    }
                except (ValueError, IndexError):
                    continue
    except OSError:
        pass
    return mounts


def _mount_points():
    """Read mount targets from mountinfo; decode Linux octal path escapes."""
    return {mount["target"] for mount in _mount_table().values()}


def _btrfs_subvolume_id(mount) -> Optional[str]:
    """Return the subvolume ID from mountinfo super options, if present."""
    if not mount or mount.get("filesystem_type") != "btrfs":
        return None
    supplied = mount.get("subvolume_id")
    if supplied not in (None, ""):
        return str(supplied)
    for option in mount.get("super_options", "").split(","):
        if option.startswith("subvolid="):
            return option.partition("=")[2]
    return None


def _is_distinct_btrfs_subvolume(first, second) -> bool:
    """Whether a nested mount is a different subvolume on the same Btrfs FS.

    Requiring distinct, positively identified subvolume IDs deliberately
    excludes same-subvolume bind mounts and ambiguous mount records.
    """
    first_id = _btrfs_subvolume_id(first) or ""
    second_id = _btrfs_subvolume_id(second) or ""
    first_uuid = str(first.get("filesystem_uuid") or "").lower()
    second_uuid = str(second.get("filesystem_uuid") or "").lower()
    return bool(
        first_id and second_id and first_id != second_id
        and first_uuid and second_uuid and first_uuid == second_uuid
    )


def _fd_mount_id(fd: int) -> Optional[int]:
    """Return the Linux mount ID for an open descriptor when procfs exposes it."""
    try:
        with open(f"/proc/self/fdinfo/{fd}", encoding="ascii") as stream:
            for line in stream:
                if line.startswith("mnt_id:"):
                    return int(line.split(":", 1)[1].strip())
    except (OSError, ValueError):
        return None
    return None


def scan_directory(
    root_path: str | os.PathLike,
    *,
    cancel_event: Optional[threading.Event] = None,
    mount_points: Optional[set[str]] = None,
    max_entries: Optional[int] = None,
    progress_callback: Optional[Callable[[int, int], None]] = None,
    progress_detail_callback: Optional[Callable[[int, int, int, str, int, int], None]] = None,
    mount_metadata: Optional[dict[str, dict]] = None,
) -> UsageScanResult:
    """Scan a filesystem using descriptor-relative, no-follow directory traversal.

    The root is resolved once, then opened without following a final symlink.
    Every descendant is statted relative to its already-open parent descriptor;
    directories are opened with O_NOFOLLOW and checked again with fstat before
    descent. This prevents a concurrent rename/symlink substitution from
    redirecting traversal outside the selected tree.

    Mount IDs, canonical filesystem UUID metadata, explicit mount targets, and
    st_dev enforce traversal boundaries. Btrfs subvolume mounts are traversed
    only when UUID and distinct subvolume IDs confirm their relationship;
    unrelated mounts and duplicate subvolume mounts are skipped. Permission
    and race errors are retained per path.
    """
    cancel_event = cancel_event or threading.Event()
    if max_entries is not None and max_entries < 1:
        raise ValueError("max_entries must be positive or None")
    started_at = time.monotonic()
    root = os.path.abspath(os.fspath(root_path))
    root_real = os.path.realpath(root)
    root_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_CLOEXEC", 0)
    root_flags |= getattr(os, "O_NOFOLLOW", 0)
    root_fd = os.open(root_real, root_flags)
    root_stat = os.fstat(root_fd)
    if not stat.S_ISDIR(root_stat.st_mode):
        os.close(root_fd)
        raise NotADirectoryError(root_real)

    root_dev = root_stat.st_dev
    root_mount_id = _fd_mount_id(root_fd)
    mount_table = _mount_table()
    # findmnt provides UUIDs that mountinfo itself does not expose. Enrich the
    # mountinfo records by target, never by major:minor alone.
    for record in mount_table.values():
        supplied = (
            (mount_metadata or {}).get(f"mount_id:{record.get('mount_id')}")
            or (mount_metadata or {}).get(record["target"], {})
        )
        if supplied:
            supplied_uuid = supplied.get("uuid")
            if supplied_uuid:
                record["filesystem_uuid"] = supplied_uuid
            supplied_subvolume_id = supplied.get("subvolume_id")
            if supplied_subvolume_id not in (None, ""):
                record["subvolume_id"] = str(supplied_subvolume_id)
            supplied_identity = supplied.get("filesystem_identity")
            if supplied_identity:
                record["filesystem_identity"] = supplied_identity
    root_mount = mount_table.get(root_mount_id)
    all_mounts = {
        os.path.abspath(os.path.normpath(os.fspath(point)))
        for point in (mount_points if mount_points is not None else _mount_points())
    }
    boundaries = set()
    mount_by_target = {}
    for record in mount_table.values():
        target = os.path.abspath(os.path.normpath(record["target"]))
        mount_by_target.setdefault(target, []).append(record)
    if len(mount_by_target.get(root_real, [])) > 1:
        os.close(root_fd)
        raise ValueError(
            "Selected root is a stacked mount target; a path-based scan cannot "
            "select a hidden lower mount."
        )
    for point in all_mounts:
        try:
            if point != root_real and os.path.commonpath((root_real, point)) == root_real:
                candidates = mount_by_target.get(point, [])
                # A path names only the currently visible mount. If multiple
                # mount instances are stacked at this target, the path cannot
                # select a particular lower instance, even when one candidate
                # looks like a traversable Btrfs subvolume.
                if len(candidates) != 1 or not _is_distinct_btrfs_subvolume(
                    root_mount, candidates[0] if candidates else None,
                ):
                    boundaries.add(point)
        except ValueError:
            continue

    skipped = []
    issues = []
    seen_files = set()
    scanned_files = 0
    symlink_count = 0
    scanned_dirs = 0
    scanned_apparent_bytes = 0
    scanned_allocated_bytes = 0
    entries_seen = 0
    truncated = False
    cancelled = False
    stat_module = stat

    visited_btrfs_subvolumes = set()
    if root_mount and root_mount["filesystem_type"] == "btrfs":
        visited_btrfs_subvolumes.add(_btrfs_subvolume_id(root_mount) or root_mount["root"])

    def is_mount_boundary(path: str, child_stat, child_mount_id: Optional[int]) -> bool:
        if path in boundaries:
            return True
        child_mount = mount_table.get(child_mount_id)
        if root_mount and _is_distinct_btrfs_subvolume(root_mount, child_mount):
            subvolume_root = _btrfs_subvolume_id(child_mount) or child_mount["root"]
            if subvolume_root in visited_btrfs_subvolumes:
                return True
            visited_btrfs_subvolumes.add(subvolume_root)
            return False
        if child_stat.st_dev != root_dev:
            return True
        return (
            root_mount_id is not None
            and child_mount_id is not None
            and child_mount_id != root_mount_id
        )

    def walk(
        directory_fd: int, path: str, name: str, directory_mount_id: Optional[int],
    ) -> UsageEntry:
        nonlocal scanned_files, symlink_count, scanned_dirs, scanned_apparent_bytes, scanned_allocated_bytes, entries_seen, truncated, cancelled
        directory = UsageEntry(name=name, path=path, is_directory=True)
        directory_mount = mount_table.get(directory_mount_id)
        directory_subvolume_id = _btrfs_subvolume_id(directory_mount)
        if cancel_event.is_set():
            cancelled = True
            return directory
        scanned_dirs += 1

        duplicate_fd = os.dup(directory_fd)
        try:
            with os.scandir(duplicate_fd) as iterator:
                for entry in iterator:
                    if cancel_event.is_set():
                        cancelled = True
                        break
                    if truncated:
                        break
                    child_name = entry.name
                    entries_seen += 1
                    if entries_seen % 128 == 0:
                        if progress_callback is not None:
                            progress_callback(scanned_files, scanned_dirs)
                        if progress_detail_callback is not None:
                            progress_detail_callback(scanned_files, scanned_dirs, entries_seen, path, scanned_apparent_bytes, scanned_allocated_bytes)
                    if max_entries is not None and entries_seen > max_entries:
                        truncated = True
                        break

                    child_path = os.path.join(path, child_name)
                    try:
                        info = os.stat(child_name, dir_fd=directory_fd, follow_symlinks=False)
                    except OSError as error:
                        issues.append(ScanIssue(child_path, str(error)))
                        continue

                    if stat_module.S_ISLNK(info.st_mode):
                        symlink_count += 1
                        directory.children.append(UsageEntry(
                            name=child_name, path=child_path, is_directory=False,
                            is_symlink=True,
                        ))
                        continue

                    if stat_module.S_ISDIR(info.st_mode):
                        if child_path in boundaries or info.st_dev != root_dev:
                            skipped.append(child_path)
                            continue
                        flags = (
                            os.O_RDONLY
                            | getattr(os, "O_DIRECTORY", 0)
                            | getattr(os, "O_CLOEXEC", 0)
                            | getattr(os, "O_NOFOLLOW", 0)
                        )
                        child_fd = None
                        try:
                            child_fd = os.open(child_name, flags, dir_fd=directory_fd)
                            opened = os.fstat(child_fd)
                            if (
                                not stat_module.S_ISDIR(opened.st_mode)
                                or opened.st_dev != info.st_dev
                                or opened.st_ino != info.st_ino
                            ):
                                issues.append(ScanIssue(child_path, "Directory changed during scan; descent skipped"))
                                continue
                            child_mount_id = _fd_mount_id(child_fd)
                            if is_mount_boundary(child_path, opened, child_mount_id):
                                skipped.append(child_path)
                                continue
                            try:
                                child = walk(child_fd, child_path, child_name, child_mount_id)
                            except RecursionError:
                                issues.append(ScanIssue(child_path, "Directory nesting exceeds safe recursion depth"))
                                continue
                        except OSError as error:
                            issues.append(ScanIssue(child_path, str(error)))
                            continue
                        finally:
                            if child_fd is not None:
                                os.close(child_fd)
                        directory.children.append(child)
                        directory.apparent_bytes += child.apparent_bytes
                        directory.allocated_bytes += child.allocated_bytes
                        directory.file_count += child.file_count
                        directory.directory_count += child.directory_count + 1
                    elif stat_module.S_ISREG(info.st_mode):
                        # Btrfs inode numbers are scoped to a subvolume. Including the
                        # subvolume ID prevents false hard-link collisions between
                        # unrelated files that happen to share (st_dev, st_ino).
                        inode = (info.st_dev, info.st_ino, directory_subvolume_id)
                        if inode in seen_files:
                            continue
                        seen_files.add(inode)
                        scanned_files += 1
                        apparent = max(0, int(info.st_size))
                        allocated = max(0, int(getattr(info, "st_blocks", 0)) * 512)
                        scanned_apparent_bytes += apparent
                        scanned_allocated_bytes += allocated
                        directory.children.append(UsageEntry(
                            name=child_name, path=child_path, is_directory=False,
                            apparent_bytes=apparent, allocated_bytes=allocated,
                            file_count=1,
                        ))
                        directory.apparent_bytes += apparent
                        directory.allocated_bytes += allocated
                        directory.file_count += 1
        except OSError as error:
            issues.append(ScanIssue(path, str(error)))
        finally:
            os.close(duplicate_fd)

        directory.children.sort(
            key=lambda child: (
                -child.allocated_bytes, -child.apparent_bytes, child.name.casefold()
            )
        )
        return directory

    try:
        result_root = walk(
            root_fd, root_real, os.path.basename(root_real) or root_real, root_mount_id,
        )
    finally:
        os.close(root_fd)
    if progress_callback is not None:
        progress_callback(scanned_files, scanned_dirs)
    if progress_detail_callback is not None:
        progress_detail_callback(scanned_files, scanned_dirs, entries_seen, root_real, scanned_apparent_bytes, scanned_allocated_bytes)
    return UsageScanResult(
        root=result_root, scanned_files=scanned_files,
        scanned_directories=scanned_dirs, skipped_mounts=sorted(set(skipped)),
        issues=issues, cancelled=cancelled, truncated=truncated,
        entries_seen=entries_seen, elapsed_seconds=max(0.0, time.monotonic() - started_at),
        symlink_count=symlink_count,
    )
