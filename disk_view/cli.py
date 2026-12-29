"""Command-line entry point for Disk View."""

from __future__ import annotations

import argparse
from importlib.metadata import PackageNotFoundError, version


def _version() -> str:
    try:
        return version("disk_view")
    except PackageNotFoundError:
        return "0.3.0"


def build_parser() -> argparse.ArgumentParser:
    """Build the public command-line parser."""
    parser = argparse.ArgumentParser(
        prog="disk-view",
        description=(
            "Explore Linux block devices, partitions, filesystems, mount points "
            "and storage usage in an interactive terminal interface."
        ),
        epilog=(
            "Run disk-view with no arguments to open the interactive interface. "
            "Use the in-app keyboard shortcuts shown in the footer for navigation."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "-V", "--version",
        action="version",
        version=f"%(prog)s {_version()}",
        help="show the installed version and exit",
    )
    update_group = parser.add_mutually_exclusive_group()
    update_group.add_argument(
        "--check-update",
        action="store_true",
        help="check GitHub for the latest published release",
    )
    update_group.add_argument(
        "--update",
        action="store_true",
        help="download, verify and install the latest published release",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Parse command-line arguments and launch the interactive application."""
    args = build_parser().parse_args(argv)
    if args.check_update or args.update:
        from .updater import UpdateError, check_for_update, install_latest_release

        installed = _version()
        try:
            if args.check_update:
                release, available = check_for_update(installed)
                if available:
                    print(
                        f"Update available: {installed} -> {release.version} "
                        f"({release.tag}). Run 'disk-view --update' to install."
                    )
                else:
                    print(f"Disk View {installed} is up to date.")
                return 0
            release, installed_update = install_latest_release(installed)
            if installed_update:
                print(f"Disk View {release.version} installed successfully.")
            else:
                print(f"Disk View {installed} is already up to date.")
            return 0
        except UpdateError as exc:
            import sys
            print(f"Disk View update failed: {exc}", file=sys.stderr)
            return 1

    # Keep help/version fast: do not initialise storage discovery or load Textual.
    from .disk_tui import DiskTuiApp

    DiskTuiApp().run()
    return 0
