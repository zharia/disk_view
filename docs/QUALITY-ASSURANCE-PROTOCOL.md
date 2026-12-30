# Disk View — Quality and completeness assurance protocol

**Applies to:** all increments, milestones, sprints, releases and maintenance changes  
**Authority:** mandatory delivery/reporting policy; complements and does not weaken the [1.0 Golden Path](RELEASE-1.0-PLAN.md)  
**Current status:** policy established; this does not certify an implementation or close an acceptance gate.

## 1. Purpose

This protocol prevents confusion between a plan and implementation, implementation and verification, and automated test success and product acceptance. A feature is not complete because code exists, a commit was made, a test passed or a report says it is done. Completion requires traceable evidence that actual behaviour satisfies the requirements and relevant regressions have been ruled out.

Every completion claim must be inspectable from repository artefacts, source references, test results, CI output, reproducible commands or genuine host-acceptance records.

## 2. Claim vocabulary — mandatory

| Claim | Meaning | Minimum proof |
|---|---|---|
| Planned | Requirements and acceptance criteria documented; implementation not begun. | Approved plan and status ledger. |
| Implemented | Code/documentation exists in the named commit. | Full commit SHA, changed paths and requirement-to-code references. No correctness claim implied. |
| Locally verified | Named checks were run against the exact commit and passed. | Exact commands, environment, exit status and captured output/log. |
| CI verified | Required CI jobs ran against the exact commit and passed. | Workflow URL, head SHA, job results and test counts. |
| Behaviour verified | Tests or controlled observations exercise required behaviour and relevant negative cases. | Test names/IDs, expected-versus-observed result and evidence location. |
| Host accepted | Behaviour/presentation exercised on the stated real host, terminal and hardware. | Environment record, scenarios, genuine captures/logs and acceptance result. |
| Milestone accepted | All mandatory milestone criteria are satisfied; exceptions explicitly approved. | Criterion ledger, evidence index, review record and no unresolved blocking defects. |
| Complete | Every required acceptance gate is closed, evidence linked, limitations disclosed and completion review passed. | Full evidence package and accepted sign-off record. |

Never use “done”, “fixed”, “working”, “tested”, “verified”, “passed” or “complete” as an undifferentiated assertion. State exactly what was done and what evidence supports it. A commit proves a change was committed, not that it works.

## 3. Requirement-to-evidence traceability

Every sprint must maintain a traceability table. Give each acceptance criterion a stable identifier (for example INC007-M4-S2-AC03) and link it to:

1. **Requirement:** exact criterion and rationale.
2. **Implementation:** source path, symbol/widget/handler and commit SHA.
3. **Positive test:** test path and test name demonstrating intended behaviour.
4. **Negative/boundary tests:** relevant unavailable, malformed, stale, permission-denied, timeout, cancellation, resize, disappearance or failure conditions.
5. **Regression scope:** adjacent workflows and safety invariants exercised.
6. **Execution evidence:** local command/output and CI run/job URL against the exact commit.
7. **Manual evidence:** host/terminal/hardware observation and genuine screenshot/log where visual or physical behaviour cannot be proven in automation.
8. **Disposition:** pass, fail, blocked or explicitly deferred, with reviewer and rationale.

A criterion without an implementation reference is not implemented. A criterion without a relevant test/observation is not verified. A failed or missing required check prevents acceptance.

## 4. Evidence standards

### 4.1 Exact source identity
- Record the full commit SHA for every verification run.
- Verify the CI run head SHA is the commit being reported.
- Do not use a green run from an earlier commit as proof for later changes unless a documented impact analysis demonstrates the later change cannot affect the tested scope. Prefer rerunning.
- Record changed paths and link to the actual source diff.
- Never claim a command was executed or a screenshot captured unless it was.

### 4.2 Automated checks
Run focused tests during development, then the required full suite before milestone acceptance. Release checks include:
- complete automated regression suite and supported Python-version matrix;
- Ruff and other configured static checks;
- compilation/import checks;
- wheel and source-distribution builds;
- clean isolated installation and launch smoke tests;
- updater/install/uninstall and release workflow checks where relevant;
- configured dependency/security audit;
- explicit failure-path, malformed-input and boundary tests.

Record test counts and distinguish skipped, xfailed, mocked and unavailable tests. A passing suite does not prove behaviour the suite does not exercise.

### 4.3 User-interface verification
Automated Textual tests are necessary but do not replace visual review. For visual milestones:
- test narrow, medium and wide terminal dimensions, plus small terminal height;
- test long identifiers, deep/broad topology, empty/partial inventories, missing data and large inventories;
- verify keyboard-only navigation, focus, screen transitions, resizing, scroll retention and stable selection during polling;
- test colour/monochrome and Unicode/ASCII fallback where claimed;
- capture genuine screenshots from the tested commit and record terminal emulator, dimensions, colour/Unicode capability, host, OS/kernel, Python and application version;
- retain captures in a documented repository evidence location or linked CI artefact. Do not manufacture, edit or substitute mockups for acceptance captures.

A screenshot proves only the state and environment it actually captures. It does not prove interaction, telemetry correctness or unpictured terminal sizes.

### 4.4 Hardware and guarded operations
- Distinguish fixture/mock verification from real-host/hardware verification.
- Do not claim SMART/NVMe acceptance on hardware that was not tested.
- Do not perform destructive storage operations solely to generate evidence.
- For mount, unmount, power-off or other consequential actions, prove confirmation, identity revalidation, permission handling, operation-result interpretation and post-operation verification. Automated tests should use safe mocks/fixtures; real-host tests require an explicit controlled plan and disposable/test hardware.
- Record unavailable hardware or privilege conditions as limitations, not passes.

### 4.5 Performance
Performance claims require repeatable measurement, not visual impression or source inspection. Record host, inventory shape/size, terminal dimensions, repetitions, warm-up policy, method and results. Compare against an agreed baseline/budget; report median and tail behaviour where useful. If no budget exists, establish one before accepting the criterion.

## 5. Required sprint delivery packet

Before closing a sprint, its documentation must contain:
- sprint objective and exact criteria addressed;
- status of every criterion, with no hidden partial completion;
- implementation commit SHA and source references;
- tests added/changed, including negative and regression cases;
- exact commands, environment and results;
- CI run URL and matching head SHA;
- genuine manual/host evidence where required;
- defects found, fixes and retest evidence;
- known limitations, unsupported scenarios and explicit deferrals;
- reviewer/acceptance decision and date.

The packet may be concise, but links must resolve to actual evidence. Do not substitute a narrative of unverified claims.

## 6. Defect and failure handling

1. A failed criterion remains **Fail** or **Blocked**; it is never silently removed or reworded to pass.
2. Record reproduction steps, expected/actual result, severity, affected environments and relevant logs/capture.
3. Fix the root cause rather than suppressing tests, weakening criteria or adding broad exceptions.
4. Add a regression test that fails before the fix and passes after it, where automation is feasible.
5. Rerun focused tests, relevant regression suites and required CI on the fix commit.
6. Reopen accepted criteria whose assumptions or implementation were invalidated.
7. Record deferrals with impact, reason, decision authority and release consequence. Critical safety/correctness defects cannot be waived for cosmetic or schedule reasons.

## 7. Milestone and release gates

A milestone can be accepted only when every mandatory criterion is individually evidenced; required tests and CI pass on the exact reviewed commit; negative/regression cases are covered; manual/host evidence exists where automation is insufficient; no unresolved critical/high-severity defect affects the milestone; limitations and approved deferrals are explicit; documentation matches implementation; and an acceptance record identifies the commit and evidence set.

A release can be accepted only when every mandatory 1.0 gate in the Golden Path is closed. A milestone completion does not automatically close a release workstream. No green CI badge, passing test count, package build, attractive screenshot or published release substitutes for missing gates.

## 8. Independent review and adversarial challenge

Before milestone closure:
- derive a checklist from acceptance criteria, not the implementer's summary;
- inspect the actual diff and trace each criterion to implementation;
- challenge assumptions with missing, malformed, stale, contradictory and adversarial inputs;
- inspect failure paths, cancellation, shutdown, concurrency and object disappearance where relevant;
- verify tests would fail if the claimed behaviour were broken;
- check tests demonstrate user-visible outcomes rather than merely implementation details;
- inspect weakened assertions, skipped tests, swallowed exceptions, broad mocks and fixture-only proof;
- confirm no safety invariant or documented behaviour was bypassed.

A reviewer other than the implementer should perform this where practical. If unavailable, record that limitation and conduct a deliberate second-pass review against the criterion list.

## 9. Mandatory status report format

| Area / criterion | Claim level | Commit | Evidence | Result / remaining gap |
|---|---|---|---|---|
| Exact requirement | Planned / Implemented / Locally verified / CI verified / Behaviour verified / Host accepted / Complete | Full SHA | Test names, run URL, captures or log links | Pass/fail/blocked and what remains |

Every report must then state:
- **Completed and proven:** only items with evidence at the level claimed.
- **Implemented but not proven:** code exists; verification remains.
- **Outstanding:** not implemented or acceptance incomplete.
- **Failures/blockers:** exact failing gate and corrective action.
- **Overall status:** the lowest unresolved mandatory gate determines status; do not average away a critical failure.

Never offer assurances about future performance as though they were evidence. State the work and the proof.

## 10. Application to INC-007

All eighteen INC-007 sprints must use criterion identifiers, traceability and delivery packets from this protocol. Each milestone ledger must link its evidence index. The planned status remains unchanged until work is implemented and verified.

Visual acceptance requires genuine terminal captures and interaction checks. Command-palette acceptance requires proof that palette/contextual actions dispatch to existing guarded handlers and cannot bypass confirmation or revalidation. Telemetry acceptance requires source attribution, stale/unknown/reset cases and correct device-disappearance behaviour. Responsive acceptance requires real terminal resizing and fallback review, not screenshots at one convenient size.

## 11. Current assurance position

This protocol is a control standard, not proof that the product has met it. Its creation does not change implementation, sprint, milestone or release status. Existing evidence must be assessed against these standards; gaps remain open until closed with evidence.
