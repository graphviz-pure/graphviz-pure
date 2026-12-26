"""Exercise the benchmark's child wait without compiling the Graphviz CLI."""
import os
from pathlib import Path
import sys
import time
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bench"))
import bench  # noqa: E402


class BenchmarkWait(unittest.TestCase):
    def setUp(self):
        # Test wait4's own RSS and exit status independently of the installed time utility.
        patch = mock.patch.object(bench, "TIME", None)
        patch.start()
        self.addCleanup(patch.stop)

    def test_linux_waits_for_exit_without_periodic_wakeups(self):
        if not hasattr(os, "pidfd_open"):
            self.skipTest("no pidfd support")
        try:
            os.close(os.pidfd_open(os.getpid()))
        except OSError:
            self.skipTest("pidfd_open unavailable on this kernel")
        with mock.patch.object(time, "sleep", wraps=time.sleep) as sleep:
            wall, cpu, rss, code = bench.run_once(
                [sys.executable, "-c", "import time; time.sleep(0.05); raise SystemExit(7)"])
        self.assertEqual(code, 7)
        self.assertGreaterEqual(wall, 0.05)
        self.assertGreater(cpu, 0)
        self.assertGreater(rss, 0)
        sleep.assert_not_called()

    def test_pidfd_denied_still_reports_exit(self):
        with mock.patch.object(os, "pidfd_open", side_effect=PermissionError, create=True):
            self.assertEqual(bench.run_once([sys.executable, "-c", "raise SystemExit(4)"])[3], 4)

    def test_timeouts_with_and_without_pidfds(self):
        command = [sys.executable, "-c", "import time; time.sleep(5)"]
        self.assertEqual(bench.run_once(command, timeout=0.03)[3], "timeout")
        with mock.patch.object(os, "pidfd_open", side_effect=OSError, create=True):
            self.assertEqual(bench.run_once(command, timeout=0.03)[3], "timeout")


if __name__ == "__main__":
    unittest.main()
