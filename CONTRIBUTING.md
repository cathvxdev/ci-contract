# Contributing to CI Contract

Thank you for your interest in contributing to CI Contract.

Contributions of all sizes are welcome, including bug reports,
documentation improvements, compatibility tests, and new features.

## Ways to Contribute

- Report bugs and unexpected evaluation results.
- Improve documentation and examples.
- Add regression tests.
- Improve GitHub Actions compatibility.
- Improve performance and reliability.
- Propose new features.
- Review existing issues and pull requests.

## Reporting Bugs

Before opening an issue, check whether a similar issue already exists.

A useful bug report should include:

- CI Contract version.
- Python version.
- Operating system.
- A minimal workflow example.
- The event context or contract being evaluated.
- The expected result.
- The actual result.
- Steps to reproduce the issue.

Remove credentials, tokens, private repository information,
and other sensitive data before sharing examples.

For security vulnerabilities, follow the instructions in
[SECURITY.md](SECURITY.md) instead of opening a public issue.

## Proposing Features

Open an issue describing:

- The problem you are trying to solve.
- Your proposed solution.
- Example use cases.
- Relevant GitHub Actions documentation, if applicable.
- Potential limitations or compatibility concerns.

For substantial changes, discuss the proposal before
investing significant time in implementation.

## Development Setup

Fork the repository and clone your fork:

```bash
git clone https://github.com/YOUR_USERNAME/ci-contract.git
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

Verify the installation:

```bash
ci-contract --version
python -m pytest -q
```

## Development Workflow

Create a descriptive branch:

```bash
git switch -c fix/example-issue
```

Make your changes and add appropriate tests.

Run the complete test suite:

```bash
python -m pytest -q
```

Check formatting and linting:

```bash
ruff format --check src/ tests/
ruff check src/ tests/
```

To apply automatic formatting and supported lint fixes:

```bash
ruff check src/ tests/ --fix
ruff format src/ tests/
```

Validate the example contracts:

```bash
ci-contract test examples/backend.contract.yml
ci-contract test .github/contracts/ci.contract.yml
```

Review your changes:

```bash
git diff
git diff --check
```

## Coding Guidelines

- Support Python 3.10 and later.
- Follow the existing project structure.
- Prefer readable and maintainable implementations.
- Add type annotations where appropriate.
- Document public functions and non-obvious behavior.
- Avoid unnecessary dependencies.
- Keep error messages clear and actionable.
- Preserve deterministic evaluation behavior.
- Avoid executing workflow commands or expressions.
- Preserve existing security and resource limits.

## Testing Guidelines

Behavior changes should include appropriate automated tests.

When fixing a bug, add a regression test that reproduces
the original problem whenever practical.

Compatibility tests should be based on documented GitHub
Actions behavior or clearly identified reproducible examples.

Do not change expected test results merely to make
a failing implementation pass.

Tests should not require GitHub credentials, external
services, or network access unless explicitly justified.

## Evaluation Principles

CI Contract is a static workflow trigger evaluator.

The project follows these principles:

1. Prefer correctness over broad feature coverage.
2. Do not silently guess unsupported behavior.
3. Return unknown when an applicable rule cannot be evaluated.
4. Provide understandable reasons for evaluation results.
5. Keep resource consumption bounded.
6. Do not execute workflow jobs or steps.

New features should preserve these principles.

## Pull Requests

Before submitting a pull request:

- Ensure the test suite passes.
- Ensure Ruff checks pass.
- Include regression tests where appropriate.
- Update documentation when behavior changes.
- Keep unrelated changes out of the pull request.
- Describe the problem and the proposed solution.
- Reference related issues when applicable.

Pull requests are reviewed for correctness, maintainability,
compatibility, security, and alignment with the project scope.

## Commit Messages

Use clear and descriptive commit messages.

Examples:

```text
fix: handle unsupported branch patterns
feat: add workflow contract discovery
test: cover nested path exclusions
docs: improve installation instructions
refactor: simplify filter evaluation
```

## Community Expectations

Be respectful, constructive, and professional.

Disagreements should focus on technical decisions rather
than individuals.

Harassment, discrimination, and abusive behavior are
not acceptable.

## License

By submitting a contribution, you agree that your
contribution may be distributed under the project's
[MIT License](LICENSE).

Thank you for helping improve CI Contract.