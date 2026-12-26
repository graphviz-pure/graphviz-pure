"""Check that the ratchet and PGO still consume the same synthetic bytes."""
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RATCHET = runpy.run_path(str(ROOT / "scripts/bench/ratchet.py"))
PGO = runpy.run_path(str(ROOT / "scripts/build-pgo.py"))


class SyntheticInputs(unittest.TestCase):
    def test_against_full_generator(self):
        with tempfile.TemporaryDirectory() as tmp:
            complete = Path(tmp) / "all"
            subprocess.run([sys.executable, "-I", str(ROOT / "scripts/bench/synth.py"),
                            "--out", str(complete)], check=True)
            cases = RATCHET["read_cases"]()
            bench = Path(tmp) / "bench"
            RATCHET["write_inputs"](bench, (source for source, _, _ in cases))
            self.assertEqual({p.name for p in bench.iterdir()},
                             {s[6:] for s, _, _ in cases if s.startswith("synth/")})

            training = Path(tmp) / "training"
            self.addCleanup(os.chdir, Path.cwd())
            os.chdir(ROOT)
            paths = PGO["training_cases"](training)
            expected = []
            for line in PGO["TRAINING"].read_text().splitlines():
                fields = line.split("#", 1)[0].split()
                if fields:
                    source, fmt = fields
                    path = training / source[6:] if source.startswith("synth/") else Path(source)
                    expected.append((path, fmt))
            self.assertEqual(paths, expected)
            self.assertEqual(set(training.iterdir()), {p for p, _ in paths if p.parent == training})
            for directory in [bench, training]:
                for path in directory.iterdir():
                    self.assertEqual(path.read_bytes(), (complete / path.name).read_bytes(), path.name)

    def test_filter_rewrites_stale_graph_and_ignores_corpus_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "graphs"
            write = RATCHET["write_inputs"]
            write(out, ["tests/a.gv"])
            self.assertFalse(out.exists())
            out.mkdir()
            graph = out / "dot_dag_1000.gv"
            graph.write_text("stale")
            write(out, ["synth/dot_dag_1000.gv"] * 2)
            self.assertEqual(list(out.iterdir()), [graph])
            self.assertTrue(graph.read_text().startswith("digraph "))
            with self.assertRaises(ValueError):
                write(out, ["synth/unknown.gv"])


if __name__ == "__main__":
    unittest.main()
