#!/usr/bin/env python3
"""Install the latest verified Disk View release into an isolated pipx environment."""

from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable
from urllib.parse import unquote, urlparse

REPOSITORY = "zharia/disk_view"
LATEST_RELEASE_URL = f"https://github.com/{REPOSITORY}/releases/latest"
USER_AGENT = "Disk-View-Release-Installer"
REQUEST_TIMEOUT = 20
MAX_WHEEL_BYTES = 128 * 1024 * 1024
MAX_CHECKSUM_BYTES = 1024 * 1024


class InstallerError(RuntimeError):
    """Raised when a release cannot be installed safely."""


def _read_url(url: str, *, limit: int) -> bytes:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/octet-stream"},
    )
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            data = response.read(limit + 1)
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise InstallerError(f"Could not retrieve release data: {error}") from error
    if len(data) > limit:
        raise InstallerError("Release asset exceeds the permitted download size.")
    return data


def _latest_tag() -> str:
    """Resolve GitHub's latest-stable redirect without consuming API rate limits."""
    request = urllib.request.Request(
        LATEST_RELEASE_URL,
        headers={"User-Agent": USER_AGENT},
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            final_url = response.geturl()
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise InstallerError(f"Could not resolve the latest GitHub release: {error}") from error
    parsed = urlparse(final_url)
    if parsed.scheme != "https" or parsed.hostname != "github.com":
        raise InstallerError("GitHub latest-release redirect left github.com.")
    path = parsed.path.rstrip("/")
    prefix = f"/{REPOSITORY}/releases/tag/"
    if not path.startswith(prefix):
        raise InstallerError("GitHub did not redirect to a stable release tag.")
    return unquote(path[len(prefix):])


def latest_release(latest_tag: Callable[[], str] = _latest_tag) -> tuple[str, str, str]:
    """Return (version, tag, checksum-manifest URL) for the latest stable release."""
    tag = latest_tag()
    if not isinstance(tag, str) or not re.fullmatch(
        r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", tag
    ):
        raise InstallerError("The latest release has no supported stable version tag.")
    version = tag[1:]
    checksums_url = (
        f"https://github.com/{REPOSITORY}/releases/download/{tag}/SHA256SUMS"
    )
    return version, tag, checksums_url


def _wheel_name_from_manifest(manifest: bytes, version: str) -> str:
    try:
        content = manifest.decode("utf-8")
    except UnicodeDecodeError as error:
        raise InstallerError("The checksum manifest is not valid UTF-8.") from error
    prefix = f"disk_view-{version}-"
    wheels = []
    for line in content.splitlines():
        match = re.fullmatch(r"([0-9a-fA-F]{64})\s+\*?(.+)", line.strip())
        if match and match.group(2).startswith(prefix) and match.group(2).endswith(".whl"):
            wheels.append(match.group(2))
    if len(wheels) != 1:
        raise InstallerError(
            f"Expected exactly one version-matched wheel in SHA256SUMS; found {len(wheels)}."
        )
    return wheels[0]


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
    latest_tag: Callable[[], str] = _latest_tag,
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

    version, tag, checksums_url = latest_release(latest_tag)
    manifest = read_url(checksums_url, limit=MAX_CHECKSUM_BYTES)
    wheel_name = _wheel_name_from_manifest(manifest, version)
    expected = _expected_checksum(manifest, wheel_name)
    wheel_url = (
        f"https://github.com/{REPOSITORY}/releases/download/{tag}/{wheel_name}"
    )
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
