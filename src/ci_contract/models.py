"""Data models for CI Contract."""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any


class TriggerStatus(str, Enum):
    """Possible workflow trigger outcomes."""

    TRIGGERED = "triggered"
    SKIPPED = "skipped"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Workflow:
    """Represent a GitHub Actions workflow."""

    name: str
    path: Path
    events: dict[str, Any]
    jobs: dict[str, Any]


@dataclass(frozen=True)
class EventContext:
    """Represent an event used to evaluate a workflow."""

    event: str
    branch: str | None = None
    base_branch: str | None = None
    tag: str | None = None
    changed_files: tuple[str, ...] | None = None
    action: str | None = None


@dataclass(frozen=True)
class TriggerResult:
    """Represent the result of a workflow evaluation."""

    workflow: str
    status: TriggerStatus
    reason: str


@dataclass(frozen=True)
class ContractCase:
    """Represent an expected workflow behavior."""

    name: str
    context: EventContext
    expected: TriggerStatus


@dataclass(frozen=True)
class Contract:
    """Represent a workflow behavior contract."""

    path: Path
    workflow: Path
    cases: tuple[ContractCase, ...]


@dataclass(frozen=True)
class ContractCaseResult:
    """Represent the result of a contract test case."""

    name: str
    expected: TriggerStatus
    actual: TriggerStatus
    reason: str

    @property
    def passed(self) -> bool:
        """Return whether the actual behavior matches expectations."""
        return self.expected == self.actual


@dataclass(frozen=True)
class ContractReport:
    """Represent the results of a complete contract."""

    contract: Path
    workflow: str
    results: tuple[ContractCaseResult, ...]

    @property
    def total(self) -> int:
        """Return the number of test cases."""
        return len(self.results)

    @property
    def passed(self) -> int:
        """Return the number of passing test cases."""
        return sum(result.passed for result in self.results)

    @property
    def failed(self) -> int:
        """Return the number of failing test cases."""
        return self.total - self.passed
