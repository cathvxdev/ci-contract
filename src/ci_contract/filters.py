"""Evaluate GitHub Actions inclusion and exclusion filters."""

from ci_contract.limits import (
    MAX_CHANGED_FILES,
    MAX_FILTER_OPERATIONS,
    MAX_FILTER_PATTERNS,
    EvaluationBudget,
)
from ci_contract.patterns import (
    UnsupportedPatternError,
    match_ordered_patterns,
    match_pattern,
    tokenize_pattern,
)


def validate_patterns(patterns: object) -> list[str]:
    """Validate filter pattern collections."""
    if not isinstance(patterns, list) or not patterns:
        raise UnsupportedPatternError("Filters must contain a non-empty list of patterns.")

    if len(patterns) > MAX_FILTER_PATTERNS:
        raise UnsupportedPatternError("Filter pattern count limit exceeded.")

    if not all(isinstance(pattern, str) and pattern for pattern in patterns):
        raise UnsupportedPatternError("Filter patterns must be non-empty strings.")

    return patterns


def validate_filter_budget(
    values: tuple[str, ...],
    patterns: list[str],
    *,
    ignore: bool = False,
    budget: EvaluationBudget | None = None,
) -> None:
    """Reject excessively expensive filter evaluations."""
    token_count = 0

    for pattern in patterns:
        expression = pattern

        if not ignore and pattern.startswith("!"):
            expression = pattern[1:]

        token_count += len(tokenize_pattern(expression))

    value_size = sum(len(value) + 1 for value in values)

    operations = token_count * (value_size + 1)

    if operations > MAX_FILTER_OPERATIONS:
        raise UnsupportedPatternError("Filter evaluation complexity limit exceeded.")

    if budget is not None:
        budget.consume(operations)


def matches_paths(
    changed_files: tuple[str, ...],
    patterns: object,
    *,
    ignore: bool = False,
    budget: EvaluationBudget | None = None,
) -> bool:
    """Evaluate changed files against path filters."""
    patterns = validate_patterns(patterns)

    if len(changed_files) > MAX_CHANGED_FILES:
        raise UnsupportedPatternError("Changed-file count limit exceeded.")

    validate_filter_budget(
        changed_files,
        patterns,
        ignore=ignore,
        budget=budget,
    )

    if ignore:
        for pattern in patterns:
            match_pattern("", pattern)
    else:
        match_ordered_patterns("", patterns)

    if not changed_files:
        return False

    if ignore:
        return any(
            not any(match_pattern(path, pattern) for pattern in patterns) for path in changed_files
        )

    return any(match_ordered_patterns(path, patterns) for path in changed_files)


def matches_ref(
    ref: str,
    patterns: object,
    *,
    ignore: bool = False,
    budget: EvaluationBudget | None = None,
) -> bool:
    """Evaluate branch or tag reference filters."""
    patterns = validate_patterns(patterns)

    validate_filter_budget(
        (ref,),
        patterns,
        ignore=ignore,
        budget=budget,
    )

    if ignore:
        matches = [match_pattern(ref, pattern) for pattern in patterns]

        return not any(matches)

    return match_ordered_patterns(ref, patterns)
