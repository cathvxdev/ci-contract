"""Command-line interface for CI Contract."""

import argparse
import json
import sys
from pathlib import Path

from ci_contract import __version__
from ci_contract.contracts import (
    ContractParseError,
    load_contract,
    run_contract,
)
from ci_contract.engine import evaluate_workflow
from ci_contract.models import EventContext, TriggerStatus
from ci_contract.parser import (
    WorkflowParseError,
    discover_workflows,
    parse_workflow,
)


def inspect_command(args: argparse.Namespace) -> int:
    """Display workflow information."""
    workflow = parse_workflow(args.workflow)

    data = {
        "name": workflow.name,
        "path": str(workflow.path),
        "events": workflow.events,
        "jobs": list(workflow.jobs),
    }

    if args.json:
        try:
            output = json.dumps(
                data,
                indent=2,
                default=str,
                allow_nan=False,
            )
        except ValueError as exc:
            raise WorkflowParseError(
                "Workflow contains values that cannot be represented in JSON."
            ) from exc

        print(output)
    else:
        print(f"Workflow: {workflow.name}")
        print(f"File: {workflow.path}")
        print("\nEvents:")

        for event, config in workflow.events.items():
            print(f"  - {event}")

            for key, value in config.items():
                print(f"      {key}: {value}")

        print("\nJobs:")

        for job in workflow.jobs:
            print(f"  - {job}")

    return 0


def evaluate_command(args: argparse.Namespace) -> int:
    """Evaluate a workflow against an event."""
    workflow = parse_workflow(args.workflow)

    changed_files = tuple(args.changed_files) if args.changed_files is not None else None

    context = EventContext(
        event=args.event,
        branch=args.branch,
        base_branch=args.base_branch,
        tag=args.tag,
        changed_files=changed_files,
        action=args.action,
    )

    result = evaluate_workflow(workflow, context)

    if args.json:
        print(
            json.dumps(
                {
                    "workflow": result.workflow,
                    "status": result.status.value,
                    "reason": result.reason,
                },
                indent=2,
            )
        )
    else:
        print(f"Workflow: {result.workflow}")
        print(f"Status:   {result.status.value.upper()}")
        print(f"Reason:   {result.reason}")

    if result.status == TriggerStatus.UNKNOWN:
        return 2

    return 0


def list_command(args: argparse.Namespace) -> int:
    """Discover workflows in a repository."""
    workflows = discover_workflows(args.root)

    if args.json:
        print(
            json.dumps(
                [str(path) for path in workflows],
                indent=2,
            )
        )
    elif workflows:
        for path in workflows:
            print(path)
    else:
        print("No workflow files found.")

    return 0


def test_command(args: argparse.Namespace) -> int:
    """Run a workflow behavior contract."""
    contract = load_contract(args.contract)
    report = run_contract(contract)

    if args.json:
        data = {
            "contract": str(report.contract),
            "workflow": report.workflow,
            "total": report.total,
            "passed": report.passed,
            "failed": report.failed,
            "results": [
                {
                    "name": case.name,
                    "expected": case.expected.value,
                    "actual": case.actual.value,
                    "passed": case.passed,
                    "reason": case.reason,
                }
                for case in report.results
            ],
        }

        print(json.dumps(data, indent=2))

    else:
        print(f"Contract: {report.contract}")
        print(f"Workflow: {report.workflow}")
        print()

        for case in report.results:
            status = "PASS" if case.passed else "FAIL"

            print(f"[{status}] {case.name}")

            if not case.passed:
                print(f"       Expected: {case.expected.value}")
                print(f"       Actual:   {case.actual.value}")
                print(f"       Reason:   {case.reason}")

        print()
        print(f"{report.total} cases: {report.passed} passed, {report.failed} failed")

    return 3 if report.failed else 0


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser."""
    parser = argparse.ArgumentParser(
        prog="ci-contract",
        description="Test and validate GitHub Actions workflow behavior.",
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    commands = parser.add_subparsers(dest="command")

    inspect_parser = commands.add_parser(
        "inspect",
        help="Inspect a workflow file.",
    )
    inspect_parser.add_argument("workflow", type=Path)
    inspect_parser.add_argument("--json", action="store_true")
    inspect_parser.set_defaults(handler=inspect_command)

    evaluate_parser = commands.add_parser(
        "evaluate",
        help="Evaluate a workflow against an event.",
    )
    evaluate_parser.add_argument("workflow", type=Path)
    evaluate_parser.add_argument("--event", required=True)

    reference = evaluate_parser.add_mutually_exclusive_group()
    reference.add_argument("--branch")
    reference.add_argument("--tag")

    evaluate_parser.add_argument("--base-branch")
    evaluate_parser.add_argument("--action")
    evaluate_parser.add_argument("--changed-files", nargs="*")
    evaluate_parser.add_argument("--json", action="store_true")
    evaluate_parser.set_defaults(handler=evaluate_command)

    list_parser = commands.add_parser(
        "list",
        help="Discover workflows in a repository.",
    )
    list_parser.add_argument(
        "--root",
        type=Path,
        default=Path("."),
    )
    list_parser.add_argument("--json", action="store_true")
    list_parser.set_defaults(handler=list_command)

    test_parser = commands.add_parser(
        "test",
        help="Run a workflow behavior contract.",
    )
    test_parser.add_argument("contract", type=Path)
    test_parser.add_argument("--json", action="store_true")
    test_parser.set_defaults(handler=test_command)

    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the CI Contract command-line interface."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if not hasattr(args, "handler"):
        parser.print_help()
        return 0

    try:
        return args.handler(args)
    except (WorkflowParseError, ContractParseError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
