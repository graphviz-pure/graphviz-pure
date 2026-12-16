"""Build wheels from stand-in release archives: the scripts directory must stay flat (#859), since
uv refuses a wheel with a subdirectory there. With uv on PATH, uv must also install each wheel."""
import io
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile


SCRIPT = Path(__file__).resolve().parents[1] / "release-wheel.py"
VERSION = "9.8.7"
LICENCES = ["LICENSE", "NOTICE", "THIRD-PARTY-LICENSES.md", "LICENSES/EPL-2.0.txt", "LICENSES/OFL-1.1.txt", "LICENSES/MIT.txt"]
# uv's --python-platform for each wheel's target.
UV_PLATFORMS = {
    "x86_64-unknown-linux-musl": "x86_64-manylinux_2_28",
    "aarch64-unknown-linux-musl": "aarch64-manylinux_2_28",
    "x86_64-pc-windows-msvc": "x86_64-pc-windows-msvc",
}


def write_archive(path, root, files):
    if path.suffix == ".zip":
        with zipfile.ZipFile(path, "w") as z:
            for name, data in files.items():
                z.writestr(f"{root}/{name}", data)
    else:
        with tarfile.open(path, "w:gz") as t:
            for name, data in files.items():
                info = tarfile.TarInfo(f"{root}/{name}")
                info.size, info.mode = len(data), 0o755
                t.addfile(info, io.BytesIO(data))


class ReleaseWheelTest(unittest.TestCase):
    def build(self, work, target):
        windows = "windows" in target
        ext = ".exe" if windows else ""
        suffix = ".zip" if windows else ".tar.gz"
        name = f"graphviz-pure-{VERSION}-{target}"
        files = {f"graphviz-pure{ext}": b"v3 binary", **{f: f.encode() for f in LICENCES}}
        args = []
        if target.startswith("x86_64"):
            files[f"graphviz-pure-launcher{ext}"] = b"launcher"
            write_archive(work / f"{name}-compat{suffix}", f"{name}-compat", {f"graphviz-pure{ext}": b"compat binary"})
            args = ["--compat", str(work / f"{name}-compat{suffix}")]
        write_archive(work / f"{name}{suffix}", name, files)
        out = subprocess.run([sys.executable, str(SCRIPT), str(work / f"{name}{suffix}"), str(work / "out"), *args],
                             capture_output=True, text=True, check=True).stdout.strip()
        with zipfile.ZipFile(out) as z:
            scripts = {n.split(".data/scripts/", 1)[1]: z.read(n) for n in z.namelist() if ".data/scripts/" in n}
        return Path(out), scripts

    def test_scripts_directory_is_flat(self):
        expected = {
            "x86_64-unknown-linux-musl": {"graphviz-pure": b"launcher", "graphviz-pure-v3": b"v3 binary", "graphviz-pure-compat": b"compat binary"},
            "x86_64-pc-windows-msvc": {"graphviz-pure.exe": b"launcher", "graphviz-pure-v3.exe": b"v3 binary", "graphviz-pure-compat.exe": b"compat binary"},
            "aarch64-unknown-linux-musl": {"graphviz-pure": b"v3 binary"},
        }
        for target, scripts in expected.items():
            with self.subTest(target=target), tempfile.TemporaryDirectory() as directory:
                wheel, actual = self.build(Path(directory), target)
                self.assertEqual(actual, scripts)
                if shutil.which("uv"):
                    subprocess.run(["uv", "pip", "install", "--quiet", "--no-cache", "--no-deps", "--target", str(Path(directory) / "site"),
                                    "--python-platform", UV_PLATFORMS[target], "--python", sys.executable, str(wheel)], check=True)


if __name__ == "__main__":
    unittest.main()
