# Disk View troubleshooting

## Disk View cannot find a storage device

Disk View uses Linux block-device discovery through `lsblk` from util-linux. Install the util-linux package using your distribution's package manager and confirm `lsblk` is available on PATH. `findmnt` is required for trustworthy mount-state verification and guarded mount/unmount/eject operations. `blkid` enriches filesystem identity but is optional.

## Filesystem capacity is unavailable

Filesystem capacity is reported only when the host provides a consistent filesystem measurement for a discovered mount. An unavailable or contradictory value is shown as unknown rather than inferred from device capacity or rounded into a plausible percentage. Check that the filesystem is mounted and that the current user can inspect its mount and statvfs data.

## SMART or NVMe health is unavailable

Health telemetry is optional and requested on demand. Install `smartmontools` for `smartctl` and the NVMe command-line utility package for `nvme`. Hardware, controller, permissions and utility support vary; missing health data does not mean that a device is healthy or unhealthy.

## Mount or unmount fails

Ordinary inspection should run as an unprivileged user. Mount and unmount operations may require host privileges or an applicable polkit policy. Disk View does not silently elevate itself. Recheck the exact target and filesystem identity, and inspect the error returned by the host mount utilities. Do not work around permission errors by running the entire application as root.

## Installation fails with externally managed Python (PEP 668)

Do not use `sudo pip` or `--break-system-packages`. Install pipx using the operating-system package manager, clone the repository, and run the checksum-verifying bootstrap installer:

```sh
git clone https://github.com/zharia/disk_view.git
cd disk_view
python3 scripts/install_release.py
pipx ensurepath
```

The installer resolves the latest stable GitHub release, verifies the wheel against `SHA256SUMS`, and installs it into pipx. It also provides the recovery path for older installations such as 0.4.1, whose updater predates the PEP 668 guard. The current published 0.4.8 release includes that guard. Ensure `~/.local/bin` is on PATH and precedes any older system-wide `disk-view` command.

## The update command refuses to install

The in-application `--update` command installs only into the Python environment that launched Disk View. It refuses to invoke pip when that interpreter is an externally managed system Python. Use the repository's pipx bootstrap installer for a standalone installation, or the package manager that owns the installation.

## The application is showing stale or unknown information

A failed or incomplete refresh must not be interpreted as a zero value. Use the application's refresh command/key to request a new inventory, and check that `lsblk`, `findmnt`, sysfs and filesystem statistics are available. If a device has disappeared or telemetry has reset, the corresponding values may remain unknown until a new valid sample is collected.
