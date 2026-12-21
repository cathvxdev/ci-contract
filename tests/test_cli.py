"""Tests for the CI Contract command-line interface."""

import json
from pathlib import Path

import pytest

from ci_contract.cli import main


@pytest.fixture
def workflow_file(tmp_path: Path) -> Path:
    """Create a sample workflow."""
    path = tmp_path / "build.yml"

    path.write_text(
        """
name: Build
on:
  push:
    branches: [main]
    paths: ['src/**']
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: echo test
""",
        encoding="utf-8",
    )

    return path


def test_version(capsys: pytest.CaptureFixture) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])

    assert exc.value.code == 0
    assert "ci-contract 0.1.0" in capsys.readouterr().out


def test_help(capsys: pytest.CaptureFixture) -> None:
    assert main([]) == 0
    assert "evaluate" in capsys.readouterr().out


def test_inspect(
    workflow_file: Path,
    capsys: pytest.CaptureFixture,
) -> None:
    assert main(["inspect", str(workflow_file)]) == 0

    output = capsys.readouterr().out

    assert "Workflow: Build" in output
    assert "push" in output
    assert "test" in output


def test_inspect_json(
    workflow_file: Path,
    capsys: pytest.CaptureFixture,
) -> None:
    assert main(["inspect", str(workflow_file), "--json"]) == 0

    data = json.loads(capsys.readouterr().out)

    assert data["name"] == "Build"
    assert data["jobs"] == ["test"]


@pytest.mark.parametrize(
    ("changed_file", "expected"),
    [
        ("src/app.py", "TRIGGERED"),
        ("README.md", "SKIPPED"),
    ],
)
def test_evaluate(
    workflow_file: Path,
    capsys: pytest.CaptureFixture,
    changed_file: str,
    expected: str,
) -> None:
    code = main(
        [
            "evaluate",
            str(workflow_file),
            "--event",
            "push",
            "--branch",
            "main",
            "--changed-files",
            changed_file,
        ]
    )

    assert code == 0
    assert expected in capsys.readouterr().out


def test_evaluate_unknown(
    workflow_file: Path,
    capsys: pytest.CaptureFixture,
) -> None:
    code = main(
        [
            "evaluate",
            str(workflow_file),
            "--event",
            "push",
            "--branch",
            "main",
        ]
    )

    assert code == 2
    assert "UNKNOWN" in capsys.readouterr().out


def test_evaluate_json(
    workflow_file: Path,
    capsys: pytest.CaptureFixture,
) -> None:
    code = main(
        [
            "evaluate",
            str(workflow_file),
            "--event",
            "push",
            "--branch",
            "main",
            "--changed-files",
            "src/app.py",
            "--json",
        ]
    )

    data = json.loads(capsys.readouterr().out)

    assert code == 0
    assert data["status"] == "triggered"


def test_missing_workflow(
    tmp_path: Path,
    capsys: pytest.CaptureFixture,
) -> None:
    code = main(["inspect", str(tmp_path / "missing.yml")])

    assert code == 1
    assert "Error:" in capsys.readouterr().err


def test_list_workflows(
    tmp_path: Path,
    capsys: pytest.CaptureFixture,
) -> None:
    directory = tmp_path / ".github" / "workflows"
    directory.mkdir(parents=True)

    (directory / "build.yml").touch()

    assert main(["list", "--root", str(tmp_path), "--json"]) == 0

    data = json.loads(capsys.readouterr().out)

    assert len(data) == 1
    assert data[0].endswith("build.yml")


@pytest.fixture
def cli_contract_file(workflow_file: Path) -> Path:
    """Create a contract for CLI testing."""
    path = workflow_file.parent / "build.contract.yml"

    path.write_text(
        """
version: 1
workflow: build.yml
cases:
  - name: Source changes trigger build
    event: push
    branch: main
    changed_files: [src/app.py]
    expect: triggered

  - name: Documentation changes skip build
    event: push
    branch: main
    changed_files: [README.md]
    expect: skipped
""",
        encoding="utf-8",
    )

    return path


def test_contract_cli_pass(
    cli_contract_file: Path,
    capsys: pytest.CaptureFixture,
) -> None:
    code = main(["test", str(cli_contract_file)])
    output = capsys.readouterr().out

    assert code == 0
    assert "[PASS]" in output
    assert "2 cases: 2 passed, 0 failed" in output


def test_contract_cli_json(
    cli_contract_file: Path,
    capsys: pytest.CaptureFixture,
) -> None:
    code = main(["test", str(cli_contract_file), "--json"])

    data = json.loads(capsys.readouterr().out)

    assert code == 0
    assert data["total"] == 2
    assert data["passed"] == 2
    assert data["failed"] == 0
    assert data["results"][0]["passed"] is True


def test_contract_cli_failure(
    cli_contract_file: Path,
    capsys: pytest.CaptureFixture,
) -> None:
    content = cli_contract_file.read_text(encoding="utf-8")

    cli_contract_file.write_text(
        content.replace(
            "expect: triggered",
            "expect: skipped",
        ),
        encoding="utf-8",
    )

    code = main(["test", str(cli_contract_file)])
    output = capsys.readouterr().out

    assert code == 3
    assert "[FAIL]" in output
    assert "Expected: skipped" in output
    assert "Actual:   triggered" in output
    assert "2 cases: 1 passed, 1 failed" in output


def test_contract_cli_failure_json(
    cli_contract_file: Path,
    capsys: pytest.CaptureFixture,
) -> None:
    content = cli_contract_file.read_text(encoding="utf-8")

    cli_contract_file.write_text(
        content.replace(
            "expect: triggered",
            "expect: skipped",
        ),
        encoding="utf-8",
    )

    code = main(["test", str(cli_contract_file), "--json"])

    data = json.loads(capsys.readouterr().out)

    assert code == 3
    assert data["failed"] == 1
    assert data["results"][0]["passed"] is False


def test_contract_cli_missing_file(
    tmp_path: Path,
    capsys: pytest.CaptureFixture,
) -> None:
    code = main(["test", str(tmp_path / "missing.yml")])

    assert code == 1
    assert "Error:" in capsys.readouterr().err


def test_contract_cli_invalid_file(
    tmp_path: Path,
    capsys: pytest.CaptureFixture,
) -> None:
    path = tmp_path / "invalid.yml"
    path.write_text("version: 99", encoding="utf-8")

    assert main(["test", str(path)]) == 1
    assert "Error:" in capsys.readouterr().err


def test_contract_cli_missing_workflow(
    cli_contract_file: Path,
    capsys: pytest.CaptureFixture,
) -> None:
    workflow = cli_contract_file.parent / "build.yml"
    workflow.unlink()

    assert main(["test", str(cli_contract_file)]) == 1
    assert "Error:" in capsys.readouterr().err


def test_contract_cli_example(
    capsys: pytest.CaptureFixture,
) -> None:
    root = Path(__file__).resolve().parents[1]
    contract = root / "examples" / "backend.contract.yml"

    assert main(["test", str(contract)]) == 0

    assert "9 cases: 9 passed, 0 failed" in capsys.readouterr().out


@pytest.mark.parametrize(
    "value",
    [".nan", ".inf", "-.inf"],
)
def test_inspect_rejects_nonfinite_json(
    tmp_path: Path,
    capsys: pytest.CaptureFixture,
    value: str,
) -> None:
    from ci_contract.cli import main

    path = tmp_path / "workflow.yml"

    path.write_text(
        f"on:\n  push:\n    branches: [{value}]\n",
        encoding="utf-8",
    )

    exit_code = main(["inspect", str(path), "--json"])

    captured = capsys.readouterr()

    assert exit_code == 1
    assert captured.out == ""
    assert "cannot be represented in JSON" in captured.err
