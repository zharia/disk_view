"""Secure, explicit self-updates from published GitHub releases."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import sysconfig
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

REPOSITORY = "zharia/disk_view"
LATEST_RELEASE_API = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
USER_AGENT = "Disk-View-Updater"
REQUEST_TIMEOUT = 20
MAX_ASSET_BYTES = 128 * 1024 * 1024
MAX_CHECKSUM_BYTES = 1024 * 1024


class UpdateError(RuntimeError):
    """Raised when a release cannot be safely checked or installed."""


@dataclass(frozen=True)
class Release:
    version: str
    tag: str
    wheel_name: str
    wheel_url: str
    checksums_url: str
    published_at: str | None = None


def _version_key(value: str) -> tuple[int, int, int]:
    match = re.fullmatch(r"v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", value)
    if not match:
        raise UpdateError(f"Unsupported release version {value!r}; expected MAJOR.MINOR.PATCH.")
    return tuple(int(part) for part in match.groups())


def _read_url(url: str, *, limit: int) -> bytes:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            data = response.read(limit + 1)
    except urllib.error.HTTPError as exc:
        if exc.code == 404 and url == LATEST_RELEASE_API:
            raise UpdateError(
                f"No published stable release exists yet for {REPOSITORY}."
            ) from exc
        raise UpdateError(f"Could not retrieve release data: {exc}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise UpdateError(f"Could not retrieve release data: {exc}") from exc
    if len(data) > limit:
        raise UpdateError("Release asset exceeds the permitted download size.")
    return data


def _github_asset_url(value: object, name: str) -> str:
    if not isinstance(value, str):
        raise UpdateError(f"Release is missing the download URL for {name}.")
    from urllib.parse import urlparse

    parsed = urlparse(value)
    if parsed.scheme != "https" or parsed.hostname != "github.com":
        raise UpdateError(f"Refusing non-GitHub or non-HTTPS release asset URL for {name}.")
    return value


def fetch_latest_release() -> Release:
    """Fetch and validate the latest stable release and its required assets."""
    try:
        payload = json.loads(_read_url(LATEST_RELEASE_API, limit=MAX_CHECKSUM_BYTES))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise UpdateError("GitHub returned an invalid release response.") from exc
    if not isinstance(payload, dict) or payload.get("draft") or payload.get("prerelease"):
        raise UpdateError("GitHub did not return a published stable release.")

    tag = payload.get("tag_name")
    if not isinstance(tag, str):
        raise UpdateError("The latest release has no valid tag.")
    release_version = tag[1:] if tag.startswith("v") else tag
    _version_key(release_version)

    assets = payload.get("assets")
    if not isinstance(assets, list):
        raise UpdateError("The latest release does not contain an asset list.")
    expected_prefix = f"disk_view-{release_version.replace('-', '_')}-"
    wheel = next(
        (
            asset for asset in assets
            if isinstance(asset, dict)
            and isinstance(asset.get("name"), str)
            and asset["name"].startswith(expected_prefix)
            and asset["name"].endswith(".whl")
        ),
        None,
    )
    checksums = next(
        (
            asset for asset in assets
            if isinstance(asset, dict) and asset.get("name") == "SHA256SUMS"
        ),
        None,
    )
    if wheel is None or checksums is None:
        raise UpdateError(
            f"Release {tag} is incomplete: expected a version-matched wheel and SHA256SUMS."
        )
    return Release(
        version=release_version,
        tag=tag,
        wheel_name=wheel["name"],
        wheel_url=_github_asset_url(wheel.get("browser_download_url"), wheel["name"]),
        checksums_url=_github_asset_url(
            checksums.get("browser_download_url"), "SHA256SUMS"
        ),
        published_at=payload.get("published_at"),
    )


def check_for_update(installed_version: str) -> tuple[Release, bool]:
    release = fetch_latest_release()
    return release, _version_key(release.version) > _version_key(installed_version)


def _expected_checksum(manifest: bytes, filename: str) -> str:
    try:
        text = manifest.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise UpdateError("The release checksum manifest is not valid UTF-8.") from exc
    for line in text.splitlines():
        match = re.fullmatch(r"([0-9a-fA-F]{64})\s+\*?(.+)", line.strip())
        if match and match.group(2) == filename:
            return match.group(1).lower()
    raise UpdateError(f"SHA256SUMS does not contain an entry for {filename}.")


def _is_externally_managed_environment() -> bool:
    """Return whether pip would be blocked by PEP 668 in this interpreter."""
    # PEP 668 applies to the base interpreter. Virtual environments (including
    # pipx environments) are intentionally writable and remain supported.
    if sys.prefix != sys.base_prefix:
        return False
    stdlib = Path(sysconfig.get_path("stdlib"))
    return (stdlib / "EXTERNALLY-MANAGED").is_file()


def install_latest_release(
    installed_version: str,
    *,
    runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> tuple[Release, bool]:
    """Download, verify and install the latest wheel into this Python environment."""
    release, available = check_for_update(installed_version)
    if not available:
        return release, False

    if _is_externally_managed_environment():
        raise UpdateError(
            "This installation runs from an externally managed system Python (PEP 668), "
            "so Disk View cannot update itself with pip. Install Disk View in an isolated "
            "environment with pipx, then manage upgrades with pipx; alternatively use "
            "the package manager that installed it. No files were changed."
        )

    manifest = _read_url(release.checksums_url, limit=MAX_CHECKSUM_BYTES)
    expected = _expected_checksum(manifest, release.wheel_name)
    wheel_data = _read_url(release.wheel_url, limit=MAX_ASSET_BYTES)
    actual = hashlib.sha256(wheel_data).hexdigest()
    if actual != expected:
        raise UpdateError(
            f"Checksum verification failed for {release.wheel_name}; nothing was installed."
        )

    with tempfile.TemporaryDirectory(prefix="disk-view-update-") as temporary_dir:
        # pip validates wheel filenames against the wheel naming convention;
        # a generic temporary basename is not a valid wheel even with a .whl suffix.
        temporary_path = Path(temporary_dir) / release.wheel_name
        temporary_path.write_bytes(wheel_data)
        result = runner(
            [
                sys.executable, "-m", "pip", "install", "--upgrade",
                "--force-reinstall", str(temporary_path),
            ],
            check=False,
        )
        if result.returncode != 0:
            raise UpdateError(
                "The verified release was downloaded, but pip could not install it. "
                "Check the environment's package permissions and pip output."
            )
    return release, True
