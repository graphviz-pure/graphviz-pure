#!/usr/bin/env python3
"""Exercise a compiled baseline launcher with controlled child processes (Unix).
Usage: scripts/check-launcher.py LAUNCHER
"""
import os
import pathlib
import shutil
import signal
import subprocess
import sys
import tempfile

with tempfile.TemporaryDirectory(prefix="graphviz launcher ") as tmp:
    root = pathlib.Path(tmp)
    launcher = root / "graphviz-pure"
    shutil.copy2(sys.argv[1], launcher)
    children = [root / v / "graphviz-pure" for v in ("v3", "compat")]
    for child in children:
        child.parent.mkdir()
    for child in children:
        child.write_text('#!/bin/sh\ncat\nprintf "%s\\n" "$@"\nprintf "%s\\n" "$GRAPHVIZ_PURE_ARGV0" >&2\n\nexit 37\n')
        child.chmod(0o755)
    result = subprocess.run([str(launcher), "a b", "; echo injected", "--"], input=b"stdin\n", capture_output=True, env=dict(os.environ, GRAPHVIZ_PURE_ARGV0="inherited name must be replaced"))
    assert (result.returncode, result.stdout, result.stderr) == (37, b"stdin\na b\n; echo injected\n--\n", os.fsencode(str(launcher)) + b"\n"), result
    alias_dir = root / "aliases"
    alias_dir.mkdir()
    alias = alias_dir / "neato"
    alias.symlink_to(launcher)
    result = subprocess.run([str(alias), "alias argument"], input=b"alias stdin\n", capture_output=True, env=dict(os.environ, GRAPHVIZ_PURE_ARGV0="inherited name must be replaced"))
    assert (result.returncode, result.stdout, result.stderr) == (37, b"alias stdin\nalias argument\n", os.fsencode(str(alias)) + b"\n"), result
    for child in children:
        child.write_text('#!/bin/sh\nkill -TERM $$\n')
    result = subprocess.run([str(launcher)])
    assert result.returncode == -signal.SIGTERM, result
    for child in children:
        child.unlink()
    result = subprocess.run([str(launcher)], capture_output=True)
    assert result.returncode == 1 and b"install the launcher together" in result.stderr, result
    # The wheels' flat layout (#859): graphviz-pure-v3 and graphviz-pure-compat beside the launcher,
    # chosen over a VARIANT/ directory a pip overlay of an older wheel left behind.
    for variant in ("v3", "compat"):
        flat = root / f"graphviz-pure-{variant}"
        flat.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\nexit 41\n')
        flat.chmod(0o755)
    for child in children:
        child.write_text('#!/bin/sh\nexit 42\n')
        child.chmod(0o755)
    result = subprocess.run([str(launcher), "flat argument"], capture_output=True)
    assert (result.returncode, result.stdout) == (41, b"flat argument\n"), result
    for child in children:
        child.unlink()
        child.parent.rmdir()
    result = subprocess.run([str(launcher), "flat argument"], capture_output=True)
    assert (result.returncode, result.stdout) == (41, b"flat argument\n"), result
print("launcher: arguments, streams, exit status, signal, missing binary and flat layout pass")
