"""Tests for workflow behavior contracts."""

from pathlib import Path

import pytest

from ci_contract.contracts import (
    ContractParseError,
    load_contract,
    run_contract,
)
from ci_contract.models import TriggerStatus


@pytest.fixture
def contract_file(tmp_path: Path) -> Path:
    """Create a workflow and its contract."""
    workflow = tmp_path / "build.yml"

    workflow.write_text(
        """
name: Build
on:
  push:
    branches: [main]
jobs: {}
""",
        encoding="utf-8",
    )

    contract = tmp_path / "build.contract.yml"

    contract.write_text(
        """
version: 1
workflow: build.yml
cases:
  - name: Main branch
    event: push
    branch: main
    expect: triggered

  - name: Develop branch
    event: push
    branch: develop
    expect: skipped
""",
        encoding="utf-8",
    )

    return contract


def test_load_contract(contract_file: Path) -> None:
    contract = load_contract(contract_file)

    assert len(contract.cases) == 2
    assert contract.workflow.name == "build.yml"
    assert contract.cases[0].name == "Main branch"
    assert contract.cases[0].expected == TriggerStatus.TRIGGERED


def test_passing_contract(contract_file: Path) -> None:
    report = run_contract(load_contract(contract_file))

    assert report.total == 2
    assert report.passed == 2
    assert report.failed == 0


def test_contract_detects_regression(
    contract_file: Path,
) -> None:
    workflow = contract_file.parent / "build.yml"

    workflow.write_text(
        """
name: Build
on:
  push:
    branches: [develop]
jobs: {}
""",
        encoding="utf-8",
    )

    report = run_contract(load_contract(contract_file))

    assert report.total == 2
    assert report.passed == 0
    assert report.failed == 2
    assert report.results[0].actual == TriggerStatus.SKIPPED


@pytest.mark.parametrize(
    "content",
    [
        "",
        "version: 2",
        "version: true",
        "version: 1\nworkflow: build.yml\ncases: []",
        "version: 1\nworkflow: build.yml\ncases: invalid",
        "version: 1\nworkflow: build.yml\ncases: [123]",
        "version: 1\nworkflow: build.yml\nunknown: true",
        "version: 1\nworkflow: [",
    ],
)
def test_invalid_contract(
    tmp_path: Path,
    content: str,
) -> None:
    path = tmp_path / "invalid.yml"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(ContractParseError):
        load_contract(path)


@pytest.mark.parametrize(
    "case",
    [
        "{name: Test, event: push, expect: invalid}",
        "{name: Test, expect: triggered}",
        "{event: push, expect: triggered}",
        "{name: Test, event: push, expect: triggered, typo: true}",
        "{name: Test, event: push, expect: triggered, changed_files: 123}",
        "{name: Test, event: push, expect: triggered, changed_files: [123]}",
        "{name: Test, event: push, expect: triggered, branch: 123}",
        "{name: Test, event: push, expect: triggered, branch: main, tag: v1}",
    ],
)
def test_invalid_case(
    tmp_path: Path,
    case: str,
) -> None:
    path = tmp_path / "invalid.yml"

    path.write_text(
        f"version: 1\nworkflow: build.yml\ncases:\n  - {case}\n",
        encoding="utf-8",
    )

    with pytest.raises(ContractParseError):
        load_contract(path)


def test_duplicate_case_names(tmp_path: Path) -> None:
    path = tmp_path / "duplicate.yml"

    path.write_text(
        """
version: 1
workflow: build.yml
cases:
  - name: Same
    event: push
    expect: triggered

  - name: Same
    event: push
    expect: skipped
""",
        encoding="utf-8",
    )

    with pytest.raises(
        ContractParseError,
        match="unique",
    ):
        load_contract(path)


def test_example_contract() -> None:
    root = Path(__file__).resolve().parents[1]
    path = root / "examples" / "backend.contract.yml"

    report = run_contract(load_contract(path))

    assert report.total == 9
    assert report.passed == 9
    assert report.failed == 0
