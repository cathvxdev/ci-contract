# Security Policy

## Supported Versions

CI Contract is currently in alpha development.

Security fixes are intended for the latest released version.

| Version | Security Support |
| --- | --- |
| 0.1.x | Supported after initial release |
| Unreleased development versions | Best effort |
| Older releases | Not guaranteed |

## Reporting a Vulnerability

Please do not report security vulnerabilities through
public GitHub issues.

Use GitHub's private vulnerability reporting feature
when it is enabled for this repository.

If private vulnerability reporting is unavailable,
request a private reporting channel without publicly
disclosing vulnerability details.

Security reports should include:

- The affected CI Contract version.
- A description of the vulnerability.
- Steps to reproduce the issue.
- A minimal proof of concept, if available.
- Potential security impact.
- Relevant operating system and Python version.

Do not include real credentials, personal information,
or confidential third-party data.

## Responsible Disclosure

Please allow a reasonable amount of time for investigation
and remediation before publicly disclosing a vulnerability.

Reports will be reviewed on a best-effort basis.

CI Contract is maintained as an open-source project and
does not currently guarantee specific response times.

## Security Model

CI Contract performs static evaluation of GitHub Actions
workflow files and declarative contracts.

It does not execute:

- Workflow jobs.
- Workflow steps.
- Shell commands.
- Third-party GitHub Actions.
- GitHub Actions expressions.
- Reusable workflows.

YAML files are processed using a restricted safe loader.

## Security Controls

The implementation includes:

- Safe YAML object construction.
- Duplicate mapping key rejection.
- Non-string mapping key rejection.
- YAML merge key rejection.
- Recursive alias rejection.
- YAML input size limits.
- YAML nesting and node limits.
- Expanded YAML resource limits.
- Regular file validation.
- File descriptor validation.
- Repository-relative workflow path validation.
- Bounded pattern matching.
- Per-filter computational limits.
- Shared contract evaluation budgets.

## Resource Limits

| Resource | Default Limit |
| --- | --- |
| YAML input size | 2 MiB |
| YAML nesting depth | 64 |
| YAML nodes | 50,000 |
| YAML aliases | 100 |
| Expanded YAML nodes | 50,000 |
| Expanded YAML scalar data | 8 MiB |
| Contract cases | 256 |
| Changed files per case | 1,000 |
| Changed files per contract | 10,000 |
| Filter patterns | 256 |
| Pattern length | 1,024 characters |
| Matching value length | 4,096 characters |
| Pattern matching operations | 1,000,000 |
| Filter evaluation operations | 5,000,000 |
| Contract evaluation operations | 20,000,000 |

Computational operation limits are estimates of pattern
evaluation complexity, not exact CPU instruction counts.

## Security Limitations

CI Contract is not a security sandbox.

The project does not guarantee protection against every
possible denial-of-service condition, filesystem race,
or operating system-specific behavior.

Filesystem protections may vary across platforms.

When processing untrusted repositories, consider using:

- An isolated execution environment.
- A restricted operating system account.
- External memory and CPU limits.
- Read-only filesystem access where practical.
- Execution time limits.

An unknown evaluation result must not be interpreted
as a security guarantee.

## Supply Chain Security

The repository uses:

- SHA-pinned GitHub Actions.
- Read-only default CI permissions.
- Disabled checkout credential persistence.
- CI job timeouts.
- Dependabot dependency update configuration.
- Automated regression tests.

Dependency updates should be reviewed and tested
before merging.

## Scope

Security reports should concern vulnerabilities in
CI Contract or its maintained repository infrastructure.

General GitHub Actions vulnerabilities and unrelated
third-party vulnerabilities should be reported to their
respective maintainers.