import unittest

from disk_view.disk_tui import storage_identity_from_tree_data


class StorageIdentityFromTreeDataTests(unittest.TestCase):
    def setUp(self):
        self.storage_nodes = {"disk-1": object(), "part-1": object()}

    def test_returns_known_storage_identity(self):
        self.assertEqual(
            storage_identity_from_tree_data("disk-1", self.storage_nodes),
            "disk-1",
        )

    def test_ignores_textual_structural_dictionary_payload(self):
        self.assertIsNone(
            storage_identity_from_tree_data({}, self.storage_nodes)
        )

    def test_ignores_unknown_string_payload(self):
        self.assertIsNone(
            storage_identity_from_tree_data("not-a-storage-node", self.storage_nodes)
        )

    def test_ignores_none_payload(self):
        self.assertIsNone(
            storage_identity_from_tree_data(None, self.storage_nodes)
        )


if __name__ == "__main__":
    unittest.main()
