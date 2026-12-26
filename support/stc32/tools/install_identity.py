#!/usr/bin/env python3
"""Generate the canonical OpenSTC32 toolchain installation identity."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath


TOOLCHAIN_SCHEMA = "openstc32.toolchain.v2"
ARTIFACT_SCHEMA = "openstc32.toolchain-artifacts.v2"
RELEASE_SCHEMA = "openstc32.toolchain-release.v2"
SOURCE_REPOSITORY = "erhao007/sdcc-upstream"
TARGET_IDENTITY = {"target": "stc32", "architecture": "mcs251", "chip": "STC32G12K128"}
ARTIFACT_MANIFEST = Path("share/openstc32/toolchain-artifacts.json")
TOOLCHAIN_MANIFEST = Path("share/openstc32/toolchain.json")
METADATA_PATHS = {ARTIFACT_MANIFEST, TOOLCHAIN_MANIFEST}
NOTICE_ROOT = "share/openstc32/licenses/sdcc"
NOTICE_FILES = (
    "COPYING",
    "LICENSE",
    "sdas/COPYING3",
    "doc/README.txt",
    "doc/stc32/THIRD_PARTY.yml",
    "doc/stc32/SOURCE_PROVENANCE.json",
    "doc/stc32/LEGAL_REVIEW_SCOPE.json",
    "doc/stc32/MAINTAINER_RELEASE_SIGNOFF.md",
)
PORT_INPUTS = {
    "device/include/asm/mcs251/features.h": "share/sdcc/include/asm/mcs251/features.h",
    "device/include/mcs251/stc32g12k128.h": "share/sdcc/include/mcs251/stc32g12k128.h",
    "device/include/stdatomic.h": "share/sdcc/include/stdatomic.h",
    "device/lib/_bitbuiltins.c": "share/sdcc/lib/src/_bitbuiltins.c",
    "device/lib/_overflowbuiltins.c": "share/sdcc/lib/src/_overflowbuiltins.c",
}
RUNTIME_MODELS = {
    "mcs251-small": {"memory_model": "small", "stack_auto": False},
    "mcs251-large": {"memory_model": "large", "stack_auto": False},
    "mcs251-small-stack-auto": {"memory_model": "small", "stack_auto": True},
    "mcs251-large-stack-auto": {"memory_model": "large", "stack_auto": True},
}
TOOL_COMMANDS = {
    "compiler": ("sdcc", ("--version",), (0,), "SDCC :"),
    "assembler": ("sdas251", ("-h",), (0,), "Assembler V"),
    # ASlink prints its version/help and exits with ER_ERROR when no link input
    # is supplied.  Empty stdin prevents an interactive prompt.
    "linker": ("sdld", ("-v",), (0, 3), "Linker V"),
    "simulator": ("ucsim_51", ("-V",), (0,), "uCsim "),
}


def unique_json_object(pairs: list[tuple[str, object]]) -> dict:
    """Reject duplicate keys at any depth before comparing identity fields."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key!r}")
        result[key] = value
    return result


def same_json_value(actual: object, expected: object) -> bool:
    """Compare manifest fields without accepting true for 1 or 0.0 for 0."""
    if isinstance(expected, (dict, list)):
        # Small nested identity fields have typed leaves and unordered keys.
        return json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True)
    return type(actual) is type(expected) and actual == expected


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_epoch(source_root: Path, commit: str = "HEAD") -> int:
    try:
        return int(subprocess.check_output(
            ["git", "--no-replace-objects", "show", "-s", "--format=%ct", commit],
            cwd=source_root, stderr=subprocess.DEVNULL,
        ).strip())
    except (OSError, subprocess.CalledProcessError, ValueError) as exc:
        raise SystemExit(f"cannot read source commit time: {commit}") from exc


def source_blob(source_root: Path, commit: str, path: str, label: str) -> bytes:
    try:
        return subprocess.check_output(
            ["git", "--no-replace-objects", "cat-file", "blob", f"{commit}:{path}"],
            cwd=source_root, stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"cannot read {label}: {commit}:{path}") from exc


def verify_runtime_payload(records: list[dict], source_root: Path, commit: str) -> None:
    """Check required files after each manifest entry has been verified against its bytes."""
    if not re.fullmatch(r"[0-9a-fA-F]{40}", commit):
        raise SystemExit(f"invalid MCS-251 source commit: {commit}")
    git = ["git", "--no-replace-objects", "cat-file"]
    try:
        kind = subprocess.check_output(
            [*git, "-t", commit], cwd=source_root, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"cannot read MCS-251 runtime source: {commit}") from exc
    if kind.strip() != b"commit":
        raise SystemExit(f"invalid MCS-251 source commit: {commit}")

    files = {item["path"]: item for item in records}
    for model in RUNTIME_MODELS:
        library = f"share/sdcc/lib/{model}/mcs251.lib"
        if library not in files or not files[library]["size"]:
            raise SystemExit(f"missing or empty MCS-251 runtime library: {library}")

    # A self-consistent archive can contain a same-named MCS-51 source.
    # Use the requested revision, even when aggregating from another checkout.
    for name in ("atomic_flag_clear.asm", "atomic_flag_test_and_set.asm",
                 "crtxclear.asm", "crtxinit.asm"):
        source = f"device/lib/mcs251/{name}"
        original = source_blob(source_root, commit, source, "MCS-251 runtime source")
        installed = files.get(f"share/sdcc/lib/src/mcs251/{name}")
        if (not original or not installed
                or installed["sha256"] != hashlib.sha256(original).hexdigest()):
            raise SystemExit(f"missing or mismatched MCS-251 runtime source: {name}")


def notice_payload(source_root: Path, commit: str) -> dict[str, bytes]:
    """Keep the LICENSE -> doc/README.txt reference relative to the other notices."""
    # A symlink is also a Git blob, but its payload is just the link target.
    # Check the requested tree, independently of the host's core.symlinks.
    try:
        listing = subprocess.check_output(
            ["git", "--no-replace-objects", "ls-tree", "-rz", "--full-tree",
             commit, "--", *NOTICE_FILES], cwd=source_root, stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"cannot read SDCC notice tree: {commit}") from exc
    regular = {
        entry.split(b"\t", 1)[1] for entry in listing.split(b"\0")
        if entry.startswith((b"100644 blob ", b"100755 blob "))
    }
    payload = {}
    for name in NOTICE_FILES:
        if name.encode("utf-8") not in regular:
            raise SystemExit(f"SDCC notice must be a regular file: {name}")
        data = source_blob(source_root, commit, name, "SDCC notice")
        if not data.strip():
            raise SystemExit(f"empty SDCC notice: {name}")
        payload[f"{NOTICE_ROOT}/{name}"] = data
    payload[f"{NOTICE_ROOT}/SOURCE.txt"] = (
        f"Toolchain source revision: https://github.com/{SOURCE_REPOSITORY}/tree/{commit}\n"
        "See COPYING, LICENSE, sdas/COPYING3, doc/README.txt and individual file notices.\n"
        "Component references: doc/stc32/THIRD_PARTY.yml\n"
        "Support snapshot history: doc/stc32/SOURCE_PROVENANCE.json\n"
        "Compliance scope & maintainer sign-off: doc/stc32/LEGAL_REVIEW_SCOPE.json, "
        "doc/stc32/MAINTAINER_RELEASE_SIGNOFF.md\n"
        "Windows packages also stage MSYS2 UCRT64 runtime notices under "
        "share/openstc32/licenses/msys2-ucrt64/ and exact package versions in "
        "share/openstc32/windows-runtime-components.tsv "
        "(corresponding upstream sources: https://repo.msys2.org/mingw/sources/ "
        "and tagged release source offers).\n"
    ).encode("ascii")
    return payload


def verify_distribution_payload(records: list[dict], source_root: Path, commit: str) -> None:
    """Both callers have verified each record against the actual installed bytes."""
    verify_runtime_payload(records, source_root, commit)
    files = {item["path"]: item for item in records}
    expected = notice_payload(source_root, commit)
    # A second spelling must not shadow a notice on case-insensitive hosts.
    for name in files:
        relative = PurePosixPath(name).as_posix().casefold()
        if relative.startswith(NOTICE_ROOT + "/") and name not in expected:
            raise SystemExit(f"unexpected SDCC notice: {name}")
    for source, target in PORT_INPUTS.items():
        expected[target] = source_blob(source_root, commit, source, "STC32 port input")
    for name, data in expected.items():
        record = files.get(name)
        if (not data.strip() or not record
                or record["sha256"] != hashlib.sha256(data).hexdigest()):
            raise SystemExit(f"missing or mismatched distribution file: {name}")


# Mirror stage_runtime_licenses in scripts/windows-build-fixups.sh. The PE
# imports determine the DLL set; GCC runtimes can be bundled or split.
WINDOWS_INDEX = PurePosixPath("share/openstc32/windows-runtime-components.tsv")
WINDOWS_LICENSES = WINDOWS_INDEX.parent / "licenses/msys2-ucrt64"
WINDOWS_PACKAGE_VERSION = re.compile(r"(?:[0-9]+:)?[A-Za-z0-9][A-Za-z0-9._+~]*-[0-9]+(?:\.[0-9]+)?")
WINDOWS_COMPONENTS = {
    "gcc-libs": ({"libgcc_s_seh-1.dll", "libstdc++-6.dll"},
                 ("COPYING3", "COPYING.RUNTIME", "COPYING.LIB", "README")),
    "libgcc": ({"libgcc_s_seh-1.dll"}, ("COPYING3", "COPYING.RUNTIME")),
    "libstdc++": ({"libstdc++-6.dll"}, ("COPYING3", "COPYING.RUNTIME")),
    "libwinpthread": ({"libwinpthread-1.dll"}, ("COPYING",)),
    "libiconv": ({"libiconv-2.dll"},
                 ("COPYING", "COPYING.LIB", "README", "libcharset/COPYING.LIB")),
    "zlib": ({"zlib1.dll"}, ("LICENSE",)),
    "zstd": ({"libzstd.dll"}, ("LICENSE",)),
}


def windows_runtime_member(path: PurePosixPath) -> bool:
    name = path.as_posix().casefold().rstrip(". ")
    return (name.endswith(".dll") or name == WINDOWS_INDEX.as_posix()
            or name.startswith(WINDOWS_LICENSES.as_posix() + "/"))


def verify_windows_runtime(members: dict[PurePosixPath, bytes]) -> None:
    """Cross-check the staged DLLs, pacman inventory and required notices."""
    try:
        rows = members[WINDOWS_INDEX].decode("ascii").replace("\r\n", "\n").split("\n")
    except (KeyError, UnicodeDecodeError) as exc:
        raise SystemExit(f"missing or invalid Windows runtime index: {WINDOWS_INDEX}") from exc
    if rows[-1] == "":
        rows.pop()
    if len(rows) < 2 or rows[0] != "package\tversion\tlicense_directory\tdlls":
        raise SystemExit("invalid or empty Windows runtime index")

    owners = set()
    declared_dlls = set()
    for row in rows[1:]:
        fields = row.split("\t")
        if len(fields) != 4:
            raise SystemExit("invalid Windows runtime row")
        package, version, owner, dlls = fields
        if (owner not in WINDOWS_COMPONENTS or owner in owners
                or package != "mingw-w64-ucrt-x86_64-" + owner
                or not WINDOWS_PACKAGE_VERSION.fullmatch(version)):
            raise SystemExit(f"invalid Windows runtime package or version: {row!r}")
        owners.add(owner)
        allowed, notices = WINDOWS_COMPONENTS[owner]
        for name in dlls.split(","):
            path = PurePosixPath("bin") / name
            if name not in allowed or path in declared_dlls or not members.get(path):
                raise SystemExit(f"invalid, duplicate or missing Windows runtime DLL: {name!r}")
            declared_dlls.add(path)
        for notice in notices:
            path = WINDOWS_LICENSES / owner / notice
            if not members.get(path, b"").strip():
                raise SystemExit(f"missing or empty Windows runtime notice: {path}")
    # The producer copies whole license directories. Allow additional notices
    # for listed owners, but never unlisted DLLs or case-insensitive shadows.
    license_dirs = {WINDOWS_LICENSES / owner for owner in owners}
    seen = set()
    for path in members:
        if not windows_runtime_member(path):
            continue
        key = path.as_posix().casefold().rstrip(". ")
        if key in seen or (key.endswith(".dll") and path not in declared_dlls):
            raise SystemExit(f"unexpected Windows runtime file: {path}")
        if (key.startswith(WINDOWS_LICENSES.as_posix() + "/")
                and license_dirs.isdisjoint(path.parents)):
            raise SystemExit(f"unlisted Windows runtime license directory: {path}")
        seen.add(key)


def source_state_sha256(commit: str, changes: bytes | bytearray = b"") -> str:
    digest = hashlib.sha256(b"HEAD\0" + commit.encode("ascii") + b"\0DIFF\0")
    digest.update(changes)
    return digest.hexdigest()


def source_state(source_root: Path) -> tuple[str, str, bool]:
    source_root = Path(source_root).resolve()
    try:
        head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=source_root,
            stderr=subprocess.DEVNULL).strip()
        diff = subprocess.check_output(
            ["git", "diff", "--binary", "HEAD"], cwd=source_root)
        untracked = subprocess.check_output(
            ["git", "ls-files", "--others", "--exclude-standard", "-z"],
            cwd=source_root)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"cannot inspect source state at {source_root}") from exc

    names = sorted(name for name in untracked.split(b"\0") if name)
    payload = bytearray(diff)
    for name in names:
        path = source_root / os.fsdecode(name)
        if path.is_file():
            content = path.read_bytes()
            marker = b"FILE"
        else:
            content = b""
            marker = b"NONFILE"
        payload.extend(b"\0UNTRACKED\0")
        payload.extend(marker)
        payload.extend(len(name).to_bytes(8, "big"))
        payload.extend(name)
        payload.extend(len(content).to_bytes(8, "big"))
        payload.extend(content)
    commit = head.decode("ascii")
    return commit, source_state_sha256(commit, payload), bool(diff or names)


def host_binary(prefix: Path, name: str) -> Path:
    path = prefix / "bin" / name
    if path.is_file():
        return path
    executable = Path(str(path) + ".exe")
    if executable.is_file():
        return executable
    raise SystemExit(f"missing installed host tool: {path}")


def file_record(path: Path, prefix: Path) -> dict:
    path = Path(path)
    data = path.read_bytes()
    return {
        "path": path.relative_to(prefix).as_posix(),
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def records_sha256(records: list[dict]) -> str:
    digest = hashlib.sha256()
    for record in sorted(records, key=lambda item: item["path"]):
        digest.update(record["path"].encode("utf-8"))
        digest.update(b"\0")
        digest.update(str(record["size"]).encode("ascii"))
        digest.update(b"\0")
        digest.update(record["sha256"].encode("ascii"))
        digest.update(b"\n")
    return digest.hexdigest()


def tool_record(prefix: Path, name: str, arguments: tuple[str, ...],
                allowed_returncodes: tuple[int, ...], marker: str) -> dict:
    path = host_binary(prefix, name)
    try:
        result = subprocess.run(
            [str(path), *arguments], input="", capture_output=True, text=True,
            errors="replace", timeout=30, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        raise SystemExit(f"cannot query installed host tool: {path}: {exc}") from exc
    output = result.stdout + "\n" + result.stderr
    version = next(
        (line.strip() for line in output.splitlines() if marker in line), None)
    if result.returncode not in allowed_returncodes or not version:
        raise SystemExit(
            f"cannot determine version for {path}: rc={result.returncode}")
    record = file_record(path, prefix)
    record["version"] = version
    return record


def build_manifests(source_root: Path, prefix: Path, *,
                    source_timestamp: bool = False) -> tuple[Path, Path, int]:
    source_root = Path(source_root).resolve()
    prefix = Path(prefix).resolve()
    commit, state_sha256, dirty = source_state(source_root)
    requested_commit = os.environ.get("STC32_SOURCE_COMMIT")
    if requested_commit and requested_commit != commit:
        raise SystemExit(
            "STC32_SOURCE_COMMIT does not match source HEAD: "
            f"requested={requested_commit} HEAD={commit}")

    source_checkout = {
        "repository": SOURCE_REPOSITORY,
        "commit": commit,
        "dirty": dirty,
        "state_sha256": state_sha256,
    }
    source = {
        "root": dict(source_checkout),
        # In the final public toolchain repository the repository root is the
        # upstream checkout.  Keep both named identities so consumers never
        # infer the pre-split root/upstream relationship.
        "upstream": dict(source_checkout),
    }

    tools = {
        role: tool_record(prefix, *spec)
        for role, spec in TOOL_COMMANDS.items()
    }
    runtimes = {}
    for model, attributes in RUNTIME_MODELS.items():
        path = prefix / "share" / "sdcc" / "lib" / model / "libsdcc.lib"
        if not path.is_file():
            raise SystemExit(f"missing installed runtime: {path}")
        runtimes[model] = {**attributes, **file_record(path, prefix)}

    header_root = prefix / "share" / "sdcc" / "include" / "mcs251"
    header_paths = sorted(path for path in header_root.rglob("*") if path.is_file())
    if not header_paths:
        raise SystemExit(f"no installed MCS-251 headers: {header_root}")
    header_records = [file_record(path, prefix) for path in header_paths]
    headers = {
        "root": header_root.relative_to(prefix).as_posix(),
        "files": header_records,
        "files_sha256": records_sha256(header_records),
    }
    compatibility = {
        "abi": {"major": 1, "minor": 0},
        "memory_models": [
            {"model": values["memory_model"],
             "stack_auto": values["stack_auto"]}
            for values in RUNTIME_MODELS.values()
        ],
    }

    artifact_files = []
    for candidate in sorted(
            prefix.rglob("*"), key=lambda path: path.relative_to(prefix).as_posix()):
        relative = candidate.relative_to(prefix)
        if candidate.is_symlink():
            raise SystemExit(f"refusing symlink in install tree: {relative}")
        if candidate.is_file() and relative not in METADATA_PATHS:
            artifact_files.append(file_record(candidate, prefix))

    built_at = (
        datetime.fromtimestamp(source_epoch(source_root, commit), timezone.utc)
        if source_timestamp else datetime.now(timezone.utc)
    )
    common = {
        **TARGET_IDENTITY,
        "host_os": platform.system(),
        "host_arch": platform.machine(),
        "sdcc_version": tools["compiler"]["version"],
        "source": source,
        # Compatibility aliases retained for v1 consumers; v2 validators bind
        # them to source.upstream and reject divergence.
        "source_commit": commit,
        "source_dirty": dirty,
        "source_state_sha256": state_sha256,
        "compatibility": compatibility,
        "built_at_utc": built_at.isoformat(),
    }
    artifact_manifest = {
        "schema": ARTIFACT_SCHEMA,
        **common,
        "files": artifact_files,
        "files_sha256": records_sha256(artifact_files),
    }
    artifact_path = prefix / ARTIFACT_MANIFEST
    artifact_path.parent.mkdir(parents=True, exist_ok=True)
    artifact_path.write_text(
        json.dumps(artifact_manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")

    manifest = {
        "schema": TOOLCHAIN_SCHEMA,
        **common,
        "tools": tools,
        "runtimes": runtimes,
        "headers": headers,
        "configure": [
            "--disable-doc",
            "--disable-pic14-port",
            "--disable-pic16-port",
            "--enable-mcs251-port",
            "--with-isl=no",
        ],
        "artifact_manifest": ARTIFACT_MANIFEST.as_posix(),
        "artifact_manifest_sha256": sha256(artifact_path),
    }
    manifest_path = prefix / TOOLCHAIN_MANIFEST
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")
    return manifest_path, artifact_path, len(artifact_files)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--prefix", type=Path, required=True)
    parser.add_argument("--source-timestamp", action="store_true",
                        help="use the source commit time in installation manifests")
    args = parser.parse_args()
    manifest, artifacts, count = build_manifests(
        args.source_root, args.prefix, source_timestamp=args.source_timestamp,
    )
    print(f"toolchain manifest: {manifest}")
    print(f"artifact manifest: {artifacts} ({count} files)")


if __name__ == "__main__":
    main()
