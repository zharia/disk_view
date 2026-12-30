#!/usr/bin/env python3
"""Install the latest verified Disk View release into an isolated pipx environment."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse
from typing import Callable

REPOSITORY = "zharia/disk_view"
LATEST_RELEASE_API = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
USER_AGENT = "Disk-View-Release-Installer"
REQUEST_TIMEOUT = 20
MAX_WHEEL_BYTES = 128 * 1024 * 1024
MAX_CHECKSUM_BYTES = 1024 * 1024


class InstallerError(RuntimeError):
    """Raised when a release cannot be installed safely."""


def _read_url(url: str, *, limit: int) -> bytes:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            data = response.read(limit + 1)
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise InstallerError(f"Could not retrieve release data: {error}") from error
    if len(data) > limit:
        raise InstallerError("Release asset exceeds the permitted download size.")
    return data


def _asset_url(value: object, name: str) -> str:
    if not isinstance(value, str):
        raise InstallerError(f"Release is missing the download URL for {name}.")
    parsed = urlparse(value)
    if parsed.scheme != "https" or parsed.hostname != "github.com":
        raise InstallerError(f"Refusing non-GitHub or non-HTTPS URL for {name}.")
    return value


def latest_release(read_url: Callable[..., bytes] = _read_url) -> tuple[str, str, str, str]:
    """Return (version, wheel name, wheel URL, checksum URL) for the stable release."""
    try:
        payload = json.loads(read_url(LATEST_RELEASE_API, limit=MAX_CHECKSUM_BYTES))
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise InstallerError("GitHub returned an invalid release response.") from error
    if not isinstance(payload, dict) or payload.get("draft") or payload.get("prerelease"):
        raise InstallerError("GitHub did not return a published stable release.")
    tag = payload.get("tag_name")
    if not isinstance(tag, str) or not re.fullmatch(
        r"v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", tag
    ):
        raise InstallerError("The latest release has no supported stable version tag.")
    version = tag[1:] if tag.startswith("v") else tag
    assets = payload.get("assets")
    if not isinstance(assets, list):
        raise InstallerError("The release does not contain an asset list.")
    prefix = f"disk_view-{version}-"
    wheel = next(
        (asset for asset in assets if isinstance(asset, dict)
         and isinstance(asset.get("name"), str)
         and asset["name"].startswith(prefix) and asset["name"].endswith(".whl")),
        None,
    )
    checksums = next(
        (asset for asset in assets if isinstance(asset, dict)
         and asset.get("name") == "SHA256SUMS"),
        None,
    )
    if wheel is None or checksums is None:
        raise InstallerError("The release is missing its version-matched wheel or SHA256SUMS.")
    return (
        version,
        wheel["name"],
        _asset_url(wheel.get("browser_download_url"), wheel["name"]),
        _asset_url(checksums.get("browser_download_url"), "SHA256SUMS"),
    )


def _expected_checksum(manifest: bytes, filename: str) -> str:
    try:
        content = manifest.decode("utf-8")
    except UnicodeDecodeError as error:
        raise InstallerError("The checksum manifest is not valid UTF-8.") from error
    for line in content.splitlines():
        match = re.fullmatch(r"([0-9a-fA-F]{64})\s+\*?(.+)", line.strip())
        if match and match.group(2) == filename:
            return match.group(1).lower()
    raise InstallerError(f"SHA256SUMS has no entry for {filename}.")


def install_latest(
    *,
    read_url: Callable[..., bytes] = _read_url,
    which: Callable[[str], str | None] = shutil.which,
    runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> str:
    """Verify the stable wheel and install it into pipx, never system Python."""
    pipx = which("pipx")
    if not pipx:
        raise InstallerError(
            "pipx is required for the isolated installation. Install pipx with your "
            "Linux distribution's package manager, then run this installer again."
        )

    version, wheel_name, wheel_url, checksums_url = latest_release(read_url)
    manifest = read_url(checksums_url, limit=MAX_CHECKSUM_BYTES)
    expected = _expected_checksum(manifest, wheel_name)
    wheel_data = read_url(wheel_url, limit=MAX_WHEEL_BYTES)
    actual = hashlib.sha256(wheel_data).hexdigest()
    if actual != expected:
        raise InstallerError(f"SHA-256 verification failed for {wheel_name}; nothing was installed.")

    with tempfile.TemporaryDirectory(prefix="disk-view-pipx-") as directory:
        wheel_path = Path(directory) / wheel_name
        wheel_path.write_bytes(wheel_data)
        result = runner([pipx, "install", "--force", str(wheel_path)], check=False)
        if result.returncode:
            raise InstallerError(
                "pipx could not install the verified release. Check pipx output and "
                "the environment's package permissions."
            )
    return version


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Install or upgrade Disk View from the latest verified GitHub release using pipx."
    )
    parser.parse_args(argv)
    try:
        version = install_latest()
    except InstallerError as error:
        print(f"Disk View installer failed: {error}", file=sys.stderr)
        return 1
    print(f"Disk View {version} is installed in an isolated pipx environment.")
    print("To remove it, run: pipx uninstall disk_view")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
