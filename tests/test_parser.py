"""Tests for the workflow parser."""

from pathlib import Path

import pytest

from ci_contract.parser import (
    WorkflowParseError,
    discover_workflows,
    parse_workflow,
)


@pytest.mark.parametrize(
    ("declaration", "expected"),
    [
        ("push", {"push": {}}),
        ("[push, pull_request]", {"push": {}, "pull_request": {}}),
        ("{push: null}", {"push": {}}),
    ],
)
def test_event_declarations(
    tmp_path: Path,
    declaration: str,
    expected: dict,
) -> None:
    path = tmp_path / "build.yml"
    path.write_text(
        f"name: Build\non: {declaration}\njobs: {{}}\n",
        encoding="utf-8",
    )

    workflow = parse_workflow(path)

    assert workflow.name == "Build"
    assert workflow.events == expected


def test_branch_filters(tmp_path: Path) -> None:
    path = tmp_path / "build.yml"
    path.write_text(
        "on:\n  push:\n    branches:\n      - main\njobs: {}\n",
        encoding="utf-8",
    )

    workflow = parse_workflow(path)

    assert workflow.events["push"]["branches"] == ["main"]


def test_missing_events(tmp_path: Path) -> None:
    path = tmp_path / "invalid.yml"
    path.write_text("name: Invalid\njobs: {}\n", encoding="utf-8")

    with pytest.raises(WorkflowParseError, match="Missing 'on'"):
        parse_workflow(path)


def test_invalid_yaml(tmp_path: Path) -> None:
    path = tmp_path / "invalid.yml"
    path.write_text("on: [", encoding="utf-8")

    with pytest.raises(WorkflowParseError):
        parse_workflow(path)


def test_discover_workflows(tmp_path: Path) -> None:
    directory = tmp_path / ".github" / "workflows"
    directory.mkdir(parents=True)

    (directory / "build.yml").touch()
    (directory / "release.yaml").touch()
    (directory / "notes.txt").touch()

    workflows = discover_workflows(tmp_path)

    assert [path.name for path in workflows] == [
        "build.yml",
        "release.yaml",
    ]


def test_discover_missing_directory(tmp_path: Path) -> None:
    assert discover_workflows(tmp_path) == []
