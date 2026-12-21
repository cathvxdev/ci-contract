"""Security regression tests for CI Contract."""

import os
from pathlib import Path

import pytest

from ci_contract import contracts, parser
from ci_contract.contracts import (
    ContractParseError,
    load_contract,
    run_contract,
)
from ci_contract.engine import evaluate_workflow
from ci_contract.filters import matches_paths, matches_ref
from ci_contract.limits import (
    EvaluationBudget,
    EvaluationBudgetError,
)
from ci_contract.models import EventContext, TriggerStatus
from ci_contract.parser import (
    WorkflowParseError,
    parse_workflow,
)
from ci_contract.patterns import (
    UnsupportedPatternError,
    match_ordered_patterns,
    match_pattern,
)


@pytest.mark.parametrize(
    "content",
    [
        """
on: push
on: pull_request
""",
        """
name: First
name: Second
on: push
""",
        """
on:
  push:
    branches: [main]
    branches: [develop]
""",
        """
on:
  push:
  push:
""",
        """
on: push
jobs:
  build:
    runs-on: ubuntu-latest
    runs-on: windows-latest
""",
    ],
)
def test_duplicate_workflow_keys(
    tmp_path: Path,
    content: str,
) -> None:
    path = tmp_path / "workflow.yml"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(
        WorkflowParseError,
        match="Duplicate key",
    ):
        parse_workflow(path)


@pytest.mark.parametrize(
    "content",
    [
        """
version: 1
version: 2
workflow: build.yml
cases: []
""",
        """
version: 1
workflow: build.yml
workflow: other.yml
cases: []
""",
        """
version: 1
workflow: build.yml
cases:
  - name: Example
    event: push
    expect: triggered
    expect: skipped
""",
    ],
)
def test_duplicate_contract_keys(
    tmp_path: Path,
    content: str,
) -> None:
    path = tmp_path / "contract.yml"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(
        ContractParseError,
        match="Duplicate key",
    ):
        load_contract(path)


def test_unsafe_yaml_tag(tmp_path: Path) -> None:
    path = tmp_path / "workflow.yml"

    path.write_text(
        "on: !!python/object:builtins.object {}",
        encoding="utf-8",
    )

    with pytest.raises(WorkflowParseError):
        parse_workflow(path)


def test_unhashable_yaml_key(tmp_path: Path) -> None:
    path = tmp_path / "workflow.yml"

    path.write_text(
        "? [one, two]\n: push\n",
        encoding="utf-8",
    )

    with pytest.raises(
        WorkflowParseError,
        match="Unhashable mapping key",
    ):
        parse_workflow(path)


def test_valid_yaml_still_works(tmp_path: Path) -> None:
    path = tmp_path / "workflow.yml"

    path.write_text(
        """
name: Secure Build
on:
  push:
    branches: [main]
jobs:
  build:
    runs-on: ubuntu-latest
""",
        encoding="utf-8",
    )

    workflow = parse_workflow(path)

    assert workflow.name == "Secure Build"
    assert workflow.events["push"]["branches"] == ["main"]
    assert "build" in workflow.jobs


@pytest.mark.parametrize(
    "loader",
    [parse_workflow, load_contract],
)
def test_yaml_file_size_limit(
    tmp_path: Path,
    loader,
) -> None:
    path = tmp_path / "large.yml"

    path.write_text(
        "#" * (2 * 1024 * 1024 + 1),
        encoding="utf-8",
    )

    with pytest.raises(
        (WorkflowParseError, ContractParseError),
        match="file size limit exceeded",
    ):
        loader(path)


def test_yaml_depth_limit(tmp_path: Path) -> None:
    path = tmp_path / "deep.yml"

    content = "on: push\ndata: " + "[" * 100 + "value" + "]" * 100

    path.write_text(content, encoding="utf-8")

    with pytest.raises(
        WorkflowParseError,
        match="nesting depth limit exceeded",
    ):
        parse_workflow(path)


def test_yaml_node_limit(tmp_path: Path) -> None:
    path = tmp_path / "nodes.yml"

    content = "on: push\ndata: [" + ",".join(["value"] * 50_001) + "]"

    path.write_text(content, encoding="utf-8")

    with pytest.raises(
        WorkflowParseError,
        match="node limit exceeded",
    ):
        parse_workflow(path)


def test_yaml_alias_limit(tmp_path: Path) -> None:
    path = tmp_path / "aliases.yml"

    content = "on: push\noriginal: &item value\ndata: [" + ",".join(["*item"] * 101) + "]"

    path.write_text(content, encoding="utf-8")

    with pytest.raises(
        WorkflowParseError,
        match="alias limit exceeded",
    ):
        parse_workflow(path)


def test_valid_yaml_alias(tmp_path: Path) -> None:
    path = tmp_path / "valid-alias.yml"

    path.write_text(
        """
on:
  push:
    branches: &branches [main]
  pull_request:
    branches: *branches
""",
        encoding="utf-8",
    )

    workflow = parse_workflow(path)

    assert workflow.events["push"]["branches"] == ["main"]
    assert workflow.events["pull_request"]["branches"] == ["main"]


@pytest.mark.parametrize(
    "content",
    [
        "on: push\ndata: &loop [*loop]\n",
        "on: push\ndata: &loop {self: *loop}\n",
        "on: push\ndata: &outer [&inner [*outer]]\n",
    ],
)
def test_recursive_yaml_alias(
    tmp_path: Path,
    content: str,
) -> None:
    path = tmp_path / "recursive.yml"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(
        WorkflowParseError,
        match="Recursive YAML alias",
    ):
        parse_workflow(path)


@pytest.mark.parametrize(
    "loader",
    [parse_workflow, load_contract],
)
def test_yaml_merge_rejected(
    tmp_path: Path,
    loader,
) -> None:
    path = tmp_path / "merge.yml"

    path.write_text(
        """
defaults: &defaults
  branches: [main]

on:
  push:
    <<: *defaults
""",
        encoding="utf-8",
    )

    with pytest.raises(
        (WorkflowParseError, ContractParseError),
        match="YAML merge keys are not supported",
    ):
        loader(path)


def test_non_recursive_aliases_allowed(
    tmp_path: Path,
) -> None:
    path = tmp_path / "aliases.yml"

    path.write_text(
        """
on:
  push:
    branches: &branches [main, develop]
  pull_request:
    branches: *branches
jobs:
  build:
    runs-on: ubuntu-latest
""",
        encoding="utf-8",
    )

    workflow = parse_workflow(path)

    assert workflow.events["push"]["branches"] == [
        "main",
        "develop",
    ]

    assert workflow.events["pull_request"]["branches"] == [
        "main",
        "develop",
    ]


def test_recursive_contract_alias(
    tmp_path: Path,
) -> None:
    path = tmp_path / "contract.yml"

    path.write_text(
        """
version: 1
workflow: build.yml
cases: &cases
  - *cases
""",
        encoding="utf-8",
    )

    with pytest.raises(
        ContractParseError,
        match="Recursive YAML alias",
    ):
        load_contract(path)


@pytest.mark.parametrize(
    ("value", "pattern", "expected"),
    [
        ("test.py", "**/test.py", True),
        ("src/test.py", "**/test.py", True),
        ("src/unit/test.py", "**/test.py", True),
        ("src/unit/main.py", "**/test.py", False),
        ("src/app.py", "src/**/app.py", True),
        ("src/api/app.py", "src/**/app.py", True),
        ("src/api/app.py", "src/*/app.py", True),
        ("src/api/v1/app.py", "src/*/app.py", False),
        ("release/v1", "release/**", True),
        ("release/v1/beta", "release/*", False),
        ("src//test.py", "**/test.py", False),
    ],
)
def test_safe_pattern_matching(
    value: str,
    pattern: str,
    expected: bool,
) -> None:
    assert match_pattern(value, pattern) is expected


def test_pattern_length_limit() -> None:
    with pytest.raises(
        UnsupportedPatternError,
        match="Invalid pattern length",
    ):
        match_pattern("main", "a" * 1025)


def test_pattern_value_length_limit() -> None:
    with pytest.raises(
        UnsupportedPatternError,
        match="Value length limit exceeded",
    ):
        match_pattern("a" * 4097, "*")


def test_pattern_count_limit() -> None:
    with pytest.raises(
        UnsupportedPatternError,
        match="Invalid pattern list",
    ):
        match_ordered_patterns("main", ["*"] * 257)


def test_pattern_complexity_limit() -> None:
    with pytest.raises(
        UnsupportedPatternError,
        match="complexity limit exceeded",
    ):
        match_pattern(
            "a" * 4096,
            "*a" * 500,
        )


def test_repeated_wildcards() -> None:
    pattern = "*a" * 100 + "b"
    value = "a" * 200

    assert match_pattern(value, pattern) is False


def test_ordered_pattern_reinclusion() -> None:
    patterns = [
        "src/**",
        "!src/docs/**",
        "src/docs/important.md",
    ]

    assert match_ordered_patterns(
        "src/docs/important.md",
        patterns,
    )

    assert not match_ordered_patterns(
        "src/docs/guide.md",
        patterns,
    )


def test_contract_case_limit(tmp_path: Path) -> None:
    path = tmp_path / "large-contract.yml"

    content = "version: 1\nworkflow: build.yml\ncases:\n" + "".join(
        f"  - name: Case {index}\n    event: push\n    expect: triggered\n" for index in range(257)
    )

    path.write_text(content, encoding="utf-8")

    with pytest.raises(
        ContractParseError,
        match="Contract case limit exceeded",
    ):
        load_contract(path)


def test_contract_changed_file_limit(tmp_path: Path) -> None:
    path = tmp_path / "contract.yml"

    content = (
        "version: 1\n"
        "workflow: build.yml\n"
        "cases:\n"
        "  - name: Large case\n"
        "    event: push\n"
        "    expect: triggered\n"
        "    changed_files:\n" + "".join(f"      - src/file{index}.py\n" for index in range(1001))
    )

    path.write_text(content, encoding="utf-8")

    with pytest.raises(
        ContractParseError,
        match="Changed-file limit exceeded",
    ):
        load_contract(path)


def test_contract_total_file_limit(tmp_path: Path) -> None:
    path = tmp_path / "contract.yml"

    content = "version: 1\nworkflow: build.yml\ncases:\n"

    for index in range(11):
        content += (
            f"  - name: Case {index}\n"
            "    event: push\n"
            "    expect: triggered\n"
            "    changed_files:\n"
            + "".join(f"      - src/file{number}.py\n" for number in range(1000))
        )

    path.write_text(content, encoding="utf-8")

    with pytest.raises(
        ContractParseError,
        match="Total changed-file limit exceeded",
    ):
        load_contract(path)


@pytest.mark.parametrize("ignore", [True, False])
def test_filter_pattern_count_limit(ignore: bool) -> None:
    with pytest.raises(
        UnsupportedPatternError,
        match="Filter pattern count limit exceeded",
    ):
        matches_ref(
            "main",
            ["*"] * 257,
            ignore=ignore,
        )


def test_filter_changed_file_count_limit() -> None:
    with pytest.raises(
        UnsupportedPatternError,
        match="Changed-file count limit exceeded",
    ):
        matches_paths(
            ("src/app.py",) * 1001,
            ["src/**"],
        )


def test_filter_complexity_budget() -> None:
    with pytest.raises(
        UnsupportedPatternError,
        match="Filter evaluation complexity limit exceeded",
    ):
        matches_paths(
            ("a" * 1000,) * 100,
            ["*a" * 100],
        )


def test_normal_filter_budget() -> None:
    assert matches_paths(
        ("src/app.py", "README.md"),
        ["src/**"],
    )

    assert matches_ref(
        "main",
        ["main", "release/**"],
    )


def write_path_contract(
    path: Path,
    workflow: str,
) -> None:
    """Create a contract for filesystem testing."""
    path.write_text(
        f"""
version: 1
workflow: '{workflow}'
cases:
  - name: Example
    event: push
    expect: triggered
""",
        encoding="utf-8",
    )


def test_absolute_workflow_path(
    tmp_path: Path,
) -> None:
    path = tmp_path / "contract.yml"

    write_path_contract(
        path,
        (tmp_path / "build.yml").as_posix(),
    )

    with pytest.raises(
        ContractParseError,
        match="Absolute workflow paths",
    ):
        load_contract(path)


def test_workflow_path_escape(
    tmp_path: Path,
) -> None:
    root = tmp_path / "repository"
    root.mkdir()

    path = root / "contract.yml"

    write_path_contract(
        path,
        "../outside.yml",
    )

    with pytest.raises(
        ContractParseError,
        match="escapes the repository root",
    ):
        load_contract(path)


def test_workflow_invalid_extension(
    tmp_path: Path,
) -> None:
    path = tmp_path / "contract.yml"

    write_path_contract(path, "secret.txt")

    with pytest.raises(
        ContractParseError,
        match="Workflow must be a YAML file",
    ):
        load_contract(path)


def test_workflow_inside_repository(
    tmp_path: Path,
) -> None:
    (tmp_path / ".git").mkdir()

    contracts = tmp_path / "contracts"
    workflows = tmp_path / "workflows"

    contracts.mkdir()
    workflows.mkdir()

    workflow = workflows / "build.yml"
    workflow.write_text(
        "on: push\n",
        encoding="utf-8",
    )

    path = contracts / "contract.yml"

    write_path_contract(
        path,
        "../workflows/build.yml",
    )

    contract = load_contract(path)

    assert contract.workflow == workflow.resolve()


def test_workflow_symlink_escape(
    tmp_path: Path,
) -> None:
    root = tmp_path / "repository"
    root.mkdir()

    outside = tmp_path / "outside.yml"
    outside.write_text(
        "on: push\n",
        encoding="utf-8",
    )

    link = root / "build.yml"

    try:
        link.symlink_to(outside)

    except (OSError, NotImplementedError):
        pytest.skip("Symbolic links are unavailable.")

    path = root / "contract.yml"
    write_path_contract(path, "build.yml")

    with pytest.raises(
        ContractParseError,
        match="escapes the repository root",
    ):
        load_contract(path)


def test_directory_as_workflow(
    tmp_path: Path,
) -> None:
    path = tmp_path / "directory.yml"
    path.mkdir()

    with pytest.raises(
        WorkflowParseError,
        match="Not a regular file",
    ):
        parse_workflow(path)


def test_directory_as_contract(
    tmp_path: Path,
) -> None:
    path = tmp_path / "directory.yml"
    path.mkdir()

    with pytest.raises(
        ContractParseError,
        match="Not a regular file",
    ):
        load_contract(path)


def test_source_distribution_root(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "example"\n',
        encoding="utf-8",
    )

    contracts = tmp_path / "contracts"
    workflows = tmp_path / "workflows"

    contracts.mkdir()
    workflows.mkdir()

    workflow = workflows / "build.yml"
    workflow.write_text(
        "on: push\n",
        encoding="utf-8",
    )

    path = contracts / "contract.yml"

    write_path_contract(
        path,
        "../workflows/build.yml",
    )

    contract = load_contract(path)

    assert contract.workflow == workflow.resolve()


def test_source_distribution_path_escape(
    tmp_path: Path,
) -> None:
    root = tmp_path / "project"
    root.mkdir()

    (root / "pyproject.toml").write_text(
        '[project]\nname = "example"\n',
        encoding="utf-8",
    )

    path = root / "contract.yml"

    write_path_contract(
        path,
        "../outside.yml",
    )

    with pytest.raises(
        ContractParseError,
        match="escapes the repository root",
    ):
        load_contract(path)


def test_fifo_workflow_rejected(tmp_path: Path) -> None:
    if not hasattr(os, "mkfifo"):
        pytest.skip("FIFO files are unavailable.")

    path = tmp_path / "pipe.yml"
    os.mkfifo(path)

    with pytest.raises(
        WorkflowParseError,
        match="Not a regular file",
    ):
        parse_workflow(path)


def test_fifo_contract_rejected(tmp_path: Path) -> None:
    if not hasattr(os, "mkfifo"):
        pytest.skip("FIFO files are unavailable.")

    path = tmp_path / "pipe.yml"
    os.mkfifo(path)

    with pytest.raises(
        ContractParseError,
        match="Not a regular file",
    ):
        load_contract(path)


def test_broken_workflow_symlink(
    tmp_path: Path,
) -> None:
    path = tmp_path / "broken.yml"

    try:
        path.symlink_to(tmp_path / "missing.yml")

    except (OSError, NotImplementedError):
        pytest.skip("Symbolic links are unavailable.")

    with pytest.raises(
        WorkflowParseError,
        match="Unable to access file",
    ):
        parse_workflow(path)


@pytest.mark.parametrize(
    "loader",
    [parse_workflow, load_contract],
)
def test_yaml_expansion_limit(
    tmp_path: Path,
    loader,
) -> None:
    path = tmp_path / "expansion.yml"

    lines = [
        "on: push",
        "level0: &level0 [value]",
    ]

    for index in range(1, 18):
        previous = f"*level{index - 1}"

        lines.append(f"level{index}: &level{index} [{previous}, {previous}]")

    path.write_text(
        "\n".join(lines),
        encoding="utf-8",
    )

    with pytest.raises(
        (WorkflowParseError, ContractParseError),
        match="Expanded YAML node limit exceeded",
    ):
        loader(path)


def test_yaml_expanded_depth_limit(
    tmp_path: Path,
) -> None:
    path = tmp_path / "expanded-depth.yml"

    lines = [
        "on: push",
        "level0: &level0 [value]",
    ]

    for index in range(1, 70):
        lines.append(f"level{index}: &level{index} [*level{index - 1}]")

    path.write_text(
        "\n".join(lines),
        encoding="utf-8",
    )

    with pytest.raises(
        WorkflowParseError,
        match="Expanded YAML depth limit exceeded",
    ):
        parse_workflow(path)


def test_small_yaml_expansion_allowed(
    tmp_path: Path,
) -> None:
    path = tmp_path / "valid-expansion.yml"

    path.write_text(
        """
on:
  push:
    branches: &branches [main, develop]
  pull_request:
    branches: *branches

jobs:
  build:
    runs-on: ubuntu-latest
  test:
    runs-on: ubuntu-latest
""",
        encoding="utf-8",
    )

    workflow = parse_workflow(path)

    assert workflow.events["push"]["branches"] == [
        "main",
        "develop",
    ]

    assert len(workflow.jobs) == 2


@pytest.mark.parametrize(
    "content",
    [
        "on: push\nname: !!int invalid\n",
        "on: push\nname: !!timestamp 2026-99-99\n",
        "on: push\nname: !!bool invalid\n",
    ],
)
@pytest.mark.parametrize(
    "loader",
    [parse_workflow, load_contract],
)
def test_invalid_yaml_scalar(
    tmp_path: Path,
    content: str,
    loader,
) -> None:
    path = tmp_path / "invalid-scalar.yml"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(
        (WorkflowParseError, ContractParseError),
    ):
        loader(path)


@pytest.mark.parametrize(
    "key",
    ["2026-01-01", "123", "true", "null"],
)
def test_non_string_mapping_key(
    tmp_path: Path,
    key: str,
) -> None:
    path = tmp_path / "invalid-key.yml"

    path.write_text(
        f"on:\n  push:\n    {key}: value\n",
        encoding="utf-8",
    )

    with pytest.raises(
        WorkflowParseError,
        match="Mapping keys must be strings",
    ):
        parse_workflow(path)


@pytest.mark.parametrize(
    "loader",
    [parse_workflow, load_contract],
)
def test_expanded_yaml_byte_limit(
    tmp_path: Path,
    loader,
) -> None:
    path = tmp_path / "large-expansion.yml"

    payload = "x" * (512 * 1024)

    lines = [
        "on: push",
        f"payload: &payload {payload}",
        "references:",
    ]

    lines.extend("  - *payload" for _ in range(20))

    path.write_text(
        "\n".join(lines),
        encoding="utf-8",
    )

    with pytest.raises(
        (WorkflowParseError, ContractParseError),
        match="Expanded YAML byte limit exceeded",
    ):
        loader(path)


def test_small_scalar_alias_expansion(
    tmp_path: Path,
) -> None:
    path = tmp_path / "small-expansion.yml"

    path.write_text(
        """
on: push
jobs:
  build:
    runs-on: &runner ubuntu-latest
  test:
    runs-on: *runner
""",
        encoding="utf-8",
    )

    workflow = parse_workflow(path)

    assert workflow.jobs["build"]["runs-on"] == "ubuntu-latest"
    assert workflow.jobs["test"]["runs-on"] == "ubuntu-latest"


def test_file_descriptor_validation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "workflow.yml"
    path.write_text("on: push\n", encoding="utf-8")

    directory = tmp_path / "directory"
    directory.mkdir()

    monkeypatch.setattr(
        parser,
        "validate_regular_file",
        lambda _: directory,
    )

    with pytest.raises(WorkflowParseError):
        parse_workflow(path)


def test_fifo_after_path_validation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if not hasattr(os, "mkfifo"):
        pytest.skip("FIFO files are unavailable.")

    path = tmp_path / "workflow.yml"
    path.write_text("on: push\n", encoding="utf-8")

    fifo = tmp_path / "replacement.yml"
    os.mkfifo(fifo)

    monkeypatch.setattr(
        parser,
        "validate_regular_file",
        lambda _: fifo,
    )

    with pytest.raises(
        WorkflowParseError,
        match="Not a regular file",
    ):
        parse_workflow(path)


def test_symlink_after_path_validation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if not getattr(os, "O_NOFOLLOW", 0):
        pytest.skip("O_NOFOLLOW is unavailable.")

    path = tmp_path / "workflow.yml"
    path.write_text("on: push\n", encoding="utf-8")

    link = tmp_path / "replacement.yml"

    try:
        link.symlink_to(path)

    except (OSError, NotImplementedError):
        pytest.skip("Symbolic links are unavailable.")

    monkeypatch.setattr(
        parser,
        "validate_regular_file",
        lambda _: link,
    )

    with pytest.raises(WorkflowParseError):
        parse_workflow(path)


def test_evaluation_budget_consumption() -> None:
    budget = EvaluationBudget(limit=100)

    budget.consume(30)
    budget.consume(20)

    assert budget.used == 50
    assert budget.remaining == 50


def test_evaluation_budget_exact_limit() -> None:
    budget = EvaluationBudget(limit=100)

    budget.consume(100)

    assert budget.used == 100
    assert budget.remaining == 0


def test_evaluation_budget_exceeded() -> None:
    budget = EvaluationBudget(limit=100)

    budget.consume(80)

    with pytest.raises(
        EvaluationBudgetError,
        match="Contract evaluation complexity limit exceeded",
    ):
        budget.consume(21)

    assert budget.used == 80


def test_evaluation_budget_negative_operations() -> None:
    budget = EvaluationBudget(limit=100)

    with pytest.raises(
        ValueError,
        match="Operation count cannot be negative",
    ):
        budget.consume(-1)


def test_evaluation_budget_independent_instances() -> None:
    first = EvaluationBudget(limit=100)
    second = EvaluationBudget(limit=100)

    first.consume(75)

    assert first.remaining == 25
    assert second.remaining == 100


def test_evaluation_budget_zero_operations() -> None:
    budget = EvaluationBudget(limit=100)

    budget.consume(0)

    assert budget.used == 0
    assert budget.remaining == 100


def test_ref_filter_consumes_budget() -> None:
    budget = EvaluationBudget(limit=100)

    assert matches_ref(
        "main",
        ["main"],
        budget=budget,
    )

    assert budget.used > 0


def test_path_filter_consumes_budget() -> None:
    budget = EvaluationBudget(limit=1000)

    assert matches_paths(
        ("src/app.py",),
        ["src/**"],
        budget=budget,
    )

    assert budget.used > 0


def test_filter_shared_budget_exceeded() -> None:
    budget = EvaluationBudget(limit=30)

    assert matches_ref(
        "main",
        ["main"],
        budget=budget,
    )

    with pytest.raises(EvaluationBudgetError):
        matches_ref(
            "main",
            ["main"],
            budget=budget,
        )


def test_engine_budget_returns_unknown(
    tmp_path: Path,
) -> None:
    path = tmp_path / "workflow.yml"

    path.write_text(
        "on:\n  push:\n    branches: [main]\n",
        encoding="utf-8",
    )

    workflow = parse_workflow(path)

    result = evaluate_workflow(
        workflow,
        EventContext(
            event="push",
            branch="main",
        ),
        budget=EvaluationBudget(limit=1),
    )

    assert result.status == TriggerStatus.UNKNOWN

    assert "Contract evaluation complexity limit exceeded" in result.reason


def test_contract_uses_shared_budget(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    workflow = tmp_path / "build.yml"

    workflow.write_text(
        "on:\n  push:\n    branches: [main]\n",
        encoding="utf-8",
    )

    path = tmp_path / "contract.yml"

    path.write_text(
        """
version: 1
workflow: build.yml
cases:
  - name: First
    event: push
    branch: main
    expect: triggered
  - name: Second
    event: push
    branch: main
    expect: triggered
""",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        contracts,
        "EvaluationBudget",
        lambda: EvaluationBudget(limit=30),
    )

    report = run_contract(load_contract(path))

    assert report.results[0].actual == TriggerStatus.TRIGGERED
    assert report.results[1].actual == TriggerStatus.UNKNOWN

    assert report.passed == 1
    assert report.failed == 1


def test_tag_filter_consumes_shared_budget(
    tmp_path: Path,
) -> None:
    path = tmp_path / "workflow.yml"

    path.write_text(
        "on:\n  push:\n    tags: ['v*']\n",
        encoding="utf-8",
    )

    workflow = parse_workflow(path)
    budget = EvaluationBudget(limit=100)

    result = evaluate_workflow(
        workflow,
        EventContext(event="push", tag="v1"),
        budget=budget,
    )

    assert result.status == TriggerStatus.TRIGGERED
    assert budget.used > 0


def test_tag_filter_respects_budget_limit(
    tmp_path: Path,
) -> None:
    path = tmp_path / "workflow.yml"

    path.write_text(
        "on:\n  push:\n    tags: ['v*']\n",
        encoding="utf-8",
    )

    result = evaluate_workflow(
        parse_workflow(path),
        EventContext(event="push", tag="v1"),
        budget=EvaluationBudget(limit=1),
    )

    assert result.status == TriggerStatus.UNKNOWN
    assert "Contract evaluation complexity limit exceeded" in result.reason
