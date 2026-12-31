"""Linux storage discovery and operations.

Inventory is read-only and structured: lsblk supplies the block graph, blkid
supplies filesystem signatures/identifiers, and findmnt supplies mount instances.
"""
import json
import math
import os
import re
import shutil
import stat
import subprocess
import threading
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Dict, List, Optional, Tuple

from .models import (
    BlockDevice, BtrfsSubvolumeInfo, DeviceHealth, FilesystemInfo, HealthMetric, MountInstance, PartitionInfo, StorageNode,
)


class DeviceManager:
    """Collect a loss-minimising view of Linux block, filesystem and mount layers."""

    MOUNT_ROOT = "/mnt"

    NON_FILESYSTEM_SIGNATURES = {
        "crypto_luks", "lvm2_member", "linux_raid_member",
        "isw_raid_member", "ddf_raid_member", "swap", "zfs_member",
    }
    NON_STORAGE_MOUNT_TYPES = {
        "proc", "sysfs", "devtmpfs", "devpts", "tmpfs", "cgroup", "cgroup2",
        "securityfs", "debugfs", "tracefs", "configfs", "pstore", "efivarfs",
        "mqueue", "hugetlbfs", "rpc_pipefs", "fusectl", "autofs",
        "binfmt_misc", "nsfs", "overlay",
    }

    LSBLK_COLUMNS = (
        "NAME,KNAME,PATH,TYPE,SIZE,PKNAME,MAJ:MIN,MODEL,VENDOR,SERIAL,TRAN,"
        "ROTA,RM,RO,FSTYPE,FSVER,LABEL,UUID,PARTLABEL,PARTUUID,PARTTYPE,"
        "PTTYPE,MOUNTPOINTS,FSSIZE,FSAVAIL,FSUSED,FSUSE%"
    )
    LSBLK_FALLBACK_COLUMNS = (
        "NAME,KNAME,PATH,TYPE,SIZE,PKNAME,MAJ:MIN,MODEL,TRAN,ROTA,RM,RO,"
        "FSTYPE,LABEL,UUID,MOUNTPOINT"
    )

    def __init__(self, runner=subprocess.run):
        self._runner = runner
        self._block_devices: List[BlockDevice] = []
        self._partitions: Dict[str, List[PartitionInfo]] = {}
        self._storage_nodes: Dict[str, StorageNode] = {}
        self._roots: List[str] = []
        self._filesystems: List[FilesystemInfo] = []
        self._mounts: List[MountInstance] = []
        self._last_error: Optional[str] = None
        self._capabilities: Dict[str, bool] = {}
        self._capability_lock = threading.Lock()
        self._warnings: List[str] = []
        self._refresh_lock = threading.Lock()
        self._health_lock = threading.Lock()
        self._health_cache: Dict[str, DeviceHealth] = {}
        self._health_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="disk-view-health")

    @property
    def block_devices(self): return self._block_devices
    @property
    def partitions(self): return self._partitions
    @property
    def storage_nodes(self): return self._storage_nodes
    @property
    def roots(self): return list(self._roots)
    @property
    def filesystems(self): return self._filesystems
    @property
    def mounts(self): return self._mounts
    @property
    def last_error(self): return self._last_error
    @property
    def capabilities(self):
        with self._capability_lock:
            return dict(self._capabilities)

    def _set_capability(self, name, available):
        with self._capability_lock:
            self._capabilities[name] = available

    @property
    def warnings(self): return list(self._warnings)

    def get_all_partitions(self, block): return self._partitions.get(block.name, [])
    def get_partitons_count(self, block): return len(self.get_all_partitions(block))

    @staticmethod
    def _human_bytes(value):
        return "N/A" if value is None else f"{value / (1024**3):,.1f} GiB"

    @staticmethod
    def _optional_int(value):
        if value in (None, "", "-", "null") or isinstance(value, bool):
            return None
        if isinstance(value, int):
            return value
        if isinstance(value, float):
            return int(value) if math.isfinite(value) and value.is_integer() else None
        text = str(value).strip()
        if not re.fullmatch(r"[+-]?\d+", text):
            return None
        try:
            return int(text)
        except (TypeError, ValueError):
            return None

    @classmethod
    def _optional_nonnegative_int(cls, value):
        parsed = cls._optional_int(value)
        return parsed if parsed is not None and parsed >= 0 else None

    @staticmethod
    def _optional_float(value):
        if value in (None, "", "-", "null"):
            return None
        try:
            parsed = float(str(value).rstrip("%"))
        except (TypeError, ValueError):
            return None
        return parsed if math.isfinite(parsed) else None

    @staticmethod
    def _optional_bool(value):
        if value in (None, "", "-", "null"):
            return None
        if isinstance(value, bool):
            return value
        normalized = str(value).strip().lower()
        if normalized in {"1", "yes", "true", "y"}:
            return True
        if normalized in {"0", "no", "false", "n"}:
            return False
        return None

    @classmethod
    def _optional_percent(cls, value):
        parsed = cls._optional_float(value)
        return parsed if parsed is not None and 0 <= parsed <= 100 else None

    @staticmethod
    def _as_list(value):
        if value in (None, "", "-"):
            return []
        if isinstance(value, list):
            return [str(item) for item in value if item not in (None, "", "-")]
        return [str(value)]

    @staticmethod
    def _decode_mount_path(path):
        return re.sub(r"\\([0-7]{3})", lambda match: chr(int(match.group(1), 8)), path)

    @staticmethod
    def _get_model_family(block_path: str) -> Optional[str]:
        """Optional SMART enrichment; deliberately not invoked during discovery."""
        try:
            result = subprocess.run(["smartctl", "-i", block_path], capture_output=True,
                                    text=True, timeout=2, check=False)
        except (OSError, subprocess.SubprocessError):
            return None
        if result.returncode:
            return None
        for line in result.stdout.splitlines():
            if "Model Family:" in line:
                return line.split(":", 1)[1].strip() or None
        return None

    def _run_readonly(self, args, timeout=8):
        return self._runner(args, capture_output=True, text=True, timeout=timeout, check=False)

    def _read_lsblk(self):
        errors = []
        attempts = [
            (self.LSBLK_COLUMNS, True),
            (self.LSBLK_FALLBACK_COLUMNS, True),
            (self.LSBLK_FALLBACK_COLUMNS, False),
        ]
        for columns, merge in attempts:
            try:
                command = ["lsblk", "--json", "--bytes", "--all", "--tree"]
                if merge:
                    command.append("--merge")
                result = self._run_readonly(command + ["--output", columns])
                if result.returncode == 0:
                    payload = json.loads(result.stdout or "{}")
                    if not isinstance(payload, dict) or not isinstance(payload.get("blockdevices"), list):
                        raise ValueError("lsblk JSON has no blockdevices array")
                    def validate_blockdevices(entries):
                        for entry in entries:
                            if not isinstance(entry, dict):
                                raise ValueError("lsblk blockdevice entry is not an object")
                            children = entry.get("children") or []
                            if not isinstance(children, list):
                                raise ValueError("lsblk children field is not an array")
                            validate_blockdevices(children)
                    validate_blockdevices(payload["blockdevices"])
                    self._set_capability("lsblk", True)
                    return payload
                errors.append((result.stderr or result.stdout or "lsblk failed").strip())
            except (OSError, subprocess.SubprocessError, ValueError, TypeError) as error:
                errors.append(str(error))
        self._set_capability("lsblk", False)
        raise RuntimeError("Unable to read block inventory: " + "; ".join(x for x in errors if x))

    def _read_blkid(self):
        """Read blkid export records without requiring sudo; failure is non-fatal."""
        try:
            result = self._run_readonly(["blkid", "--output", "export"], timeout=5)
            if result.returncode not in (0, 2):
                self._set_capability("blkid", False)
                self._warnings.append("blkid is unavailable or could not read device signatures; filesystem identifiers may be incomplete.")
                return {}
            self._set_capability("blkid", True)
            if result.returncode == 2:
                self._warnings.append("blkid returned a partial or ambiguous signature result.")
            records, current = {}, {}
            for line in (result.stdout or "").splitlines() + [""]:
                if not line.strip():
                    if current.get("DEVNAME"):
                        records[current["DEVNAME"]] = current
                    current = {}
                elif "=" in line:
                    key, value = line.split("=", 1)
                    current[key] = value
            return records
        except (OSError, subprocess.SubprocessError) as error:
            self._set_capability("blkid", False)
            self._warnings.append(f"blkid enrichment unavailable: {error}")
            return {}

    @staticmethod
    def _mount_option(options, name):
        for option in str(options or "").split(","):
            key, separator, value = option.partition("=")
            if separator and key == name:
                return value
        return ""

    def _read_mounts(self):
        """Read independent mount instances, retaining filesystem and Btrfs root metadata."""
        commands = [
            ["findmnt", "--json", "--list", "--output",
             "SOURCE,SOURCES,FSTYPE,TARGET,OPTIONS,FS-OPTIONS,UUID,FSROOT,ID,MAJ:MIN"],
            ["findmnt", "--json", "--list", "--output",
             "SOURCE,SOURCES,FSTYPE,TARGET,OPTIONS,UUID,FSROOT"],
        ]
        for command in commands:
            try:
                result = self._run_readonly(command, timeout=5)
                if result.returncode:
                    continue
                self._set_capability("findmnt", True)
                data = json.loads(result.stdout or "{}")
                if not isinstance(data, dict):
                    raise ValueError("findmnt JSON root is not an object")
                entries = data.get("filesystems")
                if not isinstance(entries, list):
                    raise ValueError("findmnt JSON has no filesystems array")
                def validate_entries(items):
                    for entry in items:
                        if not isinstance(entry, dict):
                            raise ValueError("findmnt filesystem entry is not an object")
                        children = entry.get("children") or []
                        if not isinstance(children, list):
                            raise ValueError("findmnt children field is not an array")
                        validate_entries(children)
                validate_entries(entries)
                mounts = []
                def visit(items):
                    for item in items:
                        target = item.get("target")
                        if target:
                            source = str(item.get("source") or "")
                            raw_sources = item.get("sources") or []
                            sources = self._as_list(raw_sources)
                            options = str(item.get("options") or "")
                            filesystem_options = str(item.get("fs-options") or "")
                            combined_options = ",".join(
                                value for value in (options, filesystem_options) if value
                            )
                            uuid = str(item.get("uuid") or "")
                            if not uuid and source.startswith("UUID="):
                                uuid = source[5:]
                            raw_id = self._optional_int(item.get("id"))
                            subvol_id = self._optional_int(self._mount_option(combined_options, "subvolid"))
                            root = str(item.get("fsroot") or "")
                            subvol_path = self._mount_option(combined_options, "subvol")
                            if not subvol_path and root.startswith("/") and str(item.get("fstype") or "").lower() == "btrfs":
                                subvol_path = root
                            identity = "uuid:" + uuid.lower() if uuid else ""
                            mounts.append(MountInstance(
                                source=source,
                                sources=sources or ([source] if source else []),
                                target=self._decode_mount_path(str(target)),
                                filesystem_type=str(item.get("fstype") or "unknown").lower(),
                                options=options,
                                filesystem_options=filesystem_options,
                                uuid=uuid,
                                filesystem_identity=identity,
                                mount_id=raw_id,
                                major_minor=str(item.get("maj:min") or ""),
                                filesystem_root=self._decode_mount_path(root),
                                subvolume_id=subvol_id,
                                subvolume_path=self._decode_mount_path(subvol_path),
                            ))
                        visit(item.get("children") or [])
                visit(entries)
                return mounts
            except (OSError, subprocess.SubprocessError, ValueError, TypeError):
                continue
        self._set_capability("findmnt", False)
        self._warnings.append("findmnt is unavailable or could not read the current mount namespace; mount details may be incomplete.")
        return []

    def _read_sysfs_edges(self, node):
        """Supplement lsblk's display tree with sysfs holder/slave relationships."""
        base = os.path.join("/sys/class/block", node.kernel_name or node.name)
        complete = True
        for relation, field in (("slaves", "backing_devices"), ("holders", "holders")):
            try:
                names = sorted(os.listdir(os.path.join(base, relation)))
            except OSError:
                names = []
                complete = False
            setattr(node, field, names)
        node.topology_complete = complete

    def _parse_nodes(self, payload, blkid_records):
        nodes: Dict[str, StorageNode] = {}
        nested_parent: Dict[str, str] = {}

        def visit(raw, parent_name=""):
            name = str(raw.get("name") or raw.get("kname") or raw.get("path") or "unknown")
            path = str(raw.get("path") or ("/dev/" + name if name else ""))
            kname = str(raw.get("kname") or name)
            major_minor = str(raw.get("maj:min") or "")
            identity = ("dev:" + major_minor) if major_minor else (path or "name:" + name)
            parent_name_value = str(raw.get("pkname") or parent_name or "")
            blk = blkid_records.get(path, {})
            def prefer(field, blkid_field):
                value = raw.get(field)
                return value if value not in (None, "", "-") else blk.get(blkid_field, "")
            mount_points = self._as_list(raw.get("mountpoints") or raw.get("mountpoint"))
            content_type = str(prefer("fstype", "TYPE") or "unknown").lower()
            content_uuid = str(prefer("uuid", "UUID") or "")
            uuid_source = (
                "lsblk" if raw.get("uuid") not in (None, "", "-")
                else "blkid" if blk.get("UUID") else "unknown"
            )
            is_signature = content_type in self.NON_FILESYSTEM_SIGNATURES
            node = StorageNode(
                id=identity, name=name, path=path, kernel_name=kname,
                node_type=str(raw.get("type") or "unknown").lower(),
                size=self._optional_nonnegative_int(raw.get("size")),
                parent_name=parent_name_value,
                model=str(raw.get("model") or ""),
                vendor=str(raw.get("vendor") or ""),
                serial=str(raw.get("serial") or ""),
                transport=str(raw.get("tran") or ""),
                rotational=self._optional_bool(raw.get("rota")),
                removable=self._optional_bool(raw.get("rm")),
                read_only=self._optional_bool(raw.get("ro")),
                major_minor=major_minor,
                filesystem_type=content_type,
                filesystem_version=str(prefer("fsver", "VERSION") or ""),
                filesystem_label=str(prefer("label", "LABEL") or ""),
                filesystem_uuid="" if is_signature else content_uuid,
                filesystem_uuid_source="unknown" if is_signature or not content_uuid else uuid_source,
                signature_uuid=content_uuid if is_signature else "",
                partition_label=str(prefer("partlabel", "PART_ENTRY_NAME") or ""),
                partition_uuid=str(prefer("partuuid", "PART_ENTRY_UUID") or ""),
                partition_type=str(prefer("parttype", "PART_ENTRY_TYPE") or ""),
                partition_table_type=str(prefer("pttype", "PTTYPE") or ""),
                mount_points=mount_points,
                filesystem_size=self._optional_int(raw.get("fssize")),
                filesystem_available=self._optional_int(raw.get("fsavail")),
                filesystem_used=self._optional_int(raw.get("fsused")),
                filesystem_use_percent=self._optional_percent(raw.get("fsuse%")),
            )
            existing = nodes.get(identity)
            if existing is None:
                nodes[identity] = node
            else:
                # A node may appear more than once in lsblk's merged N:M tree.
                for field in ("mount_points", "children"):
                    setattr(existing, field, list(dict.fromkeys(
                        getattr(existing, field) + getattr(node, field))))
                if existing.size is None and node.size is not None:
                    existing.size = node.size
                for field in (
                    "filesystem_type", "filesystem_version", "filesystem_label",
                    "filesystem_uuid", "filesystem_uuid_source", "signature_uuid",
                    "partition_label", "partition_uuid", "partition_type",
                    "partition_table_type", "filesystem_size", "filesystem_available",
                    "filesystem_used", "filesystem_use_percent",
                ):
                    current_value = getattr(existing, field)
                    incoming_value = getattr(node, field)
                    if current_value in (None, "", "unknown") and incoming_value not in (None, "", "unknown"):
                        setattr(existing, field, incoming_value)
                node = existing
            if parent_name_value:
                nested_parent.setdefault(identity, parent_name_value)
            for child in raw.get("children") or []:
                child_id = visit(child, name)
                if child_id not in node.children:
                    node.children.append(child_id)
            return identity

        for raw in payload.get("blockdevices") or []:
            visit(raw)

        by_name = {}
        for node in nodes.values():
            by_name[node.name] = node.id
            by_name[node.kernel_name] = node.id
            if node.path:
                by_name[node.path] = node.id
        for identity, parent_name in nested_parent.items():
            parent_id = by_name.get(parent_name) or by_name.get("/dev/" + parent_name)
            if parent_id and parent_id != identity:
                nodes[identity].parent_id = parent_id
                if identity not in nodes[parent_id].children:
                    nodes[parent_id].children.append(identity)
        for node in nodes.values():
            self._read_sysfs_edges(node)
        # Resolve sysfs names into the same stable IDs used by the graph.
        for node in nodes.values():
            node.backing_devices = [by_name.get(name, name) for name in node.backing_devices]
            node.holders = [by_name.get(name, name) for name in node.holders]
        return nodes

    def _reconcile_mounts(self, nodes, mounts):
        """Enrich mount and block records without resolving contradictory source aliases."""
        by_path, by_uuid, by_name = {}, {}, {}
        for node in nodes.values():
            if node.path:
                by_path[node.path] = node
            if node.filesystem_uuid:
                by_uuid.setdefault(node.filesystem_uuid.casefold(), []).append(node)
            by_name[node.name] = node
            by_name[node.kernel_name] = node

        # Build identity evidence across the complete mount snapshot before
        # mutating any StorageNode. Otherwise the first mount encountered can
        # lend its UUID to an unlabelled source that another mount identifies
        # as a different filesystem.
        node_mount_identities = {}
        for mount in mounts:
            identity = mount.filesystem_identity or (
                "uuid:" + mount.uuid.casefold() if mount.uuid else ""
            )
            if not identity:
                continue
            for source in mount.sources or ([mount.source] if mount.source else []):
                clean = source.split("[", 1)[0]
                if not clean:
                    continue
                matched = by_path.get(clean) or by_name.get(clean)
                if matched is not None:
                    node_mount_identities.setdefault(matched.id, set()).add(identity)

        for mount in mounts:
            candidates = mount.sources or ([mount.source] if mount.source else [])
            matched_nodes = {}
            ambiguous_sources = set()
            for source in candidates:
                clean = source.split("[", 1)[0]
                if not clean:
                    continue
                matched = by_path.get(clean) or by_name.get(clean)
                if matched is not None:
                    if (
                        len(node_mount_identities.get(matched.id, set())) > 1
                        and not matched.filesystem_uuid
                    ):
                        ambiguous_sources.add(clean)
                    else:
                        matched_nodes[matched.id] = matched
                elif clean.startswith("UUID="):
                    for candidate in by_uuid.get(clean[5:].casefold(), []):
                        matched_nodes[candidate.id] = candidate

            # UUID-based matching is independent, explicit evidence. It may
            # still identify members even when a source alias is ambiguous.
            if mount.uuid:
                for candidate in by_uuid.get(mount.uuid.casefold(), []):
                    matched_nodes[candidate.id] = candidate

            if ambiguous_sources:
                self._warnings.append(
                    f"Ambiguous mount source for {mount.target}: source aliases "
                    f"assert multiple filesystem identities; no block-node relationship "
                    f"was inferred from {', '.join(sorted(ambiguous_sources))}."
                )

            for matched in matched_nodes.values():
                if mount.uuid and matched.filesystem_uuid and (
                    mount.uuid.casefold() != matched.filesystem_uuid.casefold()
                ):
                    self._warnings.append(
                        f"Filesystem UUID conflict for mount {mount.target}: "
                        f"findmnt reports {mount.uuid}, while {matched.path} reports "
                        f"{matched.filesystem_uuid}; the relationship was not reconciled."
                    )
                    continue
                if not mount.uuid:
                    mount.uuid = matched.filesystem_uuid
                elif not matched.filesystem_uuid:
                    # Only enrich a block node where its source identity is
                    # unambiguous across the complete mount snapshot.
                    matched.filesystem_uuid = mount.uuid
                    matched.filesystem_uuid_source = "findmnt"
                if mount.target not in matched.mount_points:
                    matched.mount_points.append(mount.target)
                if matched.filesystem_type == "unknown":
                    matched.filesystem_type = mount.filesystem_type.lower()

            if mount.uuid:
                mount.filesystem_identity = "uuid:" + mount.uuid.casefold()
            elif matched_nodes:
                identities = {
                    node.filesystem_uuid.casefold()
                    for node in matched_nodes.values() if node.filesystem_uuid
                }
                if len(identities) == 1:
                    mount.uuid = next(iter(identities))
                    mount.filesystem_identity = "uuid:" + mount.uuid
                elif len(matched_nodes) == 1:
                    node = next(iter(matched_nodes.values()))
                    mount.filesystem_identity = "source:" + (node.path or node.id)

    def _build_filesystems(self, nodes, mounts):
        """Build filesystem records by canonical identity, retaining all mount/member edges."""
        filesystems = {}
        node_filesystems = {}
        mount_identities_by_source = {}
        for mount in mounts:
            mount_identity = mount.filesystem_identity or (
                "uuid:" + mount.uuid.lower() if mount.uuid else ""
            )
            if not mount_identity:
                continue
            for source in mount.sources or ([mount.source] if mount.source else []):
                clean = source.split("[", 1)[0]
                if clean:
                    mount_identities_by_source.setdefault(clean, set()).add(mount_identity)
        ambiguous_node_ids = set()
        node_mount_identities = {}
        for node in nodes.values():
            aliases = {value for value in (node.path, node.name, node.kernel_name) if value}
            identities = set().union(*(
                mount_identities_by_source.get(alias, set()) for alias in aliases
            )) if aliases else set()
            node_mount_identities[node.id] = identities
            if not node.filesystem_uuid and len(identities) > 1:
                ambiguous_node_ids.add(node.id)

        for node in nodes.values():
            fstype = (node.filesystem_type or "unknown").lower()
            if fstype in self.NON_FILESYSTEM_SIGNATURES:
                continue
            uuid = (node.filesystem_uuid or "").strip()
            if fstype in ("", "unknown") and not uuid and not node.mount_points:
                continue
            # When mount records for any alias of one source assert different
            # identities, an unlabelled block signature cannot disambiguate
            # them. Keep the mounts separate rather than inventing a source
            # identity and attaching the block node to it.
            if node.id in ambiguous_node_ids:
                continue
            identities = node_mount_identities[node.id]
            identity = (
                "uuid:" + uuid.lower() if uuid
                else next(iter(identities)) if identities
                else "source:" + (node.path or node.id)
            )
            node_filesystems[node.id] = identity
            current = filesystems.get(identity)
            if current is None:
                current = FilesystemInfo(
                    identity=identity,
                    identity_source=(
                        node.filesystem_uuid_source if uuid and node.filesystem_uuid_source != "unknown"
                        else "uuid" if uuid else "block-source"
                    ),
                    identity_sources=([
                        node.filesystem_uuid_source if node.filesystem_uuid_source != "unknown" else "uuid"
                    ] if uuid else ["block-source"]),
                    source=node.path, sources=[], member_node_ids=[],
                    filesystem_type=fstype, version=node.filesystem_version,
                    label=node.filesystem_label, uuid=uuid,
                    size=node.filesystem_size, used=node.filesystem_used,
                    available=node.filesystem_available,
                )
                filesystems[identity] = current
            if node.path and node.path not in current.sources:
                current.sources.append(node.path)
            node_uuid_source = (
                node.filesystem_uuid_source if node.filesystem_uuid_source != "unknown"
                else "uuid" if node.filesystem_uuid else ""
            )
            if node_uuid_source and node_uuid_source not in current.identity_sources:
                current.identity_sources.append(node_uuid_source)
            if node.id not in current.member_node_ids:
                current.member_node_ids.append(node.id)
            if current.filesystem_type == "unknown" and fstype != "unknown":
                current.filesystem_type = fstype
            if current.size is None and node.filesystem_size is not None:
                current.size, current.used, current.available = (
                    node.filesystem_size, node.filesystem_used, node.filesystem_available
                )

        for mount in mounts:
            if (
                mount.filesystem_type.lower() in self.NON_STORAGE_MOUNT_TYPES
                and not mount.uuid
            ):
                continue
            identity = mount.filesystem_identity
            if not identity and mount.uuid:
                identity = "uuid:" + mount.uuid.lower()
            if not identity:
                candidates = [
                    node_filesystems[node.id] for node in nodes.values()
                    if any(source.split("[", 1)[0] in {node.path, node.name, node.kernel_name}
                           for source in (mount.sources or ([mount.source] if mount.source else [])))
                ]
                identity = candidates[0] if candidates and len(set(candidates)) == 1 else ""
            if not identity:
                # Do not merge mounts solely because their major:minor or target matches.
                source = (mount.source or (mount.sources[0] if mount.sources else "")).split("[", 1)[0]
                if source:
                    identity = "source:" + source
                else:
                    continue
            current = filesystems.get(identity)
            if current is None:
                current = FilesystemInfo(
                    identity=identity,
                    identity_source="findmnt" if mount.uuid else "mount-source",
                    identity_sources=["findmnt"] if mount.uuid else ["mount-source"],
                    source=mount.source, sources=list(mount.sources),
                    filesystem_type=mount.filesystem_type.lower(), uuid=mount.uuid,
                )
                filesystems[identity] = current
            if mount.uuid:
                if not current.uuid:
                    current.uuid = mount.uuid
                if current.identity_source in ("block-source", "mount-source", "inferred"):
                    current.identity_source = "findmnt"
                    current.identity_sources = [
                        source for source in current.identity_sources
                        if source not in ("block-source", "mount-source", "inferred")
                    ]
                if "findmnt" not in current.identity_sources:
                    current.identity_sources.append("findmnt")
            current.mounts.append(mount)
            if mount.target not in current.mount_targets:
                current.mount_targets.append(mount.target)
            # Preserve the many-to-many relationship: the same block node may
            # be reported as a source for more than one independently
            # mount-confirmed filesystem. Never collapse this edge into the
            # single node_filesystems lookup used for fallback identity.
            source_values = mount.sources or ([mount.source] if mount.source else [])
            for source in source_values:
                clean = source.split("[", 1)[0]
                if clean and clean not in current.sources:
                    current.sources.append(clean)
                source_identities = mount_identities_by_source.get(clean, set())
                source_is_ambiguous = len(source_identities) > 1
                matched_nodes = [] if source_is_ambiguous else [
                    node for node in nodes.values() if node.id not in ambiguous_node_ids
                    if clean in {node.path, node.name, node.kernel_name}
                    or (
                        clean.startswith("UUID=") and node.filesystem_uuid
                        and clean[5:].casefold() == node.filesystem_uuid.casefold()
                    )
                ]
                for member in matched_nodes:
                    # A mount source is not sufficient to override a
                    # contradictory filesystem signature on that block node.
                    if (
                        mount.uuid and member.filesystem_uuid
                        and mount.uuid.casefold() != member.filesystem_uuid.casefold()
                    ):
                        continue
                    if member.id not in current.member_node_ids:
                        current.member_node_ids.append(member.id)
            if mount.filesystem_type != "unknown" and current.filesystem_type == "unknown":
                current.filesystem_type = mount.filesystem_type.lower()
            if mount.filesystem_type.lower() == "btrfs":
                sub_id = mount.subvolume_id
                sub_path = mount.subvolume_path or mount.filesystem_root
                if sub_id is not None:
                    sub_identity = f"{identity}:subvol:{sub_id}"
                elif sub_path:
                    sub_identity = f"{identity}:root:{sub_path}"
                else:
                    sub_identity = ""
                if sub_identity:
                    subvolumes = {item.identity: item for item in current.subvolumes}
                    subvolume = subvolumes.get(sub_identity)
                    if subvolume is None:
                        subvolume = BtrfsSubvolumeInfo(
                            identity=sub_identity, subvolume_id=sub_id, path=sub_path,
                        )
                        current.subvolumes.append(subvolume)
                    if mount.target not in subvolume.mount_targets:
                        subvolume.mount_targets.append(mount.target)
                    subvolume.mounted = True

        # findmnt may be absent while lsblk still reports usable mount points.
        # Preserve those roots as mount instances so the filesystem navigator
        # remains useful. These fallback records deliberately carry no mount
        # ID or subvolume ID: the scanner must obtain those from mountinfo, and
        # must keep Btrfs boundaries when that evidence is unavailable.
        if not mounts:
            for filesystem in filesystems.values():
                for member_id in filesystem.member_node_ids:
                    member = nodes.get(member_id)
                    if member is None:
                        continue
                    for target in member.mount_points:
                        if target in filesystem.mount_targets:
                            continue
                        filesystem.mounts.append(MountInstance(
                            source=member.path or member.name,
                            sources=[member.path or member.name],
                            target=target,
                            filesystem_type=filesystem.filesystem_type,
                            uuid=filesystem.uuid,
                            filesystem_identity=filesystem.identity,
                        ))
                        filesystem.mount_targets.append(target)
        return list(filesystems.values())

    def _discover_btrfs_subvolumes(self, filesystems):
        """Optionally list unmounted Btrfs subvolumes using the read-only CLI."""
        attempted = False
        available = False
        for filesystem in filesystems:
            if filesystem.filesystem_type.lower() != "btrfs" or not filesystem.mount_targets:
                continue
            attempted = True
            target = next((
                mount.target for mount in filesystem.mounts
                if mount.subvolume_id == 5
            ), filesystem.mount_targets[0])
            try:
                result = self._run_readonly(
                    ["btrfs", "subvolume", "list", "-a", target], timeout=3,
                )
            except (OSError, subprocess.SubprocessError):
                continue
            if result.returncode:
                continue
            available = True
            known = {item.subvolume_id: item for item in filesystem.subvolumes
                     if item.subvolume_id is not None}
            for line in (result.stdout or "").splitlines():
                match = re.search(r"\bID\s+(\d+).*?\bpath\s+(.+?)\s*$", line)
                if not match:
                    continue
                subvolume_id = self._optional_int(match.group(1))
                path = match.group(2).strip()
                if subvolume_id is None:
                    continue
                existing = known.get(subvolume_id)
                if existing is None:
                    normalised_path = path.strip("/")
                    existing = next((
                        item for item in filesystem.subvolumes
                        if item.path.strip("/") == normalised_path
                    ), None)
                if existing is not None:
                    existing.subvolume_id = subvolume_id
                    existing.identity = f"{filesystem.identity}:subvol:{subvolume_id}"
                    if not existing.path:
                        existing.path = path
                    existing.mounted = bool(existing.mounted or existing.mount_targets)
                    known[subvolume_id] = existing
                    continue
                filesystem.subvolumes.append(BtrfsSubvolumeInfo(
                    identity=f"{filesystem.identity}:subvol:{subvolume_id}",
                    subvolume_id=subvolume_id, path=path, mounted=False,
                ))
                known[subvolume_id] = filesystem.subvolumes[-1]
        if attempted:
            self._set_capability("btrfs_subvolume_list", available)

    def _partition_from_node(self, node, root_name):
        total = node.filesystem_size
        used = node.filesystem_used
        available = node.filesystem_available
        warning = node.capacity_issue or ""
        free = None

        if total is not None and total < 0:
            warning = "Filesystem total capacity is negative; capacity is unavailable."
            total = None
        if used is not None and used < 0:
            warning = "Filesystem used capacity is negative; capacity is unavailable."
        elif total is not None and used is not None:
            if used > total:
                warning = "Filesystem used capacity exceeds total capacity; capacity is unavailable."
            else:
                free = total - used
        if available is not None and (
            available < 0 or (free is not None and available > free)
            or (total is not None and available > total)
        ):
            warning = "Filesystem available capacity is inconsistent with total/free capacity."
            available = None
        # Do not independently sample statvfs here. Inventory construction can
        # create several legacy PartitionInfo projections for one filesystem;
        # sampling each projection would duplicate work and could report
        # contradictory values for stacked or repeated mount instances.
        # DeviceManager.refresh_filesystem_capacity owns the single canonical
        # filesystem observation and propagates it to these projections.
        points = list(node.mount_points)
        return PartitionInfo(
            name=node.name, path=node.path, type=node.filesystem_type,
            part_name=node.partition_label, label=node.filesystem_label,
            uuid=node.filesystem_uuid, signature_uuid=node.signature_uuid, disk_parent=root_name,
            size=node.size, size_str=self._human_bytes(node.size),
            filesystem_size=total, free_size=free, available_size=available,
            free_size_str=self._human_bytes(free), capacity_issue=warning,
            mount_points=points, mount_point=points[0] if points else "", node_id=node.id,
            parent_id=node.parent_id, parent_name=node.parent_name,
            backing_devices=node.backing_devices,
            holders=node.holders, node_type=node.node_type,
            partition_uuid=node.partition_uuid, partition_type=node.partition_type,
            filesystem_version=node.filesystem_version, vendor=node.vendor,
            model=node.model, serial=node.serial, transport=node.transport, major_minor=node.major_minor,
        )

    def _refresh_structured(self):
        with self._capability_lock:
            self._capabilities = {}
        self._warnings = []
        payload = self._read_lsblk()
        blkid_records = self._read_blkid()
        mounts = self._read_mounts()
        nodes = self._parse_nodes(payload, blkid_records)
        self._reconcile_mounts(nodes, mounts)

        roots = [node for node in nodes.values() if not node.parent_id]
        roots.sort(key=lambda item: item.name)
        devices, partitions = [], {}
        def descendants(root):
            result, seen = [], set()
            def walk(identity):
                for child_id in nodes[identity].children:
                    if child_id in seen or child_id not in nodes:
                        continue
                    seen.add(child_id)
                    result.append(nodes[child_id])
                    walk(child_id)
            walk(root.id)
            # Include PKNAME-linked nodes omitted from a partial lsblk tree.
            changed = True
            while changed:
                changed = False
                for candidate in nodes.values():
                    if candidate.id not in seen and candidate.parent_id in seen:
                        seen.add(candidate.id)
                        result.append(candidate)
                        changed = True
            return result

        for root in roots:
            media_type = (
                "NVME" if root.transport.lower() == "nvme" else
                "SSD" if root.rotational is False else
                "HDD" if root.rotational is True else root.node_type.upper()
            )
            devices.append(BlockDevice(
                name=root.name, path=root.path, type=media_type, node_type=root.node_type,
                model=root.model or "Unknown", size=root.size,
                size_str=self._human_bytes(root.size), identity=root.id,
                transport=root.transport, vendor=root.vendor, serial=root.serial,
                rotational=root.rotational, removable=root.removable,
                read_only=root.read_only,
            ))
            partitions[root.name] = [
                self._partition_from_node(node, root.name)
                for node in descendants(root)
            ]
            # A top-level loop/mapper/RAID node can itself carry a filesystem.
            if root.filesystem_type != "unknown" or root.mount_points:
                partitions[root.name].insert(0, self._partition_from_node(root, root.name))

        self._storage_nodes = nodes
        self._roots = [root.id for root in roots]
        self._block_devices = devices
        self._partitions = partitions
        self._mounts = mounts
        self._filesystems = self._build_filesystems(nodes, mounts)
        with self._health_lock:
            self._health_cache = {
                key: value for key, value in self._health_cache.items()
                if key in nodes and value.path == nodes[key].path
            }
        self._last_error = None

    def refresh(self):
        """Atomically replace the current snapshot only after a successful lsblk parse."""
        with self._refresh_lock:
            try:
                self._refresh_structured()
            except (OSError, subprocess.SubprocessError, RuntimeError, ValueError, TypeError) as error:
                self._last_error = str(error)
                # Retain the last known-good snapshot; callers can surface last_error.
                return False
            return True

    def discover_filesystem_subvolumes(self):
        """Lazily enrich Btrfs records with optional read-only subvolume listing."""
        with self._refresh_lock:
            self._discover_btrfs_subvolumes(self._filesystems)
            return self._filesystems

    def refresh_filesystem_capacity(self):
        """Refresh each canonical mounted filesystem once via statvfs."""
        updated = 0
        with self._refresh_lock:
            sampled = set()
            covered_node_ids = set()
            mounted_memberships = {
                member_id: [
                    filesystem for filesystem in self._filesystems
                    if member_id in filesystem.member_node_ids
                ]
                for member_id in self._storage_nodes
            }
            ambiguous_member_ids = {
                member_id for member_id, memberships in mounted_memberships.items()
                if len(memberships) > 1
            }
            # Filesystem records are authoritative for mount identity. In
            # particular, a mounted filesystem need not have a currently
            # resolved block-node member (remote, device-mapper or incomplete
            # inventory), and one block node may participate in more than one
            # mount-confirmed filesystem relationship.
            for filesystem in self._filesystems:
                covered_node_ids.update(filesystem.member_node_ids)
                for member_id in filesystem.member_node_ids:
                    member = self._storage_nodes.get(member_id)
                    if member is not None:
                        member.filesystem_size = None
                        member.filesystem_used = None
                        member.filesystem_available = None
                        member.filesystem_use_percent = None
                        member.capacity_issue = "Capacity has not been refreshed successfully."
                        for partitions in self._partitions.values():
                            for partition in partitions:
                                if partition.path == member.path:
                                    partition.filesystem_size = None
                                    partition.free_size = None
                                    partition.available_size = None
                                    partition.free_size_str = "N/A"
                                    partition.capacity_issue = (
                                        "Capacity has not been refreshed successfully."
                                    )
                # Clear the prior observation before sampling. A failed refresh
                # must never leave yesterday's capacity looking current.
                filesystem.size = None
                filesystem.used = None
                filesystem.available = None
                filesystem.capacity_issue = ""
                targets = list(dict.fromkeys(
                    list(filesystem.mount_targets)
                    + [mount.target for mount in filesystem.mounts]
                ))
                if not targets:
                    # Preserve the lsblk-only compatibility path when a
                    # canonical filesystem record exists but findmnt did not
                    # contribute mount instances. Do not choose a target from
                    # a block node with ambiguous filesystem membership.
                    for member_id in filesystem.member_node_ids:
                        if member_id in ambiguous_member_ids:
                            continue
                        member = self._storage_nodes.get(member_id)
                        if member is not None:
                            targets.extend(member.mount_points)
                    targets = list(dict.fromkeys(targets))
                if not targets:
                    filesystem.capacity_issue = "No mounted target is available for a capacity observation."
                    for member_id in filesystem.member_node_ids:
                        member = self._storage_nodes.get(member_id)
                        if member is not None and member_id not in ambiguous_member_ids:
                            member.capacity_issue = filesystem.capacity_issue
                            for partitions in self._partitions.values():
                                for partition in partitions:
                                    if partition.path == member.path:
                                        partition.capacity_issue = filesystem.capacity_issue
                    continue
                stats = None
                failures = []
                for target in targets:
                    try:
                        stats = os.statvfs(target)
                        break
                    except OSError as error:
                        failures.append(f"{target}: {error.strerror or error}")
                if stats is None:
                    filesystem.capacity_issue = (
                        "Capacity unavailable; all known mount targets failed: "
                        + "; ".join(failures)
                    )
                    for member_id in filesystem.member_node_ids:
                        member = self._storage_nodes.get(member_id)
                        if member is not None and member_id not in ambiguous_member_ids:
                            member.capacity_issue = filesystem.capacity_issue
                            for partitions in self._partitions.values():
                                for partition in partitions:
                                    if partition.path == member.path:
                                        partition.capacity_issue = filesystem.capacity_issue
                    continue
                block_bytes = stats.f_frsize or stats.f_bsize
                total = stats.f_blocks * block_bytes
                free = stats.f_bfree * block_bytes
                available = stats.f_bavail * block_bytes
                if (
                    block_bytes <= 0 or total <= 0 or free < 0
                    or available < 0 or free > total or available > free
                ):
                    filesystem.capacity_issue = (
                        "Capacity unavailable; statvfs returned inconsistent values."
                    )
                    for member_id in filesystem.member_node_ids:
                        member = self._storage_nodes.get(member_id)
                        if member is not None and member_id not in ambiguous_member_ids:
                            member.capacity_issue = filesystem.capacity_issue
                            for partitions in self._partitions.values():
                                for partition in partitions:
                                    if partition.path == member.path:
                                        partition.capacity_issue = filesystem.capacity_issue
                    continue
                used = total - free
                filesystem.size = total
                filesystem.used = used
                filesystem.available = available
                sampled.add(filesystem.identity)
                for member_id in filesystem.member_node_ids:
                    member = self._storage_nodes.get(member_id)
                    if member is None or member_id in ambiguous_member_ids:
                        continue
                    member.filesystem_size = total
                    member.filesystem_used = used
                    member.filesystem_available = available
                    member.filesystem_use_percent = (used / total) * 100
                    member.capacity_issue = ""
                    updated += 1
                    for partitions in self._partitions.values():
                        for partition in partitions:
                            if partition.path == member.path:
                                partition.filesystem_size = total
                                partition.free_size = free
                                partition.available_size = available
                                partition.capacity_issue = ""
                                partition.free_size_str = self._human_bytes(free)

            # A block node with multiple mount-confirmed filesystem identities
            # cannot expose one truthful filesystem-capacity value. Keep the
            # per-filesystem observations above, but invalidate the legacy
            # single-value block/partition projections rather than allowing
            # whichever filesystem was visited last to win.
            for member_id in ambiguous_member_ids:
                member = self._storage_nodes.get(member_id)
                if member is None:
                    continue
                member.filesystem_size = None
                member.filesystem_used = None
                member.filesystem_available = None
                member.filesystem_use_percent = None
                member.capacity_issue = (
                    "This block node is associated with multiple filesystem identities; "
                    "inspect the filesystem navigator for per-filesystem capacity."
                )
                for partitions in self._partitions.values():
                    for partition in partitions:
                        if partition.path == member.path:
                            partition.filesystem_size = None
                            partition.free_size = None
                            partition.available_size = None
                            partition.free_size_str = "N/A"
                            partition.capacity_issue = (
                                "This block node is associated with multiple filesystem identities; "
                                "inspect the filesystem navigator for per-filesystem capacity."
                            )

            # Compatibility fallback for mounted block nodes not represented
            # by a filesystem record. This is deliberately keyed by UUID or
            # node identity and cannot merge unrelated unknown filesystems.
            for node in self._storage_nodes.values():
                if node.id in covered_node_ids or not node.mount_points:
                    continue
                node.filesystem_size = None
                node.filesystem_used = None
                node.filesystem_available = None
                node.filesystem_use_percent = None
                node.capacity_issue = "Capacity has not been refreshed successfully."
                for partitions in self._partitions.values():
                    for partition in partitions:
                        if partition.path == node.path:
                            partition.filesystem_size = None
                            partition.free_size = None
                            partition.available_size = None
                            partition.free_size_str = "N/A"
                            partition.capacity_issue = (
                                "Capacity has not been refreshed successfully."
                            )
                identity = (
                    "uuid:" + node.filesystem_uuid.casefold()
                    if node.filesystem_uuid else f"node:{node.id}"
                )
                if identity in sampled:
                    continue
                stats = None
                for target in node.mount_points:
                    try:
                        stats = os.statvfs(target)
                        break
                    except OSError:
                        continue
                if stats is None:
                    node.capacity_issue = "Capacity unavailable; all known mount targets failed."
                    continue
                block_bytes = stats.f_frsize or stats.f_bsize
                total = stats.f_blocks * block_bytes
                free = stats.f_bfree * block_bytes
                available = stats.f_bavail * block_bytes
                if (
                    block_bytes <= 0 or total <= 0 or free < 0
                    or available < 0 or free > total or available > free
                ):
                    node.capacity_issue = "Capacity unavailable; statvfs returned inconsistent values."
                    continue
                used = total - free
                sampled.add(identity)
                node.filesystem_size = total
                node.filesystem_used = used
                node.filesystem_available = available
                node.filesystem_use_percent = (used / total) * 100
                node.capacity_issue = ""
                updated += 1
                for partitions in self._partitions.values():
                    for partition in partitions:
                        if partition.path == node.path:
                            partition.filesystem_size = total
                            partition.free_size = free
                            partition.available_size = available
                            partition.capacity_issue = ""
                            partition.free_size_str = self._human_bytes(free)
        return updated

    def read_io_metrics(self, sysfs_root="/sys/class/block"):
        """Read cumulative block counters from sysfs without issuing device I/O.

        Linux sector counters use fixed 512-byte units. The returned tuple is
        (read_bytes, write_bytes, read_ops, write_ops, read_ms, write_ms,
        busy_ms, weighted_io_ms). Missing,
        malformed or disappearing devices are omitted, never treated as zero.
        """
        metrics = {}
        for identity, node in list(self._storage_nodes.items()):
            kernel_name = node.kernel_name or node.name
            if not re.fullmatch(r"[A-Za-z0-9._!+-]+", kernel_name or ""):
                continue
            stat_path = os.path.join(sysfs_root, kernel_name, "stat")
            try:
                with open(stat_path, "r", encoding="ascii") as stream:
                    fields = stream.read().split()
                if len(fields) < 11:
                    continue
                read_ops, sectors_read = int(fields[0]), int(fields[2])
                read_ms = int(fields[3])
                write_ops, sectors_written = int(fields[4]), int(fields[6])
                write_ms = int(fields[7])
                busy_ms, weighted_io_ms = int(fields[9]), int(fields[10])
                if min(
                    read_ops, sectors_read, read_ms, write_ops, sectors_written,
                    write_ms, busy_ms, weighted_io_ms,
                ) < 0:
                    continue
            except (OSError, ValueError):
                continue
            metrics[identity] = (
                sectors_read * 512, sectors_written * 512,
                read_ops, write_ops, read_ms, write_ms, busy_ms, weighted_io_ms,
            )
        return metrics

    def read_io_counters(self, sysfs_root="/sys/class/block"):
        """Compatibility view of cumulative read/write byte counters."""
        return {
            identity: (values[0], values[1])
            for identity, values in self.read_io_metrics(sysfs_root).items()
        }

    def _mount_targets(self, path):
        try:
            result = self._run_readonly([
                "findmnt", "--json", "--source", path, "--output", "TARGET",
            ], timeout=3)
            if result.returncode:
                return []
            data = json.loads(result.stdout or "{}")
            targets = []
            def collect(entries):
                for item in entries:
                    if item.get("target"):
                        targets.append(self._decode_mount_path(str(item["target"])))
                    collect(item.get("children") or [])
            collect(data.get("filesystems") or [])
            return list(dict.fromkeys(targets))
        except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
            return []

    def _fetch_partitions(self, disk_name):
        return list(self._partitions.get(disk_name, []))

    def refresh_partition_info(self, part):
        if not self.refresh():
            return False
        for updated in self._fetch_partitions(part.disk_parent):
            if updated.path == part.path or (part.node_id and updated.node_id == part.node_id):
                for field in (
                    "type", "label", "uuid", "mount_point", "mount_points",
                    "filesystem_size", "free_size", "available_size", "free_size_str", "capacity_issue",
                    "filesystem_version", "partition_uuid", "partition_type", "signature_uuid",
                ):
                    setattr(part, field, getattr(updated, field))
                return True
        part.set_mount_points([])
        part.filesystem_size = part.free_size = part.available_size = None
        part.free_size_str = "N/A"
        return True

    @staticmethod
    def _error_message(error):
        if isinstance(error, subprocess.CalledProcessError):
            detail = (error.stderr or error.stdout or "").strip()
            return detail or f"Command failed with exit code {error.returncode}."
        if isinstance(error, subprocess.TimeoutExpired):
            return f"Command timed out: {error.cmd}"
        return str(error)


    def _store_health(self, health):
        current = self._storage_nodes.get(health.device_id)
        if current is not None and current.path == health.path:
            with self._health_lock:
                self._health_cache[health.device_id] = health
        return health

    @staticmethod
    def _health_metric(name, value, unit="", meaning="", source=""):
        return HealthMetric(name=name, value=value, unit=unit, meaning=meaning, source=source)

    def collect_health(self, node_id: str) -> DeviceHealth:
        """Collect optional read-only health data; never called by inventory refresh."""
        node = self._storage_nodes.get(node_id)
        if node is None:
            raise KeyError(f"Unknown storage node: {node_id}")
        device_class = "nvme" if node.transport.lower() == "nvme" or node.name.lower().startswith("nvme") else "ata-or-other"
        nvme_available = bool(shutil.which("nvme"))
        smartctl_available = bool(shutil.which("smartctl"))
        self._set_capability("nvme", nvme_available)
        self._set_capability("smartctl", smartctl_available)
        if device_class == "nvme" and nvme_available:
            try:
                result = self._run_readonly(
                    ["nvme", "smart-log", node.path, "--output-format=json"], timeout=5)
                payload = json.loads(result.stdout or "{}")
                if result.returncode == 0:
                    metrics = []
                    definitions = [
                        ("critical_warning", "bitfield", "NVMe critical warning flags"),
                        ("temperature", "kelvin", "Controller temperature as reported by NVMe"),
                        ("available_spare", "%", "Remaining spare capacity"),
                        ("available_spare_threshold", "%", "Spare capacity warning threshold"),
                        ("percentage_used", "%", "Estimated endurance consumed; not filesystem usage"),
                        ("media_errors", "count", "Uncorrectable media/data integrity errors"),
                        ("num_err_log_entries", "count", "NVMe error information log entries"),
                        ("power_on_hours", "hours", "Accumulated controller power-on time"),
                        ("unsafe_shutdowns", "count", "Unexpected power-loss shutdowns"),
                        ("data_units_written", "data units", "Host data units written"),
                    ]
                    for key, unit, meaning in definitions:
                        value = payload.get(key)
                        if value is not None:
                            metrics.append(self._health_metric(key, value, unit, meaning, "nvme-cli"))
                    critical_warning = payload.get("critical_warning")
                    warning = int(critical_warning or 0) != 0
                    spare = payload.get("available_spare")
                    threshold = payload.get("available_spare_threshold")
                    percentage_used = payload.get("percentage_used")
                    if spare is not None and threshold is not None and float(spare) < float(threshold):
                        warning = True
                    if percentage_used is not None and float(percentage_used) >= 100:
                        warning = True
                    status = "warning" if warning else (
                        "healthy" if critical_warning is not None and metrics else "unknown")
                    health = DeviceHealth(
                        device_id=node.id, path=node.path, device_class=device_class,
                        source="nvme-cli", status=status,
                        metrics=metrics,
                    )
                    self._store_health(health)
                    return health
            except (OSError, subprocess.SubprocessError, ValueError, TypeError):
                pass

        if smartctl_available:
            try:
                result = self._run_readonly(["smartctl", "--json", "-a", node.path], timeout=5)
                payload = json.loads(result.stdout or "{}")
                if payload:
                    metrics = []
                    smart_status = (payload.get("smart_status") or {}).get("passed")
                    temperature = (payload.get("temperature") or {}).get("current")
                    if temperature is not None:
                        metrics.append(self._health_metric(
                            "temperature", temperature, "°C", "Current device temperature", "smartctl"))
                    power = (payload.get("power_on_time") or {}).get("hours")
                    if power is not None:
                        metrics.append(self._health_metric(
                            "power_on_hours", power, "hours", "Accumulated power-on time", "smartctl"))
                    for attribute in (payload.get("ata_smart_attributes") or {}).get("table", []):
                        name = attribute.get("name")
                        raw = attribute.get("raw", {}).get("value")
                        if name and isinstance(raw, (str, int, float, bool)):
                            metrics.append(self._health_metric(
                                str(name), raw, "", "Raw ATA SMART attribute value", "smartctl"))
                    nvme_log = payload.get("nvme_smart_health_information_log")
                    if isinstance(nvme_log, dict):
                        for key, value in nvme_log.items():
                            if isinstance(value, (str, int, float, bool)):
                                metrics.append(self._health_metric(
                                    key, value, "", "NVMe health-log field", "smartctl"))
                    status = ("healthy" if result.returncode == 0 else "warning") if smart_status is True else (
                        "failed" if smart_status is False else "unknown")
                    if result.returncode not in (0, 2) and not metrics:
                        status = "unavailable"
                    health = DeviceHealth(
                        device_id=node.id, path=node.path, device_class=device_class,
                        source="smartctl", status=status, metrics=metrics,
                        error="" if metrics or smart_status is not None else "SMART data unavailable",
                    )
                    self._store_health(health)
                    return health
            except (OSError, subprocess.SubprocessError, ValueError, TypeError):
                pass

        health = DeviceHealth(
            device_id=node.id, path=node.path, device_class=device_class,
            source="none", status="unavailable",
            error="No supported read-only health utility or accessible health data.",
        )
        self._store_health(health)
        return health

    def request_health(self, node_id: str) -> Future:
        """Schedule opt-in health enrichment away from the Textual UI thread."""
        return self._health_executor.submit(self.collect_health, node_id)

    def shutdown_health_workers(self):
        self._health_executor.shutdown(wait=False, cancel_futures=True)

    @property
    def health_cache(self):
        with self._health_lock:
            return dict(self._health_cache)

    def _run_privileged(self, args):
        return self._runner(["sudo", *args], capture_output=True, text=True, timeout=15, check=True)

    def eject_device(self, node_id: str) -> Tuple[bool, str]:
        """Power off a selected removable/USB disk after a fresh graph-wide check."""
        selected = self._storage_nodes.get(node_id)
        if selected is None or selected.node_type.lower() != "disk" or not selected.path:
            return False, "Select a detected physical disk before requesting eject."
        selected_path = selected.path
        selected_major_minor = selected.major_minor

        if not self.refresh():
            return False, f"Cannot verify current storage state; power-off was not attempted: {self.last_error}"
        node = self._storage_nodes.get(node_id)
        if (
            node is None or node.path != selected_path
            or (selected_major_minor and node.major_minor != selected_major_minor)
            or node.node_type.lower() != "disk"
        ):
            return False, "The selected disk changed or disappeared during refresh; select it again."

        if not self.capabilities.get("findmnt", True):
            return False, "Cannot verify mounted filesystems because findmnt inventory is unavailable."
        if not node.topology_complete:
            return False, "Cannot verify the complete storage relationship graph; power-off was not attempted."

        transport = (node.transport or "").casefold()
        if node.removable is not True and transport != "usb":
            return False, "Safe power-off is supported only for disks identified as removable or USB."

        visited = set()
        pending = [node.id]
        while pending:
            identity = pending.pop()
            if identity in visited:
                continue
            visited.add(identity)
            current = self._storage_nodes.get(identity)
            if current is None:
                continue
            if current.mount_points:
                return False, (
                    f"Cannot power off {node.path}: {current.path or current.name} "
                    f"is mounted at {', '.join(current.mount_points)}."
                )
            # Children represent the lsblk/partition tree. Holders represent
            # upper layers (for example device-mapper) that depend on this node.
            if not current.topology_complete:
                return False, f"Cannot verify the complete storage graph at {current.path or current.name}; power-off was not attempted."
            edges = current.children + current.holders + current.backing_devices
            unresolved = [edge for edge in edges if edge not in self._storage_nodes]
            if unresolved:
                return False, (
                    f"Cannot verify storage relationship(s) {', '.join(unresolved)} "
                    f"from {current.path or current.name}; power-off was not attempted."
                )
            pending.extend(edges)

        try:
            self._runner(
                ["udisksctl", "power-off", "--block-device", node.path],
                capture_output=True, text=True, timeout=30, check=True,
            )
        except (subprocess.SubprocessError, OSError) as error:
            return False, self._error_message(error)
        if not self.refresh():
            return False, f"Power-off was requested, but device removal could not be verified: {self.last_error}"
        if node_id in self._storage_nodes or any(
            current.path == selected_path for current in self._storage_nodes.values()
        ):
            return False, "Power-off command completed, but the device remains in the refreshed inventory."
        return True, ""

    def _mount_target(self, part) -> Tuple[Optional[str], str]:
        root = os.path.abspath(self.MOUNT_ROOT)
        try:
            root_info = os.lstat(root)
        except OSError as error:
            return None, f"Mount root is unavailable: {error}"
        if stat.S_ISLNK(root_info.st_mode) or not stat.S_ISDIR(root_info.st_mode):
            return None, "Mount root must be a real directory, not a symlink or another file type."
        if os.path.realpath(root) != root:
            return None, "Mount root resolves through a symlink; refusing an ambiguous mount target."

        candidate = part.uuid if re.fullmatch(r"[A-Za-z0-9._+-]{1,128}", part.uuid or "") else part.name
        if not re.fullmatch(r"[A-Za-z0-9._+-]{1,128}", candidate or "") or candidate in {".", ".."}:
            return None, "The filesystem identifier cannot be used as a safe mount-directory name."
        target = os.path.join(root, candidate)
        try:
            if os.path.commonpath((root, target)) != root:
                return None, "Proposed mount target escapes the mount root."
            info = os.lstat(target)
        except FileNotFoundError:
            return target, ""
        except OSError as error:
            return None, f"Cannot inspect proposed mount target: {error}"
        if stat.S_ISLNK(info.st_mode):
            return None, "Proposed mount target is a symlink; refusing to follow it."
        if not stat.S_ISDIR(info.st_mode):
            return None, "Proposed mount target exists but is not a directory."
        try:
            with os.scandir(target) as entries:
                if next(entries, None) is not None:
                    return None, "Proposed mount target is not empty; refusing to obscure existing files."
        except OSError as error:
            return None, f"Cannot verify that proposed mount target is empty: {error}"
        if os.path.ismount(target) or any(mount.target == target for mount in self._mounts):
            return None, "Proposed mount target is already a mount point."
        return target, ""

    def mount_partition(self, part) -> Tuple[bool, str]:
        if not part.path or not part.path.startswith("/dev/"):
            return False, "Selected item has no valid block-device path."
        if part.type.lower() in {"", "unknown", "swap", "crypto_luks", "lvm2_member", "linux_raid_member"}:
            return False, "This partition does not have a supported mountable filesystem."
        if not self.refresh():
            return False, f"Cannot verify current storage state; mount was not attempted: {self.last_error}"
        if not self.capabilities.get("findmnt", True):
            return False, "Cannot verify current mount state because findmnt inventory is unavailable."
        current = next((
            candidate for candidate in self._fetch_partitions(part.disk_parent)
            if candidate.path == part.path
            and (not part.node_id or candidate.node_id == part.node_id)
        ), None)
        if current is None:
            return False, "The selected filesystem is no longer present; refresh and select it again."
        if (
            current.name != part.name or current.type != part.type
            or current.uuid != part.uuid
        ):
            return False, "Filesystem identity or proposed mount target changed since confirmation; review and confirm again."
        for field in (
            "type", "uuid", "node_id", "mount_point", "mount_points",
            "filesystem_size", "free_size", "available_size",
        ):
            setattr(part, field, getattr(current, field))
        if part.is_mounted:
            return True, "Already mounted."
        if part.type.lower() in {"", "unknown", "swap", "crypto_luks", "lvm2_member", "linux_raid_member"}:
            return False, "This partition does not have a supported mountable filesystem."

        target, error = self._mount_target(part)
        if error:
            return False, error
        if target is None:
            return False, "Could not determine a safe mount target."
        if any(mount.target == target for mount in self._mounts) or os.path.ismount(target):
            return False, "Proposed mount target is already mounted."
        try:
            try:
                os.lstat(target)
                target_exists = True
            except FileNotFoundError:
                target_exists = False
            if not target_exists:
                self._run_privileged(["mkdir", "--", target])
            self._run_privileged(["mount", part.path, target])
        except (subprocess.SubprocessError, OSError) as error:
            self.refresh_partition_info(part)
            return False, self._error_message(error)
        if not self.refresh_partition_info(part):
            return False, f"Mount command completed, but inventory state could not be verified: {self.last_error}"
        if target not in part.mount_points:
            return False, "Mount command completed, but the mount is not present in the system mount table."
        return True, ""

    def umount_partition(self, part) -> Tuple[bool, str]:
        if not self.refresh():
            return False, f"Cannot verify current storage state; unmount was not attempted: {self.last_error}"
        if not self.capabilities.get("findmnt", True):
            return False, "Cannot verify current mount state because findmnt inventory is unavailable."
        current = next((
            candidate for candidate in self._fetch_partitions(part.disk_parent)
            if candidate.path == part.path
            and (not part.node_id or candidate.node_id == part.node_id)
        ), None)
        if current is None:
            return False, "The selected filesystem is no longer present; refresh and select it again."
        confirmed_targets = set(part.mount_points or ([part.mount_point] if part.mount_point else []))
        current_targets = set(current.mount_points)
        if current_targets != confirmed_targets:
            return False, "Mount targets changed since confirmation; review the current targets and confirm again."
        targets = list(current.mount_points)
        part.set_mount_points(targets)
        if not targets:
            return False, "Partition is no longer mounted."
        errors = []
        targets.sort(key=lambda target: target.count(os.sep), reverse=True)
        for target in targets:
            try:
                self._run_privileged(["umount", target])
            except (subprocess.SubprocessError, OSError) as error:
                errors.append(self._error_message(error))
        if not self.refresh_partition_info(part):
            return False, f"Unmount attempted, but inventory state could not be verified: {self.last_error}"
        if part.mount_points:
            return False, "; ".join(errors) if errors else "One or more mount targets remain mounted."
        return True, "; ".join(errors) if errors else ""
