#!/usr/bin/env python3
"""
Minimal Modelica formatter scaffold for MyModels.

This v0.1 scaffold intentionally applies safe, mostly-local transforms:
1) Trim trailing whitespace.
2) Align '=' in named argument lists to configured column.
3) Align ',' in one-line connect(...) calls to configured column.
4) Normalize lines like ') annotation(' to configured columns.
5) Ensure a trailing newline at file end.

It reads formatting preferences from modelica-formatter-style.json.
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path
from typing import Iterable, Any

NAMED_ARG_RE = re.compile(
    r"^\s*(?:(?:final|each)\s+)*(?:redeclare\s+package\s+\w+|[A-Za-z_]\w*)\s*="
)
DECL_CALL_START_RE = re.compile(r"^\s*[A-Za-z_][\w\.]*\s+[A-Za-z_]\w*\s*\(\s*$")
EXTENDS_CALL_START_RE = re.compile(r"^\s*extends\s+[A-Za-z_][\w\.]*\s*\(\s*$")


def load_style(style_path: Path) -> dict:
    with style_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def get_style(style: dict, path: str, default: Any) -> Any:
    cur: Any = style
    for key in path.split("."):
        if not isinstance(cur, dict) or key not in cur:
            return default
        cur = cur[key]
    return cur


def iter_modelica_files(paths: list[str], repo_root: Path) -> Iterable[Path]:
    if not paths:
        yield from repo_root.glob("modelica/**/*.mo")
        return

    for raw in paths:
        p = Path(raw)
        if not p.is_absolute():
            p = (Path.cwd() / p).resolve()
        if p.is_file() and p.suffix == ".mo":
            yield p
        elif p.is_dir():
            yield from p.glob("**/*.mo")


def format_line_annotation_close(line: str, closing_col: int, annotation_col: int) -> str:
    stripped = line.strip()
    if not stripped.startswith(")"):
        return line

    marker = "annotation("
    idx = stripped.find(marker)
    if idx == -1:
        return line

    suffix = stripped[idx + len(marker) :]
    left = " " * max(closing_col - 1, 0) + ")"
    gap = " " * max(annotation_col - closing_col - 1, 1)
    return f"{left}{gap}{marker}{suffix}"


def format_connect_line(
    line: str,
    comma_col: int,
    enabled: bool,
    comma_spaces_before: int,
    comma_spaces_after: int,
) -> str:
    if not enabled:
        return line
    stripped = line.lstrip()
    if not stripped.startswith("connect("):
        return line

    start = line.find("connect(") + len("connect(")
    end = line.find(")", start)
    if end == -1:
        return line

    inner = line[start:end]
    if inner.count(",") != 1:
        return line

    lhs_raw, rhs_raw = inner.split(",", 1)
    lhs = lhs_raw.strip()
    rhs = rhs_raw.strip()
    if not lhs or not rhs:
        return line

    # 1-indexed target comma column from style.
    target_comma_idx = max(comma_col - 1, 0)
    # Keep configured spaces before comma, align LHS right against that boundary.
    lhs_end_idx = target_comma_idx - comma_spaces_before
    lhs_start_idx = lhs_end_idx - len(lhs)
    spaces_before_lhs = max(lhs_start_idx - start, 0)

    inner_fmt = (
        f"{' ' * spaces_before_lhs}{lhs}"
        f"{' ' * comma_spaces_before},"
        f"{' ' * comma_spaces_after}{rhs}"
    )
    return f"{line[:start]}{inner_fmt}{line[end:]}"


def _split_rhs_and_comment(rhs_raw: str) -> tuple[str, str]:
    # Keep a simple, conservative comment split.
    if "//" not in rhs_raw:
        return rhs_raw.strip(), ""
    lhs, comment = rhs_raw.split("//", 1)
    return lhs.strip(), "//" + comment.rstrip()


def split_top_level_commas(block_lines: list[str]) -> list[str]:
    """
    Split a declaration call block into comma-separated top-level entries.
    Commas inside (), {}, [], and quoted strings are ignored.
    """
    text = "\n".join(block_lines)
    entries: list[str] = []
    buf: list[str] = []
    paren = 0
    bracket = 0
    brace = 0
    in_string = False
    escaped = False
    in_line_comment = False

    i = 0
    n = len(text)
    while i < n:
        ch = text[i]

        if in_line_comment:
            buf.append(ch)
            if ch == "\n":
                in_line_comment = False
            i += 1
            continue

        if in_string:
            buf.append(ch)
            if escaped:
                escaped = False
                i += 1
                continue
            if ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            i += 1
            continue

        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            in_line_comment = True
            buf.append(ch)
            i += 1
            continue

        if ch == '"':
            in_string = True
            buf.append(ch)
            i += 1
            continue

        if ch == "(":
            paren += 1
        elif ch == ")":
            paren = max(paren - 1, 0)
        elif ch == "[":
            bracket += 1
        elif ch == "]":
            bracket = max(bracket - 1, 0)
        elif ch == "{":
            brace += 1
        elif ch == "}":
            brace = max(brace - 1, 0)

        if ch == "," and paren == 0 and bracket == 0 and brace == 0:
            # If a line-comment follows this comma, keep ", //..." with current entry.
            j = i + 1
            while j < n and text[j] in (" ", "\t"):
                j += 1
            if j + 1 < n and text[j] == "/" and text[j + 1] == "/":
                buf.append(",")
                while i + 1 < n:
                    i += 1
                    buf.append(text[i])
                    if text[i] == "\n":
                        break
                entry = "".join(buf).strip()
                if entry:
                    entries.append(entry)
                buf = []
                i += 1
                continue

            entry = "".join(buf).strip()
            if entry:
                entries.append(entry)
            buf = []
            i += 1
            continue

        buf.append(ch)
        i += 1

    tail = "".join(buf).strip()
    if tail:
        entries.append(tail)
    return entries


def split_line_top_level_semicolons(line: str, enabled: bool) -> list[str]:
    """
    Split a single line by top-level semicolons.
    Semicolons inside (), {}, [], quoted strings, or after // comments are ignored.
    """
    if not enabled or ";" not in line:
        return [line]

    base_indent = len(line) - len(line.lstrip(" "))
    text = line.lstrip(" ")

    paren = 0
    bracket = 0
    brace = 0
    in_string = False
    escaped = False
    comment_pos = -1
    split_positions: list[int] = []

    i = 0
    while i < len(text):
        ch = text[i]

        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            i += 1
            continue

        # Line comments: keep rest unchanged as tail comment.
        if ch == "/" and i + 1 < len(text) and text[i + 1] == "/":
            comment_pos = i
            break

        if ch == '"':
            in_string = True
            i += 1
            continue

        if ch == "(":
            paren += 1
        elif ch == ")":
            paren = max(paren - 1, 0)
        elif ch == "[":
            bracket += 1
        elif ch == "]":
            bracket = max(bracket - 1, 0)
        elif ch == "{":
            brace += 1
        elif ch == "}":
            brace = max(brace - 1, 0)
        elif ch == ";" and paren == 0 and bracket == 0 and brace == 0:
            split_positions.append(i)

        i += 1

    # Nothing to split.
    if not split_positions:
        return [line]

    body = text if comment_pos == -1 else text[:comment_pos]
    comment_tail = "" if comment_pos == -1 else text[comment_pos:].rstrip()

    parts: list[str] = []
    start = 0
    for pos in split_positions:
        seg = body[start:pos].strip()
        if seg:
            parts.append(" " * base_indent + seg + ";")
        start = pos + 1
    rest = body[start:].strip()
    if rest:
        parts.append(" " * base_indent + rest)

    # Only split if there are actually multiple statement parts.
    non_empty_parts = [p for p in parts if p.strip()]
    if len(non_empty_parts) <= 1:
        return [line]

    if comment_tail:
        if parts:
            parts[-1] = parts[-1].rstrip() + "  " + comment_tail
        else:
            parts = [" " * base_indent + comment_tail]

    return parts if parts else [line]


def expand_top_level_semicolon_lines(lines: list[str], enabled: bool) -> list[str]:
    expanded: list[str] = []
    for line in lines:
        expanded.extend(split_line_top_level_semicolons(line, enabled))
    return expanded


def split_comment_tail(line: str) -> tuple[str, str]:
    if "//" not in line:
        return line.rstrip(), ""
    left, right = line.split("//", 1)
    return left.rstrip(), "//" + right.rstrip()


def find_top_level_assignment_eq(s: str) -> int:
    """
    Find index of first top-level assignment '='.
    Ignores '=', when part of <=, >=, ==, :=, != and inside (), {}, [], strings.
    """
    paren = 0
    bracket = 0
    brace = 0
    in_string = False
    escaped = False
    for i, ch in enumerate(s):
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue

        if ch == '"':
            in_string = True
            continue
        if ch == "(":
            paren += 1
            continue
        if ch == ")":
            paren = max(paren - 1, 0)
            continue
        if ch == "[":
            bracket += 1
            continue
        if ch == "]":
            bracket = max(bracket - 1, 0)
            continue
        if ch == "{":
            brace += 1
            continue
        if ch == "}":
            brace = max(brace - 1, 0)
            continue

        if ch != "=" or paren or bracket or brace:
            continue

        prev_ch = s[i - 1] if i > 0 else ""
        next_ch = s[i + 1] if i + 1 < len(s) else ""
        if prev_ch in "<>:!":
            continue
        if next_ch in "=>":
            continue
        return i
    return -1


def wrap_equals_first_line(
    line: str,
    max_line_length: int,
    enabled: bool,
    align_col: int,
    equals_after_spaces: int,
) -> list[str]:
    if not enabled or len(line) <= max_line_length:
        return [line]

    stripped = line.lstrip()
    if not stripped or stripped.startswith("//"):
        return [line]

    code, comment_tail = split_comment_tail(line)
    if len(code) <= max_line_length:
        return [line]

    eq_idx = find_top_level_assignment_eq(code)
    if eq_idx == -1:
        return [line]

    lhs = code[:eq_idx].rstrip()
    rhs = code[eq_idx + 1 :].strip()
    if not lhs or not rhs:
        return [line]

    indent = len(line) - len(line.lstrip(" "))
    eq_leading_spaces = max(align_col - 1, indent + 2)
    eq_line = " " * eq_leading_spaces + "=" + " " * equals_after_spaces + rhs
    if comment_tail:
        eq_line += "  " + comment_tail

    return [lhs, eq_line]


def normalize_entry_whitespace(entry: str) -> str:
    # Normalize line-broken entries to one line while keeping readable spacing.
    parts = [p.strip() for p in entry.splitlines() if p.strip()]
    return " ".join(parts)


def format_named_argument_block(
    block_lines: list[str],
    align_col: int,
    break_after_each_comma: bool,
    align_equals_inside_calls: bool,
    lhs_alignment_mode: str,
    spaces_before_eq: int,
    spaces_after_eq: int,
    no_left_shift: bool,
) -> list[str]:
    if break_after_each_comma:
        entries = split_top_level_commas(block_lines)
        entries = [normalize_entry_whitespace(e) for e in entries if e.strip()]
    else:
        entries = [ln.strip() for ln in block_lines if ln.strip()]

    def is_call_assign_entry(e: str) -> bool:
        s = e.strip()
        return bool(s and not s.startswith("//") and "(" in s and ")" in s and "=" in s and not NAMED_ARG_RE.match(s))

    alignable_entries = [
        e
        for e in entries
        if (NAMED_ARG_RE.match(e) and not e.lstrip().startswith("//"))
        or (align_equals_inside_calls and is_call_assign_entry(e))
    ]

    if len(alignable_entries) < 2:
        # Still return one-entry-per-line if there are multiple top-level entries.
        if break_after_each_comma and len(entries) > 1:
            indents = []
            for ln in block_lines:
                m = re.match(r"^(\s*)\S", ln)
                if m:
                    indents.append(len(m.group(1)))
            base_indent = min(indents) if indents else 0
            out_simple: list[str] = []
            for idx, e in enumerate(entries):
                ln = " " * base_indent + e
                if idx < len(entries) - 1:
                    ln += ","
                out_simple.append(ln)
            return out_simple
        return block_lines

    indents = []
    for ln in block_lines:
        m = re.match(r"^(\s*)\S", ln)
        if m:
            indents.append(len(m.group(1)))
    base_indent = min(indents) if indents else 0
    out: list[str] = []
    for idx, ln in enumerate(entries):
        if (not NAMED_ARG_RE.match(ln) or ln.lstrip().startswith("//")) and not align_equals_inside_calls:
            rebuilt = " " * base_indent + ln
            if idx < len(entries) - 1:
                rebuilt += ","
            out.append(rebuilt)
            continue

        if not NAMED_ARG_RE.match(ln) and align_equals_inside_calls and not ln.lstrip().startswith("//"):
            non_comment, comment = split_comment_tail(ln)
            non_comment = non_comment.rstrip()
            trailing_comma = non_comment.endswith(",")
            if trailing_comma:
                non_comment = non_comment[:-1].rstrip()
            core = non_comment.strip()
            eq_idx = core.find("=")
            if eq_idx == -1:
                rebuilt = " " * base_indent + ln
                if idx < len(entries) - 1:
                    rebuilt += ","
                out.append(rebuilt)
                continue

            # Align the first '=' inside call-like entries to align_col.
            # For long entries, never shift left of column 1.
            leading_spaces = max(align_col - (eq_idx + 1), 0)
            rebuilt = " " * leading_spaces + core
            if trailing_comma:
                rebuilt += ","
            if comment:
                rebuilt += "  " + comment
            if break_after_each_comma and idx < len(entries) - 1 and not trailing_comma:
                rebuilt += ","
            out.append(rebuilt)
            continue

        left, right = ln.split("=", 1)
        lhs = left.strip()
        rhs_no_comment, comment = _split_rhs_and_comment(right)

        trailing_comma = rhs_no_comment.endswith(",")
        if trailing_comma:
            rhs_no_comment = rhs_no_comment[:-1].rstrip()

        if lhs_alignment_mode == "left":
            leading_spaces = base_indent
        else:
            # Strict operator-column alignment for named argument lists:
            # place '=' at align_col whenever structurally possible.
            # 1-indexed columns:
            # equals_col = leading_spaces + len(lhs) + spaces_before_eq + 1
            # -> leading_spaces = equals_col - len(lhs) - spaces_before_eq - 1
            # For very long LHS, fall back to column 1 indentation.
            leading_spaces = align_col - len(lhs) - spaces_before_eq - 1
            leading_spaces = max(leading_spaces, 0)

        rebuilt = (
            " " * leading_spaces
            + lhs
            + " " * spaces_before_eq
            + "="
            + " " * spaces_after_eq
            + rhs_no_comment
        )
        if trailing_comma:
            rebuilt += ","
        if comment:
            rebuilt += "  " + comment

        if break_after_each_comma and idx < len(entries) - 1 and not trailing_comma:
            rebuilt += ","
        out.append(rebuilt)

    return out


def is_named_arg_block_start(line: str) -> bool:
    stripped = line.strip()
    if not stripped.endswith("("):
        return False
    if DECL_CALL_START_RE.match(line):
        return True
    if EXTENDS_CALL_START_RE.match(line):
        return True
    return False


def find_named_arg_block_end(lines: list[str], start_idx: int) -> tuple[int, int] | None:
    """
    Return (end_line_index, close_char_index_in_end_line) for a declaration call block.
    The start line must contain the opening '(' as last token.
    """
    depth = 1
    j = start_idx + 1
    while j < len(lines):
        line = lines[j].rstrip()
        for k, ch in enumerate(line):
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    return j, k
        j += 1
    return None


def format_text(text: str, style: dict) -> str:
    align_col = int(get_style(style, "columns.align_operator_column", 40))
    closing_col = int(get_style(style, "columns.closing_paren_column", 60))
    annotation_col = int(get_style(style, "columns.annotation_column", 62))

    equals_before = int(get_style(style, "spacing.equals.before", 2))
    equals_after = int(get_style(style, "spacing.equals.after", 2))
    comma_before = int(get_style(style, "spacing.comma.before", 2))
    comma_after = int(get_style(style, "spacing.comma.after", 2))

    lhs_mode = str(get_style(style, "spacing.lhs_alignment.mode", "right"))
    # Optional explicit override for spaces before '='
    lhs_spaces_before_eq = int(get_style(style, "spacing.lhs_alignment.spaces_before_equals", equals_before))
    if lhs_spaces_before_eq < 0:
        lhs_spaces_before_eq = equals_before

    break_after_each_comma = bool(get_style(style, "line_breaks.named_argument_lists.break_after_each_comma", True))
    align_equals_inside_calls = bool(get_style(style, "line_breaks.named_argument_lists.align_equals_inside_calls", False))
    align_connect_comma = bool(get_style(style, "line_breaks.connect_calls.align_comma_column", False))
    semicolon_split_enabled = bool(get_style(style, "line_breaks.semicolon_split_top_level", True))
    no_left_shift = bool(get_style(style, "long_equations.no_left_shift", True))
    equals_first_wrap = bool(get_style(style, "long_equations.break_at_equals_first", False))
    max_line_length = int(get_style(style, "long_equations.max_line_length", 120))

    lines = text.splitlines()
    lines = expand_top_level_semicolon_lines(lines, semicolon_split_enabled)
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        # Safe step 1: trim trailing whitespace
        line = line.rstrip()
        # Step 2: align one-line connect(...) comma placement
        line = format_connect_line(
            line,
            align_col,
            align_connect_comma,
            comma_before,
            comma_after,
        )
        # Step 3: normalize ') annotation(' placement
        line = format_line_annotation_close(line, closing_col, annotation_col)
        out.append(line)

        # Step 4: align named argument blocks for declaration-like calls.
        if not is_named_arg_block_start(line):
            i += 1
            continue

        end_info = find_named_arg_block_end(lines, i)
        if end_info is None:
            i += 1
            continue
        j, close_idx = end_info

        raw_block = [lines[k].rstrip() for k in range(i + 1, j)]
        end_line = lines[j].rstrip()
        before_close = end_line[:close_idx].rstrip()
        after_close = end_line[close_idx:].rstrip()
        if before_close:
            raw_block.append(before_close)
        formatted_block = format_named_argument_block(
            raw_block,
            align_col,
            break_after_each_comma,
            align_equals_inside_calls,
            lhs_mode,
            lhs_spaces_before_eq,
            equals_after,
            no_left_shift,
        )
        out.extend(formatted_block)

        closing_line = after_close if after_close else ")"
        closing_line = format_line_annotation_close(closing_line, closing_col, annotation_col)
        out.append(closing_line)
        i = j + 1

    wrapped: list[str] = []
    for ln in out:
        wrapped.extend(
            wrap_equals_first_line(
                ln,
                max_line_length=max_line_length,
                enabled=equals_first_wrap,
                align_col=align_col,
                equals_after_spaces=equals_after,
            )
        )

    # Safe step 5: ensure one trailing newline
    return "\n".join(wrapped) + "\n"


def unified_diff(old: str, new: str, path: Path) -> str:
    diff_lines = difflib.unified_diff(
        old.splitlines(keepends=True),
        new.splitlines(keepends=True),
        fromfile=str(path),
        tofile=str(path),
    )
    return "".join(diff_lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Format Modelica files (v0.1 scaffold).")
    parser.add_argument("paths", nargs="*", help="Files/directories to format. Default: modelica/**/*.mo")
    parser.add_argument(
        "--config",
        default="modelica-formatter-style.json",
        help="Path to style JSON file.",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="Write changes to files. Without this flag, show diffs only.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Exit with code 1 if formatting changes are required.",
    )
    parser.add_argument(
        "--show-config",
        action="store_true",
        help="Print effective formatter configuration and exit.",
    )
    parser.add_argument(
        "--demo-semicolon",
        action="store_true",
        help="Show semicolon-splitting behavior on built-in demo lines and exit.",
    )
    return parser.parse_args()


def effective_config(style: dict) -> dict:
    return {
        "columns": {
            "align_operator_column": int(get_style(style, "columns.align_operator_column", 40)),
            "closing_paren_column": int(get_style(style, "columns.closing_paren_column", 60)),
            "annotation_column": int(get_style(style, "columns.annotation_column", 62)),
        },
        "spacing": {
            "equals_before": int(get_style(style, "spacing.equals.before", 2)),
            "equals_after": int(get_style(style, "spacing.equals.after", 2)),
            "comma_before": int(get_style(style, "spacing.comma.before", 2)),
            "comma_after": int(get_style(style, "spacing.comma.after", 2)),
            "lhs_alignment_mode": str(get_style(style, "spacing.lhs_alignment.mode", "right")),
            "lhs_spaces_before_equals": int(
                get_style(style, "spacing.lhs_alignment.spaces_before_equals", get_style(style, "spacing.equals.before", 2))
            ),
        },
        "line_breaks": {
            "break_after_each_comma": bool(get_style(style, "line_breaks.named_argument_lists.break_after_each_comma", True)),
            "align_equals_inside_calls": bool(get_style(style, "line_breaks.named_argument_lists.align_equals_inside_calls", False)),
            "align_connect_comma_column": bool(get_style(style, "line_breaks.connect_calls.align_comma_column", False)),
            "semicolon_split_top_level": bool(get_style(style, "line_breaks.semicolon_split_top_level", True)),
        },
        "long_equations": {
            "no_left_shift": bool(get_style(style, "long_equations.no_left_shift", True)),
            "break_at_equals_first": bool(get_style(style, "long_equations.break_at_equals_first", False)),
            "max_line_length": int(get_style(style, "long_equations.max_line_length", 120)),
        },
    }


def demo_semicolon_behavior(style: dict) -> None:
    enabled = bool(get_style(style, "line_breaks.semicolon_split_top_level", True))
    samples = [
        "a = 1; b = 2;",
        "x = f(a, b; c); y = 4;",
        "M = [1, 2; 3, 4]; z = 5;",
        's = "a;b;c"; t = 6;',
        "u = 7; v = 8; // demo comment",
    ]

    print(f"semicolon_split_top_level = {enabled}")
    print("--- demo start ---")
    for idx, line in enumerate(samples, start=1):
        print(f"[{idx}] input : {line}")
        out = split_line_top_level_semicolons(line, enabled)
        for k, ln in enumerate(out, start=1):
            print(f"    out[{k}] : {ln}")
    print("--- demo end ---")


def main() -> int:
    args = parse_args()
    repo_root = Path(__file__).resolve().parents[1]
    config_path = Path(args.config)
    if not config_path.is_absolute():
        config_path = (repo_root / config_path).resolve()

    if not config_path.exists():
        print(f"Config not found: {config_path}", file=sys.stderr)
        return 2

    style = load_style(config_path)
    if args.show_config:
        print(json.dumps(effective_config(style), indent=2))
        return 0
    if args.demo_semicolon:
        demo_semicolon_behavior(style)
        return 0
    changed = 0

    files = list(iter_modelica_files(args.paths, repo_root))
    files = sorted({f.resolve() for f in files if f.exists()})
    for path in files:
        old = path.read_text(encoding="utf-8")
        new = format_text(old, style)
        if old == new:
            continue
        changed += 1
        if args.write:
            path.write_text(new, encoding="utf-8")
            print(f"formatted: {path}")
        else:
            print(unified_diff(old, new, path), end="")

    if args.check and changed > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
