"""Tests for the workflow evaluation engine."""

from pathlib import Path

import pytest

from ci_contract.engine import evaluate_workflow
from ci_contract.models import (
    EventContext,
    TriggerStatus,
    Workflow,
)


def make_workflow(events: dict) -> Workflow:
    """Create a workflow for testing."""
    return Workflow(
        name="Build",
        path=Path("build.yml"),
        events=events,
        jobs={},
    )


def test_matching_event() -> None:
    workflow = make_workflow({"push": {}})
    context = EventContext(event="push")

    result = evaluate_workflow(workflow, context)

    assert result.status == TriggerStatus.TRIGGERED


def test_unmatched_event() -> None:
    workflow = make_workflow({"push": {}})
    context = EventContext(event="pull_request")

    result = evaluate_workflow(workflow, context)

    assert result.status == TriggerStatus.SKIPPED


def test_unsupported_event() -> None:
    workflow = make_workflow({"schedule": {}})
    context = EventContext(event="schedule")

    result = evaluate_workflow(workflow, context)

    assert result.status == TriggerStatus.UNKNOWN


def test_unresolved_filters() -> None:
    workflow = make_workflow({"push": {"paths": ["src/**"]}})
    context = EventContext(event="push", branch="main")

    result = evaluate_workflow(workflow, context)

    assert result.status == TriggerStatus.UNKNOWN


@pytest.mark.parametrize(
    "action",
    ["opened", "synchronize", "reopened"],
)
def test_default_pull_request_actions(action: str) -> None:
    workflow = make_workflow({"pull_request": {}})
    context = EventContext(
        event="pull_request",
        action=action,
    )

    result = evaluate_workflow(workflow, context)

    assert result.status == TriggerStatus.TRIGGERED


def test_disabled_pull_request_action() -> None:
    workflow = make_workflow({"pull_request": {}})
    context = EventContext(
        event="pull_request",
        action="closed",
    )

    result = evaluate_workflow(workflow, context)

    assert result.status == TriggerStatus.SKIPPED


def test_missing_pull_request_action() -> None:
    workflow = make_workflow({"pull_request": {}})
    context = EventContext(event="pull_request")

    result = evaluate_workflow(workflow, context)

    assert result.status == TriggerStatus.UNKNOWN


@pytest.mark.parametrize(
    ("branch", "expected"),
    [
        ("main", TriggerStatus.TRIGGERED),
        ("develop", TriggerStatus.SKIPPED),
        ("release/v1", TriggerStatus.TRIGGERED),
        ("release/beta", TriggerStatus.SKIPPED),
    ],
)
def test_branch_filters(
    branch: str,
    expected: TriggerStatus,
) -> None:
    workflow = make_workflow(
        {
            "push": {
                "branches": [
                    "main",
                    "release/**",
                    "!release/beta",
                ]
            }
        }
    )

    context = EventContext(event="push", branch=branch)

    assert evaluate_workflow(workflow, context).status == expected


def test_branches_ignore() -> None:
    workflow = make_workflow({"push": {"branches-ignore": ["feature/**"]}})

    context = EventContext(
        event="push",
        branch="feature/login",
    )

    assert evaluate_workflow(workflow, context).status == TriggerStatus.SKIPPED


def test_pull_request_base_branch() -> None:
    workflow = make_workflow({"pull_request": {"branches": ["main"]}})

    context = EventContext(
        event="pull_request",
        branch="feature/login",
        base_branch="main",
        action="opened",
    )

    assert evaluate_workflow(workflow, context).status == TriggerStatus.TRIGGERED


def test_missing_branch() -> None:
    workflow = make_workflow({"push": {"branches": ["main"]}})

    context = EventContext(event="push")

    assert evaluate_workflow(workflow, context).status == TriggerStatus.UNKNOWN


def test_conflicting_branch_filters() -> None:
    workflow = make_workflow(
        {
            "push": {
                "branches": ["main"],
                "branches-ignore": ["develop"],
            }
        }
    )

    context = EventContext(event="push", branch="main")

    assert evaluate_workflow(workflow, context).status == TriggerStatus.UNKNOWN


def test_tag_push_with_branch_filter() -> None:
    workflow = make_workflow({"push": {"branches": ["main"]}})

    context = EventContext(event="push", tag="v1.0")

    assert evaluate_workflow(workflow, context).status == TriggerStatus.SKIPPED
