import re
import unittest
from pathlib import Path


class ReleaseMetadataTests(unittest.TestCase):
    def test_project_and_manual_page_versions_match(self):
        project = Path("pyproject.toml").read_text(encoding="utf-8")
        manual = Path("man/disk-view.1").read_text(encoding="utf-8")
        project_version = re.search(r'(?m)^version = "([^"]+)"$', project)
        manual_version = re.search(
            r'(?m)^\\.TH DISK-VIEW 1 "[^"]+" "disk_view ([^"]+)" "User Commands"$',
            manual,
        )
        self.assertIsNotNone(project_version, "pyproject.toml version is missing")
        self.assertIsNotNone(manual_version, "manual page version header is missing")
        self.assertEqual(manual_version.group(1), project_version.group(1))


if __name__ == "__main__":
    unittest.main()
