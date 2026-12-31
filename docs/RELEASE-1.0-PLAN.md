# Disk View 1.0 — Golden Path to Production

**Status:** Active release programme — W0 documentation/control-plane audit complete; W1–W6 remain open  
**Current published baseline:** 0.4.8  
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

The project has a Python 3.10–3.13 automated test matrix, selected Ruff checks, compilation, wheel/source-distribution builds and package import smoke tests. Earlier engineering-audit records document 100-test and later 113-test baselines. The release workflow builds a wheel and source distribution, generates SHA-256 checksums and publishes a GitHub Release. Version 0.4.8 is now the current published baseline; the release includes the PEP 668-safe updater and the checksum-verifying pipx bootstrap remains the recommended standalone route.

### Not yet demonstrated as production-ready

The following are not to be treated as complete merely because related code exists:

- Live terminal acceptance of the topology and visualisation screens at narrow, medium and wide sizes.
- Live observation of filesystem polling, block-I/O rates, health telemetry and device disappearance/reappearance on representative Linux hosts.
- Clean install, launch, reinstallation/upgrade and uninstall through virtualenv and pipx now pass automated CI smoke tests; real Arch/CachyOS PEP 668 host acceptance remains outstanding.
- A real published-version upgrade/rollback is not yet demonstrated. The latest stable release is 0.4.8 and includes the PEP 668 guard; 0.4.1 remains a legacy installation requiring migration through the pipx bootstrap. The repository bootstrap installer has been exercised against the published release in CI.
- A complete licence decision and repository licence file.
- A declared and tested Linux distribution/support matrix.
- End-to-end release rehearsal, clean-environment installation, upgrade, rollback/recovery guidance and uninstall verification.
- Final user-facing documentation, screenshots and release notes that match the shipped interface.
- A broader dependency-maintenance/constraints policy and a documented vulnerability-response process; the automated pip-audit gate is now in place and reports no known vulnerabilities for the declared runtime dependency set.

## 4. Golden path — workstreams and exit criteria

Workstreams may proceed in parallel when dependencies permit. The numbered order expresses the release path, not a requirement to complete one isolated task before starting another.

### W0 — Establish the release control plane

**Objective:** Make the 1.0 target, status and evidence unambiguous.

- [x] Create this authoritative 1.0 plan.
- [x] Reconcile the README, development index, roadmap, INC-006 record and CLI reference with this plan.
- [x] Audit the current `master` documentation state, release workflow and latest CI evidence. The published 0.4.8 wheel is installed by the bootstrap integration in CI; its release also contains an sdist and SHA256SUMS. Independent local re-download/checksum verification of all release assets remains outstanding.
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

- [ ] Deliver [INC-007 — Terminal-native product polish](../increments/INC-007-terminal-product-polish.md), using its five milestone gates and eighteen sprint acceptance plans.
- [ ] Apply a consistent semantic visual language, spacing/alignment system and information hierarchy across topology, details, disk visualisation, directory usage, dialogs, confirmations, empty states, errors and help.
- [ ] Refine device/filesystem identity, topology relationships, details grouping, IEC capacity units, used/available/reserved graphs, and visible filter/sort state.
- [ ] Refine live read/write throughput, rolling activity traces, health presentation, freshness/source confidence, stale-state distinction and material-change indicators without notification noise.
- [ ] Audit keyboard bindings and focus; add persistent context-sensitive key hints, a terminal-native command palette, contextual actions, improved search/sorting, safe navigation history and complete in-app help. Palette actions must reuse existing guarded handlers.
- [ ] Verify narrow, medium and wide terminal layouts; long device names, deep topology, many disks/partitions, missing values and large inventories.
- [ ] Verify ASCII/low-Unicode and monochrome/limited-colour fallbacks, light/dark terminal legibility, redraw stability, no flicker, resize behaviour, focus/selection/scroll retention and clean shutdown.
- [ ] Exercise empty, no-results, missing-utility, permission-denied, unsupported-hardware, stale/partial telemetry, timeout and disappearing-device states with explicit recovery behaviour.
- [ ] Verify keyboard focus, navigation consistency, shortcuts, scrolling, selection retention, filter/sort behaviour and return navigation.
- [ ] Verify visual hierarchy, spacing, alignment, graph legends, units, contrast, stale indicators and status messages. Routine background refreshes must not generate noisy success announcements.
- [ ] Observe live filesystem capacity polling, block read/write rates and rolling activity traces under real I/O; verify unknown/reset/disappearing-device behaviour.
- [ ] Exercise optional SMART/NVMe telemetry on available compatible hardware; document unavailable hardware coverage rather than pretending it was tested.
- [ ] Replace the README screenshot with current, genuine screenshots of the accepted interface.

**Exit:** The live UI acceptance record contains terminal dimensions, host/environment, scenarios exercised, screenshots and defects resolved. No visual acceptance claim rests solely on snapshot tests.

### W3 — Installation, update and removal

**Objective:** Make installation dependable on modern Linux distributions.

The 1.0 supported installation paths are:

1. **pipx (recommended standalone path):** use the repository's checksum-verifying `scripts/install_release.py` bootstrap/upgrade installer. It installs the release wheel into an isolated pipx environment.
2. **Virtual environment / source install:** retain the developer and advanced-user path; document creation, installation, launch, upgrade and removal.
3. **Distribution package:** not currently provided. Do not imply an official distro package exists until one is published and maintained.

Required work:

- [x] Define the recommended standalone path: the repository's checksum-verifying pipx release installer. The source/virtual-environment route remains for developers and advanced users; no distro package is claimed.
- [ ] Test clean installation on supported distributions, including Arch/CachyOS with PEP 668 enforcement. CI now exercises the checksum bootstrap against the published release and the built wheel in pipx, plus virtualenv install/reinstall/uninstall. These tests run on Ubuntu; real Arch/CachyOS PEP 668 host acceptance remains open.
- [x] Ensure the recommended installer uses pipx and never writes to system Python; the in-app updater rejects a PEP 668-managed base interpreter. No `sudo pip` or `--break-system-packages` path is used.
- [x] Define the updater contract: `--update` updates only the writable environment running Disk View; a PEP 668 base interpreter is refused before download/pip; pipx installations can be bootstrapped/reinstalled/upgraded through the separate checksum-verifying pipx installer. Never assume a system `sys.executable -m pip` is writable.
- [x] Narrow `--update` to writable virtual environments and add a separate pipx bootstrap/upgrade installer for GitHub Release assets. The installer verifies SHA256SUMS and never writes to system Python. Do not ship an updater that predictably fails on a supported installation.
- [x] Add regression coverage for latest-stable redirect discovery (pre-release tags rejected), numeric version comparison, manifest-based asset selection, SHA-256 validation, canonical wheel filename handling, interrupted downloads, pip failure and temporary-file cleanup. CI #460 passed all four Python versions with these tests. Real version-to-version upgrade remains separately open.
- [ ] Verify upgrade from the previous supported release, clean reinstall, uninstall and recovery after a failed upgrade.
- [ ] Ensure `disk-view`, `python -m disk_view`, `--help`, `--version`, manual-page installation and package metadata behave consistently for each supported method.

**Exit:** A clean machine can install, launch, update and uninstall using documented commands. PEP 668 systems are explicitly tested. No update path silently changes environments or bypasses OS package policy.

### W4 — Packaging, compatibility and supply-chain hygiene

**Objective:** Publish a clean, defensible Python/Linux application package.

- [x] Validate package metadata, dependency bounds, package data, entry points, source distribution and wheel contents through the build/import checks and package/manual version-consistency regression test.
- [x] Test built wheel installation in isolated virtualenv and pipx environments, including launch and uninstall.
- [x] Review declared runtime dependencies: the application currently has two direct runtime dependencies (Textual and Pydantic), each bounded to a compatible major-version range; no additional runtime package is required by the reviewed feature set. The strict CI audit covers the resolved runtime requirements. Build/test tools are installed separately by CI and are not part of the runtime dependency set; their versions are not yet pinned, so byte-for-byte environment reproducibility is not claimed.
- [ ] Decide whether to add a constraints/lock strategy for CI and release reproducibility; distinguish reproducible test environments from runtime dependency policy.
- [x] Add a strict automated dependency audit and document its scope and limitations. `pip-audit --strict -r requirements.txt` passes in CI; it audits the declared runtime dependency set, not unpublished project metadata.
- [x] Declare the presently verified Python range as 3.10–3.13, matching the CI matrix and README. Linux remains the target OS; the automated reference environment is GitHub-hosted Ubuntu. No broader distribution support claim is made until distro-specific host acceptance is recorded.
- [ ] Test terminal behaviour and external command compatibility against the declared util-linux baseline.
- [ ] Ensure no credentials, local paths, user data or host-specific identifiers enter release assets or logs.

**Exit:** Release artefacts install cleanly in isolated environments; compatibility claims match tested environments; dependency and security review has a recorded result.

### W5 — Documentation, licence and support readiness

**Objective:** Give users and maintainers the information needed to use and support 1.0.

- [ ] Resolve project licensing with the project owner and add the selected licence file and metadata. Until this is done, do not imply open-source redistribution rights.
- [ ] Finish the README: concise product description, accurate feature list, screenshots, requirements, recommended install, first launch, key reference, safety boundaries and support links.
- [x] Reconcile the CLI reference and man page with current update/install-method behaviour and keyboard controls; release workflow now updates/checks the man-page version alongside package version.
- [ ] Document supported distributions/Python versions and known limitations.
- [ ] Add troubleshooting for missing utilities, permissions, PEP 668, pipx/venv installation, unavailable health telemetry, stale inventory and failed updates.
- [x] Add a concise security reporting policy (`SECURITY.md`) and contribution/development instructions (`docs/CONTRIBUTING.md`); link both from the README.
- [ ] Ensure release notes describe user-visible changes, migration considerations and known limitations.

**Exit:** A new user can install and use the product without consulting development history; a maintainer can diagnose common failures; licence and support expectations are explicit.

### W6 — Release engineering and 1.0 candidate

**Objective:** Make the release repeatable and verifiable.

- [x] Implement and statically verify release workflow permissions, tag/version consistency, fail-closed duplicate-tag rejection, release asset naming and SHA256SUMS generation. End-to-end execution remains a separate gate.
- [x] Make the exact prepared source SHA the release tag target; test that release-gating checks precede pushing the versioned source commit and publishing the release. End-to-end execution remains a separate gate.
- [ ] Add a release-candidate checklist and a clean-room rehearsal from a fresh checkout/tag.
- [x] Add and pass the full Python 3.10–3.13 test matrix, static checks, wheel/sdist builds, installed-wheel smoke tests, pipx/venv lifecycle checks and dependency audit on the current pre-release source. Re-run these checks against the eventual release candidate.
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
| W1 — Correctness and safety | In progress | Corrected malformed booleans, non-finite/out-of-range percentages, missing/negative block sizes and fractional/boolean integer telemetry. CI run [52679965893](https://github.com/zharia/disk_view/actions/runs/52679965893) (#466) passed all four Python versions with 149 tests, including the release-workflow ordering assertions and interrupted-download test. Broader inventory reconciliation, refresh concurrency, worker shutdown and guarded-operation safety audit remain. |
| W2 — TUI polish/live acceptance | In progress | INC-007 implementation is active across all five milestones. Semantic styling, grouped storage details, telemetry/change awareness, contextual palette/help, previous-selection navigation, ASCII fallback and responsive/performance regressions are recorded in [the increment evidence packet](../increments/evidence/INC007-M1-M5-implementation.md). CI #633 passed 171 regression tests on Python 3.10–3.13 and the packaging/install/audit gates. Remaining focus/degraded-state/performance review, independent second-party review and genuine live-host acceptance are open; no completion is claimed. |
| W3 — Install/update/removal | **Implementation in progress; host acceptance blocked** | PEP 668 guard, redirect-based in-app updater, checksum-verifying pipx bootstrap and documented migration from legacy 0.4.1 are implemented. Published v0.4.8 contains the PEP 668 guard. Exact-commit CI run [1304](https://github.com/zharia/disk_view/actions/runs/53054404551) passed all four Python versions and, on Python 3.12, verified a real published v0.4.7 → v0.4.8 in-app update, a separate v0.4.7 → v0.4.8 pipx-bootstrap upgrade, candidate-wheel replacement, launch and uninstall. Real Arch/CachyOS PEP 668 host acceptance and rollback after a failed upgrade remain open. |
| W4 — Packaging/compatibility/security | **In progress** | Runtime dependency review recorded: two direct dependencies with major-version bounds; strict pip-audit covers the resolved runtime set. Python 3.10–3.13 are the verified versions. A separate Ubuntu 22.04/24.04 INC-010 host matrix is added; its first runs exposed legacy bpftrace CLI incompatibility, with a fallback preflight fix now under test. This is broader host evidence, not a general distro support claim. Toolchain pinning/reproducibility, util-linux baseline and release-host compatibility remain open. |
| W5 — Documentation/licence/support | In progress | README, CLI reference, man page and troubleshooting guide cover pipx installation, PEP 668, legacy 0.4.1 recovery, required utilities, health telemetry limitations and keyboard controls. Added `SECURITY.md` and `docs/CONTRIBUTING.md`, linked from README. Python 3.10–3.13/Ubuntu CI scope is explicit. Genuine current screenshots and release notes remain. Licensing is blocked pending rights confirmation: this repository is a fork of Pratham-Chauhan/disk_view, neither repository contains a LICENSE file, and GitHub reports no licence metadata. Do not add a licence until upstream ownership/permission and contributor rights are established. |
| W6 — Release engineering | **Implementation in progress** | Release workflow prepares/tests/audits/builds versioned source, captures exact source SHA, targets tag at that SHA, synchronizes man-page version, fails closed on duplicate-tag lookup errors, and pushes the version commit only after gates pass. Exact-commit CI run [1304](https://github.com/zharia/disk_view/actions/runs/53054404551) passed on `0eebb281e30c46f72a08020e452e38ee52982a49`, including all four Python jobs and real v0.4.7→v0.4.8 in-app and pipx upgrade tests. The release workflow itself has not been executed. Clean-room rehearsal, published sdist/asset verification, rollback after a failed upgrade and 1.0 release notes remain. |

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
- Important limitation: the published 0.4.1 wheel still contains its old API-based updater and does not include the PEP 668 guard. The repository's bootstrap installer now installs the published wheel into pipx and has passed CI against the real release assets. Real CachyOS host acceptance remains open.


### Storage telemetry parser correction

- Fresh source review found that an unrecognised lsblk boolean token was silently coerced to false, and the generic float parser accepted non-finite values such as nan/inf. The filesystem usage percentage parser also did not constrain the value to the valid 0–100 range.
- Commit [2b1fa93](https://github.com/zharia/disk_view/commit/2b1fa93480d904ee30d7c9e6f73ccc4de93bae9a) now maps only recognised true/false tokens, retains unrecognised booleans as unknown, rejects non-finite floats, and rejects usage percentages outside 0–100.
- Commit [278343f](https://github.com/zharia/disk_view/commit/278343f36a1ff7769b6db6b082d80ca58f5fe6de) adds regression coverage for those cases.
- CI run [52677169337](https://github.com/zharia/disk_view/actions/runs/52677169337) (#394) passed all four Python versions. Run [52677183760](https://github.com/zharia/disk_view/actions/runs/52677183760) (#395) also passed all four Python versions.


### pipx bootstrap installer and CI integration

- Commit [79b78de](https://github.com/zharia/disk_view/commit/79b78ded52a6613cc48f6b21f45920614719a936) adds `scripts/install_release.py`. It resolves the latest stable release, selects the version-matched wheel, downloads the SHA256SUMS manifest, verifies the wheel digest, and delegates installation to `pipx install --force` using a temporary canonical wheel filename. It does not invoke pip against the system interpreter.
- Commit [47e6749](https://github.com/zharia/disk_view/commit/47e67491cb3af22a353f35ffc809c2faed6fd192) adds tests for asset selection, checksum enforcement, canonical filename, temporary cleanup, pipx absence and rejection of non-GitHub asset URLs.
- CI now builds a wheel, installs it into a pipx-managed virtual environment, runs `disk-view --version`, and uninstalls it. This smoke test runs in the Python 3.12 matrix job because current pipx releases require Python 3.11 or newer. Private `PIPX_HOME`, `PIPX_BIN_DIR` and `PIPX_MAN_DIR` are set for hosted-runner isolation.
- First pipx CI attempt failed because pipx defaulted to shared `/opt/pipx`; this was a runner configuration issue, not an application failure. Workflow commits [06733d5](https://github.com/zharia/disk_view/commit/06733d58a8aa9a18e7750e248224d98e21a0c92b) and [d02ae2a](https://github.com/zharia/disk_view/commit/d02ae2aee2e62acab0cd29086d883e2c43b88f70) now use private runner directories. Runs [52677853355](https://github.com/zharia/disk_view/actions/runs/52677853355) (#407) and [52677859259](https://github.com/zharia/disk_view/actions/runs/52677859259) (#408) passed all four Python jobs; the pipx installation/launch/uninstall step passed on Python 3.12. Run #412 failed because pipx selected the GitHub Actions Python under /opt, which pipx correctly rejected as untrusted. Commit [746664c](https://github.com/zharia/disk_view/commit/746664ccd7459f72c718318272a258d1ee9c6d1c) sets PIPX_DEFAULT_PYTHON to the trusted system interpreter for CI; run [52678159505](https://github.com/zharia/disk_view/actions/runs/52678159505) (#417) then passed all four Python jobs, including the pipx install, real GitHub release bootstrap, wheel replacement and uninstall. Commit [968c3ad](https://github.com/zharia/disk_view/commit/968c3ad3cf81e96eca2e2f45728d40c51d25f26b) subsequently reorders the test to bootstrap from the published release first and then replace it with the just-built wheel. Run [52678389419](https://github.com/zharia/disk_view/actions/runs/52678389419) (#424) passed all four Python versions. Its Python 3.12 job executed the bootstrap from the published release, replaced it with the locally built wheel, ran the application and uninstalled it. The full suite passed 143 tests. The subsequent bootstrap test hit GitHub's unauthenticated API rate limit; commits [937f788](https://github.com/zharia/disk_view/commit/937f7886184f6d7592ab42c39d2688346bf72868) and [8b50b7e](https://github.com/zharia/disk_view/commit/8b50b7e2b2edab4b78a5f7bc7fb2bf3b2775a6c5) now resolve the latest stable release through GitHub's /releases/latest redirect and derive the exact wheel from SHA256SUMS, avoiding the rate-limited API. The installer and in-app updater both now resolve the latest stable tag through GitHub's /releases/latest redirect and select the version-matched wheel from SHA256SUMS. Runs #449–#451 cover these changes. Run #451 passed all four Python versions with 147 tests; its Python 3.12 job also passed venv and pipx install/reinstall/upgrade-path smoke tests, the real published-release bootstrap, and the dependency audit.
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


### Latest integrated verification — CI run #451

- Commit: [a74f982](https://github.com/zharia/disk_view/commit/a74f9822d89edf303c1ff839838a55c70ba8e48c).
- Workflow: [run 52679280410](https://github.com/zharia/disk_view/actions/runs/52679280410), all four matrix jobs succeeded (Python 3.10, 3.11, 3.12 and 3.13).
- Regression suite: **147 tests passed**.
- Python 3.12 release-path checks: workflow YAML syntax validation; isolated virtualenv wheel install, reinstall and uninstall; pipx bootstrap from the published GitHub release; built-wheel replacement; application launch; pipx uninstall; strict runtime dependency audit. No known vulnerabilities were reported for the declared runtime dependency set.
- This run verifies the redirect-based in-app updater and bootstrap discovery logic, including manifest-based wheel selection and checksum verification tests. It does not verify an actual update to a newer published version because no newer release has been published during this work.
- Still not verified by this CI run: real CachyOS/Arch PEP 668 host behaviour, live terminal appearance/telemetry, physical mount/unmount/eject workflows, or a complete release workflow execution.


### Interrupted-download and current updater verification

- CI run [52679762507](https://github.com/zharia/disk_view/actions/runs/52679762507) (#460) passed all four Python versions and **148 tests**. The Python 3.12 job also passed virtualenv install/reinstall/uninstall, pipx bootstrap/install/launch/uninstall, strict dependency audit and workflow YAML validation.
- The new interrupted-download test verifies that a connection reset becomes a clear updater error and does not proceed to installation. Ruff caught a missing test import in runs #455–#457; commit [f85560f](https://github.com/zharia/disk_view/commit/f85560fbc47e7d3df46972b198575035079d4fea) added the import, and run #460 passed.
- Release workflow refinements: duplicate-tag lookup now fails closed on remote-query errors, and a workflow_dispatch version commit is pushed to master only after tests, audit, build and pipx smoke checks succeed. Commits [585639b](https://github.com/zharia/disk_view/commit/585639be72d20da95a1940a8c770835ea6bfc868) and [2dbffce](https://github.com/zharia/disk_view/commit/2dbffcebf8e8542cf3bef4438f6023c49e33b52b). CI runs #462–#464 validate the revised workflow syntax and source; the latest runs were still in progress.


### Release workflow control-plane regression tests

- Commit [f66e92c](https://github.com/zharia/disk_view/commit/f66e92c10af8cd266b48936a8cc6a6b8fcd6d797) adds regression assertions that the release workflow exposes the prepared source SHA, rejects duplicate-tag lookup failures, runs release gates before pushing the versioned source commit, and pushes before publishing the GitHub Release.
- CI run [52679965893](https://github.com/zharia/disk_view/actions/runs/52679965893) (#466) passed all four Python versions with **149 tests**. Its Python 3.12 job also passed Ruby YAML parsing for both workflows, virtualenv install/reinstall/uninstall, pipx bootstrap from the real published release, local wheel install/launch/uninstall, and `pip-audit --strict -r requirements.txt` with no known vulnerabilities.
- The release workflow has still not been dispatched or executed end to end; this source-level test is not a substitute for the release rehearsal.

## 8. Definition of done

Disk View 1.0 is done when every mandatory gate in section 5 is closed with evidence; all workstreams have an accepted exit record; the release candidate is built from the exact tagged commit; published artefacts pass independent checksum and clean-install verification; and the user-facing documentation describes the actual release.

Until then, describe the application as a pre-1.0 release. Do not substitute a date, a feature count, a green unit-test run or a successful GitHub publication for production readiness.

## 9. Evidence-led quality assurance

All 1.0 workstreams, increments and acceptance claims are governed by the mandatory [Quality and completeness assurance protocol](QUALITY-ASSURANCE-PROTOCOL.md). A green CI run, test count, commit, package build or screenshot is not sufficient on its own. Every gate must be traceable to the exact commit, criterion-level tests, matching CI head SHA and genuine host evidence wherever automation cannot establish the behaviour.

Progress reports must distinguish Planned, Implemented, Locally verified, CI verified, Behaviour verified, Host accepted, Milestone accepted and Complete. The lowest unresolved mandatory gate determines the reported status. Missing evidence, mocked hardware, skipped tests, unsupported environments and deferrals must be disclosed explicitly. No milestone or release gate may be marked complete without its evidence packet and acceptance record.

## 10. Change control

Any proposal to add scope before 1.0 must state which release gate it satisfies, what it displaces, and why it is necessary for the 1.0 product promise. New storage mutation capabilities are deferred by default. Changes to the release gates require an explicit documented decision, not silent omission.


### Documentation and dependency-policy increment — 2027-01-01

- Added [SECURITY.md](../SECURITY.md) with private reporting guidance, disclosure expectations and explicit limits of the automated dependency audit.
- Added [CONTRIBUTING.md](CONTRIBUTING.md) with environment setup, exact test/static-check commands and storage-safety requirements; linked both documents from the README.
- Reviewed the runtime dependency declaration: Textual and Pydantic are the only direct runtime dependencies, both bounded to a compatible major-version range. CI's strict pip-audit checks the resolved runtime requirements. Build/test tools remain separately installed and unpinned; this is disclosed rather than presented as a reproducible locked toolchain.
- Declared Python 3.10–3.13 as the currently verified range. The workflow's Ubuntu runner is the CI reference environment; it is not evidence of acceptance on Arch/CachyOS, Fedora or every Linux distribution.
- Exact-current-head CI run [1290](https://github.com/zharia/disk_view/actions/runs/53053352495) passed on `93799c1535373c332e94fc64d993532bae84bc65`. The Python 3.10–3.13 matrix, static checks, compilation, packaging and regression suites passed; the Python 3.12 job also completed venv/pipx checks, dependency audit and optional INC-010 Linux host acceptance. Other matrix jobs correctly skipped the Python-3.12-only integration steps.
- Remaining W5 decisions are not implementation defects: the project owner must select a licence, and current screenshots/release notes must be approved against a live accepted interface. W1/W2/W3/W4/W6 acceptance gaps remain tracked in the ledger above.


### Published release baseline refresh — 2027-01-01

- The latest stable GitHub Release is [v0.4.8](https://github.com/zharia/disk_view/releases/tag/v0.4.8), published 2026-12-31. Its assets include `disk_view-0.4.8-py3-none-any.whl`, `disk_view-0.4.8.tar.gz` and `SHA256SUMS`. The release API reports the wheel digest as `sha256:b65732bf4210f430520101f7bf921395864d2a268ecff65f3f49cbbfb97b73c9`; independent re-download and local verification of every asset remain a separate gate.
- The tagged v0.4.8 `disk_view/updater.py` was inspected and contains both the PEP 668 guard and redirect-based latest-release resolution. References to v0.4.1 in this plan are historical or describe the legacy updater migration path, not the current published baseline.
- Added a genuine pipx upgrade test to `.github/workflows/tests.yml`: download the previous published v0.4.7 wheel and checksum manifest, verify the wheel digest, install it, verify the installed version, run the repository bootstrap to upgrade to latest stable, verify the candidate's pyproject version, then install the exact wheel built by CI and uninstall. This tests an actual version transition rather than reinstalling the same wheel.
- Added `tests/test_pipx_upgrade_workflow.py` to protect the workflow ordering and checksum/version assertions. CI for the new workflow change is pending; no pass is claimed until its exact-head run completes.


### Verified published-version upgrade — CI run 1304

- Exact commit: `0eebb281e30c46f72a08020e452e38ee52982a49`.
- All four Python jobs (3.10–3.13) passed compilation, Ruff checks, wheel/sdist build/import smoke tests and regression tests.
- The Python 3.12 job downloaded the published v0.4.7 wheel and SHA256SUMS, verified the wheel, installed it into a virtual environment, ran the application's `disk-view --update` path to reach v0.4.8, verified the installed version, and uninstalled it.
- The same job separately installed published v0.4.7 into pipx, ran the repository bootstrap installer to upgrade to latest stable v0.4.8, verified the version, replaced it with the candidate wheel and uninstalled it.
- The job also passed strict runtime dependency auditing and the optional INC-010 host acceptance on the Ubuntu 24.04 runner. This establishes the two automated upgrade paths; it does not test rollback after a failed upgrade or PEP 668 migration on the target CachyOS host.


### Licence provenance audit — 2027-01-01

The current repository is marked as a fork of `Pratham-Chauhan/disk_view`. Neither the fork nor its parent root contains a `LICENSE` file, and GitHub reports no licence metadata for either repository. A licence cannot safely be selected or added on assumption: the project owner must establish the applicable copyright ownership and obtain any necessary upstream/contributor permission before publishing a licence or claiming redistribution rights. Until then, the repository remains without an explicit licence.
