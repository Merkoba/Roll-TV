"""Apply the AGENTS.md blank-line rules to statement bodies inside defs and classes.

Usage: blanks.py [--check] files...

- Consecutive single-line statements stay together with no blank lines.
- Multi-line statements, and statements with a leading comment, get a blank line around them.
- Single lines directly under a comment stay grouped with it until an existing blank line.
- No blank line directly after a block header.

Module-level code is left alone (import groups and top-level def spacing belong to ruff).
Where ruff format insists on a blank line (after a local import block, before a def that
opens a block) this defers to ruff, so the two tools agree.
Gaps holding a comment that isn't attached to a statement are left as written.
"""

import ast
import sys
from collections.abc import Iterator

DEFS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
IMPORTS = (ast.Import, ast.ImportFrom)


def stmt_start(node: ast.stmt) -> int:
    """First line of a statement, counting its decorators."""
    decorators: list[ast.expr] = getattr(node, "decorator_list", None) or []
    return min([node.lineno] + [d.lineno for d in decorators])


def walk_bodies(node: ast.AST, inside: bool) -> Iterator[list[ast.stmt]]:
    """Yield every statement list nested inside a def or class."""
    for field in ("body", "orelse", "finalbody", "handlers"):
        seq = getattr(node, field, None)

        if not isinstance(seq, list) or not seq:
            continue

        if field == "handlers":
            for handler in seq:
                yield from walk_bodies(handler, inside)

            continue

        nested = inside or isinstance(node, DEFS)

        if nested:
            yield seq

        for child in seq:
            yield from walk_bodies(child, nested)

    for case in getattr(node, "cases", None) or []:
        yield case.body

        for child in case.body:
            yield from walk_bodies(child, True)


def plan(src: str) -> dict[int, tuple[int, int]]:
    """Map each statement's first line to (last line before its gap, wanted blank lines)."""
    lines = src.split("\n")
    wanted: dict[int, tuple[int, int]] = {}

    def is_blank(n: int) -> bool:
        return lines[n - 1].strip() == ""

    def is_comment(n: int) -> bool:
        return lines[n - 1].lstrip().startswith("#")

    for seq in walk_bodies(ast.parse(src), False):
        units = []

        for node in seq:
            start = stmt_start(node)
            first = start

            # Comment lines directly above a statement belong to it.
            while first > 1 and is_comment(first - 1):
                first -= 1

            end = node.end_lineno or start
            units.append((node, first, first < start, end > start))

        prev_end = 0
        group_open = False

        for i, (node, first, has_comment, multi) in enumerate(units):
            if i == 0:
                # ruff format owns the blank line before a def that opens a block.
                if not isinstance(node, DEFS):
                    gap_top = first - 1

                    while gap_top >= 1 and is_blank(gap_top):
                        gap_top -= 1

                    wanted[first] = (gap_top, 0)

                group_open = has_comment and not multi
                prev_end = node.end_lineno or first
                continue

            gap = range(prev_end + 1, first)

            if any(not is_blank(n) for n in gap):
                group_open = False
                prev_end = node.end_lineno or first
                continue

            prev_node, _, _, prev_multi = units[i - 1]
            had_blank = len(gap) > 0

            if isinstance(prev_node, IMPORTS) and not isinstance(node, IMPORTS):
                # ruff format always separates an import block from following code.
                want = 1
                group_open = has_comment and not multi
            elif has_comment or multi:
                want = 1
                group_open = has_comment and not multi
            elif prev_multi:
                want = 1
                group_open = False
            elif group_open:
                # An existing blank line is the only sign that a comment's group has ended.
                want = 1 if had_blank else 0
                group_open = not had_blank
            else:
                want = 0

            wanted[first] = (prev_end, want)
            prev_end = node.end_lineno or first

    return wanted


def apply(src: str) -> str:
    """Return the source with blank lines rewritten to match the rules."""
    lines = src.split("\n")
    wanted = plan(src)

    # Rewrite bottom-up so earlier line numbers stay valid.
    for first in sorted(wanted, reverse=True):
        top, want = wanted[first]
        lines[top : first - 1] = [""] * want

    return "\n".join(lines)


def main() -> None:
    check = "--check" in sys.argv
    paths = [a for a in sys.argv[1:] if a != "--check"]
    changed = []

    for path in paths:
        with open(path, encoding="utf-8") as f:
            src = f.read()

        out = apply(src)

        if out == src:
            continue

        changed.append(path)

        if not check:
            with open(path, "w", encoding="utf-8") as f:
                f.write(out)

    for path in changed:
        print(("would fix " if check else "fixed ") + path)

    sys.exit(1 if check and changed else 0)


if __name__ == "__main__":
    main()
