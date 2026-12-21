"""Resource limits for contract evaluation."""

from dataclasses import dataclass

MAX_CONTRACT_CASES = 256
MAX_CHANGED_FILES = 1000
MAX_TOTAL_CHANGED_FILES = 10_000
MAX_FILTER_PATTERNS = 256
MAX_FILTER_OPERATIONS = 5_000_000
MAX_CONTRACT_OPERATIONS = 20_000_000


class EvaluationBudgetError(ValueError):
    """Raised when an evaluation exceeds its resource budget."""


@dataclass
class EvaluationBudget:
    """Track cumulative evaluation complexity."""

    limit: int = MAX_CONTRACT_OPERATIONS
    used: int = 0

    def consume(self, operations: int) -> None:
        """Reserve operations before evaluating a filter."""
        if operations < 0:
            raise ValueError("Operation count cannot be negative.")

        if self.used + operations > self.limit:
            raise EvaluationBudgetError("Contract evaluation complexity limit exceeded.")

        self.used += operations

    @property
    def remaining(self) -> int:
        """Return the remaining operation budget."""
        return self.limit - self.used
