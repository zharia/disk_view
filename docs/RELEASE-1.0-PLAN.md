# Disk View 1.0 — Golden Path to Production

**Status:** Active release programme — W0 documentation/control-plane audit complete; W1–W6 remain open  
**Current published baseline:** 0.4.1  
**Target:** First production-quality 1.0 release  
**Governing rule:** Ship a trustworthy, installable, supportable storage application before adding further storage-management scope.

This document is the authoritative 1.0 delivery plan. The increment roadmap remains useful for feature history and implementation detail, but work is considered 1.0 work only when it advances an acceptance gate in this plan. Update this document as evidence changes. Do not mark a gate complete on the strength of intention, code inspection alone, or an unverified verbal assertion.

## 1. Product definition

Disk View 1.0 is a polished, dependable, keyboard-first Linux terminal application for understanding storage topology, filesystem capacity and activity, and performing a deliberately limited set of guarded storage operations.

The 1.0 product promise:

1. **Trustworthy information:** represent the storage stack faithfully; distinguish physical-device capacity from filesystem capacity; never invent values when telemetry is absent, contradictory or stale.
2. **Safe operation:** discovery and inspection are read-only. State-changing operations are explicit, narrowly scoped, confirmed, revalidated immediately before execution, and checked against observed post-operation state.
3. **Useful visualisation:** topology and disk visualisation are coherent, legible, responsive and navigable on real terminals, including over SSH.
4. **Operational resilience:** device changes, missing utilities, permission failures, malformed command output, timeouts and partial telemetry do not crash the application or silently corrupt the displayed state.
5. **Straightforward installation and maintenance:** a new user can install, launch, identify the installed version, upgrade and uninstall using a documented supported path without damaging or bypassing the operating system's Python package policy.
6. **Supportable release:** versioned source and binary distributions, checksums, release notes, licence, user documentation and reproducible release evidence are published together.

### Explicit 1.0 non-goals

Do not add filesystem repair, formatting, partition editing, RAID/LVM mutation, encryption changes, data recovery, automatic optimisation or destructive cleanup to reach 1.0. These require separate product and safety design decisions. The existing limited mount, unmount and removable-device power-off workflows remain subject to the safety gates below.

Do not broaden scope merely to make the application appear more feature-rich. Polish, correctness, installability and evidence take precedence.

## 2. Release principles and execution rules

- Work directly on the repository's existing default branch. Do not create branches or pull requests unless explicitly authorised.
- Fix root causes and related failure modes together; do not serialise work into arbitrary one-test-at-a-time changes.
- Keep a single authoritative status in this document and reconcile the README, roadmap, increment index, CLI reference and man page when facts change.
- Every claimed fix must have a regression test or a clearly identified manual acceptance procedure.
- Tests must not require root, real disks or destructive host changes. Host integration checks are separate, explicitly controlled acceptance activities.
- Preserve last-known-good inventory on failed refreshes; visibly distinguish stale, unknown and unavailable data from valid zero values.
- No silent update, privilege escalation, package-manager bypass or automatic storage mutation.
- Record commit identifiers, CI run URLs, test counts, supported environments and unresolved limitations. A green CI run is evidence for that run and commit only.
- Do not call a release gate complete until its evidence is linked here.

## 3. Current baseline — what is known

### Delivered capability

The repository records INC-001 through INC-005 as delivered: correctness/reliability hardening, structured storage topology, the primary TUI, directory-usage analysis, and guarded advanced operations. INC-006 restores the separate disk visualisation screen and adds live filesystem and block-I/O telemetry.

The project has a Python 3.10–3.13 automated test matrix, selected Ruff checks, compilation, wheel/source-distribution builds and package import smoke tests. Earlier engineering-audit records document 100-test and later 113-test baselines. The release workflow builds a wheel and source distribution, generates SHA-256 checksums and publishes a GitHub Release. Version 0.4.1 is the current published baseline recorded for this programme.

### Not yet demonstrated as production-ready

The following are not to be treated as complete merely because related code exists:

- Live terminal acceptance of the topology and visualisation screens at narrow, medium and wide sizes.
- Live observation of filesystem polling, block-I/O rates, health telemetry and device disappearance/reappearance on representative Linux hosts.
- End-to-end clean installation, upgrade and removal through the new checksum-verifying pipx release installer on a PEP 668 distribution; the CI pipx smoke test is being added, but real CachyOS host acceptance remains outstanding.
- End-to-end validation of the self-update contract for virtual environments and pipx, plus a clean bootstrap/recovery path for the already-published 0.4.1 updater on PEP 668 systems.
- A complete licence decision and repository licence file.
- A declared and tested Linux distribution/support matrix.
- End-to-end release rehearsal, clean-environment installation, upgrade, rollback/recovery guidance and uninstall verification.
- Final user-facing documentation, screenshots and release notes that match the shipped interface.
- Dependency/security review and a documented policy for handling vulnerabilities and supported dependency ranges.

## 4. Golden path — workstreams and exit criteria

Workstreams may proceed in parallel when dependencies permit. The numbered order expresses the release path, not a requirement to complete one isolated task before starting another.

### W0 — Establish the release control plane

**Objective:** Make the 1.0 target, status and evidence unambiguous.

- [x] Create this authoritative 1.0 plan.
- [x] Reconcile the README, development index, roadmap, INC-006 record and CLI reference with this plan.
- [x] Audit the current `master` documentation state, release workflow and latest CI evidence. The published 0.4.1 asset contents have not been independently re-downloaded in this audit.
- [x] Establish this single release checklist/status ledger with workstreams, acceptance criteria and evidence requirements.

**Exit:** There is one coherent, current account of what remains before 1.0; no stale status or contradictory release claim remains in primary documentation.

### W1 — Product correctness and storage safety

**Objective:** Prove that the information and actions can be trusted.

- [ ] Re-audit core inventory parsing and reconciliation against representative `lsblk`, `findmnt`, `blkid`, sysfs and `statvfs` fixtures, including unfamiliar devices, layered storage, multiple mounts, namespaces, disappearing devices and malformed/partial command output.
- [ ] Verify every capacity label, unit, denominator and percentage. Device capacity, filesystem total, used, free-to-user, reserved/unavailable and unknown values must remain distinct.
- [ ] Verify refresh races, stale snapshots, cancellation, worker lifecycle, application shutdown and device replacement.
- [ ] Re-audit mount/unmount/eject preconditions, exact target confirmation, identity revalidation, fail-closed behaviour and post-operation verification.
- [ ] Confirm the application never requires root for ordinary inspection and never invokes privileged commands without explicit user intent.
- [ ] Expand regression tests for any uncovered defect discovered by the audit.

**Exit:** No known high-severity correctness or safety defect remains open; all identified defects have regression coverage; the safety invariants are documented and demonstrable. Physical mutation tests remain controlled manual acceptance, not ordinary CI.

### W2 — TUI polish and live-host acceptance

**Objective:** Make the application feel finished, not merely functional.

- [ ] Review topology, details, disk visualisation, directory usage, dialogs, confirmations, empty states, error states and help on a real Linux terminal.
- [ ] Verify narrow, medium and wide terminal layouts; long device names, deep topology, many disks/partitions, missing values and large inventories.
- [ ] Verify keyboard focus, navigation consistency, shortcuts, scrolling, selection retention, filter/sort behaviour and return navigation.
- [ ] Verify visual hierarchy, spacing, alignment, graph legends, units, contrast, stale indicators and status messages. Routine background refreshes must not generate noisy success announcements.
- [ ] Observe live filesystem capacity polling, block read/write rates and rolling activity traces under real I/O; verify unknown/reset/disappearing-device behaviour.
- [ ] Exercise optional SMART/NVMe telemetry on available compatible hardware; document unavailable hardware coverage rather than pretending it was tested.
- [ ] Replace the README screenshot with current, genuine screenshots of the accepted interface.

**Exit:** The live UI acceptance record contains terminal dimensions, host/environment, scenarios exercised, screenshots and defects resolved. No visual acceptance claim rests solely on snapshot tests.

### W3 — Installation, update and removal

**Objective:** Make installation dependable on modern Linux distributions.

Supported installation methods must be chosen deliberately and tested end to end. Candidate paths:

1. **pipx (recommended for standalone Python applications):** install into an isolated managed environment; document install, upgrade, run and uninstall commands.
2. **Virtual environment / source install:** retain the developer and advanced-user path; document creation, installation, launch, upgrade and removal.
3. **Distribution package:** pursue only if maintainership and packaging are practical; do not imply an official distro package exists until published.

Required work:

- [x] Define the recommended standalone path: the repository's checksum-verifying pipx release installer. The source/virtual-environment route remains for developers and advanced users; no distro package is claimed.
- [ ] Test clean installation on supported distributions, including Arch/CachyOS with PEP 668 enforcement. A CI pipx wheel-install/launch/uninstall smoke test is now wired into the Python 3.12 job; real PEP 668 host acceptance remains open.
- [ ] Ensure installation does not require system-wide pip writes, `sudo pip`, or `--break-system-packages`.
- [ ] Decide the updater contract. A pipx install must be upgraded by pipx (or a deliberately implemented and tested pipx-aware updater); a venv install must update that venv. Never assume `sys.executable -m pip` is writable.
- [x] Narrow `--update` to writable virtual environments and add a separate pipx bootstrap/upgrade installer for GitHub Release assets. The installer verifies SHA256SUMS and never writes to system Python. Do not ship an updater that predictably fails on a supported installation.
- [ ] Verify update discovery, stable/pre-release filtering, version comparison, asset selection, SHA-256 validation, canonical wheel filename handling, interrupted downloads, pip failure and temporary-file cleanup.
- [ ] Verify upgrade from the previous supported release, clean reinstall, uninstall and recovery after a failed upgrade.
- [ ] Ensure `disk-view`, `python -m disk_view`, `--help`, `--version`, manual-page installation and package metadata behave consistently for each supported method.

**Exit:** A clean machine can install, launch, update and uninstall using documented commands. PEP 668 systems are explicitly tested. No update path silently changes environments or bypasses OS package policy.

### W4 — Packaging, compatibility and supply-chain hygiene

**Objective:** Publish a clean, defensible Python/Linux application package.

- [ ] Validate package metadata, dependency bounds, package data, entry points, source distribution and wheel contents.
- [ ] Test built wheel installation in an isolated environment, not only imports from the repository checkout.
- [ ] Review runtime and build dependencies for necessity, compatibility, maintenance health and known vulnerabilities.
- [ ] Decide whether to add a constraints/lock strategy for CI and release reproducibility; distinguish reproducible test environments from runtime dependency policy.
- [ ] Add an appropriate automated dependency/security audit and document its scope and limitations.
- [ ] Decide the supported Python versions and Linux distributions; ensure CI and documentation agree.
- [ ] Test terminal behaviour and external command compatibility against the declared util-linux baseline.
- [ ] Ensure no credentials, local paths, user data or host-specific identifiers enter release assets or logs.

**Exit:** Release artefacts install cleanly in isolated environments; compatibility claims match tested environments; dependency and security review has a recorded result.

### W5 — Documentation, licence and support readiness

**Objective:** Give users and maintainers the information needed to use and support 1.0.

- [ ] Resolve project licensing with the project owner and add the selected licence file and metadata. Until this is done, do not imply open-source redistribution rights.
- [ ] Finish the README: concise product description, accurate feature list, screenshots, requirements, recommended install, first launch, key reference, safety boundaries and support links.
- [ ] Finish the CLI reference and man page, including update/install-method behaviour and all current keyboard controls.
- [ ] Document supported distributions/Python versions and known limitations.
- [ ] Add troubleshooting for missing utilities, permissions, PEP 668, pipx/venv installation, unavailable health telemetry, stale inventory and failed updates.
- [ ] Add a concise security/safety reporting policy and contribution/development instructions.
- [ ] Ensure release notes describe user-visible changes, migration considerations and known limitations.

**Exit:** A new user can install and use the product without consulting development history; a maintainer can diagnose common failures; licence and support expectations are explicit.

### W6 — Release engineering and 1.0 candidate

**Objective:** Make the release repeatable and verifiable.

- [ ] Verify release workflow permissions, tag/version consistency, duplicate-tag rejection, release asset naming and checksum generation.
- [ ] Ensure the exact tagged source is what is built and published; avoid a release workflow whose source commit differs from the published tag.
- [ ] Add a release-candidate checklist and a clean-room rehearsal from a fresh checkout/tag.
- [ ] Run the full test matrix, static checks, package builds, installed-wheel smoke tests and dependency/security checks against the release candidate.
- [ ] Verify GitHub Release contains the wheel, source archive, checksum manifest and complete release notes.
- [ ] Verify checksums independently and test installation from the published assets.
- [ ] Confirm upgrade from the last supported stable version and document rollback/recovery.
- [ ] Tag and publish 1.0 only after all blocking gates are closed and the evidence is recorded here.

**Exit:** A release candidate passes every mandatory gate and a release rehearsal proves that published artefacts can be installed and run.

## 5. Mandatory 1.0 release gates

A 1.0 release is **NO-GO** if any of the following is true:

1. A known high-severity data-integrity, storage-safety or crash defect remains unresolved.
2. The recommended installation path fails on any declared supported distribution.
3. The updater can corrupt or bypass a managed Python environment, or documented upgrade instructions are absent.
4. Live terminal acceptance of both primary screens has not been recorded.
5. Core telemetry semantics or stale/unknown behaviour are misleading.
6. The test matrix, package build or installed-artifact smoke test fails.
7. The release tag, package version and artefact metadata disagree.
8. Checksums are absent or fail verification.
9. The licence decision is unresolved or repository licensing metadata contradicts the published licence.
10. Primary documentation materially misrepresents shipped behaviour or supported platforms.

### Required release evidence

| Evidence | Required record |
|---|---|
| Source baseline | Exact commit SHA and release tag |
| Automated quality | CI run URL, matrix, test count, static-check result |
| Packaging | Wheel/sdist build and isolated install/import results |
| Installation | Clean install, launch, upgrade and uninstall on each supported method/platform |
| Live UI | Host/distribution, terminal dimensions, scenarios and screenshots |
| Storage safety | Regression coverage and controlled manual acceptance record |
| Release assets | Published asset links and independently verified SHA-256 results |
| Documentation | README, CLI reference, man page, troubleshooting and release notes |
| Licence | Selected licence and committed file |

## 6. Status ledger

Update this table as work is completed. A status of **Implemented** is not equivalent to **Accepted**; the evidence column must support the latter.

| Workstream | Status | Current evidence / outstanding work |
|---|---|---|
| W0 — Release control plane | **Complete** | Plan and cross-document links committed; current release workflow inspected; documentation commit `7576b37d9082d626e65e85668e651e9401149d77` passed CI run [52675983799](https://github.com/zharia/disk_view/actions/runs/52675983799), with all four Python 3.10–3.13 jobs successful. Published 0.4.1 asset bytes were not independently re-downloaded in this audit. |
| W1 — Correctness and safety | In progress | Fresh review corrected malformed boolean telemetry and non-finite/out-of-range filesystem percentages (CI #394/#395 passed all four Python versions). A further review found missing block-device size was coerced to 0 B; storage models now allow unknown size, inventory parsing preserves None, and capacity sorting/overview handle unknown values. CI #422 caught two remaining model fields still typed as non-optional; commit `cdc5fab` corrected them. CI run [52678389419](https://github.com/zharia/disk_view/actions/runs/52678389419) (#424) passed all four Python versions with 143 tests; the corrected unknown-capacity models/parser/UI path is now verified. Continue the broader inventory, capacity, concurrency and operation-safety audit. |
| W2 — TUI polish/live acceptance | In progress | INC-006 automated work exists; live host/terminal acceptance and screenshot refresh remain. |
| W3 — Install/update/removal | **Implementation in progress; acceptance blocked** | Development updater now detects a PEP 668-managed base interpreter and refuses before asset download or pip execution; regression tests added in commits `44c70f1` and `7c71916`. README, CLI reference and man page now state the guard and the 0.4.1 limitation. CI runs [52676861554](https://github.com/zharia/disk_view/actions/runs/52676861554) (#389), [52676977945](https://github.com/zharia/disk_view/actions/runs/52676977945) (#391) and [52676988298](https://github.com/zharia/disk_view/actions/runs/52676988298) (#392) completed successfully across Python 3.10–3.13. Run 391 includes the release-workflow output-step correction; run 392 includes direct PEP 668 marker-detection coverage. Runs 394/395 are testing the subsequent telemetry-parser changes. Still required: test the new code on a real PEP 668 host, verify pipx/venv install-upgrade-uninstall, and provide a safe bootstrap path for users still running 0.4.1. Still required: test the new code on a real PEP 668 host, verify pipx/venv install-upgrade-uninstall, and provide a safe bootstrap path for users still running 0.4.1. |
| W4 — Packaging/compatibility/security | **In progress** | Wheel/sdist build and isolated import smoke tests exist. CI now adds pip-audit --strict -r requirements.txt in the Python 3.12 job and release workflow. The first audit attempt failed because pip-audit cannot resolve the unpublished Disk View project itself from PyPI; the audit was narrowed to the declared runtime dependency manifest. The revised audit step passed in runs [52678159505](https://github.com/zharia/disk_view/actions/runs/52678159505) (#417) and [52678164125](https://github.com/zharia/disk_view/actions/runs/52678164125) (#418). Runs [52678389419](https://github.com/zharia/disk_view/actions/runs/52678389419) (#424) and [52678839191](https://github.com/zharia/disk_view/actions/runs/52678839191) (#438) also reported 'No known vulnerabilities found' for the declared runtime dependency set. Support matrix and cross-distribution util-linux compatibility review remain. |
| W5 — Documentation/licence/support | In progress | Existing README/CLI/man docs; licence decision, installation/troubleshooting guidance and final reconciliation remain. |
| W6 — Release engineering | **Implementation in progress** | Release workflow now prepares the versioned source first, runs release-gating tests against that exact source commit, records its SHA, and targets the release tag at that SHA (`a552a82`). CI runs 389, 391 and 392 passed all four Python jobs; run 391 includes the release-workflow output-step correction. The release workflow itself has not yet been executed end to end. Still required: successful execution of the release workflow, clean-room release rehearsal, published-asset checksum verification and upgrade/rollback test. Still required: successful execution of the release workflow itself, clean-room release rehearsal, published-asset checksum verification and upgrade/rollback test. |

## 7. Verification record

### Documentation/control-plane change

- Latest documentation commit: `7576b37d9082d626e65e85668e651e9401149d77`.
- CI: [run 52675983799](https://github.com/zharia/disk_view/actions/runs/52675983799), workflow run #381.
- Result: **success**; Python 3.10, 3.11, 3.12 and 3.13 jobs all completed successfully.
- Verified job steps: dependency installation, application/test compilation, Ruff checks, wheel and source-distribution build plus smoke test, and regression suite.
- Scope of this evidence: it verifies the repository's automated software checks at this commit. It does **not** validate the accuracy of every prose statement, live terminal behaviour, physical storage operations, installation on CachyOS, or the published 0.4.1 asset contents.
- Cross-document retrieval check: the README, development index, roadmap, INC-006 and CLI reference were fetched from the default branch after the edits; their intended 1.0 references and PEP 668 policy text are present.


### Updater safety and release-source integrity changes

- Updater guard: commit [44c70f1](https://github.com/zharia/disk_view/commit/44c70f1d4fcca82c5716399f8ece4d0c924613a5) checks the PEP 668 marker in the base interpreter and refuses a self-update before downloading assets or invoking pip. Virtual environments, including pipx environments, are not rejected by this check.
- Regression coverage: commit [7c71916](https://github.com/zharia/disk_view/commit/7c7191641bd176931172ff7f2e398efc0521689d) tests the PEP 668 refusal path and verifies that a virtual environment is not misclassified. Commit [ed98bcc](https://github.com/zharia/disk_view/commit/ed98bccdb28e4fb99b9f8d3a0a8b415d6486fc7d) directly tests detection of the PEP 668 marker in the base interpreter.
- Release-source integrity: commit [a552a82](https://github.com/zharia/disk_view/commit/a552a828eba052bfdbcca0bb83bd7dc696d631c8) moves release-gating tests after version preparation and captures the exact source commit SHA. Commit [368e836](https://github.com/zharia/disk_view/commit/368e8363e5e04e864e80ce71aa00620bedd8ec70) adds the required `prepare` step identifier so the publisher can target that SHA. The build therefore runs against the source commit intended to be tagged rather than relying on the moving `master` ref.
- User documentation: commits [edf649a](https://github.com/zharia/disk_view/commit/edf649a482485d1ce8776da75d23027559e2f9bd), [27e61da](https://github.com/zharia/disk_view/commit/27e61daef260661e8776bbb4f3a51f94b0f74e12), [044cd3e](https://github.com/zharia/disk_view/commit/044cd3e7beb663d0482e7577804dbbd0a316f448) and [00544af](https://github.com/zharia/disk_view/commit/00544af58ea036d93f3aeff460381d515aa5ae59) reconcile the README, CLI reference and manual with the new behaviour and its legacy 0.4.1 limitation.
- CI: [run 52676861554](https://github.com/zharia/disk_view/actions/runs/52676861554) (#389), [run 52676977945](https://github.com/zharia/disk_view/actions/runs/52676977945) (#391) and [run 52676988298](https://github.com/zharia/disk_view/actions/runs/52676988298) (#392) completed successfully on all four Python versions. Run 391 includes the prepare output fix; run 392 includes direct PEP 668 marker-detection coverage. Subsequent telemetry parser commits are under CI runs #394 and #395.
- Important limitation: this code change does not alter the already-published 0.4.1 wheel. A user whose only installed copy is 0.4.1 on a PEP 668-managed base interpreter still needs a separate supported bootstrap route; that route has not yet been proven.


### Storage telemetry parser correction

- Fresh source review found that an unrecognised lsblk boolean token was silently coerced to false, and the generic float parser accepted non-finite values such as nan/inf. The filesystem usage percentage parser also did not constrain the value to the valid 0–100 range.
- Commit [2b1fa93](https://github.com/zharia/disk_view/commit/2b1fa93480d904ee30d7c9e6f73ccc4de93bae9a) now maps only recognised true/false tokens, retains unrecognised booleans as unknown, rejects non-finite floats, and rejects usage percentages outside 0–100.
- Commit [278343f](https://github.com/zharia/disk_view/commit/278343f36a1ff7769b6db6b082d80ca58f5fe6de) adds regression coverage for those cases.
- CI run [52677169337](https://github.com/zharia/disk_view/actions/runs/52677169337) (#394) passed all four Python versions. Run [52677183760](https://github.com/zharia/disk_view/actions/runs/52677183760) (#395) also passed all four Python versions.


### pipx bootstrap installer and CI integration

- Commit [79b78de](https://github.com/zharia/disk_view/commit/79b78ded52a6613cc48f6b21f45920614719a936) adds `scripts/install_release.py`. It resolves the latest stable release, selects the version-matched wheel, downloads the SHA256SUMS manifest, verifies the wheel digest, and delegates installation to `pipx install --force` using a temporary canonical wheel filename. It does not invoke pip against the system interpreter.
- Commit [47e6749](https://github.com/zharia/disk_view/commit/47e67491cb3af22a353f35ffc809c2faed6fd192) adds tests for asset selection, checksum enforcement, canonical filename, temporary cleanup, pipx absence and rejection of non-GitHub asset URLs.
- CI now builds a wheel, installs it into a pipx-managed virtual environment, runs `disk-view --version`, and uninstalls it. This smoke test runs in the Python 3.12 matrix job because current pipx releases require Python 3.11 or newer. Private `PIPX_HOME`, `PIPX_BIN_DIR` and `PIPX_MAN_DIR` are set for hosted-runner isolation.
- First pipx CI attempt failed because pipx defaulted to shared `/opt/pipx`; this was a runner configuration issue, not an application failure. Workflow commits [06733d5](https://github.com/zharia/disk_view/commit/06733d58a8aa9a18e7750e248224d98e21a0c92b) and [d02ae2a](https://github.com/zharia/disk_view/commit/d02ae2aee2e62acab0cd29086d883e2c43b88f70) now use private runner directories. Runs [52677853355](https://github.com/zharia/disk_view/actions/runs/52677853355) (#407) and [52677859259](https://github.com/zharia/disk_view/actions/runs/52677859259) (#408) passed all four Python jobs; the pipx installation/launch/uninstall step passed on Python 3.12. Run #412 failed because pipx selected the GitHub Actions Python under /opt, which pipx correctly rejected as untrusted. Commit [746664c](https://github.com/zharia/disk_view/commit/746664ccd7459f72c718318272a258d1ee9c6d1c) sets PIPX_DEFAULT_PYTHON to the trusted system interpreter for CI; run [52678159505](https://github.com/zharia/disk_view/actions/runs/52678159505) (#417) then passed all four Python jobs, including the pipx install, real GitHub release bootstrap, wheel replacement and uninstall. Commit [968c3ad](https://github.com/zharia/disk_view/commit/968c3ad3cf81e96eca2e2f45728d40c51d25f26b) subsequently reorders the test to bootstrap from the published release first and then replace it with the just-built wheel. Run [52678389419](https://github.com/zharia/disk_view/actions/runs/52678389419) (#424) passed all four Python versions. Its Python 3.12 job executed the bootstrap from the published release, replaced it with the locally built wheel, ran the application and uninstalled it. The full suite passed 143 tests. The subsequent bootstrap test hit GitHub's unauthenticated API rate limit; commits [937f788](https://github.com/zharia/disk_view/commit/937f7886184f6d7592ab42c39d2688346bf72868) and [8b50b7e](https://github.com/zharia/disk_view/commit/8b50b7e2b2edab4b78a5f7bc7fb2bf3b2775a6c5) now resolve the latest stable release through GitHub's /releases/latest redirect and derive the exact wheel from SHA256SUMS, avoiding the rate-limited API. Runs #440/#441 are verifying this final change.
- The installer does not install pipx itself. Users must install pipx using their distribution's package manager, then run the installer from a repository checkout. `~/.local/bin` must precede an older system-wide `disk-view` on PATH.


### Dependency vulnerability audit

- CI now creates a clean audit virtual environment, installs the declared project dependencies and pip-audit, then runs `pip-audit --strict` in the Python 3.12 job. The release workflow also runs the same strict audit before building release assets.
- This checks known advisories for the resolved installed dependency set at build time; it does not prove absence of unknown vulnerabilities or replace ongoing monitoring.
- CI runs [52677958619](https://github.com/zharia/disk_view/actions/runs/52677958619) (#410) and [52677963565](https://github.com/zharia/disk_view/actions/runs/52677963565) (#411) were in progress when this record was prepared.


### Missing block capacity remains unknown

- Review found `_parse_nodes` used `optional_int(size) or 0`, causing an absent measurement to be represented as a genuine zero-byte device. This contradicted the data-integrity rule that missing measurements must remain unavailable.
- Commits [22d95de](https://github.com/zharia/disk_view/commit/22d95def278473a957d17aab5e9d37cda067b14f), [c9e154c](https://github.com/zharia/disk_view/commit/c9e154cef1c281076c17aff8e9ae90415036f279) and [fa3a85e](https://github.com/zharia/disk_view/commit/fa3a85e1ea46f9dd1462a8d4e767ec8dde864095) changed the storage model/parser/UI path to retain unknown capacity and sort it safely. Commit [7a0fe78](https://github.com/zharia/disk_view/commit/7a0fe78d42f6c72c33f2a854bc029710d9777294) added regression coverage distinguishing missing capacity from a real zero.
- CI #420–#422 exposed that BlockDevice and PartitionInfo still required integer size even though StorageNode allowed None. Commit [cdc5fa](https://github.com/zharia/disk_view/commit/cdc5fabceef2dd3016ef9de914542f8c97bb4554) made those fields optional as well; run [52678389419](https://github.com/zharia/disk_view/actions/runs/52678389419) (#424) will verify the complete correction.


### Release metadata consistency

- The release workflow previously updated pyproject.toml but left the manual page header at the prior version, producing a version-mismatched distribution. On workflow_dispatch it now updates both the package version and the man-page version/date in the same source commit; on tag pushes it refuses a tag if either metadata source disagrees.
- Commit [bbc0c80](https://github.com/zharia/disk_view/commit/bbc0c806489ec614e945d256ce3b0051cf012e09) implements the synchronized update and tag validation. Commit [02f6da2](https://github.com/zharia/disk_view/commit/02f6da21c72f622172cd4314087f9d480a730791) adds a regression test requiring pyproject.toml and the man-page version to match.
- The workflow YAML parser check passed on run #427. CI run #429 validated the workflow YAML and package/manual update source. Run #430 caught an over-escaped regular expression in the new manual-version regression test; commit [6323fa6](https://github.com/zharia/disk_view/commit/6323fa62e412b971b88b13879c7130c1d8963397) corrects the matcher. Runs #431 onward cover the corrected test and negative block-capacity validation.


- The in-application updater initially still used the rate-limited GitHub Releases API even after the bootstrap script was corrected. Commits [58b86c5](https://github.com/zharia/disk_view/commit/58b86c522291a70ea3466f461a4aa38f00ffdf27), [7e13757](https://github.com/zharia/disk_view/commit/7e137573167a07da420745dc4ccb1acf5e5d91a7), [55cf34a](https://github.com/zharia/disk_view/commit/55cf34ac55a7cc808fff704c7cd059e7230131d2), [4af2433](https://github.com/zharia/disk_view/commit/4af2433b4f4054150972f292ef896a996aca583f) and [a74f982](https://github.com/zharia/disk_view/commit/a74f9822d89edf303c1ff839838a55c70ba8e48c) move the in-app updater to the same redirect + SHA256SUMS discovery model and add tests for redirect parsing, manifest-based wheel selection and checksum behaviour. This removes the unauthenticated API rate-limit dependency from both update paths. CI runs #445/#446 are pending.

## 8. Definition of done

Disk View 1.0 is done when every mandatory gate in section 5 is closed with evidence; all workstreams have an accepted exit record; the release candidate is built from the exact tagged commit; published artefacts pass independent checksum and clean-install verification; and the user-facing documentation describes the actual release.

Until then, describe the application as a pre-1.0 release. Do not substitute a date, a feature count, a green unit-test run or a successful GitHub publication for production readiness.

## 9. Change control

Any proposal to add scope before 1.0 must state which release gate it satisfies, what it displaces, and why it is necessary for the 1.0 product promise. New storage mutation capabilities are deferred by default. Changes to the release gates require an explicit documented decision, not silent omission.
