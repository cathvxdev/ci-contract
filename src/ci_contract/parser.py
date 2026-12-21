"""Parse GitHub Actions workflow files."""

import os
import re
import stat
from pathlib import Path
from typing import Any

import yaml

from ci_contract.filesystem import (
    FileAccessError,
    validate_regular_file,
)
from ci_contract.models import Workflow

MAX_YAML_BYTES = 2 * 1024 * 1024
MAX_YAML_DEPTH = 64
MAX_YAML_NODES = 50_000
MAX_YAML_ALIASES = 100
MAX_EXPANDED_YAML_NODES = 50_000
MAX_EXPANDED_YAML_BYTES = 8 * 1024 * 1024


class WorkflowParseError(ValueError):
    """Raised when a workflow cannot be parsed."""


class WorkflowLoader(yaml.SafeLoader):
    """Safe YAML loader with strict mapping validation."""

    def __init__(self, stream):
        super().__init__(stream)

        self._depth = 0
        self._node_count = 0
        self._alias_count = 0
        self._active_anchors = set()

    def compose_node(self, parent, index):
        """Limit YAML complexity and reject recursive aliases."""
        self._depth += 1
        self._node_count += 1

        active_anchor = None

        try:
            if self._depth > MAX_YAML_DEPTH:
                raise yaml.YAMLError("YAML nesting depth limit exceeded.")

            if self._node_count > MAX_YAML_NODES:
                raise yaml.YAMLError("YAML node limit exceeded.")

            event = self.peek_event()

            if isinstance(event, yaml.AliasEvent):
                self._alias_count += 1

                if self._alias_count > MAX_YAML_ALIASES:
                    raise yaml.YAMLError("YAML alias limit exceeded.")

                if event.anchor in self._active_anchors:
                    raise yaml.YAMLError("Recursive YAML alias is not supported.")

            else:
                anchor = getattr(event, "anchor", None)

                if anchor is not None:
                    if anchor in self._active_anchors:
                        raise yaml.YAMLError("Duplicate active YAML anchor.")

                    self._active_anchors.add(anchor)
                    active_anchor = anchor

            return super().compose_node(parent, index)

        finally:
            if active_anchor is not None:
                self._active_anchors.discard(active_anchor)

            self._depth -= 1

    def get_single_node(self):
        """Validate expanded YAML complexity before construction."""
        root = super().get_single_node()

        if root is None:
            return None

        expanded_nodes = 0
        expanded_bytes = 0
        scalar_sizes = {}

        def visit(node, depth):
            nonlocal expanded_nodes, expanded_bytes

            expanded_nodes += 1

            if expanded_nodes > MAX_EXPANDED_YAML_NODES:
                raise yaml.YAMLError("Expanded YAML node limit exceeded.")

            if depth > MAX_YAML_DEPTH:
                raise yaml.YAMLError("Expanded YAML depth limit exceeded.")

            if isinstance(node, yaml.ScalarNode):
                node_id = id(node)

                if node_id not in scalar_sizes:
                    scalar_sizes[node_id] = len(node.value.encode("utf-8"))

                expanded_bytes += scalar_sizes[node_id]

                if expanded_bytes > MAX_EXPANDED_YAML_BYTES:
                    raise yaml.YAMLError("Expanded YAML byte limit exceeded.")

            elif isinstance(node, yaml.SequenceNode):
                for child in node.value:
                    visit(child, depth + 1)

            elif isinstance(node, yaml.MappingNode):
                for key, value in node.value:
                    visit(key, depth + 1)
                    visit(value, depth + 1)

        visit(root, 1)

        return root

    def construct_mapping(
        self,
        node: yaml.MappingNode,
        deep: bool = False,
    ) -> dict:
        """Reject duplicate, merge and non-string mapping keys."""
        for key_node, _ in node.value:
            if key_node.tag == "tag:yaml.org,2002:merge":
                raise yaml.constructor.ConstructorError(
                    "While constructing a mapping",
                    node.start_mark,
                    "YAML merge keys are not supported.",
                    key_node.start_mark,
                )

        mapping = {}

        for key_node, value_node in node.value:
            key = self.construct_object(
                key_node,
                deep=deep,
            )

            try:
                duplicate = key in mapping

            except TypeError as exc:
                raise yaml.constructor.ConstructorError(
                    "While constructing a mapping",
                    node.start_mark,
                    "Unhashable mapping key",
                    key_node.start_mark,
                ) from exc

            if not isinstance(key, str):
                raise yaml.constructor.ConstructorError(
                    "While constructing a mapping",
                    node.start_mark,
                    "Mapping keys must be strings.",
                    key_node.start_mark,
                )

            if duplicate:
                raise yaml.constructor.ConstructorError(
                    "While constructing a mapping",
                    node.start_mark,
                    f"Duplicate key: {key!r}",
                    key_node.start_mark,
                )

            mapping[key] = self.construct_object(
                value_node,
                deep=deep,
            )

        return mapping


WorkflowLoader.yaml_implicit_resolvers = {
    key: [(tag, pattern) for tag, pattern in resolvers if tag != "tag:yaml.org,2002:bool"]
    for key, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}

WorkflowLoader.add_implicit_resolver(
    "tag:yaml.org,2002:bool",
    re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"),
    list("tTfF"),
)


def normalize_events(value: Any) -> dict[str, Any]:
    """Normalize supported workflow event declarations."""
    if isinstance(value, str) and value:
        return {value: {}}

    if isinstance(value, list):
        if not value or not all(isinstance(event, str) and event for event in value):
            raise WorkflowParseError("Invalid workflow event list.")

        return {event: {} for event in value}

    if isinstance(value, dict):
        events = {}

        for event, config in value.items():
            if not isinstance(event, str) or not event:
                raise WorkflowParseError("Invalid workflow event name.")

            if config is not None and not isinstance(config, dict):
                raise WorkflowParseError(f"Invalid configuration for event: {event}")

            events[event] = config if config is not None else {}

        if events:
            return events

    raise WorkflowParseError("Invalid or missing workflow event declaration.")


def read_yaml_file(path: Path) -> str:
    """Read a regular YAML file with bounded input size."""
    try:
        resolved = validate_regular_file(path)

    except FileAccessError as exc:
        raise yaml.YAMLError(str(exc)) from exc

    flags = os.O_RDONLY
    flags |= getattr(os, "O_NONBLOCK", 0)
    flags |= getattr(os, "O_BINARY", 0)
    flags |= getattr(os, "O_NOFOLLOW", 0)

    descriptor = os.open(resolved, flags)

    try:
        metadata = os.fstat(descriptor)

        if not stat.S_ISREG(metadata.st_mode):
            raise yaml.YAMLError(f"Not a regular file: {path}")

        if metadata.st_size > MAX_YAML_BYTES:
            raise yaml.YAMLError("YAML file size limit exceeded.")

        with os.fdopen(
            descriptor,
            "rb",
            closefd=False,
        ) as stream:
            content = stream.read(MAX_YAML_BYTES + 1)

    finally:
        os.close(descriptor)

    if len(content) > MAX_YAML_BYTES:
        raise yaml.YAMLError("YAML file size limit exceeded.")

    return content.decode("utf-8")


def parse_workflow(path: Path) -> Workflow:
    """Read and parse a GitHub Actions workflow file."""
    path = Path(path)

    try:
        content = read_yaml_file(path)

        data = yaml.load(
            content,
            Loader=WorkflowLoader,
        )

    except (
        OSError,
        ValueError,
        OverflowError,
        KeyError,
        yaml.YAMLError,
    ) as exc:
        raise WorkflowParseError(f"Unable to parse workflow {path}: {exc}") from exc

    if not isinstance(data, dict):
        raise WorkflowParseError(f"Workflow must contain a YAML mapping: {path}")

    if "on" not in data:
        raise WorkflowParseError(f"Missing 'on' declaration: {path}")

    name = data.get("name", path.stem)

    if not isinstance(name, str) or not name:
        raise WorkflowParseError(f"Invalid workflow name: {path}")

    jobs = data.get("jobs", {})

    if not isinstance(jobs, dict):
        raise WorkflowParseError(f"Invalid jobs declaration: {path}")

    return Workflow(
        name=name,
        path=path,
        events=normalize_events(data["on"]),
        jobs=jobs,
    )


def discover_workflows(root: Path) -> list[Path]:
    """Discover workflow files in a repository."""
    directory = Path(root) / ".github" / "workflows"

    if not directory.is_dir():
        return []

    return sorted(
        path for path in directory.iterdir() if path.is_file() and path.suffix in {".yml", ".yaml"}
    )
