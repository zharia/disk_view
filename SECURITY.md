# Security policy

## Reporting a vulnerability

Please do not publish exploitable vulnerability details in a public issue or discussion.

Use GitHub's **Report a vulnerability** action on this repository when private vulnerability reporting is available. If that facility is unavailable, contact the maintainer privately through the contact route on the [maintainer's GitHub profile](https://github.com/zharia) and include:

- the affected release or commit;
- the affected platform, Python version and installation method;
- a concise impact description and reproducible steps;
- relevant logs, with personal data, device identifiers and filesystem paths redacted where possible.

Do not include credentials, private keys, disk images or other sensitive user data. A minimal proof of concept is preferable to a destructive demonstration.

## Scope and response

The project is pre-1.0. No formal response-time or remediation-time SLA is promised. Reports will be assessed for reproducibility, affected versions, severity and practical impact. Please allow reasonable time for triage and a coordinated fix before public disclosure.

The principal security properties are that ordinary inspection remains read-only, privileged storage operations are explicit and guarded, updates do not bypass externally managed Python policy, and monitoring/analytics data is not persisted by the application.

## Security evidence

CI runs the regression suite across Python 3.10–3.13 and audits the declared runtime dependency set with pip-audit --strict. This detects known advisories in resolved dependencies at audit time; it does not prove the absence of unknown vulnerabilities or audit every build tool, host utility, kernel, or distribution package.

See the [1.0 release plan](docs/RELEASE-1.0-PLAN.md) for current support and acceptance status.
