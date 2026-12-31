"""Filesystem-first navigation, separate from the block-device topology."""
from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import Footer, Header, Static, Tree

from .usage_tui import UsageScreen


def _format_bytes(value):
    if value is None:
        return "unavailable"
    amount = float(value)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB", "PiB"):
        if amount < 1024 or unit == "PiB":
            return f"{int(amount):,} B" if unit == "B" else f"{amount:,.1f} {unit}"
        amount /= 1024
    return f"{amount:,.1f} PiB"


class FilesystemScreen(Screen):
    """Browse filesystem identities, Btrfs subvolumes and their mount instances."""

    BINDINGS = [
        Binding("escape", "app.pop_screen", "Back"),
        Binding("q", "app.pop_screen", "Back"),
        Binding("j", "move_down", "Down"),
        Binding("k", "move_up", "Up"),
        Binding("u", "usage", "Scan selected mount"),
        Binding("b", "backing_device", "Backing device"),
        Binding("r", "refresh_inventory", "Refresh inventory"),
    ]

    def __init__(self, filesystems, storage_nodes, selected_node_id=None, warnings=None):
        super().__init__()
        self.filesystems = list(filesystems)
        self.storage_nodes = storage_nodes
        self.selected_node_id = selected_node_id
        self.warnings = list(warnings or [])

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static("FILESYSTEMS  ·  identity, subvolumes and mount instances", id="filesystem-heading")
        yield Static("Filesystem capacity is filesystem-wide. Subvolume directory scans are not unique physical allocation.", id="filesystem-legend")
        if self.warnings:
            yield Static("DISCOVERY WARNINGS\n" + "\n".join(self.warnings), id="filesystem-warnings")
        yield Tree("Filesystem inventory", id="filesystem-tree")
        yield Static("Select a filesystem, subvolume or mount to inspect its relationships.", id="filesystem-details")
        yield Footer()

    def on_mount(self):
        tree = self.query_one("#filesystem-tree", Tree)
        tree.root.expand()
        selected_filesystem_node = None
        for filesystem in sorted(self.filesystems, key=lambda item: (item.filesystem_type, item.identity)):
            uuid = filesystem.uuid or "UUID unavailable"
            label = (
                f"{filesystem.filesystem_type.upper()}  ·  {uuid}  ·  "
                f"{len(filesystem.mounts)} mount instance(s)"
            )
            fs_node = tree.root.add(label, data={"kind": "filesystem", "filesystem": filesystem})
            fs_node.expand()
            if self.selected_node_id in filesystem.member_node_ids:
                selected_filesystem_node = fs_node
            for subvolume in filesystem.subvolumes:
                subvolume_mounts = [
                    mount for mount in filesystem.mounts
                    if (
                        mount.subvolume_id == subvolume.subvolume_id
                        if subvolume.subvolume_id is not None
                        else mount.subvolume_path == subvolume.path
                    )
                ]
                state = "mounted" if subvolume_mounts or subvolume.mounted else "not mounted"
                sub_label = (
                    f"Subvolume {subvolume.subvolume_id if subvolume.subvolume_id is not None else '?'}"
                    f"  ·  {subvolume.path or '/'}  ·  {state}"
                )
                sub_node = fs_node.add(sub_label, data={
                    "kind": "subvolume", "filesystem": filesystem, "subvolume": subvolume,
                })
                sub_node.expand()
                for index, mount in enumerate(subvolume_mounts, start=1):
                    mount_label = f"Mounted at {mount.target}"
                    if mount.mount_id is not None:
                        mount_label += f"  ·  mount {mount.mount_id}"
                    elif len(subvolume_mounts) > 1:
                        mount_label += f"  ·  instance {index}"
                    sub_node.add(mount_label, data={
                        "kind": "mount", "filesystem": filesystem, "target": mount.target,
                        "subvolume": subvolume, "mount_id": mount.mount_id, "mount": mount,
                    })
            for index, mount in enumerate(filesystem.mounts, start=1):
                if mount.subvolume_id is not None or mount.subvolume_path:
                    continue
                mount_label = f"Mounted at {mount.target}"
                if mount.mount_id is not None:
                    mount_label += f"  ·  mount {mount.mount_id}"
                elif len(filesystem.mounts) > 1:
                    mount_label += f"  ·  instance {index}"
                fs_node.add(mount_label, data={
                    "kind": "mount", "filesystem": filesystem, "target": mount.target,
                    "mount_id": mount.mount_id, "mount": mount,
                })
            backing_node = fs_node.add(
                "Backing block nodes",
                data={"kind": "backing", "filesystem": filesystem},
            )
            backing_node.expand()
            members = [
                identity for identity in filesystem.member_node_ids
                if identity in self.storage_nodes
            ]
            if members:
                for identity in members:
                    member = self.storage_nodes[identity]
                    backing_node.add_leaf(
                        member.path or member.name,
                        data={"kind": "backing_node", "filesystem": filesystem,
                              "node_id": identity},
                    )
            else:
                backing_node.add_leaf("unresolved")
        if selected_filesystem_node is not None:
            tree.move_cursor(selected_filesystem_node)
        tree.focus()
        if not self.filesystems:
            self.query_one("#filesystem-details", Static).update(
                "No filesystem records could be established from the current inventory."
            )

    def on_tree_node_highlighted(self, event: Tree.NodeHighlighted):
        data = event.node.data or {}
        filesystem = data.get("filesystem")
        if filesystem is None:
            return
        lines = [
            f"FILESYSTEM  {filesystem.filesystem_type.upper()}",
            f"Identity: {filesystem.identity}",
            f"Identity evidence: {', '.join(filesystem.identity_sources) or filesystem.identity_source}",
            f"UUID: {filesystem.uuid or 'unavailable'}",
            f"Backing block nodes: {', '.join(filesystem.member_node_ids) or 'unresolved'}",
            f"Mount targets: {', '.join(filesystem.mount_targets) or 'none'}",
            f"Capacity total: {_format_bytes(filesystem.size)}",
            f"Used: {_format_bytes(filesystem.used)}",
            f"Available to users: {_format_bytes(filesystem.available)}",
            f"Capacity status: {filesystem.capacity_issue or 'Current observation'}",
            "Capacity is filesystem-wide; mount instances and member devices are not additive.",
        ]
        if data.get("subvolume"):
            subvolume = data["subvolume"]
            lines.extend([
                f"Subvolume ID: {subvolume.subvolume_id if subvolume.subvolume_id is not None else 'unavailable'}",
                f"Subvolume path: {subvolume.path or 'unavailable'}",
                f"Mounted targets: {', '.join(subvolume.mount_targets) or 'none'}",
                "Directory allocated bytes are not unique physical extent consumption.",
            ])
        if data.get("target"):
            lines.append(f"Selected mount target: {data['target']}")
        self.query_one("#filesystem-details", Static).update("\n".join(lines))

    def action_move_down(self):
        self.query_one("#filesystem-tree", Tree).action_cursor_down()

    def action_move_up(self):
        self.query_one("#filesystem-tree", Tree).action_cursor_up()

    def action_usage(self):
        node = self.query_one("#filesystem-tree", Tree).cursor_node
        data = node.data or {}
        filesystem = data.get("filesystem")
        selected_mount = data.get("mount")
        if selected_mount is None:
            subvolume = data.get("subvolume")
            if subvolume is not None:
                candidates = [
                    mount for mount in filesystem.mounts
                    if (
                        mount.subvolume_id == subvolume.subvolume_id
                        if subvolume.subvolume_id is not None
                        else mount.subvolume_path == subvolume.path
                    )
                ]
                selected_mount = candidates[0] if len(candidates) == 1 else None
            elif data.get("kind") == "filesystem" and filesystem is not None and len(filesystem.mounts) == 1:
                selected_mount = filesystem.mounts[0]
        target = selected_mount.target if selected_mount is not None else data.get("target")
        if not target:
            self.app.notify(
                "Select a specific mounted root. This filesystem has multiple mount instances.",
                title="Filesystem usage", severity="warning",
            )
            return
        same_target = [
            mount for item in self.filesystems for mount in item.mounts
            if mount.target == target
        ]
        if len(same_target) > 1:
            self.app.notify(
                "Multiple stacked mount instances share this target. A path-based scan cannot select a hidden lower mount; no scan was started.",
                title="Filesystem usage", severity="warning",
            )
            return
        metadata = {}
        by_target = {}
        for mount in filesystem.mounts:
            record = {
                "uuid": mount.uuid or filesystem.uuid,
                "filesystem_identity": mount.filesystem_identity or filesystem.identity,
                "subvolume_id": mount.subvolume_id,
            }
            by_target.setdefault(mount.target, []).append(record)
            if mount.mount_id is not None:
                metadata[f"mount_id:{mount.mount_id}"] = record
        for mount_target, records in by_target.items():
            if records and all(record == records[0] for record in records[1:]):
                metadata[mount_target] = records[0]
        if filesystem.filesystem_type.lower() == "btrfs" and not filesystem.uuid:
            self.app.notify(
                "Canonical Btrfs filesystem UUID is unavailable. Nested subvolume mounts will remain scan boundaries.",
                title="Filesystem identity", severity="warning",
            )
        mount_id = selected_mount.mount_id if selected_mount is not None else data.get("mount_id")
        self.app.push_screen(UsageScreen(target, metadata, mount_id))

    def action_refresh_inventory(self):
        """Return to the console and request its normal verified inventory refresh."""
        self.app.pop_screen()
        self.app.call_after_refresh(self.app.action_refresh)

    def action_backing_device(self):
        node = self.query_one("#filesystem-tree", Tree).cursor_node
        data = node.data or {}
        filesystem = data.get("filesystem")
        if filesystem is None or not filesystem.member_node_ids:
            self.app.notify("No backing block-device relationship is known for this filesystem.",
                            title="Filesystem inventory", severity="warning")
            return
        identity = data.get("node_id")
        if identity is None and len(filesystem.member_node_ids) == 1:
            identity = filesystem.member_node_ids[0]
        if identity is None:
            self.app.notify(
                "This filesystem has multiple backing devices. Expand Backing block nodes and select the intended device.",
                title="Filesystem inventory", severity="warning",
            )
            return
        if identity not in self.storage_nodes:
            self.app.notify("The backing block node is no longer present in the inventory.",
                            title="Filesystem inventory", severity="warning")
            return
        self.app.selected_node_id = identity
        self.app.pop_screen()
        self.app.call_after_refresh(self.app._rebuild_topology, identity)
