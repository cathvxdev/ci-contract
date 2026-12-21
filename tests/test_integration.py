"""Integration tests for workflow trigger evaluation."""

from pathlib import Path

import pytest

from ci_contract.engine import evaluate_workflow
from ci_contract.models import EventContext, TriggerStatus
from ci_contract.parser import parse_workflow


@pytest.mark.parametrize(
    ("branch", "files", "expected"),
    [
        ("main", ("src/app.py",), TriggerStatus.TRIGGERED),
        ("main", ("README.md",), TriggerStatus.SKIPPED),
        ("develop", ("src/app.py",), TriggerStatus.SKIPPED),
        ("main", ("src/docs/a.md",), TriggerStatus.SKIPPED),
        ("main", (), TriggerStatus.SKIPPED),
        ("main", None, TriggerStatus.UNKNOWN),
    ],
)
def test_combined_branch_and_path_filters(
    tmp_path: Path,
    branch: str,
    files: tuple[str, ...] | None,
    expected: TriggerStatus,
) -> None:
    path = tmp_path / "build.yml"

    path.write_text(
        """
name: Backend Tests
on:
  push:
    branches:
      - main
    paths:
      - 'src/**'
      - '!src/docs/**'
jobs: {}
""",
        encoding="utf-8",
    )

    workflow = parse_workflow(path)

    context = EventContext(
        event="push",
        branch=branch,
        changed_files=files,
    )

    assert evaluate_workflow(workflow, context).status == expected


@pytest.mark.parametrize(
    ("tag", "expected"),
    [
        ("v1.0", TriggerStatus.TRIGGERED),
        ("v2.5", TriggerStatus.TRIGGERED),
        ("beta", TriggerStatus.SKIPPED),
        ("v1.0-beta", TriggerStatus.SKIPPED),
    ],
)
def test_tag_filters(
    tmp_path: Path,
    tag: str,
    expected: TriggerStatus,
) -> None:
    path = tmp_path / "release.yml"

    path.write_text(
        """
name: Release
on:
  push:
    tags:
      - 'v*'
      - '!v*-beta'
jobs: {}
""",
        encoding="utf-8",
    )

    workflow = parse_workflow(path)
    context = EventContext(event="push", tag=tag)

    assert evaluate_workflow(workflow, context).status == expected


def test_tag_push_ignores_path_filters(tmp_path: Path) -> None:
    path = tmp_path / "release.yml"

    path.write_text(
        """
on:
  push:
    tags:
      - 'v*'
    paths:
      - 'src/**'
jobs: {}
""",
        encoding="utf-8",
    )

    workflow = parse_workflow(path)

    context = EventContext(
        event="push",
        tag="v1.0",
        changed_files=("README.md",),
    )

    assert evaluate_workflow(workflow, context).status == TriggerStatus.TRIGGERED


@pytest.mark.parametrize(
    ("action", "expected"),
    [
        ("closed", TriggerStatus.TRIGGERED),
        ("opened", TriggerStatus.SKIPPED),
        ("synchronize", TriggerStatus.SKIPPED),
    ],
)
def test_custom_pull_request_types(
    tmp_path: Path,
    action: str,
    expected: TriggerStatus,
) -> None:
    path = tmp_path / "pull_request.yml"

    path.write_text(
        """
on:
  pull_request:
    types: [closed]
    branches: [main]
jobs: {}
""",
        encoding="utf-8",
    )

    workflow = parse_workflow(path)

    context = EventContext(
        event="pull_request",
        base_branch="main",
        action=action,
    )

    assert evaluate_workflow(workflow, context).status == expected


def test_conflicting_path_filters(tmp_path: Path) -> None:
    path = tmp_path / "build.yml"

    path.write_text(
        """
on:
  push:
    paths: ['src/**']
    paths-ignore: ['docs/**']
jobs: {}
""",
        encoding="utf-8",
    )

    workflow = parse_workflow(path)

    context = EventContext(
        event="push",
        branch="main",
        changed_files=("src/app.py",),
    )

    assert evaluate_workflow(workflow, context).status == TriggerStatus.UNKNOWN


def test_branch_push_with_tag_only_filter(tmp_path: Path) -> None:
    path = tmp_path / "release.yml"

    path.write_text(
        """
on:
  push:
    tags: ['v*']
jobs: {}
""",
        encoding="utf-8",
    )

    workflow = parse_workflow(path)
    context = EventContext(event="push", branch="main")

    assert evaluate_workflow(workflow, context).status == TriggerStatus.SKIPPED
