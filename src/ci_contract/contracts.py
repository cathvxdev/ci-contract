"""Load and evaluate workflow behavior contracts."""

from pathlib import Path
from typing import Any

import yaml

from ci_contract.engine import evaluate_workflow
from ci_contract.filesystem import (
    FileAccessError,
    resolve_workflow_path,
)
from ci_contract.limits import (
    MAX_CHANGED_FILES,
    MAX_CONTRACT_CASES,
    MAX_TOTAL_CHANGED_FILES,
    EvaluationBudget,
)
from ci_contract.models import (
    Contract,
    ContractCase,
    ContractCaseResult,
    ContractReport,
    EventContext,
    TriggerStatus,
)
from ci_contract.parser import (
    WorkflowLoader,
    parse_workflow,
    read_yaml_file,
)


class ContractParseError(ValueError):
    """Raised when a contract cannot be parsed."""


def require_string(value: Any, field: str) -> str:
    """Validate a required string field."""
    if not isinstance(value, str) or not value.strip():
        raise ContractParseError(f"'{field}' must be a non-empty string.")

    return value


def optional_string(value: Any, field: str) -> str | None:
    """Validate an optional string field."""
    if value is None:
        return None

    return require_string(value, field)


def validate_keys(
    data: dict,
    allowed: set[str],
    location: str,
) -> None:
    """Reject unknown configuration fields."""
    unknown = set(data) - allowed

    if unknown:
        names = ", ".join(sorted(str(key) for key in unknown))
        raise ContractParseError(f"Unknown fields in {location}: {names}")


def parse_case(data: Any) -> ContractCase:
    """Parse an individual contract test case."""
    if not isinstance(data, dict):
        raise ContractParseError("Each contract case must be a mapping.")

    validate_keys(
        data,
        {
            "name",
            "event",
            "branch",
            "base_branch",
            "tag",
            "action",
            "changed_files",
            "expect",
        },
        "contract case",
    )

    name = require_string(data.get("name"), "name")
    event = require_string(data.get("event"), "event")

    try:
        expected = TriggerStatus(require_string(data.get("expect"), "expect"))
    except ValueError as exc:
        raise ContractParseError(f"Invalid expected status in case '{name}'.") from exc

    files = data.get("changed_files")

    if isinstance(files, list) and len(files) > MAX_CHANGED_FILES:
        raise ContractParseError(f"Changed-file limit exceeded in case '{name}'.")

    if files is not None:
        if not isinstance(files, list) or not all(isinstance(path, str) and path for path in files):
            raise ContractParseError(f"Invalid changed_files in case '{name}'.")

    branch = optional_string(data.get("branch"), "branch")
    tag = optional_string(data.get("tag"), "tag")

    if branch is not None and tag is not None:
        raise ContractParseError(f"Case '{name}' cannot specify both branch and tag.")

    return ContractCase(
        name=name,
        context=EventContext(
            event=event,
            branch=branch,
            base_branch=optional_string(
                data.get("base_branch"),
                "base_branch",
            ),
            tag=tag,
            action=optional_string(
                data.get("action"),
                "action",
            ),
            changed_files=(tuple(files) if files is not None else None),
        ),
        expected=expected,
    )


def load_contract(path: Path) -> Contract:
    """Load a workflow behavior contract from YAML."""
    path = Path(path)

    try:
        content = read_yaml_file(path)
        data = yaml.load(content, Loader=WorkflowLoader)
    except (OSError, ValueError, OverflowError, KeyError, yaml.YAMLError) as exc:
        raise ContractParseError(f"Unable to parse contract {path}: {exc}") from exc

    if not isinstance(data, dict):
        raise ContractParseError("Contract must contain a YAML mapping.")

    validate_keys(
        data,
        {"version", "workflow", "cases"},
        "contract",
    )

    if type(data.get("version")) is not int or data["version"] != 1:
        raise ContractParseError("Unsupported or missing contract version.")

    workflow = require_string(
        data.get("workflow"),
        "workflow",
    )

    raw_cases = data.get("cases")

    if not isinstance(raw_cases, list) or not raw_cases:
        raise ContractParseError("Contract must contain at least one test case.")

    if len(raw_cases) > MAX_CONTRACT_CASES:
        raise ContractParseError("Contract case limit exceeded.")

    cases = tuple(parse_case(case) for case in raw_cases)

    total_files = sum(len(case.context.changed_files or ()) for case in cases)

    if total_files > MAX_TOTAL_CHANGED_FILES:
        raise ContractParseError("Total changed-file limit exceeded.")

    names = [case.name for case in cases]

    if len(names) != len(set(names)):
        raise ContractParseError("Contract case names must be unique.")

    try:
        workflow_path = resolve_workflow_path(
            path,
            workflow,
        )

    except FileAccessError as exc:
        raise ContractParseError(str(exc)) from exc

    return Contract(
        path=path,
        workflow=workflow_path,
        cases=cases,
    )


def run_contract(
    contract: Contract,
) -> ContractReport:
    """Evaluate all contract cases with a shared resource budget."""
    workflow = parse_workflow(contract.workflow)
    budget = EvaluationBudget()
    results = []

    for case in contract.cases:
        actual = evaluate_workflow(
            workflow,
            case.context,
            budget=budget,
        )

        results.append(
            ContractCaseResult(
                name=case.name,
                expected=case.expected,
                actual=actual.status,
                reason=actual.reason,
            )
        )

    return ContractReport(
        contract=contract.path,
        workflow=workflow.name,
        results=tuple(results),
    )
