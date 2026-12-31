"""INC-009 filesystem identity and subvolume reconciliation tests."""
import json
import unittest
from textual.app import App, ComposeResult
from textual.widgets import Static, Tree
from types import SimpleNamespace
from unittest.mock import patch

from disk_view.disk_utils import DeviceManager
from disk_view.models import BtrfsSubvolumeInfo, FilesystemInfo, MountInstance, PartitionInfo, StorageNode
from disk_view.filesystem_tui import FilesystemScreen
from disk_view.disk_tui import DiskTuiApp, device_manager


class FilesystemIdentityTests(unittest.TestCase):
    def setUp(self):
        self.manager = DeviceManager(runner=lambda *args, **kwargs: SimpleNamespace(
            returncode=0, stdout="", stderr="",
        ))

    def node(self, identity, path, uuid, fstype="btrfs"):
        return StorageNode(
            id=identity, name=path.rsplit("/", 1)[-1], path=path,
            node_type="part", filesystem_type=fstype, filesystem_uuid=uuid,
        )

    def test_blkid_uuid_is_recorded_as_identity_provenance(self):
        payload = {"blockdevices": [{
            "name": "sda2", "kname": "sda2", "path": "/dev/sda2",
            "maj:min": "8:2", "type": "part", "fstype": "-", "uuid": "-",
        }]}
        nodes = self.manager._parse_nodes(
            payload, {"/dev/sda2": {"TYPE": "btrfs", "UUID": "fs-uuid"}},
        )
        node = next(iter(nodes.values()))
        self.assertEqual(node.filesystem_type, "btrfs")
        self.assertEqual(node.filesystem_uuid, "fs-uuid")
        self.assertEqual(node.filesystem_uuid_source, "blkid")

    def test_duplicate_block_rows_merge_late_filesystem_uuid_evidence(self):
        payload = {"blockdevices": [
            {"name": "sda2", "kname": "sda2", "path": "/dev/sda2",
             "maj:min": "8:2", "type": "part", "fstype": "unknown", "uuid": "-"},
            {"name": "sda2", "kname": "sda2", "path": "/dev/sda2",
             "maj:min": "8:2", "type": "part", "fstype": "btrfs", "uuid": "fs-uuid"},
        ]}
        nodes = self.manager._parse_nodes(payload, {})
        self.assertEqual(len(nodes), 1)
        node = next(iter(nodes.values()))
        self.assertEqual(node.filesystem_type, "btrfs")
        self.assertEqual(node.filesystem_uuid, "fs-uuid")
        self.assertEqual(node.filesystem_uuid_source, "lsblk")

    def test_missing_uuid_uses_explicit_source_fallback_identity(self):
        node = self.node("node-a", "/dev/sda2", "")
        mount = MountInstance(
            source="/dev/sda2", target="/", filesystem_type="btrfs",
        )
        filesystem = self.manager._build_filesystems({node.id: node}, [mount])[0]
        self.assertEqual(filesystem.identity, "source:/dev/sda2")
        self.assertEqual(filesystem.identity_source, "block-source")
        self.assertEqual(filesystem.identity_sources, ["block-source"])
        self.assertEqual(filesystem.member_node_ids, ["node-a"])

    def test_multidevice_btrfs_is_one_filesystem_with_all_members_and_subvolumes(self):
        uuid = "A1B2-C3D4"
        first = self.node("node-a", "/dev/sda2", uuid)
        second = self.node("node-b", "/dev/sdb2", uuid)
        mounts = [
            MountInstance(
                source="/dev/sda2", sources=["/dev/sda2", "/dev/sdb2"],
                target="/", filesystem_type="btrfs", uuid=uuid,
                filesystem_identity="uuid:" + uuid.lower(), subvolume_id=5,
                subvolume_path="/",
            ),
            MountInstance(
                source="/dev/sda2", sources=["/dev/sda2", "/dev/sdb2"],
                target="/home", filesystem_type="btrfs", uuid=uuid,
                filesystem_identity="uuid:" + uuid.lower(), subvolume_id=256,
                subvolume_path="/@home",
            ),
        ]
        filesystems = self.manager._build_filesystems(
            {first.id: first, second.id: second}, mounts,
        )
        self.assertEqual(len(filesystems), 1)
        filesystem = filesystems[0]
        self.assertEqual(filesystem.identity, "uuid:" + uuid.lower())
        self.assertEqual(filesystem.identity_source, "uuid")
        self.assertEqual(set(filesystem.member_node_ids), {"node-a", "node-b"})
        self.assertEqual(set(filesystem.mount_targets), {"/", "/home"})
        self.assertEqual({item.subvolume_id for item in filesystem.subvolumes}, {5, 256})

    def test_lsblk_mount_points_remain_navigable_when_findmnt_is_unavailable(self):
        node = self.node("node-a", "/dev/sda2", "fs-uuid")
        node.mount_points = ["/", "/home"]
        filesystem = self.manager._build_filesystems({node.id: node}, [])[0]
        self.assertEqual(set(filesystem.mount_targets), {"/", "/home"})
        self.assertEqual({mount.target for mount in filesystem.mounts}, {"/", "/home"})
        self.assertTrue(all(mount.mount_id is None for mount in filesystem.mounts))
        self.assertTrue(all(mount.subvolume_id is None for mount in filesystem.mounts))
        self.assertTrue(all(mount.filesystem_identity == filesystem.identity for mount in filesystem.mounts))

    def test_unknown_mounted_block_signature_remains_navigable_without_findmnt(self):
        node = StorageNode(
            id="node-unknown", name="sda2", path="/dev/sda2",
            node_type="part", filesystem_type="unknown",
            filesystem_uuid="", mount_points=["/mnt/unknown"],
        )
        filesystem = self.manager._build_filesystems({node.id: node}, [])[0]
        self.assertEqual(filesystem.identity, "source:/dev/sda2")
        self.assertEqual(filesystem.filesystem_type, "unknown")
        self.assertEqual(filesystem.mount_targets, ["/mnt/unknown"])
        self.assertEqual(len(filesystem.mounts), 1)
        self.assertEqual(filesystem.mounts[0].target, "/mnt/unknown")

    def test_filesystem_inventory_excludes_kernel_pseudo_mounts_but_keeps_network_filesystems(self):
        mounts = [
            MountInstance(source="proc", target="/proc", filesystem_type="proc"),
            MountInstance(source="tmpfs", target="/run", filesystem_type="tmpfs"),
            MountInstance(source="server:/export", target="/mnt/share", filesystem_type="nfs"),
        ]
        filesystems = self.manager._build_filesystems({}, mounts)
        self.assertEqual(len(filesystems), 1)
        self.assertEqual(filesystems[0].filesystem_type, "nfs")
        self.assertEqual(filesystems[0].mount_targets, ["/mnt/share"])

    def test_repeated_mounts_of_same_subvolume_share_one_subvolume_record(self):
        node = self.node("node-a", "/dev/sda2", "uuid-a")
        mounts = [
            MountInstance(source="/dev/sda2", target="/", filesystem_type="btrfs",
                          uuid="uuid-a", subvolume_id=256, subvolume_path="/@"),
            MountInstance(source="/dev/sda2", target="/mnt/alternate", filesystem_type="btrfs",
                          uuid="uuid-a", subvolume_id=256, subvolume_path="/@"),
        ]
        filesystem = self.manager._build_filesystems({node.id: node}, mounts)[0]
        self.assertEqual(len(filesystem.subvolumes), 1)
        self.assertEqual(set(filesystem.subvolumes[0].mount_targets), {"/", "/mnt/alternate"})

    def test_distinct_filesystem_uuids_are_not_merged(self):
        first = self.node("node-a", "/dev/sda1", "same-label-a", "ext4")
        second = self.node("node-b", "/dev/sdb1", "same-label-b", "ext4")
        filesystems = self.manager._build_filesystems({first.id: first, second.id: second}, [])
        self.assertEqual(len(filesystems), 2)
        self.assertEqual({item.identity for item in filesystems},
                         {"uuid:same-label-a", "uuid:same-label-b"})

    def test_mount_uuid_enriches_block_node_when_blkid_uuid_is_missing(self):
        node = self.node("node-a", "/dev/sda2", "")
        mount = MountInstance(
            source="/dev/sda2", sources=["/dev/sda2"], target="/",
            filesystem_type="btrfs", uuid="canonical-uuid",
        )
        self.manager._reconcile_mounts({node.id: node}, [mount])
        self.assertEqual(node.filesystem_uuid, "canonical-uuid")
        self.assertEqual(node.filesystem_uuid_source, "findmnt")
        self.assertIn("/", node.mount_points)
        filesystem = self.manager._build_filesystems({node.id: node}, [mount])[0]
        self.assertEqual(filesystem.identity, "uuid:canonical-uuid")
        self.assertEqual(filesystem.identity_sources, ["findmnt"])
        self.assertEqual(filesystem.member_node_ids, ["node-a"])

    def test_conflicting_mount_and_block_uuids_are_not_reconciled(self):
        node = self.node("node-a", "/dev/sda2", "block-uuid")
        mount = MountInstance(
            source="/dev/sda2", sources=["/dev/sda2"], target="/mnt/data",
            filesystem_type="btrfs", uuid="mount-uuid",
        )
        self.manager._reconcile_mounts({node.id: node}, [mount])
        self.assertEqual(node.filesystem_uuid, "block-uuid")
        self.assertNotIn("/mnt/data", node.mount_points)
        self.assertTrue(any("UUID conflict" in warning for warning in self.manager.warnings))
        filesystem_records = self.manager._build_filesystems({node.id: node}, [mount])
        by_uuid = {item.uuid: item for item in filesystem_records}
        self.assertEqual(set(by_uuid), {"block-uuid", "mount-uuid"})
        self.assertEqual(by_uuid["block-uuid"].member_node_ids, ["node-a"])
        self.assertEqual(by_uuid["mount-uuid"].member_node_ids, [])

    def test_optional_btrfs_list_adds_unmounted_subvolumes(self):
        from disk_view.models import FilesystemInfo
        filesystem = FilesystemInfo(
            identity="uuid:fs", uuid="fs", filesystem_type="btrfs",
            mount_targets=["/"],
            mounts=[MountInstance(source="/dev/sda2", target="/",
                                  filesystem_type="btrfs", uuid="fs", subvolume_id=5)],
            subvolumes=[
                BtrfsSubvolumeInfo(
                    identity="uuid:fs:subvol:5", subvolume_id=5, path="/",
                    mount_targets=["/"], mounted=True,
                ),
                BtrfsSubvolumeInfo(
                    identity="uuid:fs:root:/@home", subvolume_id=None, path="/@home",
                    mount_targets=["/home"], mounted=True,
                ),
            ],
        )
        self.manager._run_readonly = lambda *args, **kwargs: SimpleNamespace(
            returncode=0,
            stdout=chr(10).join(("ID 256 gen 42 top level 5 path @home", "ID 257 gen 43 top level 5 path @snapshots")),
            stderr="",
        )
        self.manager._discover_btrfs_subvolumes([filesystem])
        by_id = {item.subvolume_id: item for item in filesystem.subvolumes}
        self.assertEqual(set(by_id), {5, 256, 257})
        self.assertEqual(by_id[256].path, "/@home")
        self.assertTrue(by_id[256].mounted)
        self.assertEqual(by_id[256].mount_targets, ["/home"])
        self.assertTrue(self.manager.capabilities["btrfs_subvolume_list"])

    def test_optional_btrfs_list_failure_does_not_break_inventory(self):
        from disk_view.models import FilesystemInfo
        filesystem = FilesystemInfo(
            identity="uuid:fs", uuid="fs", filesystem_type="btrfs",
            mount_targets=["/"],
        )
        self.manager._run_readonly = lambda *args, **kwargs: SimpleNamespace(
            returncode=1, stdout="", stderr="btrfs command unavailable",
        )
        self.manager._discover_btrfs_subvolumes([filesystem])
        self.assertEqual(filesystem.subvolumes, [])
        self.assertFalse(self.manager.capabilities["btrfs_subvolume_list"])

    def test_disk_visualisation_does_not_duplicate_multi_device_filesystem_cards(self):
        disk_a = StorageNode(
            id="disk-a", name="sda", path="/dev/sda", node_type="disk", size=10_000,
        )
        disk_b = StorageNode(
            id="disk-b", name="sdb", path="/dev/sdb", node_type="disk", size=10_000,
        )
        member_a = self.node("member-a", "/dev/sda2", "shared-fs")
        member_b = self.node("member-b", "/dev/sdb2", "SHARED-FS")
        member_a.mount_points = ["/"]
        member_b.mount_points = ["/"]
        nodes = {
            item.id: item for item in (disk_a, disk_b, member_a, member_b)
        }
        app = DiskTuiApp()
        app._children = {
            "disk-a": ["member-a"], "disk-b": ["member-b"],
            "member-a": [], "member-b": [],
        }
        def visible_node_ids(_query):
            return set(nodes)

        def sort_key(identity, _sort_mode=None):
            return identity

        def io_sparkline(*_args):
            return "—"

        app._visible_node_ids = visible_node_ids
        app._sort_key = sort_key
        app._io_rates = {}
        app._io_sparkline = io_sparkline
        app.search_query = ""
        app.selected_node_id = None
        filesystem = FilesystemInfo(
            identity="uuid:shared-fs", uuid="shared-fs",
            filesystem_type="btrfs",
            member_node_ids=["member-a", "member-b"],
            mount_targets=["/"],
        )
        with patch.object(device_manager, "_storage_nodes", nodes), \
             patch.object(device_manager, "_roots", ["disk-a", "disk-b"]), \
             patch.object(device_manager, "_filesystems", [filesystem]):
            app._render_visual_overview()
        self.assertEqual(app._visual_node_ids, ["member-a"])

    def test_aggregate_analytics_deduplicates_multi_device_filesystems_by_uuid(self):
        first = self.node("node-a", "/dev/sda2", "ABC-UUID")
        second = self.node("node-b", "/dev/sdb2", "abc-uuid")
        third = self.node("node-c", "/dev/sdc2", "other-uuid")
        first.mount_points = ["/"]
        second.mount_points = ["/home"]
        third.mount_points = ["/data"]
        second.filesystem_size = 1000
        second.filesystem_used = 500
        filesystems = [
            FilesystemInfo(
                identity="uuid:abc-uuid", uuid="ABC-UUID", filesystem_type="btrfs",
                member_node_ids=["node-a", "node-b"], mount_targets=["/", "/home"],
            ),
            FilesystemInfo(
                identity="uuid:other-uuid", uuid="other-uuid", filesystem_type="ext4",
                member_node_ids=["node-c"], mount_targets=["/data"],
            ),
            FilesystemInfo(
                identity="uuid:third-uuid", uuid="third-uuid", filesystem_type="xfs",
                member_node_ids=["node-a"], mount_targets=["/other"],
                size=2000, used=500, available=1500,
            ),
        ]
        app = DiskTuiApp()
        with patch.object(
            device_manager, "_storage_nodes",
            {first.id: first, second.id: second, third.id: third},
        ), patch.object(device_manager, "_filesystems", filesystems):
            result = app._analytics_unique_mounted_filesystems()
        self.assertEqual(len(result), 3)
        by_uuid = {node.filesystem_uuid.casefold(): node for node in result}
        self.assertEqual(by_uuid["abc-uuid"].id, "filesystem:uuid:abc-uuid")
        self.assertEqual(by_uuid["other-uuid"].id, "filesystem:uuid:other-uuid")
        self.assertEqual(by_uuid["third-uuid"].id, "filesystem:uuid:third-uuid")

    def test_filesystem_capacity_is_refreshed_once_as_a_shared_filesystem_value(self):
        from disk_view.models import FilesystemInfo
        first = self.node("node-a", "/dev/sda2", "shared-uuid")
        second = self.node("node-b", "/dev/sdb2", "shared-uuid")
        first.mount_points = ["/"]
        second.mount_points = ["/"]
        self.manager._storage_nodes = {first.id: first, second.id: second}
        self.manager._filesystems = [FilesystemInfo(
            identity="uuid:shared-uuid", uuid="shared-uuid",
            filesystem_type="btrfs", member_node_ids=["node-a", "node-b"],
        )]
        stats = SimpleNamespace(f_frsize=4096, f_bsize=4096, f_blocks=100,
                                f_bfree=40, f_bavail=30)
        with patch("disk_view.disk_utils.os.statvfs", return_value=stats) as statvfs:
            updated = self.manager.refresh_filesystem_capacity()
        self.assertEqual(updated, 2)
        self.assertEqual(statvfs.call_count, 1)
        filesystem = self.manager.filesystems[0]
        self.assertEqual(filesystem.size, 409600)
        self.assertEqual(filesystem.used, 245760)
        self.assertEqual(filesystem.available, 122880)
        self.assertEqual(filesystem.capacity_issue, "")

    def test_failed_capacity_refresh_invalidates_stale_filesystem_and_member_values(self):
        from disk_view.models import FilesystemInfo
        node = self.node("node-a", "/dev/sda2", "stale-uuid")
        node.mount_points = ["/mnt/data"]
        node.filesystem_size = 1000
        node.filesystem_used = 600
        node.filesystem_available = 300
        node.filesystem_use_percent = 60.0
        filesystem = FilesystemInfo(
            identity="uuid:stale-uuid", uuid="stale-uuid",
            filesystem_type="ext4", member_node_ids=[node.id],
            mount_targets=["/mnt/data"], size=1000, used=600, available=300,
        )
        self.manager._storage_nodes = {node.id: node}
        self.manager._filesystems = [filesystem]
        partition = PartitionInfo(
            name="sda2", path=node.path, disk_parent="sda",
            filesystem_size=1000, free_size=400, available_size=300,
            mount_points=["/mnt/data"],
        )
        self.manager._partitions = {"sda": [partition]}
        with patch(
            "disk_view.disk_utils.os.statvfs",
            side_effect=PermissionError("permission denied"),
        ):
            self.manager.refresh_filesystem_capacity()
        self.assertIsNone(filesystem.size)
        self.assertIsNone(filesystem.used)
        self.assertIsNone(filesystem.available)
        self.assertIn("Capacity unavailable", filesystem.capacity_issue)
        self.assertIsNone(node.filesystem_size)
        self.assertIsNone(node.filesystem_used)
        self.assertIsNone(node.filesystem_available)
        self.assertIsNone(node.filesystem_use_percent)
        self.assertIn("permission denied", node.capacity_issue)
        self.assertIn("permission denied", partition.capacity_issue)

    def test_canonical_filesystem_uses_lsblk_mountpoint_when_findmnt_is_absent(self):
        from disk_view.models import FilesystemInfo
        node = self.node("node-a", "/dev/sda2", "lsblk-only-uuid")
        node.mount_points = ["/mnt/legacy"]
        filesystem = FilesystemInfo(
            identity="uuid:lsblk-only-uuid", uuid="lsblk-only-uuid",
            filesystem_type="ext4", member_node_ids=[node.id],
        )
        self.manager._storage_nodes = {node.id: node}
        self.manager._filesystems = [filesystem]
        stats = SimpleNamespace(
            f_frsize=4096, f_bsize=4096, f_blocks=100,
            f_bfree=25, f_bavail=20,
        )
        with patch("disk_view.disk_utils.os.statvfs", return_value=stats) as statvfs:
            updated = self.manager.refresh_filesystem_capacity()
        self.assertEqual(updated, 1)
        statvfs.assert_called_once_with("/mnt/legacy")
        self.assertEqual(filesystem.size, 409600)
        self.assertEqual(filesystem.capacity_issue, "")
        self.assertEqual(node.filesystem_size, 409600)

    def test_mount_only_filesystem_capacity_is_sampled_without_block_members(self):
        from disk_view.models import FilesystemInfo, MountInstance
        filesystem = FilesystemInfo(
            identity="uuid:remote-uuid", uuid="remote-uuid",
            filesystem_type="nfs", mount_targets=["/mnt/remote"],
            mounts=[MountInstance(
                source="server:/export", target="/mnt/remote",
                filesystem_type="nfs", uuid="remote-uuid",
            )],
        )
        self.manager._storage_nodes = {}
        self.manager._filesystems = [filesystem]
        stats = SimpleNamespace(
            f_frsize=4096, f_bsize=4096, f_blocks=200,
            f_bfree=80, f_bavail=70,
        )
        with patch("disk_view.disk_utils.os.statvfs", return_value=stats) as statvfs:
            updated = self.manager.refresh_filesystem_capacity()
        self.assertEqual(updated, 0)
        self.assertEqual(statvfs.call_count, 1)
        self.assertEqual(filesystem.size, 819200)
        self.assertEqual(filesystem.used, 491520)
        self.assertEqual(filesystem.available, 286720)

    def test_conflicting_mount_identities_remain_unlinked_and_capacity_separate(self):
        node = self.node("node-a", "/dev/sda2", "")
        mounts = [
            MountInstance(
                source="/dev/sda2", target="/mnt/first",
                filesystem_type="ext4", uuid="first-fs",
            ),
            MountInstance(
                source="sda2", target="/mnt/second",
                filesystem_type="xfs", uuid="second-fs",
            ),
        ]
        filesystems = self.manager._build_filesystems({node.id: node}, mounts)
        self.manager._storage_nodes = {node.id: node}
        self.manager._filesystems = filesystems
        first_stats = SimpleNamespace(
            f_frsize=4096, f_bsize=4096, f_blocks=100,
            f_bfree=50, f_bavail=40,
        )
        second_stats = SimpleNamespace(
            f_frsize=4096, f_bsize=4096, f_blocks=200,
            f_bfree=100, f_bavail=90,
        )
        with patch(
            "disk_view.disk_utils.os.statvfs",
            side_effect=lambda target: (
                first_stats if target == "/mnt/first" else second_stats
            ),
        ) as statvfs:
            self.manager.refresh_filesystem_capacity()
        self.assertEqual(statvfs.call_count, 2)
        by_uuid = {filesystem.uuid: filesystem for filesystem in filesystems}
        self.assertEqual(by_uuid["first-fs"].size, 409600)
        self.assertEqual(by_uuid["second-fs"].size, 819200)
        self.assertEqual(len(filesystems), 2)
        self.assertEqual(by_uuid["first-fs"].member_node_ids, [])
        self.assertEqual(by_uuid["second-fs"].member_node_ids, [])
        self.assertIsNone(node.filesystem_size)
        self.assertIsNone(node.filesystem_used)
        self.assertIsNone(node.filesystem_available)

    def test_discovery_does_not_enrich_block_node_from_conflicting_source_aliases(self):
        node = self.node("node-a", "/dev/sda2", "")
        mounts = [
            MountInstance(
                source="/dev/sda2", target="/mnt/first",
                filesystem_type="ext4", uuid="first-fs",
            ),
            MountInstance(
                source="sda2", target="/mnt/second",
                filesystem_type="xfs", uuid="second-fs",
            ),
        ]
        self.manager._reconcile_mounts({node.id: node}, mounts)
        self.assertEqual(node.filesystem_uuid, "")
        self.assertEqual(node.mount_points, [])
        self.assertTrue(any("Ambiguous mount source" in warning
                            for warning in self.manager.warnings))

        filesystems = self.manager._build_filesystems({node.id: node}, mounts)
        self.assertEqual(len(filesystems), 2)
        self.assertTrue(all(not item.member_node_ids for item in filesystems))
        self.assertEqual({item.uuid for item in filesystems}, {"first-fs", "second-fs"})

    def test_findmnt_metadata_populates_mount_and_subvolume_identity(self):
        payload = {
            "filesystems": [{
                "source": "/dev/sda2", "sources": ["/dev/sda2", "/dev/sdb2"],
                "fstype": "btrfs", "target": "/home",
                "options": "rw,relatime", "fs-options": "space_cache=v2,subvolid=256,subvol=/@home",
                "uuid": "a1b2-c3d4", "fsroot": "/@home", "id": "42", "maj:min": "0:42",
            }],
        }
        self.manager._run_readonly = lambda *args, **kwargs: SimpleNamespace(
            returncode=0, stdout=json.dumps(payload), stderr="",
        )
        mounts = self.manager._read_mounts()
        self.assertEqual(len(mounts), 1)
        mount = mounts[0]
        self.assertEqual(mount.uuid, "a1b2-c3d4")
        self.assertEqual(mount.filesystem_identity, "uuid:a1b2-c3d4")
        self.assertEqual(mount.mount_id, 42)
        self.assertEqual(mount.major_minor, "0:42")
        self.assertEqual(mount.filesystem_root, "/@home")
        self.assertEqual(mount.subvolume_id, 256)
        self.assertEqual(mount.subvolume_path, "/@home")
        self.assertIn("subvolid=256", mount.filesystem_options)
        self.assertEqual(mount.sources, ["/dev/sda2", "/dev/sdb2"])


class FilesystemNavigatorTests(unittest.IsolatedAsyncioTestCase):
    async def test_filesystem_navigator_separates_filesystem_subvolume_and_mount_nodes(self):
        node = StorageNode(
            id="node-a", name="sda2", path="/dev/sda2", node_type="part",
            filesystem_type="btrfs", filesystem_uuid="fs-uuid",
        )
        mounted = MountInstance(
            source="/dev/sda2", target="/home", filesystem_type="btrfs",
            uuid="fs-uuid", subvolume_id=256, subvolume_path="/@home", mount_id=42,
        )
        repeated_mount = MountInstance(
            source="/dev/sda2", target="/home", filesystem_type="btrfs",
            uuid="fs-uuid", subvolume_id=256, subvolume_path="/@home", mount_id=43,
        )
        filesystem = FilesystemInfo(
            identity="uuid:fs-uuid", identity_source="uuid", uuid="fs-uuid",
            filesystem_type="btrfs", member_node_ids=["node-a"],
            mount_targets=["/home"], mounts=[mounted, repeated_mount],
            subvolumes=[BtrfsSubvolumeInfo(
                identity="uuid:fs-uuid:subvol:256", subvolume_id=256,
                path="/@home", mount_targets=["/home"], mounted=True,
            )],
        )

        class Harness(App):
            def compose(self) -> ComposeResult:
                yield Static("Harness")

        app = Harness()
        async with app.run_test(size=(100, 30)) as pilot:
            app.push_screen(FilesystemScreen([filesystem], {"node-a": node}))
            await pilot.pause()
            tree = app.screen.query_one("#filesystem-tree", Tree)
            self.assertEqual(len(tree.root.children), 1)
            fs_node = tree.root.children[0]
            self.assertIn("BTRFS", str(fs_node.label))
            self.assertEqual(len(fs_node.children), 2)  # subvolume and backing-node relationship
            subvolume = fs_node.children[0]
            self.assertIn("Subvolume 256", str(subvolume.label))
            self.assertEqual(len(subvolume.children), 2)
            self.assertEqual(
                {child.data["mount_id"] for child in subvolume.children}, {42, 43},
            )
            self.assertEqual(subvolume.children[0].data["target"], "/home")
            tree.move_cursor(subvolume.children[0])
            app.screen.action_usage()
            await pilot.pause()
            self.assertIsInstance(app.screen, FilesystemScreen)
            app.screen.action_move_down()
            app.screen.action_move_up()

    async def test_path_scan_refuses_stacked_mounts_from_different_filesystems(self):
        first = FilesystemInfo(
            identity="uuid:first", uuid="first", filesystem_type="ext4",
            mounts=[MountInstance(
                source="/dev/sda2", target="/mnt/shared", filesystem_type="ext4",
                uuid="first", mount_id=10,
            )],
        )
        second = FilesystemInfo(
            identity="uuid:second", uuid="second", filesystem_type="ext4",
            mounts=[MountInstance(
                source="/dev/sdb2", target="/mnt/shared", filesystem_type="ext4",
                uuid="second", mount_id=11,
            )],
        )

        class Harness(App):
            def compose(self) -> ComposeResult:
                yield Static("Harness")

        app = Harness()
        async with app.run_test(size=(100, 30)) as pilot:
            app.push_screen(FilesystemScreen([first, second], {}))
            await pilot.pause()
            tree = app.screen.query_one("#filesystem-tree", Tree)
            first_node = tree.root.children[0]
            mount_node = next(
                child for child in first_node.children
                if (child.data or {}).get("kind") == "mount"
            )
            tree.move_cursor(mount_node)
            app.screen.action_usage()
            await pilot.pause()
            self.assertIsInstance(app.screen, FilesystemScreen)


    async def test_path_scan_refuses_stacked_mounts_within_one_filesystem(self):
        first_mount = MountInstance(
            source="/dev/sda2", target="/mnt/shared", filesystem_type="btrfs",
            uuid="shared", mount_id=20, subvolume_id=256, subvolume_path="/@home",
        )
        second_mount = MountInstance(
            source="/dev/sda2", target="/mnt/shared", filesystem_type="btrfs",
            uuid="shared", mount_id=21, subvolume_id=257, subvolume_path="/@data",
        )
        filesystem = FilesystemInfo(
            identity="uuid:shared", uuid="shared", filesystem_type="btrfs",
            mounts=[first_mount, second_mount],
            subvolumes=[
                BtrfsSubvolumeInfo(
                    identity="uuid:shared:subvol:256", subvolume_id=256,
                    path="/@home", mount_targets=["/mnt/shared"], mounted=True,
                ),
                BtrfsSubvolumeInfo(
                    identity="uuid:shared:subvol:257", subvolume_id=257,
                    path="/@data", mount_targets=["/mnt/shared"], mounted=True,
                ),
            ],
        )

        class Harness(App):
            def compose(self) -> ComposeResult:
                yield Static("Harness")

        app = Harness()
        async with app.run_test(size=(100, 30)) as pilot:
            app.push_screen(FilesystemScreen([filesystem], {}))
            await pilot.pause()
            tree = app.screen.query_one("#filesystem-tree", Tree)
            fs_node = tree.root.children[0]
            mount_node = next(
                child for subvolume in fs_node.children for child in subvolume.children
                if (child.data or {}).get("kind") == "mount"
            )
            tree.move_cursor(mount_node)
            app.screen.action_usage()
            await pilot.pause()
            self.assertIsInstance(app.screen, FilesystemScreen)

    async def test_backing_device_navigation_returns_to_the_linked_block_node(self):
        node = StorageNode(
            id="node-a", name="sda2", path="/dev/sda2", node_type="part",
            filesystem_type="btrfs", filesystem_uuid="fs-uuid",
        )
        filesystem = FilesystemInfo(
            identity="uuid:fs-uuid", uuid="fs-uuid", filesystem_type="btrfs",
            member_node_ids=["node-a"],
        )

        class Harness(App):
            selected_node_id = None
            rebuilt_node_id = None

            def compose(self) -> ComposeResult:
                yield Static("Harness")

            def _rebuild_topology(self, preferred_id=None):
                self.rebuilt_node_id = preferred_id

        app = Harness()
        async with app.run_test(size=(100, 30)) as pilot:
            app.push_screen(FilesystemScreen([filesystem], {"node-a": node}))
            await pilot.pause()
            tree = app.screen.query_one("#filesystem-tree", Tree)
            tree.move_cursor(tree.root.children[0])
            app.screen.action_backing_device()
            await pilot.pause()
            self.assertEqual(app.selected_node_id, "node-a")
            self.assertEqual(app.rebuilt_node_id, "node-a")
            self.assertNotIsInstance(app.screen, FilesystemScreen)

    async def test_multi_device_backing_navigation_requires_member_selection(self):
        first = self._node_for_navigation("node-a", "/dev/sda2")
        second = self._node_for_navigation("node-b", "/dev/sdb2")
        filesystem = FilesystemInfo(
            identity="uuid:fs-uuid", uuid="fs-uuid", filesystem_type="btrfs",
            member_node_ids=["node-a", "node-b"],
        )

        class Harness(App):
            selected_node_id = None
            rebuilt_node_id = None

            def compose(self) -> ComposeResult:
                yield Static("Harness")

            def _rebuild_topology(self, preferred_id=None):
                self.rebuilt_node_id = preferred_id

        app = Harness()
        async with app.run_test(size=(100, 30)) as pilot:
            app.push_screen(FilesystemScreen(
                [filesystem], {"node-a": first, "node-b": second},
            ))
            await pilot.pause()
            tree = app.screen.query_one("#filesystem-tree", Tree)
            fs_node = tree.root.children[0]
            tree.move_cursor(fs_node)
            app.screen.action_backing_device()
            await pilot.pause()
            self.assertIsInstance(app.screen, FilesystemScreen)
            backing_group = fs_node.children[-1]
            self.assertEqual(len(backing_group.children), 2)
            tree.move_cursor(backing_group.children[1])
            app.screen.action_backing_device()
            await pilot.pause()
            self.assertEqual(app.selected_node_id, "node-b")
            self.assertEqual(app.rebuilt_node_id, "node-b")

    @staticmethod
    def _node_for_navigation(identity, path):
        return StorageNode(
            id=identity, name=path.rsplit("/", 1)[-1], path=path,
            node_type="part", filesystem_type="btrfs", filesystem_uuid="fs-uuid",
        )


if __name__ == "__main__":
    unittest.main()
