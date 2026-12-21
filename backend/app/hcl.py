"""Minimal, deterministic HCL rendering helpers.

Only what the generator needs: scalar/collection value formatting, a ``Raw``
wrapper for pre-resolved expressions (references), and block-body assembly.
No arbitrary HCL is ever parsed or accepted from users.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

INDENT = "  "


@dataclass(frozen=True)
class Raw:
    """A pre-rendered HCL expression (e.g. ``aws_vpc.main.id``)."""

    text: str


def indent(text: str, level: int = 1) -> str:
    prefix = INDENT * level
    return "\n".join(prefix + line if line else line for line in text.splitlines())


def render_value(value: Any) -> str:
    """Render a Python value as an HCL expression."""
    if isinstance(value, Raw):
        return value.text
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, str):
        return json.dumps(value)
    if isinstance(value, (list, tuple)):
        inner = ", ".join(render_value(item) for item in value)
        return f"[{inner}]" if inner else "[]"
    if isinstance(value, dict):
        if not value:
            return "{}"
        inner = ", ".join(f"{key} = {render_value(val)}" for key, val in value.items())
        return "{ " + inner + " }"
    if value is None:
        return "null"
    raise TypeError(f"cannot render value of type {type(value).__name__} as HCL")


def _align_equals(lines: list[str]) -> list[str]:
    """Align consecutive ``key = value`` lines the way ``terraform fmt`` does."""

    aligned: list[str] = []
    run: list[tuple[str, str, str]] = []

    def flush() -> None:
        if not run:
            return
        width = max(len(key) for _, key, _ in run)
        for indent_str, key, value in run:
            aligned.append(f"{indent_str}{key}{' ' * (width - len(key) + 1)}= {value}")
        run.clear()

    for line in lines:
        stripped = line.lstrip()
        indent_str = line[: len(line) - len(stripped)]
        if " = " in stripped and not stripped.startswith("}") and not stripped.endswith("{"):
            key, _, value = stripped.partition(" = ")
            if " " not in key:
                run.append((indent_str, key, value))
                continue
        flush()
        aligned.append(line)
    flush()
    return aligned


def render_attributes(
    attributes: dict[str, Any],
    block_names: frozenset[str] = frozenset(),
    level: int = 1,
) -> list[str]:
    """Render attributes as HCL body lines.

    Keys listed in ``block_names`` whose values are lists of objects are
    emitted as repeated nested blocks; everything else is emitted as
    ``name = value``.
    """
    lines: list[str] = []
    for key, value in attributes.items():
        if key in block_names and isinstance(value, (list, tuple)):
            for block in value:
                nested = render_attributes(block, block_names, level + 1)
                if nested:
                    body = "\n".join(nested)
                    lines.append(f"{INDENT * level}{key} {{")
                    lines.append(body)
                    lines.append(f"{INDENT * level}}}")
                else:
                    lines.append(f"{INDENT * level}{key} {{}}")
        else:
            lines.append(f"{INDENT * level}{key} = {render_value(value)}")
    return _align_equals(lines)


def render_block(
    block_type: str,
    body_lines: list[str],
    labels: list[str] | None = None,
    level: int = 0,
) -> str:
    """Render a top-level ``block_type "label" { ... }`` block."""
    header = block_type
    if labels:
        header += " " + " ".join(json.dumps(label) for label in labels)
    pad = INDENT * level
    if not body_lines:
        return f"{pad}{header} {{}}"
    inner = "\n".join(body_lines)
    return f"{pad}{header} {{\n{inner}\n{pad}}}"