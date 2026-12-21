"""Evaluate GitHub Actions workflow triggers."""

from ci_contract.filters import matches_paths, matches_ref
from ci_contract.limits import (
    EvaluationBudget,
    EvaluationBudgetError,
)
from ci_contract.models import (
    EventContext,
    TriggerResult,
    TriggerStatus,
    Workflow,
)
from ci_contract.patterns import UnsupportedPatternError

SUPPORTED_EVENTS = frozenset({"push", "pull_request"})

DEFAULT_PR_ACTIONS = frozenset(
    {
        "opened",
        "synchronize",
        "reopened",
    }
)

BRANCH_FILTERS = {"branches", "branches-ignore"}
TAG_FILTERS = {"tags", "tags-ignore"}
PATH_FILTERS = {"paths", "paths-ignore"}


def evaluate_workflow(
    workflow: Workflow,
    context: EventContext,
    *,
    budget: EvaluationBudget | None = None,
) -> TriggerResult:
    """Evaluate whether a workflow matches an event."""

    def result(
        status: TriggerStatus,
        reason: str,
    ) -> TriggerResult:
        return TriggerResult(
            workflow=workflow.name,
            status=status,
            reason=reason,
        )

    if context.event not in workflow.events:
        return result(
            TriggerStatus.SKIPPED,
            f"Event '{context.event}' is not configured.",
        )

    if context.event not in SUPPORTED_EVENTS:
        return result(
            TriggerStatus.UNKNOWN,
            f"Event '{context.event}' is not supported yet.",
        )

    config = workflow.events[context.event]

    if not all(isinstance(key, str) for key in config):
        return result(
            TriggerStatus.UNKNOWN,
            "Invalid filter configuration.",
        )

    allowed = BRANCH_FILTERS | PATH_FILTERS

    if context.event == "push":
        allowed |= TAG_FILTERS
    else:
        allowed |= {"types"}

    unsupported = set(config) - allowed

    if unsupported:
        return result(
            TriggerStatus.UNKNOWN,
            f"Unsupported filters: {', '.join(sorted(unsupported))}",
        )

    for positive, negative in (
        ("branches", "branches-ignore"),
        ("tags", "tags-ignore"),
        ("paths", "paths-ignore"),
    ):
        if positive in config and negative in config:
            return result(
                TriggerStatus.UNKNOWN,
                f"Conflicting filters: {positive} and {negative}.",
            )

    if context.event == "pull_request":
        if context.action is None:
            return result(
                TriggerStatus.UNKNOWN,
                "Pull request activity type is missing.",
            )

        actions = config.get("types", DEFAULT_PR_ACTIONS)

        if "types" in config:
            if not isinstance(actions, list) or not actions:
                return result(
                    TriggerStatus.UNKNOWN,
                    "Invalid pull request activity types.",
                )

            if not all(isinstance(action, str) and action for action in actions):
                return result(
                    TriggerStatus.UNKNOWN,
                    "Invalid pull request activity type.",
                )

        if context.action not in actions:
            return result(
                TriggerStatus.SKIPPED,
                f"Pull request activity '{context.action}' is not enabled.",
            )

    has_branches = bool(BRANCH_FILTERS & config.keys())
    has_tags = bool(TAG_FILTERS & config.keys())
    has_paths = bool(PATH_FILTERS & config.keys())

    is_tag_push = context.event == "push" and context.tag is not None

    if context.event == "push" and context.branch is not None and context.tag is not None:
        return result(
            TriggerStatus.UNKNOWN,
            "A push cannot specify both a branch and a tag.",
        )

    if (
        context.event == "push"
        and (has_branches or has_tags or has_paths)
        and context.branch is None
        and context.tag is None
    ):
        return result(
            TriggerStatus.UNKNOWN,
            "Push reference information is missing.",
        )

    try:
        if is_tag_push:
            if has_branches and not has_tags:
                return result(
                    TriggerStatus.SKIPPED,
                    "Branch filters do not match tag pushes.",
                )

            if has_tags:
                for key in ("tags", "tags-ignore"):
                    if key in config:
                        if not matches_ref(
                            context.tag,
                            config[key],
                            ignore=key == "tags-ignore",
                            budget=budget,
                        ):
                            return result(
                                TriggerStatus.SKIPPED,
                                f"Tag '{context.tag}' does not match.",
                            )

        else:
            if context.event == "push":
                if has_tags and not has_branches:
                    return result(
                        TriggerStatus.SKIPPED,
                        "Tag filters do not match branch pushes.",
                    )

            if has_branches:
                branch = context.base_branch if context.event == "pull_request" else context.branch

                if branch is None:
                    return result(
                        TriggerStatus.UNKNOWN,
                        "Branch information is missing.",
                    )

                for key in ("branches", "branches-ignore"):
                    if key in config:
                        if not matches_ref(
                            branch,
                            config[key],
                            ignore=key == "branches-ignore",
                            budget=budget,
                        ):
                            return result(
                                TriggerStatus.SKIPPED,
                                f"Branch '{branch}' does not match.",
                            )

            if has_paths:
                if context.changed_files is None:
                    return result(
                        TriggerStatus.UNKNOWN,
                        "Changed-file information is missing.",
                    )

                for key in ("paths", "paths-ignore"):
                    if key in config:
                        if not matches_paths(
                            context.changed_files,
                            config[key],
                            ignore=key == "paths-ignore",
                            budget=budget,
                        ):
                            return result(
                                TriggerStatus.SKIPPED,
                                "Changed files do not match path filters.",
                            )

    except (
        UnsupportedPatternError,
        EvaluationBudgetError,
    ) as exc:
        return result(
            TriggerStatus.UNKNOWN,
            str(exc),
        )

    return result(
        TriggerStatus.TRIGGERED,
        "Event matches all applicable workflow filters.",
    )
