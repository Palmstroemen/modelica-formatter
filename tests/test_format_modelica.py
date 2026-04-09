import importlib.util
import json
import unittest
from pathlib import Path


def load_formatter_module():
    repo_root = Path(__file__).resolve().parents[1]
    script_path = repo_root / "scripts" / "format_modelica.py"
    spec = importlib.util.spec_from_file_location("format_modelica", script_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


fm = load_formatter_module()


def eq_col(line: str) -> int:
    idx = line.find("=")
    return idx + 1 if idx >= 0 else -1


def comma_col(line: str) -> int:
    idx = line.find(",")
    return idx + 1 if idx >= 0 else -1


def load_project_style() -> dict:
    repo_root = Path(__file__).resolve().parents[1]
    style_path = repo_root / "modelica-formatter-style.json"
    return json.loads(style_path.read_text(encoding="utf-8"))


class FormatterTests(unittest.TestCase):
    def _assert_fixture_golden_and_eq_alignment(
        self,
        input_name: str,
        expected_name: str,
        prefixes: tuple[str, ...],
        expected_count: int,
    ) -> None:
        repo_root = Path(__file__).resolve().parents[1]
        fixtures = repo_root / "tests" / "fixtures"
        style = load_project_style()
        align_col = int(style["columns"]["align_operator_column"])

        src = (fixtures / input_name).read_text(encoding="utf-8")
        expected = (fixtures / expected_name).read_text(encoding="utf-8")
        out = fm.format_text(src, style)
        self.assertEqual(out, expected)

        eq_cols = [eq_col(ln) for ln in out.splitlines() if ln.strip().startswith(prefixes)]
        self.assertEqual(eq_cols, [align_col] * expected_count)

    def test_semicolon_split_multiple_statements(self):
        out = fm.split_line_top_level_semicolons("a = 1; b = 2;", enabled=True)
        self.assertEqual(out, ["a = 1;", "b = 2;"])

    def test_semicolon_not_split_in_matrix(self):
        out = fm.split_line_top_level_semicolons("M = [1, 2; 3, 4]; z = 5;", enabled=True)
        self.assertEqual(out, ["M = [1, 2; 3, 4];", "z = 5;"])

    def test_semicolon_not_split_in_string(self):
        out = fm.split_line_top_level_semicolons('s = "a;b;c"; t = 6;', enabled=True)
        self.assertEqual(out, ['s = "a;b;c";', "t = 6;"])

    def test_connect_comma_column_alignment(self):
        line = "    connect(a, b) annotation("
        out = fm.format_connect_line(
            line,
            comma_col=20,
            enabled=True,
            comma_spaces_before=2,
            comma_spaces_after=2,
        )
        self.assertEqual(comma_col(out), 20)
        self.assertIn("  ,  ", out)

    def test_named_argument_block_wraps_on_top_level_commas(self):
        block = [
            "              redeclare package MediumLiquid = MediumLiquid, h_brine(fixed = true)"
        ]
        out = fm.format_named_argument_block(
            block_lines=block,
            align_col=40,
            break_after_each_comma=True,
            align_equals_inside_calls=False,
            lhs_alignment_mode="right",
            spaces_before_eq=2,
            spaces_after_eq=2,
            no_left_shift=True,
        )
        self.assertEqual(len(out), 2)
        self.assertTrue(out[0].rstrip().endswith(","))
        self.assertIn("h_brine(fixed = true)", out[1])

    def test_split_top_level_commas_keeps_inline_comments_with_entry(self):
        block = [
            "  a = 1, // first",
            "  b = 2, // second",
            "  c = 3",
        ]
        parts = fm.split_top_level_commas(block)
        self.assertEqual(len(parts), 3)
        self.assertIn("// first", parts[0])
        self.assertIn("// second", parts[1])

    def test_split_top_level_commas_ignores_nested_commas(self):
        block = [
            "  startValues = f(a = 1, b = 2, c = g(x = 3, y = {4, 5})),",
            "  table = [1, 2; 3, 4],",
            "  p = p_ini + max(0, min(1, ramp.y))",
        ]
        parts = fm.split_top_level_commas(block)
        self.assertEqual(len(parts), 3)
        self.assertIn("f(a = 1, b = 2, c = g(x = 3, y = {4, 5}))", parts[0])
        self.assertIn("[1, 2; 3, 4]", parts[1])

    def test_named_args_align_to_exact_operator_column(self):
        align_col = int(load_project_style()["columns"]["align_operator_column"])
        original = [
            "                    redeclare package Medium  =  MediumLiquid,",
            "                                      nPorts  =  1,",
            "                                           p  =  p_ini",
        ]
        out = fm.format_named_argument_block(
            block_lines=original,
            align_col=align_col,
            break_after_each_comma=True,
            align_equals_inside_calls=False,
            lhs_alignment_mode="right",
            spaces_before_eq=2,
            spaces_after_eq=2,
            no_left_shift=True,
        )
        new_eq_cols = [eq_col(x) for x in out]
        self.assertEqual(new_eq_cols, [align_col, align_col, align_col])

    def test_regression_snippets_align_to_style_operator_column(self):
        repo_root = Path(__file__).resolve().parents[1]
        fixtures = repo_root / "tests" / "fixtures"
        style = load_project_style()
        align_col = int(style["columns"]["align_operator_column"])
        text = (fixtures / "nozzle_pipes_input.mo").read_text(encoding="utf-8")
        out = fm.format_text(text, style)
        keys = (
            "redeclare package Medium",
            "nPorts",
            "p",
            "length",
            "diameter",
            "height_ab",
        )
        eq_cols = []
        for ln in out.splitlines():
            s = ln.strip()
            if s.startswith(keys):
                eq_cols.append(eq_col(ln))
        self.assertEqual(eq_cols, [align_col] * 7)

    def test_golden_nozzle_pipes_fixture(self):
        self._assert_fixture_golden_and_eq_alignment(
            input_name="nozzle_pipes_input.mo",
            expected_name="nozzle_pipes_expected.mo",
            prefixes=(
                "redeclare package Medium",
                "nPorts",
                "p",
                "length",
                "diameter",
                "height_ab",
            ),
            expected_count=7,
        )

    def test_golden_extends_fixture(self):
        self._assert_fixture_golden_and_eq_alignment(
            input_name="extends_input.mo",
            expected_name="extends_expected.mo",
            prefixes=("redeclare package Medium", "useHomotopy", "nPorts"),
            expected_count=3,
        )

    def test_golden_named_args_with_comments_fixture(self):
        self._assert_fixture_golden_and_eq_alignment(
            input_name="comments_named_args_input.mo",
            expected_name="comments_named_args_expected.mo",
            prefixes=("redeclare package Medium", "nPorts", "p"),
            expected_count=3,
        )

    def test_golden_nested_args_fixture(self):
        self._assert_fixture_golden_and_eq_alignment(
            input_name="nested_args_input.mo",
            expected_name="nested_args_expected.mo",
            prefixes=("redeclare package Medium", "startValues", "table", "p"),
            expected_count=4,
        )

    def test_expected_fixtures_are_idempotent(self):
        repo_root = Path(__file__).resolve().parents[1]
        fixtures = repo_root / "tests" / "fixtures"
        style = load_project_style()

        expected_files = sorted(fixtures.glob("*_expected.mo"))
        self.assertGreater(len(expected_files), 0)

        for path in expected_files:
            with self.subTest(fixture=path.name):
                first = path.read_text(encoding="utf-8")
                second = fm.format_text(first, style)
                self.assertEqual(second, first)

    def test_connect_comma_column_from_project_style(self):
        style = load_project_style()
        target_comma_col = int(style["columns"]["align_operator_column"])
        comma_before = int(style["spacing"]["comma"]["before"])
        comma_after = int(style["spacing"]["comma"]["after"])

        lines = [
            "  connect(    temperature.port_b  ,  brineOut.ports[1])  annotation(",
            "  connect(prescribedTemperature.port  ,  evap.heatFromWall)  annotation(",
            "  connect(prescribedTemperature.T  ,  trapezoid.y)        annotation(",
        ]

        for line in lines:
            with self.subTest(connect_line=line):
                out = fm.format_connect_line(
                    line=line,
                    comma_col=target_comma_col,
                    enabled=True,
                    comma_spaces_before=comma_before,
                    comma_spaces_after=comma_after,
                )
                min_possible = (
                    line.find("connect(")
                    + len("connect(")
                    + len(line[line.find("connect(") + len("connect(") : line.find(")")].split(",", 1)[0].strip())
                    + comma_before
                    + 1
                )
                # If lhs is too long for target column, comma must stay to the right.
                self.assertGreaterEqual(comma_col(out), max(target_comma_col, min_possible))
                self.assertIn(" " * comma_before + "," + " " * comma_after, out)

    def test_redeclare_and_function_argument_line_behavior(self):
        style = load_project_style()
        align_col = int(style["columns"]["align_operator_column"])
        text = (
            "  Some.Component instance(\n"
            "       redeclare package MediumLiquid  =  MediumLiquid,\n"
            "              h_brine(fixed = true)\n"
            "                                                     ) annotation(\n"
            "    Placement(transformation(origin = {0, 0}, extent = {{-10, -10}, {10, 10}})));\n"
        )
        out = fm.format_text(text, style)
        lines = out.splitlines()

        redeclare_lines = [ln for ln in lines if ln.strip().startswith("redeclare package MediumLiquid")]
        self.assertEqual(len(redeclare_lines), 1)
        self.assertEqual(eq_col(redeclare_lines[0]), align_col)

        h_brine_lines = [ln for ln in lines if ln.strip().startswith("h_brine(")]
        self.assertEqual(len(h_brine_lines), 1)
        self.assertIn("h_brine(fixed = true)", h_brine_lines[0].strip())
        self.assertEqual(eq_col(h_brine_lines[0]), align_col)

    def test_equals_first_wrapping(self):
        style = {
            "columns": {
                "align_operator_column": 40,
                "closing_paren_column": 60,
                "annotation_column": 62,
            },
            "spacing": {
                "equals": {"before": 2, "after": 2},
                "comma": {"before": 2, "after": 2},
                "lhs_alignment": {"mode": "right", "spaces_before_equals": 2},
            },
            "line_breaks": {
                "semicolon_split_top_level": False,
                "named_argument_lists": {"break_after_each_comma": False},
                "connect_calls": {"align_comma_column": False},
            },
            "long_equations": {
                "no_left_shift": True,
                "break_at_equals_first": True,
                "max_line_length": 50,
            },
        }
        text = (
            "model X\n"
            "equation\n"
            "  veryLongVariableName = rhs_term_1 + rhs_term_2 + rhs_term_3 + rhs_term_4;\n"
            "end X;\n"
        )
        out = fm.format_text(text, style)
        self.assertIn("veryLongVariableName\n", out)
        self.assertIn("=  rhs_term_1 + rhs_term_2 + rhs_term_3 + rhs_term_4;", out)

    def test_annotation_close_positioning(self):
        line = "      ) annotation("
        out = fm.format_line_annotation_close(line, closing_col=60, annotation_col=62)
        self.assertTrue(out.startswith(" " * 59 + ")"))
        self.assertIn("annotation(", out)


if __name__ == "__main__":
    unittest.main()
