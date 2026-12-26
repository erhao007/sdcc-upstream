#!/usr/bin/env python3
"""Fail-closed tests for install and release-package boundaries."""

from __future__ import annotations

import hashlib
import io
import json
import os
import platform as host_platform
import stat
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path, PurePosixPath
from unittest import mock


STC32_ROOT = Path(__file__).resolve().parents[1]
TOOLS = STC32_ROOT / "tools"
REPOSITORY = STC32_ROOT.parents[1]
sys.path.insert(0, str(TOOLS))

import package_install  # noqa: E402
import check_install_hygiene  # noqa: E402
import install_identity  # noqa: E402
import install_notices  # noqa: E402
import sanitize_generated_paths  # noqa: E402
import validate_package_install  # noqa: E402
import verify_install  # noqa: E402
import verify_release_assets  # noqa: E402


PLATFORM_BY_HOST = {
    ("Darwin", "arm64"): "macos-arm64",
    ("Linux", "aarch64"): "linux-arm64",
    ("Linux", "x86_64"): "linux-x86_64",
    ("Windows", "amd64"): "windows-x86_64",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class ConfigureRevisionTests(unittest.TestCase):
    def test_only_git_svn_metadata_sets_the_numeric_revision(self) -> None:
        # Run the shipped configure fragment in a real, isolated repository.
        configure = (REPOSITORY / "configure").read_text(encoding="utf-8")
        start = configure.index('GIT_REVISION=""')
        end = configure.index("# Now handle the port selection", start)
        script = 'srcdir=.\n' + configure[start:end] + 'echo "$SVN_REVISION"\n'
        signoff = "Signed-off-by: Test User <test@example.org>"
        svn = "git-svn-id: https://example.org/svn/trunk@12345 01234567-89ab-cdef-0123-456789abcdef"
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init", "-q"], cwd=tmp, check=True)
            for body, expected in (
                (signoff, "0"),
                ("Use @DPX in the instruction", "0"),
                ("", "0"),
                (svn, "12345"),
                (svn + "\n" + signoff, "12345"),
                (svn.replace("12345", "12x"), "0"),
            ):
                with self.subTest(body=body):
                    subprocess.run(
                        ["git", "-c", "user.name=Test User", "-c", "user.email=test@example.org",
                         "-c", "commit.gpgSign=false", "commit", "-q", "--allow-empty",
                         "-m", "Revision test", "-m", body],
                        cwd=tmp, check=True,
                    )
                    output = subprocess.check_output(["sh", "-c", script], cwd=tmp, text=True)
                    self.assertEqual(output.splitlines()[-1], expected)


class GeneratedPathSanitizerTests(unittest.TestCase):
    def test_host_prefix_is_removed_from_recorded_configure_flags(self) -> None:
        content = ('CFLAGS=-ffile-prefix-map=D:/a/_temp/msys64/ucrt64=.host '
                   'CXXFLAGS=-ffile-prefix-map=/ucrt64=.host')
        sanitized = sanitize_generated_paths.sanitize_text(
            content, [("D:/a/_temp/msys64/ucrt64", ".host"),
                      ("/ucrt64", ".host")])
        self.assertNotIn("msys64", sanitized)
        self.assertNotIn("/ucrt64", sanitized)
        self.assertEqual(sanitized.count("-ffile-prefix-map=.host=.host"), 2)

    def test_early_hygiene_rejects_native_path_and_reports_location(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            prefix = Path(temporary)
            with self.assertRaisesRegex(SystemExit, "empty installation"):
                check_install_hygiene.check_install(prefix, [])
            binary = prefix / "sdcc.exe"
            binary.write_bytes(b'MZ\0D:/a/_temp/msys64/ucrt64/include/boost/assert.hpp\0')
            with self.assertRaises(SystemExit) as caught:
                check_install_hygiene.check_install(prefix, ["/d/a/_temp"])
            diagnostic = str(caught.exception)
            for value in ("sdcc.exe", "offset=0x3", "token=", "boost/assert.hpp"):
                self.assertIn(value, diagnostic)
            binary.write_bytes(b'MZ\0.host/include/boost/assert.hpp\0')
            self.assertEqual(
                check_install_hygiene.check_install(prefix, ["/d/a/_temp"]), 1)

    def test_sanitizes_msys_native_and_escaped_windows_paths(self) -> None:
        source = r"D:\a\sdcc-upstream\sdcc-upstream"
        build = "/d/a/_temp/stc32-build"
        content = "\n".join(
            (
                "/d/a/sdcc-upstream/sdcc-upstream/src/SDCC.y",
                r"D:\a\sdcc-upstream\sdcc-upstream\src\SDCC.lex",
                r"D:\\a\\sdcc-upstream\\sdcc-upstream\\src\\SDCC.y",
                "/d/a/_temp/stc32-build/src/SDCCy.c",
                "D:/a/_temp/stc32-build/src/SDCClex.c",
            )
        )
        sanitized = sanitize_generated_paths.sanitize_text(
            content, [(source, "."), (build, ".build")]
        )
        self.assertNotIn("sdcc-upstream", sanitized)
        self.assertNotIn("stc32-build", sanitized)
        self.assertIn("./src/SDCC.y", sanitized)
        self.assertIn(".build/src/SDCCy.c", sanitized)

    def test_sanitization_is_idempotent_and_prefers_longest_root(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            generated = Path(temporary) / "generated.c"
            generated.write_text(
                '#line 1 "/workspace/build/generated.c"\n'
                '#line 1 "/workspace/source.c"\n',
                encoding="utf-8",
            )
            replacements = [("/workspace", "."), ("/workspace/build", ".build")]
            self.assertEqual(
                sanitize_generated_paths.sanitize_files([generated], replacements),
                [generated],
            )
            self.assertEqual(
                generated.read_text(encoding="utf-8"),
                '#line 1 ".build/generated.c"\n#line 1 "./source.c"\n',
            )
            self.assertEqual(
                sanitize_generated_paths.sanitize_files([generated], replacements), []
            )


class ReleaseToolTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "source"
        self.prefix = self.root / "prefix"
        self.output = self.root / "dist"
        self.source.mkdir()
        self.prefix.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=self.source, check=True)
        subprocess.run(
            ["git", "config", "user.email", "release-tests@example.invalid"],
            cwd=self.source,
            check=True,
        )
        subprocess.run(
            ["git", "config", "user.name", "OpenSTC32 release tests"],
            cwd=self.source,
            check=True,
        )
        (self.source / "tracked.txt").write_text("source\n", encoding="utf-8")
        originals = self.source / "device/lib/mcs251"
        self.installed_asm = self.prefix / "share/sdcc/lib/src/mcs251"
        originals.mkdir(parents=True)
        self.installed_asm.mkdir(parents=True)
        for name in ("atomic_flag_clear.asm", "atomic_flag_test_and_set.asm",
                     "crtxclear.asm", "crtxinit.asm"):
            data = f"; MCS-251 {name}\n".encode()
            (originals / name).write_bytes(data)
            (self.installed_asm / name).write_bytes(data)
        self.example = self.source / "support/stc32/tests/package/mt5d_smoke.c"
        self.example.parent.mkdir(parents=True)
        self.example_bytes = b"void main(void) { /* pinned fixture */ }\n"
        self.example.write_bytes(self.example_bytes)
        self.notices = self.prefix / "share/openstc32/licenses/sdcc"
        self.notice_names = (
            "COPYING",
            "LICENSE",
            "sdas/COPYING3",
            "doc/README.txt",
            "doc/stc32/THIRD_PARTY.yml",
            "doc/stc32/SOURCE_PROVENANCE.json",
            "doc/stc32/LEGAL_REVIEW_SCOPE.json",
            "doc/stc32/MAINTAINER_RELEASE_SIGNOFF.md",
        )
        for name in self.notice_names:
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(f"committed {name}\n".encode())
        self.port_files = []
        for name in ("include/asm/mcs251/features.h", "include/mcs251/stc32g12k128.h",
                     "include/stdatomic.h", "lib/_bitbuiltins.c", "lib/_overflowbuiltins.c"):
            source = self.source / "device" / name
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_bytes(f"original {name}\n".encode())
            target = self.prefix / "share/sdcc" / name.replace("lib/", "lib/src/")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read_bytes())
            self.port_files.append(target)
        subprocess.run(["git", "add", "--", "tracked.txt", "device", "support",
                        *self.notice_names],
                       cwd=self.source, check=True)
        subprocess.run(
            ["git", "commit", "-q", "-m", "test source"],
            cwd=self.source,
            check=True,
        )
        self.head, self.state_sha256, dirty = verify_install.source_state(self.source)
        self.assertFalse(dirty)

        system = host_platform.system()
        machine = host_platform.machine().lower()
        key = (system, machine)
        if key not in PLATFORM_BY_HOST:
            self.skipTest(f"unsupported release-test host: {system}/{machine}")
        self.platform = PLATFORM_BY_HOST[key]
        host_os, host_arch, _ = verify_release_assets.PLATFORMS[self.platform]
        self.host_os = host_os
        self.host_arch = host_arch

        for role, (name, _arguments, _codes, _marker) in \
                install_identity.TOOL_COMMANDS.items():
            executable = self.prefix / "bin" / name
            executable.parent.mkdir(parents=True, exist_ok=True)
            executable.write_bytes(f"synthetic-{role}\n".encode())
            executable.chmod(0o755)
        for model in install_identity.RUNTIME_MODELS:
            runtime = (
                self.prefix / "share" / "sdcc" / "lib" / model / "libsdcc.lib"
            )
            runtime.parent.mkdir(parents=True, exist_ok=True)
            runtime.write_bytes(f"synthetic-{model}\n".encode())
            (runtime.parent / "mcs251.lib").write_bytes(f"port-{model}\n".encode())
        with mock.patch.dict(os.environ, STC32_SOURCE_COMMIT=self.head):
            install_notices.install_notices(self.source, self.prefix)
        if self.host_os == "Windows":
            self._stage_windows_runtime()
        self._write_manifests()

    def _stage_windows_runtime(self, gcc_layout: str = "none") -> Path:
        self.platform = "windows-x86_64"
        self.host_os, self.host_arch, _ = verify_release_assets.PLATFORMS[self.platform]
        components = [
            ("libwinpthread", "14.0.0.r777.g38da246f8-2", "libwinpthread-1.dll", ["COPYING"]),
            ("libiconv", "1.19.1-1", "libiconv-2.dll",
             ["COPYING", "COPYING.LIB", "README", "libcharset/COPYING.LIB"]),
        ]
        if gcc_layout == "legacy":
            components += [
                ("gcc-libs", "16.2.0-3", "libgcc_s_seh-1.dll,libstdc++-6.dll",
                 ["COPYING3", "COPYING.RUNTIME", "COPYING.LIB", "README"]),
                ("zlib", "1.3.2-2", "zlib1.dll", ["LICENSE"]),
            ]
        elif gcc_layout == "split":
            components += [
                ("libgcc", "16.2.0-8", "libgcc_s_seh-1.dll", ["COPYING3", "COPYING.RUNTIME"]),
                ("libstdc++", "16.2.0-8", "libstdc++-6.dll", ["COPYING3", "COPYING.RUNTIME"]),
            ]
        index = self.prefix / "share/openstc32/windows-runtime-components.tsv"
        rows = ["package\tversion\tlicense_directory\tdlls"]
        for name, version, dlls, notices in components:
            rows.append(f"mingw-w64-ucrt-x86_64-{name}\t{version}\t{name}\t{dlls}")
            for dll in dlls.split(","):
                (self.prefix / "bin" / dll).write_bytes(b"synthetic runtime")
            for notice in notices:
                path = index.parent / "licenses/msys2-ucrt64" / name / notice
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"synthetic notice")
        index.write_bytes(("\n".join(rows) + "\n").encode("ascii"))
        return index

    def _write_manifests(self, **overrides) -> None:
        metadata_dir = self.prefix / "share" / "openstc32"
        metadata_dir.mkdir(parents=True, exist_ok=True)
        files = []
        metadata_paths = {
            Path("share/openstc32/toolchain.json"),
            Path("share/openstc32/toolchain-artifacts.json"),
        }
        for path in sorted(self.prefix.rglob("*")):
            if not path.is_file() or path.relative_to(self.prefix) in metadata_paths:
                continue
            data = path.read_bytes()
            files.append(
                {
                    "path": path.relative_to(self.prefix).as_posix(),
                    "size": len(data),
                    "sha256": sha256_bytes(data),
                }
            )
        source_checkout = {
            "repository": install_identity.SOURCE_REPOSITORY,
            "commit": self.head,
            "dirty": False,
            "state_sha256": self.state_sha256,
        }
        compatibility = {
            "abi": {"major": 1, "minor": 0},
            "memory_models": [
                {"model": values["memory_model"],
                 "stack_auto": values["stack_auto"]}
                for values in install_identity.RUNTIME_MODELS.values()
            ],
        }
        identity = {
            "target": "stc32",
            "architecture": "mcs251",
            "chip": "STC32G12K128",
            "host_os": self.host_os,
            "host_arch": self.host_arch,
            "sdcc_version": "synthetic test toolchain",
            "source": {
                "root": dict(source_checkout),
                "upstream": dict(source_checkout),
            },
            "source_commit": self.head,
            "source_dirty": False,
            "source_state_sha256": self.state_sha256,
            "compatibility": compatibility,
            "built_at_utc": "2026-01-01T00:00:00+00:00",
        }
        identity.update(overrides)
        artifact = {
            "schema": install_identity.ARTIFACT_SCHEMA,
            **identity,
            "files": files,
            "files_sha256": install_identity.records_sha256(files),
        }
        artifact_path = metadata_dir / "toolchain-artifacts.json"
        artifact_path.write_text(
            json.dumps(artifact, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        tools = {}
        for role, (name, _arguments, _codes, _marker) in \
                install_identity.TOOL_COMMANDS.items():
            record = install_identity.file_record(
                self.prefix / "bin" / name, self.prefix)
            record["version"] = f"synthetic {role} version"
            tools[role] = record
        runtimes = {}
        for model, attributes in install_identity.RUNTIME_MODELS.items():
            path = self.prefix / "share" / "sdcc" / "lib" / model / "libsdcc.lib"
            runtimes[model] = {
                **attributes,
                **install_identity.file_record(path, self.prefix),
            }
        header_dir = self.prefix / "share/sdcc/include/mcs251"
        header_records = [install_identity.file_record(p, self.prefix)
                          for p in sorted(header_dir.rglob("*")) if p.is_file()]
        toolchain = {
            "schema": install_identity.TOOLCHAIN_SCHEMA,
            **identity,
            "tools": tools,
            "runtimes": runtimes,
            "headers": {
                "root": "share/sdcc/include/mcs251",
                "files": header_records,
                "files_sha256": install_identity.records_sha256(header_records),
            },
            "artifact_manifest": "share/openstc32/toolchain-artifacts.json",
            "artifact_manifest_sha256": hashlib.sha256(
                artifact_path.read_bytes()
            ).hexdigest(),
        }
        (metadata_dir / "toolchain.json").write_text(
            json.dumps(toolchain, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    def _run_packager(self, output: Path | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                str(TOOLS / "package_install.py"),
                str(self.prefix),
                str(output or self.output),
                "--tag",
                "test-release",
                "--platform",
                self.platform,
                "--source-root",
                str(self.source),
            ],
            check=True,
            text=True,
            capture_output=True,
        )

    def _run_verifier(self, commit: str | None = None,
                      require_validation: bool = False) -> subprocess.CompletedProcess[str]:
        command = [
                sys.executable,
                str(TOOLS / "verify_release_assets.py"),
                str(self.output),
                "--tag",
                "test-release",
                "--source-commit",
                commit or self.head,
                "--source-root",
                str(self.source),
                "--platform",
                self.platform,
            ]
        if require_validation:
            command.append("--require-validation")
        return subprocess.run(
            command,
            check=False,
            text=True,
            capture_output=True,
        )

    def _write_validation(self) -> Path:
        stem = f"openstc32-toolchain-test-release-{self.platform}"
        release = json.loads((self.output / f"{stem}.release.json").read_text())
        toolchain = json.loads((self.output / f"{stem}.toolchain.json").read_text())
        validation = {
            "schema": validate_package_install.SCHEMA,
            "roadmap_id": "MT-5D",
            "validated_at_utc": "2026-01-01T00:00:00+00:00",
            "platform": self.platform,
            "package": release["package"],
            "package_sha256": release["package_sha256"],
            "source_commit": self.head,
            "source_state_sha256": release["source_state_sha256"],
            "host": {
                "system": self.host_os,
                "machine": self.host_arch,
                "release": "synthetic-release",
                "version": "synthetic-version",
                "platform": "synthetic-platform",
            },
            "native_compiler": {
                "command": ["<native-compiler>/cc", "--version"],
                "returncode": 0,
                "version": "synthetic native compiler",
            },
            "installed_compiler": {
                "command": ["<unpacked-prefix>/bin/sdcc", "--version"],
                "returncode": 0,
                "version": toolchain["sdcc_version"],
                "sha256": toolchain["tools"]["compiler"]["sha256"],
            },
            "commands": [
                {
                    "name": "installed-compiler-version",
                    "argv": ["<unpacked-prefix>/bin/sdcc", "--version"],
                    "returncode": 0,
                },
                {
                    "name": "native-compiler-version",
                    "argv": ["<native-compiler>/cc", "--version"],
                    "returncode": 0,
                },
                {
                    "name": "compile-clean-room-example",
                    "argv": [
                        "<unpacked-prefix>/bin/sdcc", "-mstc32", "--model-small",
                        "--code-loc", "0xFF0000", "<work-dir>/mt5d_smoke.c",
                        "-o", "<work-dir>/mt5d_smoke.ihx",
                    ],
                    "returncode": 0,
                },
            ],
            "example": {
                "source": "support/stc32/tests/package/mt5d_smoke.c",
                "source_sha256": sha256_bytes(self.example_bytes),
                "output": "<work-dir>/mt5d_smoke.ihx",
                "output_sha256": "2" * 64,
                "code_start": 0xFF0000,
            },
        }
        path = self.output / f"{stem}.validation.json"
        path.write_text(json.dumps(validation), encoding="utf-8")
        return path

    def test_valid_package_and_asset_boundary_failures(self) -> None:
        verified = verify_install.verify(
            self.prefix, self.source, self.host_os, self.host_arch
        )
        artifact = json.loads((
            self.prefix / "share/openstc32/toolchain-artifacts.json"
        ).read_text(encoding="utf-8"))
        self.assertEqual(verified, len(artifact["files"]))
        self._run_packager()
        result = self._run_verifier()
        self.assertEqual(result.returncode, 0, result.stderr)

        unexpected = self.output / "unexpected.bin"
        unexpected.write_bytes(b"stale asset")
        result = self._run_verifier()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("release asset boundary mismatch", result.stderr)
        unexpected.unlink()

        result = self._run_verifier("0" * 40)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("source_commit", result.stderr)

        package = next(
            path
            for path in self.output.iterdir()
            if path.name.endswith((".tar.gz", ".zip"))
        )
        original_package = package.read_bytes()
        package.write_bytes(original_package + b"tampered")
        result = self._run_verifier()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("package digest mismatch", result.stderr)
        package.write_bytes(original_package)

        checksum = next(self.output.glob("*.sha256"))
        original = checksum.read_bytes()
        checksum.write_text("0" * 64 + "  wrong.zip\n", encoding="ascii")
        result = self._run_verifier()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("checksum file mismatch", result.stderr)
        checksum.write_bytes(original)

        checksum.unlink()
        result = self._run_verifier()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing release asset", result.stderr)

    def test_linux_arm64_package_metadata_round_trip(self) -> None:
        self.assertEqual(
            package_install.PLATFORMS["linux-arm64"],
            ("Linux", "aarch64", "tar.gz"),
        )
        self.assertEqual(
            verify_release_assets.PLATFORMS["linux-arm64"],
            ("Linux", "aarch64", ".tar.gz"),
        )
        self.assertEqual(
            PLATFORM_BY_HOST[("Linux", "aarch64")], "linux-arm64"
        )

        self.platform = "linux-arm64"
        self.host_os = "Linux"
        self.host_arch = "aarch64"
        self._write_manifests()
        self._run_packager()
        result = self._run_verifier()
        self.assertEqual(result.returncode, 0, result.stderr)
        package = self.output / (
            "openstc32-toolchain-test-release-linux-arm64.tar.gz"
        )
        self.assertTrue(package.is_file())

    def test_macos_arm64_version_label_matches_package_platform(self) -> None:
        validate_package_install.verify_compiler_platform_marker(
            "SDCC : mcs251 4.6.0 #1 (Mac OS X arm64)", "macos-arm64"
        )
        with self.assertRaisesRegex(
            SystemExit, "does not identify macos-arm64"
        ):
            validate_package_install.verify_compiler_platform_marker(
                "SDCC : mcs251 4.6.0 #1 (Mac OS X ppc)", "macos-arm64"
            )
        validate_package_install.verify_compiler_platform_marker(
            "SDCC : mcs251 4.6.0 #1 (Linux)", "linux-arm64"
        )

    def test_package_is_deterministic_and_rejects_build_paths(self) -> None:
        self._run_packager()
        second = self.root / "dist-second"
        self._run_packager(second)
        first_package = next(self.output.glob("*.tar.gz"), None) or next(
            self.output.glob("*.zip"))
        second_package = second / first_package.name
        self.assertEqual(first_package.read_bytes(), second_package.read_bytes())

        members = verify_release_assets.read_archive(first_package)
        executables = validate_package_install.executable_members(first_package)
        self.assertIn(PurePosixPath("bin/sdcc"), executables)
        validate_package_install.verify_package_hygiene(members, [str(self.source)])
        polluted = dict(members)
        polluted[PurePosixPath("bin/polluted")] = str(self.source).encode()
        with self.assertRaisesRegex(SystemExit, "absolute build path"):
            validate_package_install.verify_package_hygiene(
                polluted, [str(self.source)])
        polluted = dict(members)
        polluted[PurePosixPath("share/openstc32/build.log")] = b"log"
        with self.assertRaisesRegex(SystemExit, "temporary file"):
            validate_package_install.verify_package_hygiene(polluted, [])
        polluted = dict(members)
        polluted[PurePosixPath("lib/stale.la")] = b"libdir='/tmp/stale'"
        with self.assertRaisesRegex(SystemExit, "build metadata"):
            validate_package_install.verify_package_hygiene(polluted, [])

    def test_validation_sidecar_is_required_and_bound(self) -> None:
        self._run_packager()
        missing = self._run_verifier(require_validation=True)
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("cannot read JSON", missing.stderr)

        validation_path = self._write_validation()
        valid = self._run_verifier(require_validation=True)
        self.assertEqual(valid.returncode, 0, valid.stderr)

        validation = json.loads(validation_path.read_text())
        validation["commands"][2]["returncode"] = 1
        validation_path.write_text(json.dumps(validation), encoding="utf-8")
        failed = self._run_verifier(require_validation=True)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("failed package command evidence", failed.stderr)

        validation["commands"][2]["returncode"] = 0
        validation["commands"][2]["argv"][0] = "/tmp/stale/sdcc"
        validation_path.write_text(json.dumps(validation), encoding="utf-8")
        failed = self._run_verifier(require_validation=True)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("absolute path in package command evidence", failed.stderr)

        validation = json.loads(validation_path.read_text())
        validation["commands"][2]["argv"][0] = (
            validation["commands"][0]["argv"][0])
        validation["commands"][2]["argv"][1] = "-mmcs51"
        validation_path.write_text(json.dumps(validation), encoding="utf-8")
        failed = self._run_verifier(require_validation=True)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("unexpected clean-room compile command", failed.stderr)

    def _assert_install_and_archive_reject(self, diagnostic: str) -> None:
        with self.subTest(gate="install"), self.assertRaisesRegex(SystemExit, diagnostic):
            verify_install.verify(self.prefix, self.source)
        self._package_without_install_check()
        with self.subTest(gate="archive"):
            result = self._run_verifier()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(diagnostic, result.stderr)

    @staticmethod
    def _replace_field(data, key, value):
        for part in key[:-1]:
            data = data[part]
        data[key[-1]] = value

    def test_duplicate_keys_in_install_manifests_and_archive(self) -> None:
        tool = self.prefix / install_identity.TOOLCHAIN_MANIFEST
        artifacts = self.prefix / install_identity.ARTIFACT_MANIFEST
        for path in (tool, artifacts):
            with self.subTest(file=path.name):
                self._write_manifests()
                text = path.read_text(encoding="utf-8")
                self.assertEqual(text.count('"major": 1'), 1)
                path.write_text(text.replace('"major": 1', '"major": 2, "major": 1'),
                                encoding="utf-8")
                if path == artifacts:
                    data = json.loads(tool.read_bytes())
                    data["artifact_manifest_sha256"] = sha256_bytes(path.read_bytes())
                    tool.write_text(json.dumps(data), encoding="utf-8")
                self._assert_install_and_archive_reject("duplicate JSON key")

    def test_duplicate_headers_rejected_with_updated_digest(self) -> None:
        path = self.prefix / install_identity.TOOLCHAIN_MANIFEST
        data = json.loads(path.read_bytes())
        headers = data["headers"]
        headers["files"].append(dict(headers["files"][0]))
        headers["files_sha256"] = install_identity.records_sha256(headers["files"])
        path.write_text(json.dumps(data), encoding="utf-8")
        self._assert_install_and_archive_reject("duplicate header")

    def test_ambiguous_release_and_receipt_are_rejected(self) -> None:
        self._run_packager()
        receipt = self._write_validation()
        release = next(self.output.glob("*.release.json"))
        self.assertEqual(self._run_verifier(require_validation=True).returncode, 0)
        for path in (release, receipt):
            with self.subTest(file=path.name):
                original = path.read_bytes()
                self.assertTrue(original.startswith(b"{"))
                path.write_bytes(b'{"source_commit":"wrong",' + original[1:])
                result = self._run_verifier(require_validation=True)
                path.write_bytes(original)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("duplicate JSON key", result.stderr)

    def test_manifest_value_types_in_both_gates(self) -> None:
        path = self.prefix / install_identity.TOOLCHAIN_MANIFEST
        size = (self.prefix / "bin/sdcc").stat().st_size
        for key, value, diagnostic in (
            (("compatibility", "abi", "major"), True, "incompatible ABI"),
            (("compatibility", "abi", "minor"), 0.0, "incompatible ABI"),
            (("compatibility", "memory_models", 0, "stack_auto"), 0, "incompatible ABI"),
            (("source", "upstream", "dirty"), 0, "source root/upstream"),
            (("runtimes", "mcs251-small", "stack_auto"), 0, "runtime compatibility mismatch"),
            (("tools", "compiler", "size"), float(size), "compiler tool mismatch"),
        ):
            with self.subTest(key=key):
                self._write_manifests()
                data = json.loads(path.read_bytes())
                self._replace_field(data, key, value)
                if key[0] in ("compatibility", "source"):
                    # Two identical malformed manifests must not validate one another.
                    self._write_manifests(**{key[0]: data[key[0]]})
                else:
                    path.write_text(json.dumps(data), encoding="utf-8")
                self._assert_install_and_archive_reject(diagnostic)

    def test_artifact_types_checked_even_with_recomputed_digests(self) -> None:
        path = self.prefix / install_identity.TOOLCHAIN_MANIFEST
        sidecar = self.prefix / install_identity.ARTIFACT_MANIFEST
        for diagnostic in ("manifest pair mismatch", "artifact mismatch"):
            with self.subTest(diagnostic=diagnostic):
                self._write_manifests()
                tool = json.loads(path.read_bytes())
                artifact = json.loads(sidecar.read_bytes())
                if diagnostic == "manifest pair mismatch":
                    artifact["compatibility"]["abi"]["major"] = True
                else:
                    entry = artifact["files"][0]
                    entry["size"] = float(entry["size"])
                    artifact["files_sha256"] = install_identity.records_sha256(artifact["files"])
                sidecar.write_text(json.dumps(artifact), encoding="utf-8")
                tool["artifact_manifest_sha256"] = sha256_bytes(sidecar.read_bytes())
                path.write_text(json.dumps(tool), encoding="utf-8")
                self._assert_install_and_archive_reject(diagnostic)

    def test_typed_release_and_validation_sidecars(self) -> None:
        self._run_packager()
        release_path = next(self.output.glob("*.release.json"))
        original = release_path.read_bytes()
        release = json.loads(original)
        release["compatibility"]["abi"]["major"] = True
        release_path.write_text(json.dumps(release), encoding="utf-8")
        with self.subTest(field="release ABI"):
            result = self._run_verifier()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("release compatibility mismatch", result.stderr)
        release_path.write_bytes(original)

        path = self._write_validation()
        original = path.read_bytes()
        accepted = self._run_verifier(require_validation=True)
        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        for key, value, diagnostic in (
            (("installed_compiler", "returncode"), False, "invalid installed compiler evidence"),
            (("native_compiler", "returncode"), 0.0, "invalid native compiler evidence"),
            (("commands", 2, "returncode"), False, "failed package command evidence"),
            (("example", "code_start"), float(0xFF0000), "invalid package example evidence"),
        ):
            with self.subTest(key=key):
                validation = json.loads(original)
                self._replace_field(validation, key, value)
                path.write_text(json.dumps(validation), encoding="utf-8")
                result = self._run_verifier(require_validation=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(diagnostic, result.stderr)

    def test_epoch_must_be_integer_commit_time(self) -> None:
        self._run_packager()
        path = next(self.output.glob("*.release.json"))
        release = json.loads(path.read_bytes())
        epoch = release.pop("source_date_epoch")
        for value in (None, epoch + 1, float(epoch), str(epoch), True):
            with self.subTest(epoch=value):
                if value is not None:
                    release["source_date_epoch"] = value
                path.write_text(json.dumps(release), encoding="utf-8")
                result = self._run_verifier()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("source_date_epoch", result.stderr)

    def test_archive_requires_canonical_identity(self) -> None:
        for field in ("target", "architecture", "chip", "source_state_sha256"):
            with self.subTest(field=field):
                if field == "source_state_sha256":
                    self.state_sha256 = "0" * 64
                    self._write_manifests()
                else:
                    self._write_manifests(**{field: "other"})
                # An independent producer can write two matching wrong manifests.
                self._package_without_install_check()
                result = self._run_verifier()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(field, result.stderr)

    def test_validation_uses_archived_example_and_epoch(self) -> None:
        self._run_packager()
        path = self._write_validation()
        self.example.write_bytes(b"void main(void) { /* changed */ }\n")
        subprocess.run(["git", "commit", "-qm", "change smoke example", "--",
                        "support/stc32/tests/package/mt5d_smoke.c"],
                       env=dict(os.environ, GIT_COMMITTER_DATE="2001-01-01T00:00:00Z"),
                       cwd=self.source, check=True)
        result = self._run_verifier(require_validation=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        validation = json.loads(path.read_bytes())
        for other in (self.example, STC32_ROOT / "tests/package/mt5d_smoke.c"):
            with self.subTest(other=other):
                validation["example"]["source_sha256"] = sha256_bytes(other.read_bytes())
                path.write_text(json.dumps(validation), encoding="utf-8")
                result = self._run_verifier(require_validation=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("invalid package example evidence", result.stderr)

    def test_missing_committed_example_is_rejected(self) -> None:
        self.example.unlink()
        self._check_invalid_example()

    def test_empty_committed_example_is_rejected(self) -> None:
        self.example.write_bytes(b"")
        self._check_invalid_example()

    def _check_invalid_example(self) -> None:
        subprocess.run(["git", "commit", "-qm", "invalidate smoke example", "--",
                        "support/stc32/tests/package/mt5d_smoke.c"],
                       cwd=self.source, check=True)
        self.head, self.state_sha256, _ = verify_install.source_state(self.source)
        source_note = self.notices / "SOURCE.txt"
        payload = install_identity.notice_payload(self.source, self.head)
        source_note.write_bytes(payload[source_note.relative_to(self.prefix).as_posix()])
        self._write_manifests()
        self._run_packager()
        with self.assertRaisesRegex(SystemExit, "mt5d_smoke.c"):
            validate_package_install.validate(
                self.output, "test-release", self.head, self.platform,
                "cc", [], self.output / "unused.json", self.source)
        # Even a receipt matching the verifier's local example must fail.
        self.example_bytes = (STC32_ROOT / "tests/package/mt5d_smoke.c").read_bytes()
        self._write_validation()
        result = self._run_verifier(require_validation=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("mt5d_smoke.c", result.stderr)

    def test_package_smoke_ihex_parser_is_fail_closed(self) -> None:
        path = self.root / "sample.ihx"
        path.write_text(":0200000400FFFB\n:010000005AA5\n:00000001FF\n")
        self.assertEqual(validate_package_install.parse_ihex_start(path), 0xFF0000)
        path.write_text(":0200000400FFFB\n:010000005AA4\n:00000001FF\n")
        with self.assertRaisesRegex(SystemExit, "invalid IHX record"):
            validate_package_install.parse_ihex_start(path)

    def test_generator_writes_v2_complete_identity(self) -> None:
        metadata = self.prefix / "share" / "openstc32"
        for name in ("toolchain.json", "toolchain-artifacts.json"):
            (metadata / name).unlink()

        def fake_tool_record(prefix, name, _arguments, _codes, _marker):
            record = install_identity.file_record(prefix / "bin" / name, prefix)
            record["version"] = f"synthetic {name} version"
            return record

        with mock.patch.dict(
                os.environ, {"STC32_SOURCE_COMMIT": self.head,
                             "SOURCE_DATE_EPOCH": "1"}), \
                mock.patch.object(install_identity, "source_epoch", return_value=1767225600), \
                mock.patch.object(
                    install_identity, "tool_record", side_effect=fake_tool_record):
            manifest_path, artifact_path, count = install_identity.build_manifests(
                self.source, self.prefix, source_timestamp=True)
        toolchain = json.loads(manifest_path.read_text(encoding="utf-8"))
        artifacts = json.loads(artifact_path.read_text(encoding="utf-8"))
        self.assertEqual(toolchain["schema"], install_identity.TOOLCHAIN_SCHEMA)
        self.assertEqual(artifacts["schema"], install_identity.ARTIFACT_SCHEMA)
        self.assertEqual(set(toolchain["tools"]), set(install_identity.TOOL_COMMANDS))
        self.assertEqual(set(toolchain["runtimes"]), set(install_identity.RUNTIME_MODELS))
        self.assertEqual(toolchain["source"]["root"], toolchain["source"]["upstream"])
        self.assertFalse(toolchain["source_dirty"])
        self.assertEqual(toolchain["built_at_utc"], "2026-01-01T00:00:00+00:00")
        self.assertEqual(artifacts["built_at_utc"], toolchain["built_at_utc"])
        self.assertEqual(count, len(artifacts["files"]))

    def test_install_requires_original_mcs251_sources(self) -> None:
        # A fresh manifest can faithfully describe an incomplete installation.
        for path in sorted(self.installed_asm.glob("*.asm")):
            original = path.read_bytes()
            for replacement in (None, b"; same name, different port\n"):
                with self.subTest(source=path.name, missing=replacement is None):
                    if replacement is None:
                        path.unlink()
                    else:
                        path.write_bytes(replacement)
                    self._write_manifests()
                    with self.assertRaisesRegex(SystemExit, "MCS-251 runtime source"):
                        verify_install.verify(self.prefix, self.source)
                    path.write_bytes(original)

    def test_archive_checks_declared_revision(self) -> None:
        self._run_packager()
        (self.source / "device/lib/mcs251/crtxinit.asm").write_bytes(b"; newer revision\n")
        subprocess.run(["git", "commit", "-qm", "newer source", "--",
                        "device/lib/mcs251/crtxinit.asm"], cwd=self.source, check=True)
        result = self._run_verifier()
        self.assertEqual(result.returncode, 0, result.stderr)
        empty = self.root / "empty-repository"
        subprocess.run(["git", "init", "-q", str(empty)], check=True)
        with self.assertRaisesRegex(SystemExit, "cannot read MCS-251 runtime source"):
            verify_release_assets.verify_platform(
                self.output, "test-release", self.head, self.platform,
                empty,
            )

    def test_tree_is_not_a_source_commit(self) -> None:
        tree = subprocess.check_output(
            ["git", "write-tree"], cwd=self.source, text=True).strip()
        files = json.loads((self.prefix / install_identity.ARTIFACT_MANIFEST).read_text())
        for value in (tree, "HEAD"):
            with self.subTest(value=value), self.assertRaisesRegex(
                    SystemExit, "invalid MCS-251 source commit"):
                install_identity.verify_runtime_payload(files["files"], self.source, value)

    def test_native_validation_uses_explicit_source_repository(self) -> None:
        self._run_packager()
        argv = ["validate_package_install.py", str(self.output), "--tag", "test-release",
                "--platform", self.platform, "--source-commit", self.head,
                "--source-root", str(self.source)]
        # Stop after the real archive check, before executing any synthetic tools.
        with mock.patch.object(sys, "argv", argv), mock.patch.object(
                validate_package_install, "verify_package_hygiene",
                side_effect=SystemExit("archive verified")):
            with self.assertRaisesRegex(SystemExit, "archive verified"):
                validate_package_install.main()
        with self.assertRaisesRegex(SystemExit, "full 40-character"):
            verify_release_assets.verify_platform(
                self.output, "test-release", "HEAD", self.platform, self.source)

    def test_both_gates_require_each_port_library(self) -> None:
        for model in install_identity.RUNTIME_MODELS:
            path = self.prefix / "share/sdcc/lib" / model / "mcs251.lib"
            for data in (None, b""):
                with self.subTest(model=model, missing=data is None):
                    self._check_reindexed_file(path, data, "MCS-251 runtime library")

    def test_archive_requires_original_port_sources(self) -> None:
        for path in sorted(self.installed_asm.glob("*.asm")):
            for data in (None, b"; same filename from another port\n"):
                with self.subTest(name=path.name, missing=data is None):
                    self._check_reindexed_file(path, data, "MCS-251 runtime source")

    def test_distribution_notices_match_committed_bytes(self) -> None:
        self.assertEqual({p.relative_to(self.notices).as_posix()
                          for p in self.notices.rglob("*") if p.is_file()},
                         {*self.notice_names, "SOURCE.txt"})
        for name in self.notice_names:
            self.assertEqual((self.notices / name).read_bytes(), f"committed {name}\n".encode())
        source_txt = (self.notices / "SOURCE.txt").read_text(encoding="ascii")
        self.assertIn(f"https://github.com/erhao007/sdcc-upstream/tree/{self.head}",
                      source_txt)
        self.assertIn("sdas/COPYING3", source_txt)
        self.assertIn("doc/stc32/MAINTAINER_RELEASE_SIGNOFF.md", source_txt)
        self.assertIn("share/openstc32/windows-runtime-components.tsv", source_txt)
        verify_install.verify(self.prefix, self.source)
        self._run_packager()
        self._write_validation()
        (self.source / "LICENSE").write_bytes(b"newer revision\n")
        subprocess.run(["git", "commit", "-qm", "new notice", "--", "LICENSE"],
                       cwd=self.source, check=True)
        result = self._run_verifier(require_validation=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_both_gates_reject_reindexed_notices(self) -> None:
        for name in (*self.notice_names, "SOURCE.txt"):
            path = self.notices / name
            for data in (None, b"substitute\n"):
                with self.subTest(name=name, missing=data is None):
                    self._check_reindexed_file(path, data, "distribution file")

    def _check_windows_runtime_package(self, gcc_layout: str) -> None:
        self._stage_windows_runtime(gcc_layout)
        self._write_manifests()
        self._run_packager()
        self._write_validation()
        result = self._run_verifier(require_validation=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_windows_runtime_legacy_package(self) -> None:
        self._check_windows_runtime_package("legacy")

    def test_windows_runtime_split_package(self) -> None:
        self._check_windows_runtime_package("split")

    def test_windows_runtime_owner_and_notice_boundaries(self) -> None:
        index = self._stage_windows_runtime("legacy")
        members = {PurePosixPath(p.relative_to(self.prefix).as_posix()): p.read_bytes()
                   for p in self.prefix.rglob("*") if p.is_file()}
        licenses = PurePosixPath("share/openstc32/licenses/msys2-ucrt64")
        # The producer copies complete license directories, including extra notices.
        members[licenses / "libiconv/NEWS"] = b"additional upstream notice"
        index_path = PurePosixPath(index.relative_to(self.prefix).as_posix())
        members[index_path] = index.read_bytes().replace(b"\n", b"\r\n")
        install_identity.verify_windows_runtime(members)
        for path in (licenses / "libgcc/COPYING3", licenses / "gcc-libs/copying3",
                     PurePosixPath("bin/LIBGCC_S_SEH-1.DLL"),
                     PurePosixPath("share/openstc32/WINDOWS-runtime-components.tsv")):
            with self.subTest(path=path), self.assertRaisesRegex(SystemExit, "Windows runtime"):
                install_identity.verify_windows_runtime({**members, path: b"unlisted"})
        for value in (b" ", b"\n"):
            with self.subTest(value=value), self.assertRaisesRegex(SystemExit, "Windows runtime"):
                install_identity.verify_windows_runtime({**members, licenses / "gcc-libs/README": value})

    def test_both_gates_reject_reindexed_windows_runtime(self) -> None:
        index = self._stage_windows_runtime("split")
        rows = index.read_bytes()
        for bad in (None, b"broken\n", b"\xff", rows.split(b"\n")[0] + b"\n",
                    rows + rows.splitlines(keepends=True)[1],
                    rows.replace(b"\t16.2.0-8\t", b"\t\t"),
                    rows.replace(b"\tlibgcc\t", b"\t../libgcc\t"),
                    rows.replace(b"x86_64-libgcc", b"x86_64-libstdc++"),
                    rows.replace(b"libstdc++-6.dll", b"libgcc_s_seh-1.dll"),
                    rows.replace(b"libgcc_s_seh-1.dll", b"libgcc_s_seh-1.dll,libgcc_s_seh-1.dll"),
                    b"\n".join(rows.splitlines()[:-1]) + b"\n"):
            with self.subTest(tsv=bad):
                self._check_reindexed_file(index, bad, "Windows runtime")
        licenses = "share/openstc32/licenses/msys2-ucrt64"
        for name in ("bin/libgcc_s_seh-1.dll", f"{licenses}/libgcc/COPYING.RUNTIME",
                     f"{licenses}/libiconv/libcharset/COPYING.LIB"):
            for bad in (None, b""):
                with self.subTest(name=name, bad=bad):
                    self._check_reindexed_file(self.prefix / name, bad, "Windows runtime")
        extra = self.prefix / "bin/extra.DLL"
        extra.write_bytes(b"unknown")
        self._check_reindexed_file(extra, b"unknown", "Windows runtime")

    def test_both_gates_reject_reindexed_port_inputs(self) -> None:
        for path in self.port_files:
            cases = (b"substitute\n",) if path.name == "stc32g12k128.h" else (None, b"substitute\n")
            for data in cases:
                with self.subTest(name=path.name, missing=data is None):
                    self._check_reindexed_file(path, data, "distribution file")

    def test_both_gates_require_device_header_even_with_another_header(self) -> None:
        directory = self.prefix / "share/sdcc/include/mcs251"
        (directory / "other.h").write_bytes(b"another device\n")
        self._check_reindexed_file(directory / "stc32g12k128.h", None,
                                   "distribution file")

    def test_notice_subtree_excludes_untracked_or_shadow_entries(self) -> None:
        extra = self.notices / "additional.txt"
        extra.write_bytes(b"unexpected\n")
        self._check_reindexed_file(extra, b"unexpected\n", "unexpected SDCC notice")
        extra.unlink()
        artifact = json.loads((self.prefix / install_identity.ARTIFACT_MANIFEST).read_bytes())
        entry = next(r for r in artifact["files"] if r["path"].endswith("additional.txt"))
        entry["path"] = "share/OpenSTC32/licenses/sdcc/license"
        with self.assertRaisesRegex(SystemExit, "unexpected SDCC notice"):
            install_identity.verify_distribution_payload(artifact["files"], self.source, self.head)

    def test_notice_check_precedes_native_extraction(self) -> None:
        (self.notices / "LICENSE").unlink()
        self._write_manifests()
        self._package_without_install_check()
        output = self.output / "unexpected.json"
        with mock.patch.object(validate_package_install, "extract_members") as extract:
            with self.assertRaisesRegex(SystemExit, "distribution file: .*LICENSE"):
                validate_package_install.validate(
                    self.output, "test-release", self.head, self.platform,
                    "cc", [], output, self.source)
            extract.assert_not_called()
        self.assertFalse(output.exists())

    def test_notice_installer_rejects_redirected_parent(self) -> None:
        prefix = self.root / "fresh"
        prefix.mkdir()
        outside = self.root / "outside"
        outside.mkdir()
        parent = prefix / "share"
        if os.name == "nt":
            # UCRT64 pathlib can emit forward slashes, which mklink reads as switches.
            paths = [str(p).replace("/", "\\") for p in (parent, outside)]
            subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", *paths],
                           check=True, capture_output=True)
        else:
            parent.symlink_to(outside, target_is_directory=True)
        with mock.patch.dict(os.environ, STC32_SOURCE_COMMIT=self.head):
            with self.assertRaisesRegex(SystemExit, "unsafe notice directory"):
                install_notices.install_notices(self.source, prefix)
        self.assertEqual(list(outside.iterdir()), [])

    def test_notice_installer_rejects_existing_tree_and_wrong_source(self) -> None:
        marker = self.notices / "LICENSE"
        marker.write_bytes(b"existing\n")
        with mock.patch.dict(os.environ, STC32_SOURCE_COMMIT=self.head):
            with self.assertRaises(FileExistsError):
                install_notices.install_notices(self.source, self.prefix)
        self.assertEqual(marker.read_bytes(), b"existing\n")
        with mock.patch.dict(os.environ, STC32_SOURCE_COMMIT="f" * 40):
            with self.assertRaisesRegex(SystemExit, "notice source HEAD"):
                install_notices.install_notices(self.source, self.root)
        self.assertFalse((self.root / "share").exists())

    def test_notice_installer_rejects_committed_link_without_following_it(self) -> None:
        # Set the Git mode directly. No symlink privilege is required on Windows.
        name = "doc/stc32/MAINTAINER_RELEASE_SIGNOFF.md"
        blob = subprocess.check_output(
            ["git", "hash-object", "-w", "--stdin"], input=b"another.md", cwd=self.source,
        ).decode("ascii").strip()
        subprocess.run(["git", "update-index", "--cacheinfo", f"120000,{blob},{name}"],
                       cwd=self.source, check=True)
        subprocess.run(["git", "commit", "-qm", "linked notice"], cwd=self.source, check=True)
        with mock.patch.dict(os.environ, STC32_SOURCE_COMMIT=""):
            with self.assertRaisesRegex(SystemExit, "SDCC notice.*regular"):
                install_notices.install_notices(self.source, self.root)
        self.assertFalse((self.root / "share").exists())
        # Verification of an older commit must use its own tree.
        self.assertEqual(install_identity.notice_payload(self.source, self.head)[
            f"{install_identity.NOTICE_ROOT}/{name}"], f"committed {name}\n".encode())

    def test_notice_installer_uses_git_and_rejects_missing_or_blank_inputs(self) -> None:
        prefix = self.root / "fresh"
        prefix.mkdir()
        license_file = self.source / "LICENSE"
        license_file.write_bytes(b" \n")
        with mock.patch.dict(os.environ, STC32_SOURCE_COMMIT=self.head):
            install_notices.install_notices(self.source, prefix)
        self.assertEqual((prefix / install_identity.NOTICE_ROOT / "LICENSE").read_bytes(),
                         b"committed LICENSE\n")
        for case in ("blank", "missing"):
            if case == "missing":
                license_file.unlink()
            subprocess.run(["git", "commit", "-qm", case, "--", "LICENSE"],
                           cwd=self.source, check=True)
            with self.subTest(case=case), mock.patch.dict(os.environ, STC32_SOURCE_COMMIT=""):
                with self.assertRaisesRegex(SystemExit, "SDCC notice"):
                    install_notices.install_notices(self.source, self.root)
                self.assertFalse((self.root / "share").exists())

    def _package_without_install_check(self) -> None:
        argv = ["package_install.py", str(self.prefix), str(self.output),
                "--tag", "test-release", "--platform", self.platform,
                "--source-root", str(self.source)]
        with mock.patch.object(sys, "argv", argv), mock.patch.object(
                package_install, "verify"):
            package_install.main()

    def _check_reindexed_file(self, path: Path, data: bytes | None,
                                  diagnostic: str) -> None:
        original = path.read_bytes()
        try:
            if data is None:
                path.unlink()
            else:
                path.write_bytes(data)
            self._write_manifests()
            # Model an incomplete producer independently of the install gate.
            self._package_without_install_check()
            self._write_validation()
            result = self._run_verifier(require_validation=True)
            with self.subTest(gate="archive"):
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(diagnostic, result.stderr)
            with self.subTest(gate="install"), self.assertRaisesRegex(
                    SystemExit, diagnostic):
                verify_install.verify(self.prefix, self.source)
        finally:
            path.write_bytes(original)

    def test_install_rejects_extra_dirty_and_unsafe_paths(self) -> None:
        extra = self.prefix / "unlisted.bin"
        extra.write_bytes(b"not in manifest")
        with self.assertRaisesRegex(SystemExit, "artifact coverage mismatch"):
            verify_install.verify(self.prefix, self.source)
        extra.unlink()

        (self.source / "untracked.txt").write_text("dirty\n", encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "current source tree is dirty"):
            verify_install.verify(self.prefix, self.source)
        (self.source / "untracked.txt").unlink()

        executable = self.prefix / "bin" / "sdcc"
        original = executable.read_bytes()
        executable.write_bytes(original + b"tampered")
        with self.assertRaisesRegex(SystemExit, "artifact mismatch"):
            verify_install.verify(self.prefix, self.source)
        executable.write_bytes(original)

        with self.assertRaisesRegex(SystemExit, "unexpected host OS"):
            verify_install.verify(self.prefix, self.source, "WrongOS", self.host_arch)

        artifact_path = self.prefix / "share/openstc32/toolchain-artifacts.json"
        artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
        artifact["files"][0]["path"] = "..\\escape.exe"
        artifact_path.write_text(json.dumps(artifact), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "unsafe artifact path"):
            verify_install.verify(self.prefix, self.source)

    def test_install_rejects_legacy_missing_and_incompatible_identity(self) -> None:
        metadata = self.prefix / "share" / "openstc32"
        toolchain_path = metadata / "toolchain.json"
        artifact_path = metadata / "toolchain-artifacts.json"

        toolchain = json.loads(toolchain_path.read_text(encoding="utf-8"))
        toolchain["schema"] = 1
        toolchain_path.write_text(json.dumps(toolchain), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "unsupported toolchain manifest schema"):
            verify_install.verify(self.prefix, self.source)

        self._write_manifests()
        toolchain = json.loads(toolchain_path.read_text(encoding="utf-8"))
        toolchain["tools"].pop("linker")
        toolchain_path.write_text(json.dumps(toolchain), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "incomplete host-tool identity"):
            verify_install.verify(self.prefix, self.source)

        self._write_manifests()
        toolchain = json.loads(toolchain_path.read_text(encoding="utf-8"))
        artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
        toolchain["compatibility"]["abi"]["major"] = 2
        artifact["compatibility"]["abi"]["major"] = 2
        toolchain_path.write_text(json.dumps(toolchain), encoding="utf-8")
        artifact_path.write_text(json.dumps(artifact), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "incompatible ABI"):
            verify_install.verify(self.prefix, self.source)

        self._write_manifests()
        artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
        artifact["files_sha256"] = "0" * 64
        artifact_path.write_text(json.dumps(artifact), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "artifact file-set digest mismatch"):
            verify_install.verify(self.prefix, self.source)

    def test_archive_reader_rejects_unsafe_and_special_members(self) -> None:
        tar_path = self.root / "unsafe.tar.gz"
        with tarfile.open(tar_path, "w:gz") as archive:
            info = tarfile.TarInfo("../escape")
            info.size = 1
            archive.addfile(info, io.BytesIO(b"x"))
        with self.assertRaisesRegex(SystemExit, "unsafe archive member"):
            verify_release_assets.read_archive(tar_path)

        with tarfile.open(tar_path, "w:gz") as archive:
            info = tarfile.TarInfo("link")
            info.type = tarfile.SYMTYPE
            info.linkname = "target"
            archive.addfile(info)
        with self.assertRaisesRegex(SystemExit, "non-file archive member"):
            verify_release_assets.read_archive(tar_path)

        with tarfile.open(tar_path, "w:gz") as archive:
            for content in (b"a", b"b"):
                info = tarfile.TarInfo("duplicate")
                info.size = 1
                archive.addfile(info, io.BytesIO(content))
        with self.assertRaisesRegex(SystemExit, "duplicate archive member"):
            verify_release_assets.read_archive(tar_path)

        zip_path = self.root / "unsafe.zip"
        with zipfile.ZipFile(zip_path, "w") as archive:
            info = zipfile.ZipInfo("link")
            info.create_system = 3
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            archive.writestr(info, "target")
        with self.assertRaisesRegex(SystemExit, "non-file archive member"):
            verify_release_assets.read_archive(zip_path)

        with zipfile.ZipFile(zip_path, "w") as archive:
            info = zipfile.ZipInfo("C:\\escape.exe")
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            archive.writestr(info, b"x")
        with self.assertRaisesRegex(SystemExit, "unsafe archive member"):
            verify_release_assets.read_archive(zip_path)

        regular_zip = self.root / "regular.zip"
        package_install.write_zip(self.prefix, regular_zip, 315532800)
        regular_members = verify_release_assets.read_archive(regular_zip)
        self.assertIn(PurePosixPath("bin/sdcc"), regular_members)

    def test_hardlinks_are_expanded_and_release_workflow_is_immutable(self) -> None:
        executable = self.prefix / "bin" / "sdcc"
        alias = self.prefix / "bin" / "sdar"
        try:
            os.link(executable, alias)
        except OSError as exc:
            self.skipTest(f"hard links unavailable: {exc}")
        self._write_manifests()
        self._run_packager()
        package = next(
            path
            for path in self.output.iterdir()
            if path.name.endswith((".tar.gz", ".zip"))
        )
        members = verify_release_assets.read_archive(package)
        self.assertEqual(
            members[PurePosixPath("bin/sdcc")], members[PurePosixPath("bin/sdar")]
        )

        workflow = (REPOSITORY / ".github/workflows/release.yml").read_text(
            encoding="utf-8"
        )
        windows_job = workflow.split("  windows-package:", 1)[1].split(
            "  publish-release:", 1
        )[0]
        self.assertIn("timeout-minutes: 360", windows_job)
        self.assertNotIn("gh release upload", workflow)
        self.assertIn("validate_package_install.py", workflow)
        self.assertIn("--require-validation", workflow)
        self.assertIn("platform: linux-arm64", workflow)
        self.assertIn("runner: ubuntu-24.04-arm", workflow)
        publish_job = workflow.split("  publish-release:", 1)[1]
        guard = "python3 support/stc32/tools/check_release_target.py"
        self.assertLess(publish_job.index(guard), publish_job.index("gh release create"))
        self.assertIn("--verify-tag", publish_job)
        self.assertIn("--platform linux-arm64", publish_job)
        for name in ("ci.yml", "platforms.yml"):
            branch_workflow = (REPOSITORY / ".github/workflows" / name).read_text(
                encoding="utf-8"
            )
            self.assertIn("validate_package_install.py", branch_workflow)
            self.assertIn("--require-validation", branch_workflow)
            self.assertIn('--forbid-path "$PREFIX"', branch_workflow)
            self.assertIn('--forbid-path "$RUNNER_TEMP"', branch_workflow)
        platform_workflow = (
            REPOSITORY / ".github/workflows/platforms.yml"
        ).read_text(encoding="utf-8")
        self.assertIn("  linux-arm64:", platform_workflow)
        self.assertIn("needs: [linux-arm64, macos-arm64, windows-x86_64]",
                      platform_workflow)

        build_script = (
            REPOSITORY / "support/stc32/scripts/build-toolchain.sh"
        ).read_text(encoding="utf-8")
        self.assertIn('CONFIGURE_PREFIX="/opt/openstc32"', build_script)
        self.assertIn('CONFIGURE_POLICY="relocatable-v2-disable-nls-zstd"',
                      build_script)
        self.assertIn('--prefix="$CONFIGURE_PREFIX"', build_script)
        self.assertIn('--disable-nls', build_script)
        self.assertIn('--without-zstd', build_script)
        self.assertIn('install DESTDIR="$INSTALL_STAGE"', build_script)
        self.assertIn('cpp_configargs="$BUILD_DIR/support/cpp/gcc/configargs.h"',
                      build_script)
        self.assertIn('sanitize_generated_paths.py', build_script)
        self.assertIn('source "$SUPPORT_ROOT/scripts/host-path-maps.sh"', build_script)
        self.assertIn('host_path_args+=("--host-prefix=$host_path_root")', build_script)
        self.assertIn('check_install_hygiene.py', build_script)
        self.assertLess(build_script.index('install_notices.py'),
                        build_script.index('check_install_hygiene.py'))
        self.assertLess(build_script.index('post-install'),
                        build_script.index('check_install_hygiene.py'))
        self.assertLess(build_script.index('check_install_hygiene.py'),
                        build_script.index('install_identity.py'))
        for generated_name in ("SDCCy.c", "SDCCy.h", "SDCClex.c"):
            self.assertIn(f'"$BUILD_DIR/src/{generated_name}"', build_script)
        self.assertIn('make -C "$BUILD_DIR/src" -j"$JOBS"', build_script)
        src_rebuild = build_script.index('make -C "$BUILD_DIR/src" -j"$JOBS"')
        self.assertLess(build_script.index("unset COMPILER_PATH"), src_rebuild)
        self.assertGreater(
            build_script.index('export COMPILER_PATH="$saved_compiler_path"'),
            src_rebuild,
        )
        self.assertLess(
            build_script.index("sanitize_generated_paths.py"),
            build_script.index("model-mcs251"),
        )
        self.assertIn('if [[ "${CFLAGS+x}" == x ]]; then', build_script)
        self.assertIn('host_cflags="-g -O2"', build_script)
        self.assertIn('host_cxxflags="-g -O2"', build_script)
        path_maps = (REPOSITORY / "support/stc32/scripts/host-path-maps.sh").read_text()
        self.assertIn('export MSYS2_ARG_CONV_EXCL=', path_maps)
        self.assertIn('--host-prefix=;--forbid-path=', path_maps)
        self.assertIn('hygiene_args+=("--forbid-path=$hygiene_root")', build_script)
        for define in ("BINDIR", "LIBDIR", "LOCALEDIR", "DEBUGDIR", "PREFIX",
                       "STANDARD_EXEC_PREFIX", "GCC_INCLUDE_DIR",
                       "NATIVE_SYSTEM_HEADER_DIR"):
            self.assertIn(define, path_maps)
        self.assertIn('"$msys_root_native" ${host_path_roots[@]+"${host_path_roots[@]}"}',
                      build_script)
        self.assertIn('command rm -rf "$INSTALL_STAGE"', build_script)
        self.assertIn('unset COMPILER_PATH', build_script)
        self.assertIn('export COMPILER_PATH="$saved_compiler_path"',
                      build_script)
        self.assertIn("-name '*.la' -delete", build_script)
        self.assertIn('shutil.which("strip")', build_script)
        self.assertIn('options = ["-S"] if platform.system() == "Darwin"',
                      build_script)
        self.assertIn('b"!<ar"', build_script)
        self.assertIn('suffix == ".a"', build_script)
        self.assertIn('suffix in {".exe", ".dll"}', build_script)
        self.assertIn('subprocess.run([strip, *options, str(path)], check=True)',
                      build_script)
        self.assertIn("refusing to replace non-empty install prefix", build_script)

        windows_fixups = (
            REPOSITORY / "support/stc32/scripts/windows-build-fixups.sh"
        ).read_text(encoding="utf-8")
        post_host_tools = windows_fixups.split("post-host-tools)", 1)[1].split(
            "post-install)", 1
        )[0]
        self.assertIn('extensionless_copies "$BUILD_DIR/bin"',
                      post_host_tools)
        self.assertIn('copy_exact "$BUILD_DIR/bin/sdcc.exe" "$BUILD_DIR/bin/sdcc"',
                      post_host_tools)
        self.assertIn('copy_exact "$BUILD_DIR/bin/sdcpp.exe" "$BUILD_DIR/bin/sdcpp"',
                      post_host_tools)
        self.assertIn('[System.IO.File]::WriteAllBytes', windows_fixups)
        self.assertNotIn('rm -f "$BUILD_DIR/bin/sdcc"', post_host_tools)
        for runtime_dll in (
            "zlib1.dll",
            "libzstd.dll",
            "libgcc_s_seh-1.dll",
            "libstdc++-6.dll",
            "libwinpthread-1.dll",
            "libiconv-2.dll",
        ):
            self.assertIn(runtime_dll, windows_fixups)
        self.assertIn('for binary in "$dir"/*.exe "$dir"/*.dll',
                      windows_fixups)
        self.assertIn("windows-runtime-components.tsv", windows_fixups)
        self.assertIn('$GOOD_DLL_DIR/../share/licenses/$license_name', windows_fixups)
        self.assertIn('cp -a "$license_source"/. "$license_target/"',
                      windows_fixups)
        self.assertIn("mingw-w64-ucrt-x86_64-gcc-libs", windows_fixups)
        self.assertIn("mingw-w64-ucrt-x86_64-libwinpthread", windows_fixups)
        self.assertIn("mingw-w64-ucrt-x86_64-libiconv", windows_fixups)
        self.assertIn("mingw-w64-ucrt-x86_64-zlib", windows_fixups)

        posix_gates = (
            REPOSITORY / "support/stc32/scripts/run-posix-gates.sh"
        ).read_text(encoding="utf-8")
        self.assertIn('export SDCC_HOME="$PREFIX"', posix_gates)
        self.assertIn('SIM_TIMEOUT="${SIM_TIMEOUT:-30}"', posix_gates)

        windows_build = (
            REPOSITORY / "support/stc32/scripts/build-windows.sh"
        ).read_text(encoding="utf-8")
        self.assertIn('SIM_TIMEOUT="${SIM_TIMEOUT:-30}"', windows_build)
        self.assertIn('SIM_TIMEOUT="$SIM_TIMEOUT"', windows_build)
        self.assertIn('library_jobs=1', build_script)
        self.assertIn('-j"$library_jobs" model-mcs251', build_script)


if __name__ == "__main__":
    unittest.main()
