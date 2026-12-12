"""Exercise the Windows post-install step without changing the host package DB."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


FIXUPS = Path(__file__).resolve().parents[1] / "scripts/windows-build-fixups.sh"
UCRT = "mingw-w64-ucrt-x86_64-"
GCC = "libgcc_s_seh-1.dll"
CXX = "libstdc++-6.dll"


class WindowsRuntimeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.prefix = self.root / "install"
        (self.prefix / "bin").mkdir(parents=True)
        (self.root / "ucrt64/bin").mkdir(parents=True)
        self.notices = self.root / "ucrt64/share/licenses"
        self.output = self.prefix / "share/openstc32"
        shutil.copyfile(FIXUPS, self.root / "fixups.sh")

    def runtime(self, name, dll, notices=("COPYING3", "COPYING.RUNTIME")):
        for folder in ("ucrt64", "install"):
            (self.root / folder / "bin" / dll).write_bytes(dll.encode())
        (self.root / (dll + ".owner")).write_text(UCRT + name)
        directory = self.notices / name
        directory.mkdir(parents=True, exist_ok=True)
        for notice in notices:
            (directory / notice).write_text(name + "/" + notice)

    def stage(self, error=None):
        # All DLLs are already staged. Only pacman's owner/version lookups
        # and the platform probe are simulated. Run the actual copy/TSV code.
        # A bare "bash" can start System32's WSL launcher before PATH is
        # searched. Use the Bash shipped alongside the Windows CI Python.
        bash = Path(sys.base_prefix).parent / "usr/bin/bash.exe"
        if os.name != "nt" or not bash.is_file():
            bash = shutil.which("bash")
            self.assertIsNotNone(bash, "Bash is required to test the install script")
        result = subprocess.run([bash, "-c", r"""
uname() { echo MINGW64_NT; }
objdump() { :; }
pacman() {
    case "$1" in
        -Qqo) cat "${2##*/}.owner" ;;
        -Q) echo "$2 16.2.0-7"; test ! -f version-error ;;
        *) return 1 ;;
    esac
}
GOOD_DLL_DIR="$PWD/ucrt64/bin"
PREFIX="$PWD/install"
source ./fixups.sh post-install
"""], cwd=self.root, capture_output=True, text=True,
            env={**os.environ, "LC_ALL": "C"})
        detail = f"{bash}: stdout={result.stdout!r} stderr={result.stderr!r}"
        if error:
            self.assertNotEqual(result.returncode, 0, detail)
            self.assertIn(error, result.stderr, detail)
            return
        self.assertEqual(result.returncode, 0, detail)
        rows = (self.output / "windows-runtime-components.tsv").read_text().splitlines()
        self.assertEqual(rows[0], "package\tversion\tlicense_directory\tdlls")
        for row in rows[1:]:
            owner, version, name, dlls = row.split("\t")
            self.assertEqual(owner, UCRT + name)
            self.assertEqual(version, "16.2.0-7")
            for source in (self.notices / name).iterdir():
                copied = self.output / "licenses/msys2-ucrt64" / name / source.name
                self.assertEqual(copied.read_bytes(), source.read_bytes())
        return [(row.split("\t")[2], row.split("\t")[3]) for row in rows[1:]]

    def test_split_packages_and_pthread_notice(self):
        self.runtime("libgcc", GCC)
        self.runtime("libstdc++", CXX)
        self.runtime("libwinpthread", "libwinpthread-1.dll", ("COPYING",))
        self.assertEqual(self.stage(), [
            ("libgcc", GCC), ("libstdc++", CXX),
            ("libwinpthread", "libwinpthread-1.dll")])

    def test_legacy_combined_package_keeps_one_row(self):
        self.runtime("gcc-libs", GCC, ("COPYING.LIB", "README"))
        self.runtime("gcc-libs", CXX)
        self.assertEqual(self.stage(), [("gcc-libs", GCC + "," + CXX)])

    def test_only_imported_runtime_is_recorded(self):
        self.runtime("libgcc", GCC)
        self.assertEqual(self.stage(), [("libgcc", GCC)])

    def test_unexpected_owner_is_rejected(self):
        self.runtime("libstdc++", GCC)
        self.stage("unexpected runtime owner")

    def test_missing_owner_is_rejected(self):
        self.runtime("libgcc", GCC)
        (self.root / (GCC + ".owner")).unlink()
        self.stage("cannot resolve runtime owner")

    def test_failed_package_query_rejects_partial_output(self):
        self.runtime("libgcc", GCC)
        (self.root / "version-error").touch()
        self.stage("cannot resolve runtime package version")

    def test_missing_exception_notice_is_rejected(self):
        self.runtime("libstdc++", CXX, ("COPYING3",))
        self.stage("COPYING.RUNTIME")

    def test_changed_dll_is_rejected(self):
        self.runtime("libgcc", GCC)
        (self.prefix / "bin" / GCC).write_bytes(b"stale")
        self.stage("runtime DLL mismatch")
