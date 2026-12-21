"""Tests for GitHub Actions pattern matching."""

import pytest

from ci_contract.patterns import (
    UnsupportedPatternError,
    match_ordered_patterns,
    match_pattern,
)


@pytest.mark.parametrize(
    ("value", "pattern", "expected"),
    [
        ("main", "main", True),
        ("develop", "main", False),
        ("release/v1", "release/*", True),
        ("release/v1/beta", "release/*", False),
        ("release/v1/beta", "release/**", True),
        ("feature/login", "feature/**", True),
        ("develop", "release/**", False),
        ("release/v1.0", "release/v1.0", True),
        ("release/v1x0", "release/v1.0", False),
        ("main", "MAIN", False),
    ],
)
def test_match_pattern(
    value: str,
    pattern: str,
    expected: bool,
) -> None:
    assert match_pattern(value, pattern) == expected


def test_negative_pattern() -> None:
    assert not match_ordered_patterns(
        "release/beta",
        ["release/**", "!release/beta"],
    )


def test_reinclude_pattern() -> None:
    assert match_ordered_patterns(
        "release/beta",
        ["release/**", "!release/beta", "release/beta"],
    )


def test_positive_pattern() -> None:
    assert match_ordered_patterns(
        "release/stable",
        ["release/**", "!release/beta"],
    )


def test_unsupported_pattern() -> None:
    with pytest.raises(UnsupportedPatternError):
        match_pattern("release/v1", "release/v[0-9]")


def test_negative_only_patterns() -> None:
    with pytest.raises(UnsupportedPatternError):
        match_ordered_patterns("main", ["!main"])
