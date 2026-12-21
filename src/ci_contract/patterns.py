"""Bounded pattern matching for GitHub Actions filters."""

MAX_PATTERN_LENGTH = 1024
MAX_VALUE_LENGTH = 4096
MAX_PATTERN_COUNT = 256
MAX_MATCH_OPERATIONS = 1_000_000


class UnsupportedPatternError(ValueError):
    """Raised when a pattern cannot be evaluated safely."""


def tokenize_pattern(pattern: str) -> list[tuple[str, str]]:
    """Convert a supported pattern into matching tokens."""
    if not pattern or len(pattern) > MAX_PATTERN_LENGTH:
        raise UnsupportedPatternError("Invalid pattern length.")

    if any(char in pattern for char in "?+[]\\!"):
        raise UnsupportedPatternError(f"Unsupported pattern: {pattern}")

    tokens = []
    index = 0

    while index < len(pattern):
        if pattern[index : index + 3] == "**/":
            if index != 0 and pattern[index - 1] != "/":
                raise UnsupportedPatternError(f"Unsupported globstar placement: {pattern}")

            tokens.append(("globstar_dir", ""))
            index += 3

        elif pattern[index : index + 2] == "**":
            tokens.append(("globstar", ""))
            index += 2

        elif pattern[index] == "*":
            tokens.append(("star", ""))
            index += 1

        else:
            tokens.append(("literal", pattern[index]))
            index += 1

    return tokens


def match_pattern(value: str, pattern: str) -> bool:
    """Match a value without regular expression backtracking."""
    if len(value) > MAX_VALUE_LENGTH:
        raise UnsupportedPatternError("Value length limit exceeded.")

    tokens = tokenize_pattern(pattern)
    size = len(value)

    if len(tokens) * (size + 1) > MAX_MATCH_OPERATIONS:
        raise UnsupportedPatternError("Pattern matching complexity limit exceeded.")

    previous = [False] * (size + 1)
    previous[0] = True

    for kind, literal in tokens:
        current = [False] * (size + 1)

        if kind == "literal":
            for index in range(1, size + 1):
                current[index] = previous[index - 1] and value[index - 1] == literal

        elif kind == "star":
            current[0] = previous[0]

            for index in range(1, size + 1):
                current[index] = previous[index] or (current[index - 1] and value[index - 1] != "/")

        elif kind == "globstar":
            current[0] = previous[0]

            for index in range(1, size + 1):
                current[index] = previous[index] or (
                    current[index - 1] and value[index - 1] != "\n"
                )

        elif kind == "globstar_dir":
            current[0] = previous[0]
            inside_segment = False

            for index in range(1, size + 1):
                char = value[index - 1]

                if char == "/":
                    current[index] = previous[index] or inside_segment
                    inside_segment = False

                else:
                    inside_segment = inside_segment or current[index - 1]
                    current[index] = previous[index]

        previous = current

    return previous[size]


def match_ordered_patterns(
    value: str,
    patterns: list[str],
) -> bool:
    """Evaluate ordered inclusion and exclusion patterns."""
    if (
        not patterns
        or len(patterns) > MAX_PATTERN_COUNT
        or not all(isinstance(pattern, str) and pattern for pattern in patterns)
    ):
        raise UnsupportedPatternError("Invalid pattern list.")

    if not any(not pattern.startswith("!") for pattern in patterns):
        raise UnsupportedPatternError("At least one positive pattern is required.")

    included = False

    for pattern in patterns:
        negative = pattern.startswith("!")
        expression = pattern[1:] if negative else pattern

        if match_pattern(value, expression):
            included = not negative

    return included
