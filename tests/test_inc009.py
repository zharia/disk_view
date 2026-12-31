"""INC-009 filesystem identity and subvolume reconciliation tests."""
import json
import unittest
from types import SimpleNamespace

from disk_view.disk_utils import DeviceManager
from disk_view.models import MountInstance, StorageNode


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

    def test_findmnt_metadata_populates_mount_and_subvolume_identity(self):
        payload = {
            "filesystems": [{
                "source": "/dev/sda2", "sources": ["/dev/sda2", "/dev/sdb2"],
                "fstype": "btrfs", "target": "/home",
                "options": "rw,relatime,subvolid=256,subvol=/@home",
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
        self.assertEqual(mount.sources, ["/dev/sda2", "/dev/sdb2"])


if __name__ == "__main__":
    unittest.main()
