"""Regression tests based on documented GitHub Actions behavior."""

from pathlib import Path

import pytest

from ci_contract.engine import evaluate_workflow
from ci_contract.models import (
    EventContext,
    TriggerStatus,
    Workflow,
)
from ci_contract.patterns import (
    match_ordered_patterns,
    match_pattern,
)


@pytest.mark.parametrize(
    ("pattern", "value", "expected"),
    [
        ("feature/*", "feature/my-branch", True),
        ("feature/*", "feature/beta/my-branch", False),
        ("feature/**", "feature/beta/my-branch", True),
        ("*", "main", True),
        ("*", "feature/main", False),
        ("**", "all/the/branches", True),
        ("*feature", "mona-feature", True),
        ("v2*", "v2.9", True),
        ("v2*", "v3.0", False),
        ("*.js", "app.js", True),
        ("*.js", "src/app.js", False),
        ("**.js", "src/js/app.js", True),
        ("docs/*", "docs/README.md", True),
        ("docs/*", "docs/sub/README.md", False),
        ("docs/**", "docs/sub/README.md", True),
        ("docs/**/*.md", "docs/README.md", True),
        ("docs/**/*.md", "docs/a/markdown/file.md", True),
        ("**/docs/**", "docs/hello.md", True),
        ("**/docs/**", "dir/docs/my-file.txt", True),
        ("**/README.md", "README.md", True),
        ("**/README.md", "js/README.md", True),
        ("**/*src/**", "a/src/app.js", True),
        ("**/*src/**", "my-src/code/js/app.js", True),
        ("**/*-post.md", "my-post.md", True),
        ("**/*-post.md", "path/their-post.md", True),
        ("**/migrate-*.sql", "migrate-10909.sql", True),
        ("**/migrate-*.sql", "db/migrate-v1.0.sql", True),
        ("**/migrate-*.sql", "db/sept/migrate-v1.sql", True),
    ],
)
def test_documented_github_patterns(
    pattern: str,
    value: str,
    expected: bool,
) -> None:
    assert match_pattern(value, pattern) is expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("releases/10", True),
        ("releases/beta/mona", True),
        ("releases/10-alpha", False),
        ("releases/beta/3-alpha", False),
        ("main", False),
    ],
)
def test_documented_branch_exclusions(
    value: str,
    expected: bool,
) -> None:
    patterns = [
        "releases/**",
        "!releases/**-alpha",
    ]

    assert match_ordered_patterns(value, patterns) is expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("hello.md", True),
        ("README.md", False),
        ("docs/hello.md", False),
    ],
)
def test_documented_path_exclusions(
    value: str,
    expected: bool,
) -> None:
    patterns = [
        "*.md",
        "!README.md",
    ]

    assert match_ordered_patterns(value, patterns) is expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("hello.md", True),
        ("README.md", True),
        ("README.doc", True),
        ("docs/hello.md", False),
    ],
)
def test_documented_pattern_reinclusion(
    value: str,
    expected: bool,
) -> None:
    patterns = [
        "*.md",
        "!README.md",
        "README*",
    ]

    assert match_ordered_patterns(value, patterns) is expected


@pytest.mark.parametrize(
    "pattern",
    [
        "v[0-9]*",
        "release/v[12]",
        "v1.?.0",
        "v1.+",
        r"feature/\*",
    ],
)
def test_unsupported_branch_patterns_return_unknown(
    pattern: str,
) -> None:
    workflow = Workflow(
        name="Compatibility",
        path=Path("workflow.yml"),
        events={
            "push": {
                "branches": [pattern],
            },
        },
        jobs={},
    )

    result = evaluate_workflow(
        workflow,
        EventContext(
            event="push",
            branch="main",
        ),
    )

    assert result.status == TriggerStatus.UNKNOWN


@pytest.mark.parametrize(
    "pattern",
    [
        "src/file?.py",
        "src/file[0-9].py",
        "src/file+.py",
        r"src/\*.py",
    ],
)
def test_unsupported_path_patterns_return_unknown(
    pattern: str,
) -> None:
    workflow = Workflow(
        name="Compatibility",
        path=Path("workflow.yml"),
        events={
            "push": {
                "paths": [pattern],
            },
        },
        jobs={},
    )

    result = evaluate_workflow(
        workflow,
        EventContext(
            event="push",
            branch="main",
            changed_files=("src/file1.py",),
        ),
    )

    assert result.status == TriggerStatus.UNKNOWN


@pytest.mark.parametrize(
    "event",
    [
        "schedule",
        "workflow_dispatch",
        "workflow_call",
        "pull_request_target",
        "merge_group",
        "repository_dispatch",
        "release",
        "issues",
    ],
)
def test_unsupported_events_return_unknown(
    event: str,
) -> None:
    workflow = Workflow(
        name="Compatibility",
        path=Path("workflow.yml"),
        events={event: {}},
        jobs={},
    )

    result = evaluate_workflow(
        workflow,
        EventContext(event=event),
    )

    assert result.status == TriggerStatus.UNKNOWN
