"""Exercise the parser used by scripts/panic-sites.sh without running Clippy."""
import io
import json
import runpy
import unittest
from contextlib import redirect_stdout
from pathlib import Path

count_sites = runpy.run_path(str(Path(__file__).parents[1] / "panic-sites.py"))["count_sites"]


def diagnostic(code, *spans):
    return json.dumps({"reason": "compiler-message", "message": {
        "code": {"code": code} if code else None, "spans": spans, "rendered": f"warning: {code}",
    }})


class PanicSites(unittest.TestCase):
    def setUp(self):
        self.output = io.StringIO()
        self.errors = io.StringIO()

    def test_count_distinct_primary_spans_per_lint_and_module(self):
        span = dict(file_name="crates/graphviz-pure-layout/src/a/b.rs", is_primary=True,
                    line_start=1, column_start=2, line_end=1, column_end=6)
        events = [
            '{"reason":"build-finished"}', diagnostic(None, span),
            diagnostic("clippy::indexing_slicing", span, dict(span, column_end=9)),
            diagnostic("clippy::indexing_slicing", span),
            diagnostic("clippy::unwrap_used", span, dict(span, is_primary=False, line_start=2)),
            diagnostic("clippy::expect_used", dict(span, file_name="crates/other/src/file.rs")),
            diagnostic("clippy::arithmetic_side_effects",
                       dict(span, file_name="crates/graphviz-pure-geom/src/lib.rs")),
        ]
        with redirect_stdout(self.output):
            count_sites(events, self.errors)
        self.assertEqual(self.errors.getvalue(), "")
        self.assertEqual(self.output.getvalue(),
                         "module\tunwrap\texpect\tindex\tarith\n"
                         "geom/lib.rs\t0\t0\t0\t1\nlayout/a/b.rs\t1\t0\t2\t0\n")

    def test_bad_lints_reach_the_shell_guard(self):
        codes = ["E0602", "unknown_lints", "renamed_and_removed_lints"]
        with redirect_stdout(self.output):
            count_sites(map(diagnostic, codes), self.errors)
        self.assertEqual(self.errors.getvalue(), "".join(f"warning: {c}\n" for c in codes))

    def test_malformed_message_fails(self):
        with self.assertRaises(json.JSONDecodeError):
            count_sites(["{"], self.errors)


if __name__ == "__main__":
    unittest.main()
