"""Regression checks for the published-version pipx upgrade workflow."""

from pathlib import Path
import unittest


class PipxUpgradeWorkflowTests(unittest.TestCase):
    def test_ci_exercises_a_real_published_version_transition(self):
        workflow = Path(".github/workflows/tests.yml").read_text(encoding="utf-8")
        self.assertIn("Smoke-test pipx installation and published-version upgrade", workflow)
        self.assertIn("releases/download/v0.4.7/SHA256SUMS", workflow)
        self.assertIn("sha256sum --check -", workflow)
        self.assertIn("pipx install --force ./disk_view-0.4.7-py3-none-any.whl", workflow)
        self.assertIn("disk-view --version | grep -F '0.4.7'", workflow)

    def test_bootstrap_upgrade_precedes_candidate_wheel_replacement(self):
        workflow = Path(".github/workflows/tests.yml").read_text(encoding="utf-8")
        step = workflow.split(
            "- name: Smoke-test pipx installation and published-version upgrade", 1
        )[1].split("- name: Audit runtime dependencies", 1)[0]
        self.assertLess(
            step.index("python scripts/install_release.py"),
            step.index("python -m pipx install --force dist/*.whl"),
        )
        self.assertIn('grep -F "$CURRENT_VERSION"', step)
        self.assertIn("python -m pipx uninstall disk_view", step)


if __name__ == "__main__":
    unittest.main()
