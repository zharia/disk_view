#!/usr/bin/env python3
"""Collect a local, read-only INC-009 filesystem acceptance snapshot.

The report may contain device paths, mount paths, filesystem UUIDs and Btrfs
subvolume names. It is written locally with mode 0600; it is never uploaded.
No mount, unmount, repair, balance, scrub, resize or other mutating command is
run. Execute from the repository root with:

    python scripts/inc009_host_audit.py --output inc009-host-evidence.json

Use --output - to write JSON to stdout instead.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def run_readonly(command: list[str], timeout: int = 12) -> dict[str, Any]:
    if shutil.which(command[0]) is None:
        return {"available": False, "error": f"{command[0]} is not installed"}
    try:
        result = subprocess.run(
            command, capture_output=True, text=True, timeout=timeout, check=False,
        )
    except subprocess.TimeoutExpired:
        return {"available": True, "error": f"command timed out after {timeout}s"}
    except OSError as error:
        return {"available": True, "error": str(error)}
    return {
        "available": True,
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


def collect() -> dict[str, Any]:
    report: dict[str, Any] = {
        "schema": "disk-view.inc009-host-evidence.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "host": {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "python": platform.python_version(),
        },
        "read_only": True,
        "privacy_note": (
            "Local evidence only. Contains device paths, mount paths, filesystem "
            "UUIDs and possibly Btrfs subvolume names. Review/redact before sharing."
        ),
        "commands": {},
        "application_inventory": {},
        "btrfs": {},
    }

    report["commands"]["lsblk"] = run_readonly([
        "lsblk", "--json", "--bytes", "--all", "--tree",
        "--output",
        "NAME,KNAME,PATH,TYPE,SIZE,FSTYPE,FSVER,LABEL,UUID,MOUNTPOINTS,"
        "PKNAME,MAJ:MIN,RO",
    ])
    report["commands"]["findmnt"] = run_readonly([
        "findmnt", "--json", "--list", "--output",
        "SOURCE,SOURCES,FSTYPE,TARGET,OPTIONS,FS-OPTIONS,UUID,FSROOT,ID,MAJ:MIN",
    ])
    try:
        report["commands"]["mountinfo"] = {
            "available": Path("/proc/self/mountinfo").is_file(),
            "content": Path("/proc/self/mountinfo").read_text(encoding="utf-8"),
        }
    except OSError as error:
        report["commands"]["mountinfo"] = {"available": False, "error": str(error)}

    try:
        from disk_view.disk_utils import DeviceManager

        manager = DeviceManager()
        refreshed = manager.refresh()
        capacity_updated = manager.refresh_filesystem_capacity()
        report["application_inventory"] = {
            "refresh_succeeded": bool(refreshed),
            "capacity_observations_updated": capacity_updated,
            "filesystems": [
                item.model_dump(mode="json") for item in manager.filesystems
            ],
            "nodes": [
                {
                    "id": node.id,
                    "name": node.name,
                    "path": node.path,
                    "node_type": node.node_type,
                    "filesystem_type": node.filesystem_type,
                    "filesystem_version": node.filesystem_version,
                    "filesystem_uuid": node.filesystem_uuid,
                    "filesystem_uuid_source": node.filesystem_uuid_source,
                    "mount_points": list(node.mount_points),
                    "capacity_issue": node.capacity_issue,
                }
                for node in manager.storage_nodes.values()
            ],
        }

        if shutil.which("btrfs"):
            for filesystem in manager.filesystems:
                if filesystem.filesystem_type.lower() != "btrfs":
                    continue
                target = next(iter(filesystem.mount_targets), None)
                if not target:
                    continue
                report["btrfs"][filesystem.identity] = {
                    "target": target,
                    "filesystem_show": run_readonly(
                        ["btrfs", "filesystem", "show", target]
                    ),
                    "subvolume_list_all": run_readonly(
                        ["btrfs", "subvolume", "list", "-a", target], timeout=30,
                    ),
                }
    except Exception as error:  # evidence should retain command output on app failure
        report["application_inventory"] = {
            "error": f"{type(error).__name__}: {error}",
        }

    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", default="inc009-host-evidence.json",
        help="report path, or '-' for stdout (default: %(default)s)",
    )
    args = parser.parse_args()
    payload = json.dumps(collect(), indent=2, ensure_ascii=False) + "\n"
    if args.output == "-":
        sys.stdout.write(payload)
        return 0

    destination = Path(args.output).expanduser()
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
    descriptor = os.open(destination, flags, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        stream.write(payload)
    try:
        os.chmod(destination, 0o600)
    except OSError:
        pass
    print(f"INC-009 evidence written locally: {destination}")
    print("Review/redact device paths, UUIDs and subvolume names before sharing.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
