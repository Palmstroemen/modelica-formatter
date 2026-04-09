# Modelica Formatter (JSON-driven)

A small, project-focused formatter for Modelica files with stable, reproducible rules for alignment and line wrapping.

## What you get

- A JSON-configurable formatter in `scripts/format_modelica.py`
- Project style configuration in `modelica-formatter-style.json`
- Test suite with unit, regression, golden, and idempotency tests in `tests/test_format_modelica.py`
- Realistic fixture snippets in `tests/fixtures/*.mo`

## Current formatting features

- Trim trailing whitespace
- Align `=` in named argument blocks to a target column
- Optional alignment of `=` inside call-style entries (e.g. `h_brine(fixed = true)`)
- Align comma placement in one-line `connect(...)` calls
- Normalize `) annotation(` placement to configured columns
- Top-level splitting for `;` and comma-aware splitting for argument blocks (parentheses/string aware)
- Optional equals-first wrapping for long equations

## Requirements

- Python 3.10+ (no external dependencies)

## Usage

### Preview changes (show diff only)

```bash
python3 scripts/format_modelica.py modelica/core/MVC_System.mo
```

### Write changes in place

```bash
python3 scripts/format_modelica.py --write modelica/core/MVC_System.mo
```

### CI / pre-commit check (exit code `1` if formatting is needed)

```bash
python3 scripts/format_modelica.py --check modelica/core/MVC_System.mo
```

### Print effective configuration

```bash
python3 scripts/format_modelica.py --show-config
```

If no path is provided, the formatter defaults to `modelica/**/*.mo`.

## Configuration

Rules are defined in `modelica-formatter-style.json`. Key fields include:

- `columns.align_operator_column`
- `columns.closing_paren_column`
- `columns.annotation_column`
- `spacing.equals.before` / `spacing.equals.after`
- `spacing.comma.before` / `spacing.comma.after`
- `line_breaks.named_argument_lists.break_after_each_comma`
- `line_breaks.named_argument_lists.align_equals_inside_calls`
- `line_breaks.connect_calls.align_comma_column`
- `long_equations.break_at_equals_first`

## Run tests

```bash
python3 -m unittest tests/test_format_modelica.py
```

The suite covers:

- `=` alignment against the JSON target column
- comma alignment in `connect(...)`
- golden output comparisons for real snippets
- idempotency (`format(format(x)) == format(x)`)
- nested arguments, inline comments, and semicolon edge cases

## Notes

- The formatter is intentionally conservative and project-oriented, not a full Modelica parser.
- For very long left-hand expressions, a target column may be geometrically unreachable (especially in `connect(...)` calls).
- For style background and rationale, see `STYLE_MODELICA_FORMATTER.md`.
