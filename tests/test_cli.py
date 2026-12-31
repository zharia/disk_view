import contextlib
import io
import unittest
from unittest.mock import patch

from disk_view.cli import build_parser


class CommandLineTests(unittest.TestCase):
    def test_help_describes_application_and_options(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            with self.assertRaises(SystemExit) as raised:
                build_parser().parse_args(["--help"])
        self.assertEqual(raised.exception.code, 0)
        self.assertIn("interactive terminal interface", output.getvalue())
        self.assertIn("--version", output.getvalue())

    def test_version_option_exits_successfully(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            with self.assertRaises(SystemExit) as raised:
                build_parser().parse_args(["--version"])
        self.assertEqual(raised.exception.code, 0)
        self.assertIn("disk-view", output.getvalue())

    def test_update_options_are_exposed_and_mutually_exclusive(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            with self.assertRaises(SystemExit) as raised:
                build_parser().parse_args(["--help"])
        self.assertEqual(raised.exception.code, 0)
        self.assertIn("--check-update", output.getvalue())
        self.assertIn("--update", output.getvalue())
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                build_parser().parse_args(["--check-update", "--update"])
        self.assertEqual(raised.exception.code, 2)

    def test_check_update_reports_available_release(self):
        from disk_view import cli
        release = type("Release", (), {"version": "0.4.0", "tag": "v0.4.0"})()
        output = io.StringIO()
        with patch("disk_view.cli._version", return_value="0.3.0"), patch(
            "disk_view.updater.check_for_update", return_value=(release, True)
        ):
            with contextlib.redirect_stdout(output):
                self.assertEqual(cli.main(["--check-update"]), 0)
        self.assertIn("0.3.0 -> 0.4.0", output.getvalue())

    def test_update_failure_returns_nonzero_without_launching_tui(self):
        from disk_view import cli
        from disk_view.updater import UpdateError
        errors = io.StringIO()
        with patch("disk_view.updater.install_latest_release", side_effect=UpdateError("no release")):
            with contextlib.redirect_stderr(errors):
                self.assertEqual(cli.main(["--update"]), 1)
        self.assertIn("no release", errors.getvalue())

    def test_unknown_option_is_rejected(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                build_parser().parse_args(["--not-an-option"])
        self.assertEqual(raised.exception.code, 2)

    def test_no_arguments_launches_interactive_application(self):
        with patch("disk_view.disk_tui.DiskTuiApp") as app:
            from disk_view.cli import main

            self.assertEqual(main([]), 0)
            app.return_value.run.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
