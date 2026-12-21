"""Tests for changed-file filtering."""

import pytest

from ci_contract.filters import matches_paths
from ci_contract.patterns import UnsupportedPatternError


@pytest.mark.parametrize(
    ("files", "patterns", "expected"),
    [
        (("src/app.py",), ["src/**"], True),
        (("README.md",), ["src/**"], False),
        (("app.py",), ["**/*.py"], True),
        (("src/app.py",), ["**/*.py"], True),
        (("src/backend/app.py",), ["**/*.py"], True),
        (("app.js",), ["**/*.py"], False),
        ((), ["src/**"], False),
        (
            ("README.md", "src/app.py"),
            ["src/**"],
            True,
        ),
        (
            ("src/docs/guide.md",),
            ["src/**", "!src/docs/**"],
            False,
        ),
        (
            ("src/docs/guide.md", "src/app.py"),
            ["src/**", "!src/docs/**"],
            True,
        ),
        (
            ("src/docs/guide.md",),
            ["src/**", "!src/docs/**", "src/docs/guide.md"],
            True,
        ),
    ],
)
def test_paths(
    files: tuple[str, ...],
    patterns: list[str],
    expected: bool,
) -> None:
    assert matches_paths(files, patterns) == expected


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        (("docs/guide.md",), False),
        (("src/app.py",), True),
        (("docs/guide.md", "src/app.py"), True),
        (("docs/a.md", "docs/b.md"), False),
        ((), False),
    ],
)
def test_paths_ignore(
    files: tuple[str, ...],
    expected: bool,
) -> None:
    assert (
        matches_paths(
            files,
            ["docs/**"],
            ignore=True,
        )
        == expected
    )


@pytest.mark.parametrize(
    "patterns",
    [
        [],
        "src/**",
        [123],
        [""],
        ["!src/**"],
        ["src/[a-z].py"],
    ],
)
def test_invalid_patterns(patterns: object) -> None:
    with pytest.raises(UnsupportedPatternError):
        matches_paths(("src/app.py",), patterns)


def test_invalid_ignore_pattern() -> None:
    with pytest.raises(UnsupportedPatternError):
        matches_paths(
            ("src/app.py",),
            ["!docs/**"],
            ignore=True,
        )


def test_unsupported_pattern_with_no_files() -> None:
    with pytest.raises(UnsupportedPatternError):
        matches_paths((), ["src/[a-z].py"])
