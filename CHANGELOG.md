# Changelog

All notable changes to CI Contract will be documented
in this file.

The project follows the principles of
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-21

### Added

- Initial CI Contract implementation.
- GitHub Actions workflow discovery and inspection.
- Static push and pull request trigger evaluation.
- Branch, tag, and changed-file filters.
- Ordered inclusion and exclusion patterns.
- Declarative YAML workflow contracts.
- Human-readable evaluation explanations.
- JSON output for CLI commands.
- Explicit unknown evaluation results.
- Documented CLI exit codes.
- Example workflows and contracts.
- 274 automated compatibility, security, and regression tests.
- GitHub Actions CI configuration.
- Python 3.10 through 3.14 CI test matrix.
- Linux, Windows, and macOS CI configuration.
- Python wheel and source distribution packaging.
- Contributor documentation.
- Security policy.

### Security

- Restricted safe YAML loading.
- Duplicate and non-string mapping key rejection.
- Recursive alias and merge key rejection.
- Bounded YAML input size and nesting.
- Expanded YAML node and scalar size limits.
- Bounded pattern matching implementation.
- Filter and contract resource limits.
- Repository-relative workflow path validation.
- Regular file and file descriptor validation.
- SHA-pinned GitHub Actions.
- Read-only CI permissions.
- Disabled checkout credential persistence.
- CI job execution timeouts.
- Dependabot configuration.

[Unreleased]: https://github.com/cathvxdev/ci-contract/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/cathvxdev/ci-contract/releases/tag/v0.1.0
