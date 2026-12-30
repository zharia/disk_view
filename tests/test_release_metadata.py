import re
import unittest
from pathlib import Path


class ReleaseMetadataTests(unittest.TestCase):
    def test_release_workflow_tests_and_builds_before_pushing_or_publishing(self):
        workflow = Path(".github/workflows/release.yml").read_text(encoding="utf-8")
        self.assertIn("id: prepare", workflow)
        self.assertIn("target_commitish: ${{ steps.prepare.outputs.source_sha }}", workflow)
        self.assertIn("Could not verify whether release tag", workflow)
        self.assertLess(
            workflow.index("Run release-gating tests against release source"),
            workflow.index("Push verified release source commit to master"),
        )
        self.assertLess(
            workflow.index("Push verified release source commit to master"),
            workflow.index("Publish GitHub release"),
        )

    def test_project_and_manual_page_versions_match(self):
        project = Path("pyproject.toml").read_text(encoding="utf-8")
        manual = Path("man/disk-view.1").read_text(encoding="utf-8")
        project_version = re.search(r'(?m)^version = "([^"]+)"$', project)
        manual_version = re.search(
            r'(?m)^\.TH DISK-VIEW 1 "[^"]+" "disk_view ([^"]+)" "User Commands"$',
            manual,
        )
        self.assertIsNotNone(project_version, "pyproject.toml version is missing")
        self.assertIsNotNone(manual_version, "manual page version header is missing")
        self.assertEqual(manual_version.group(1), project_version.group(1))


if __name__ == "__main__":
    unittest.main()
