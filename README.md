# CI Contract

**Test your GitHub Actions workflow triggers before they break your CI.**

[![CI](https://github.com/cathvxdev/ci-contract/actions/workflows/ci.yml/badge.svg)](https://github.com/cathvxdev/ci-contract/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/ci-contract)](https://pypi.org/project/ci-contract/)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Status](https://img.shields.io/badge/status-alpha-orange.svg)](https://github.com/cathvxdev/ci-contract)

CI Contract is an open-source testing tool for GitHub Actions
workflow trigger behavior.

Define the events, branches, tags, and changed files that should
trigger or skip your workflows, then verify those expectations
locally or as part of your CI pipeline.

No workflow execution. No containers. No GitHub token required
for local evaluation.

## Why CI Contract?

A workflow can be syntactically valid and still behave differently
from what you intended.

For example:

- A documentation-only change unexpectedly triggers an expensive build.
- A release branch is accidentally excluded from CI.
- A pull request does not trigger the expected workflow.
- A change to path filters silently introduces a regression.

CI Contract turns these expectations into repeatable tests.

Instead of manually reviewing workflow filters after every change,
you can define a contract and automatically detect regressions.

## Features

- Declarative YAML-based workflow contracts.
- Local evaluation of push and pull request triggers.
- Branch, tag, and changed-file filtering.
- Ordered inclusion and exclusion patterns.
- Human-readable explanations for evaluation results.
- JSON output for automation and integrations.
- Explicit unknown results for unsupported behavior.
- Bounded YAML parsing and pattern evaluation.
- Cross-platform command-line interface.
- No execution of workflow jobs or steps.

## Installation

CI Contract requires Python 3.10 or later.

Install from PyPI:

```bash
python -m pip install ci-contract
```

Alternatively, install from the source repository:

```bash
git clone https://github.com/cathvxdev/ci-contract.git
cd ci-contract
python -m pip install .
```

Verify the installation:

```bash
ci-contract --version
```

## Quick Start

Consider the following GitHub Actions workflow:

```yaml
name: Backend Tests

on:
  push:
    branches:
      - main
    paths:
      - 'src/**'

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: echo "Running tests"
```

Save it as `backend.yml`.

Create a contract named `backend.contract.yml` in the same directory:

```yaml
version: 1
workflow: backend.yml

cases:
  - name: Backend changes trigger tests
    event: push
    branch: main
    changed_files:
      - src/app.py
    expect: triggered

  - name: Documentation changes skip tests
    event: push
    branch: main
    changed_files:
      - README.md
    expect: skipped

  - name: Develop branch skips tests
    event: push
    branch: develop
    changed_files:
      - src/app.py
    expect: skipped
```

Run the contract:

```bash
ci-contract test backend.contract.yml
```

Example output:

```text
Contract: backend.contract.yml
Workflow: Backend Tests

[PASS] Backend changes trigger tests
[PASS] Documentation changes skip tests
[PASS] Develop branch skips tests

3 cases: 3 passed, 0 failed
```

If someone changes the workflow filters and breaks an expectation,
the contract test fails.

## CLI Reference

### List workflows

Discover GitHub Actions workflows in a repository:

```bash
ci-contract list
```

Specify a different repository:

```bash
ci-contract list --root /path/to/repository
```

### Inspect a workflow

```bash
ci-contract inspect .github/workflows/ci.yml
```

### Evaluate a push event

```bash
ci-contract evaluate examples/backend.yml \
  --event push \
  --branch main \
  --changed-files src/app.py
```

### Evaluate a pull request

```bash
ci-contract evaluate examples/backend.yml \
  --event pull_request \
  --base-branch main \
  --action opened
```

### Evaluate a tag push

```bash
ci-contract evaluate examples/backend.yml \
  --event push \
  --tag v1.0.0
```

### Run a contract

```bash
ci-contract test examples/backend.contract.yml
```

### JSON output

```bash
ci-contract test examples/backend.contract.yml --json
```

JSON output is also available for the list, inspect,
and evaluate commands.

## Evaluation Results

| Status | Meaning |
| --- | --- |
| `triggered` | The supplied event matches the applicable supported filters. |
| `skipped` | The event is not configured or does not match an applicable filter. |
| `unknown` | The available information or supported behavior is insufficient to determine the result. |

An unknown result is not confirmation that GitHub Actions
will trigger or skip a workflow.

Contracts may explicitly expect an unknown result.

## Exit Codes

| Code | Meaning |
| --- | --- |
| 0 | Successful command or passing contract. |
| 1 | File access or parsing error. |
| 2 | Unknown standalone evaluation or invalid CLI arguments. |
| 3 | One or more contract expectations failed. |

A standalone evaluation returning `skipped` is considered
a successful evaluation and returns exit code 0.

## Supported Behavior

| Feature | Support |
| --- | --- |
| Push events | Supported |
| Pull request events | Supported |
| Branch filters | Supported |
| Branch exclusion filters | Supported |
| Tag filters | Supported |
| Tag exclusion filters | Supported |
| Path filters | Supported |
| Path exclusion filters | Supported |
| Pull request activity types | Supported |
| Ordered negative patterns | Supported |
| Single wildcard (`*`) | Supported |
| Recursive wildcard (`**`) | Supported |
| Recursive directory patterns (`**/`) | Supported |
| Character ranges | Not supported |
| Additional pattern quantifiers | Not supported |
| Escaped pattern characters | Not supported |
| Other configured event types | Not supported |
| Job-level conditions | Not supported |
| Workflow execution | Out of scope |

## Limitations

CI Contract is a static evaluator, not a GitHub Actions runner
or a complete implementation of GitHub Actions semantics.

Version 0.1.0 evaluates workflow-level trigger filters using
the event context supplied by the user.

It does not:

- Generate Git diffs automatically.
- Reproduce GitHub's changed-file truncation or diff timeout behavior.
- Evaluate commit message skip instructions.
- Evaluate job-level or step-level expressions.
- Resolve repository rulesets or branch protection requirements.
- Determine whether required status checks will be satisfied.
- Execute reusable workflows, actions, jobs, or shell commands.
- Validate the complete GitHub Actions workflow schema.

Changed-file inputs should represent the files relevant to the
event being evaluated.

A triggered result means that the supported filters match.
It does not guarantee that GitHub will execute the workflow.

Unsupported behavior may produce an unknown result when
encountered during evaluation.

## Security

CI Contract treats YAML input as data and does not execute
workflow commands.

The parser and evaluation engine include protections against:

- Unsafe YAML object construction.
- Duplicate mapping keys.
- Non-string mapping keys.
- Recursive YAML aliases.
- YAML merge keys.
- Excessive YAML nesting and expansion.
- Excessive pattern matching complexity.
- Excessive contract evaluation complexity.
- Contract workflow paths escaping the detected project root.

Resource limits are intentionally enforced to reduce the risk
of excessive processing.

These protections are not a complete security sandbox.
Use additional isolation when processing untrusted repositories.

See [SECURITY.md](SECURITY.md) for security reporting information.

## Using CI Contract in GitHub Actions

Add a step to an existing CI job after checking out the repository
and configuring Python:

```yaml
- name: Install CI Contract
  run: python -m pip install ci-contract==0.1.0

- name: Validate workflow contracts
  run: ci-contract test .github/contracts/ci.contract.yml
```

This example installs CI Contract from PyPI. Pin the package version
for reproducible CI runs.

CI Contract uses its own contract tests to verify the trigger
behavior of its CI workflow.

See:

- [CI workflow](.github/workflows/ci.yml)
- [CI workflow contract](.github/contracts/ci.contract.yml)
- [Example workflow](examples/backend.yml)
- [Example contract](examples/backend.contract.yml)

## Development

Clone the repository:

```bash
git clone https://github.com/cathvxdev/ci-contract.git
cd ci-contract
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on macOS or Linux:

```bash
source .venv/bin/activate
```

On Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Install development dependencies:

```bash
python -m pip install -e ".[dev]"
```

Run the test suite:

```bash
python -m pytest -q
```

Check code quality:

```bash
ruff check src/ tests/
ruff format --check src/ tests/
```

Build the distribution packages:

```bash
python -m build
```

## Project Structure

```text
ci-contract/
├── .github/
│   ├── contracts/
│   ├── workflows/
│   └── dependabot.yml
├── examples/
├── src/
│   └── ci_contract/
│       ├── cli.py
│       ├── contracts.py
│       ├── engine.py
│       ├── filesystem.py
│       ├── filters.py
│       ├── limits.py
│       ├── models.py
│       ├── parser.py
│       └── patterns.py
├── tests/
├── CHANGELOG.md
├── CONTRIBUTING.md
├── LICENSE
├── README.md
├── SECURITY.md
└── pyproject.toml
```

## Roadmap

CI Contract is currently in early development.

Potential future improvements include:

- Additional GitHub Actions event support.
- Extended pattern syntax compatibility.
- Git-based changed-file detection.
- Repository-wide contract discovery.
- Improved evaluation diagnostics.
- Required status check analysis.
- Reusable workflow analysis.
- Additional automation integrations.

Feature requests and real-world workflow examples are welcome.

## Contributing

Contributions, bug reports, documentation improvements,
and compatibility test cases are welcome.

Please read [CONTRIBUTING.md](CONTRIBUTING.md) before
submitting a pull request.

## References

- [GitHub Actions workflow syntax](https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions)
- [Events that trigger workflows](https://docs.github.com/en/actions/writing-workflows/choosing-when-your-workflow-runs/events-that-trigger-workflows)

## License

CI Contract is released under the [MIT License](LICENSE).

CI Contract is an independent open-source project and is not
affiliated with or endorsed by GitHub.