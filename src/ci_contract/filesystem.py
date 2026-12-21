"""Filesystem validation for CI Contract."""

import stat
from pathlib import Path


class FileAccessError(ValueError):
    """Raised when a file cannot be accessed safely."""


def find_repository_root(path: Path) -> Path:
    """Find the nearest repository or Python project root."""
    directory = path.resolve().parent
    candidates = (directory, *directory.parents)

    for candidate in candidates:
        if (candidate / ".git").exists():
            return candidate

    for candidate in candidates:
        if (candidate / "pyproject.toml").is_file():
            return candidate

    return directory


def validate_regular_file(path: Path) -> Path:
    """Require an existing regular file."""
    try:
        resolved = path.resolve(strict=True)
        mode = resolved.stat().st_mode

    except (OSError, RuntimeError, ValueError) as exc:
        raise FileAccessError(f"Unable to access file: {path}") from exc

    if not stat.S_ISREG(mode):
        raise FileAccessError(f"Not a regular file: {path}")

    return resolved


def resolve_workflow_path(
    contract_path: Path,
    workflow: str,
) -> Path:
    """Resolve a workflow reference within its repository."""
    reference = Path(workflow)

    if reference.is_absolute() or reference.drive or reference.root:
        raise FileAccessError("Absolute workflow paths are not allowed.")

    if reference.suffix not in {".yml", ".yaml"}:
        raise FileAccessError("Workflow must be a YAML file.")

    try:
        contract_path = contract_path.resolve()
        root = find_repository_root(contract_path)
        target = (contract_path.parent / reference).resolve()

    except (OSError, RuntimeError, ValueError) as exc:
        raise FileAccessError("Unable to resolve workflow path.") from exc

    if not target.is_relative_to(root):
        raise FileAccessError("Workflow path escapes the repository root.")

    return target
