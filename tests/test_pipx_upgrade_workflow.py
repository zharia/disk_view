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

    def test_ci_exercises_the_in_application_updater_across_versions(self):
        workflow = Path(".github/workflows/tests.yml").read_text(encoding="utf-8")
        step = workflow.split(
            "- name: Smoke-test virtual-environment install, in-app upgrade and removal", 1
        )[1].split("- name: Smoke-test pipx installation", 1)[0]
        self.assertIn("releases/download/v0.4.7/SHA256SUMS", step)
        self.assertIn("sha256sum --check --ignore-missing SHA256SUMS", step)
        self.assertIn('"$VENV/bin/disk-view" --update', step)
        self.assertLess(step.index("--update"), step.index('grep -F "$CURRENT_VERSION"'))
        self.assertIn('"$VENV/bin/pip" uninstall --yes disk_view', step)

    def test_inc010_host_acceptance_runs_on_two_ubuntu_lts_releases(self):
        workflow = Path(".github/workflows/tests.yml").read_text(encoding="utf-8")
        host_job = workflow.split("  inc010-host-acceptance:", 1)[1]
        self.assertIn("os: [ubuntu-22.04, ubuntu-24.04]", host_job)
        self.assertIn("scripts/inc010_host_acceptance.py", host_job)
        self.assertNotIn("Run optional INC-010 Linux host acceptance", workflow)


if __name__ == "__main__":
    unittest.main()
