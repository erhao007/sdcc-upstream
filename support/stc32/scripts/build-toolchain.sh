#!/usr/bin/env bash
set -euo pipefail

# This driver lives below support/stc32 in the standalone public toolchain
# repository.  Keep the repository root separate from the support snapshot so
# the script never depends on the old integration checkout layout.
SUPPORT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ROOT="$(cd "$SUPPORT_ROOT/../.." && pwd)"
BUILD_DIR="${BUILD_DIR:-$ROOT/build}"
PREFIX="${PREFIX:-$BUILD_DIR/install}"
JOBS="${JOBS:-$(getconf _NPROCESSORS_ONLN 2>/dev/null || printf '2')}"
# Compile against a stable logical installation prefix, then override `prefix`
# only while staging the package tree.  Using the temporary staging directory
# as configure's prefix embeds CI/developer paths in host tools such as sdar.
CONFIGURE_PREFIX="/opt/openstc32"
CONFIGURE_POLICY="relocatable-v2-disable-nls-zstd"

[[ "$BUILD_DIR" = /* ]] || BUILD_DIR="$ROOT/$BUILD_DIR"
[[ "$PREFIX" = /* ]] || PREFIX="$ROOT/$PREFIX"
mkdir -p "$BUILD_DIR"
INSTALL_STAGE="$BUILD_DIR/.openstc32-install-stage"
if [[ "$(uname -s)" == Darwin ]]; then
  CONFIGURE_POLICY+="-darwin-reproducible-rsp"
  # The Apple linker keeps content-derived UUIDs. Apple ar and strip
  # both need ZERO_AR_DATE when writing archive headers.
  SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH-$(git -C "$ROOT" show -s --format=%ct HEAD)}"
  export SOURCE_DATE_EPOCH ZERO_AR_DATE=1
  # GNU libtool rewrites -Xlinker to -Wl and splits commas in the path.
  # Pass a compiler response file through the nested build instead.
  darwin_linker_options="$BUILD_DIR/.stc32-darwin-linker.rsp"
  printf '%s\n' '-Wl,-reproducible' '-Xlinker' '-oso_prefix' '-Xlinker' \
    "\"$BUILD_DIR/\"" > "$darwin_linker_options"
fi

# Host compiler diagnostics and assertion strings can otherwise retain the
# checkout/build directory through __FILE__.  Release packages must not expose
# CI or developer paths, so normalize both roots at compile time while keeping
# caller-supplied optimization/warning flags intact.
source "$SUPPORT_ROOT/scripts/host-path-maps.sh"
# An explicitly supplied CFLAGS/CXXFLAGS value tells Autoconf that the caller
# supplied the complete host flags and suppresses its normal GCC defaults
# (-g -O2). Keep those defaults when the caller did not provide an override;
# otherwise the SDCC host binary is built unoptimized and the target-library
# rebuild becomes several times slower on CI.
if [[ "${CFLAGS+x}" == x ]]; then
  host_cflags="$CFLAGS"
else
  host_cflags="-g -O2"
fi
if [[ "${CXXFLAGS+x}" == x ]]; then
  host_cxxflags="$CXXFLAGS"
elif [[ "$(uname -s)" == MINGW* ]]; then
  # Autoconf can select gnu++11 with UCRT64 GCC. Boost.Graph 1.93
  # requires at least C++14 and already deprecates that language mode.
  host_cxxflags="-g -O2 -std=gnu++17"
else
  host_cxxflags="-g -O2"
fi
configure_cflags="${host_cflags:+$host_cflags }$path_map_flags"
configure_cxxflags="${host_cxxflags:+$host_cxxflags }$path_map_flags"
configure_key="$(printf '%s\n%s\n%s\n%s\n%s\n' \
  "$PREFIX" "$CONFIGURE_PREFIX" "$CONFIGURE_POLICY" \
  "$configure_cflags" "$configure_cxxflags")"

if [[ "$(uname -s)" == MINGW* ]]; then
  # Windows-native host: stage DLLs that a rogue legacy
  # C:\Windows\System32\zlib1.dll would otherwise shadow (see
  # scripts/windows-build-fixups.sh).  No-op on POSIX hosts.
  bash "$SUPPORT_ROOT/scripts/windows-build-fixups.sh" pre
fi

configured=0
if [[ "${FORCE_CONFIGURE:-0}" == 1 ]]; then
  configured=1
elif [[ ! -f "$BUILD_DIR/.stc32-configured" ]]; then
  configured=1
elif [[ "$(<"$BUILD_DIR/.stc32-configured")" != "$configure_key" ]]; then
  configured=1
fi

if ((configured)); then
  configure_cppflags="${CPPFLAGS-}"
  configure_ldflags="${LDFLAGS-}"
  # Apple Silicon Homebrew keeps Boost outside the system include path.  Keep
  # explicit caller flags authoritative, but make a clean checkout work with
  # the standard Homebrew prefixes when no flags were supplied.
  if [[ -z "${CPPFLAGS+x}" && "$(uname -s)" == Darwin ]]; then
    brew_prefixes=()
    for candidate in /opt/homebrew /usr/local; do
      [[ -d "$candidate" ]] && brew_prefixes+=("$candidate")
    done
    if command -v brew >/dev/null 2>&1; then
      detected_prefix="$(brew --prefix 2>/dev/null || true)"
      [[ -n "$detected_prefix" && -d "$detected_prefix" ]] && brew_prefixes+=("$detected_prefix")
    fi
    for brew_prefix in "${brew_prefixes[@]}"; do
      if [[ -f "$brew_prefix/include/boost/graph/adjacency_list.hpp" ]]; then
        if [[ -z "${CPPFLAGS+x}" ]]; then
          configure_cppflags="-I$brew_prefix/include"
        fi
        if [[ -z "${LDFLAGS+x}" ]]; then
          configure_ldflags="-L$brew_prefix/lib"
        fi
        echo "Using Homebrew dependencies from $brew_prefix"
        break
      fi
    done
  fi
  if [[ -n "${darwin_linker_options-}" ]]; then
    configure_ldflags="${configure_ldflags:+$configure_ldflags }@$darwin_linker_options"
  fi
  (
    cd "$BUILD_DIR"
    env CPPFLAGS="$configure_cppflags" LDFLAGS="$configure_ldflags" \
      CFLAGS="$configure_cflags" CXXFLAGS="$configure_cxxflags" \
      "$ROOT/configure" \
      --disable-doc \
      --disable-pic14-port --disable-pic16-port \
      --enable-mcs251-port \
      --disable-nls \
      --without-zstd \
      --with-isl=no \
      --prefix="$CONFIGURE_PREFIX"
  )
  printf '%s\n' "$configure_key" > "$BUILD_DIR/.stc32-configured"
fi

if [[ "$(uname -s)" == MINGW* ]]; then
  # The in-tree bin/sdcc + bin/sdcpp POSIX sh shims cannot be spawned by
  # the native compiler during the device-library stage, so the first
  # top-level make may fail there.  Let it, replace the shims once the
  # host tools exist, then retry strictly; any real error still fails
  # the strict retry below.
  make -C "$BUILD_DIR" -j"$JOBS" || true
  bash "$SUPPORT_ROOT/scripts/windows-build-fixups.sh" post-host-tools
  # The native compiler resolves sdcpp via PATH (cmd-style spawn), and
  # sdcpp resolves cc1 through COMPILER_PATH.
  export PATH="$BUILD_DIR/bin:$PATH"
  export COMPILER_PATH="$BUILD_DIR/support/cpp/gcc"
fi
make -C "$BUILD_DIR" -j"$JOBS"

# GCC's bundled preprocessor records its configure command in configargs.h.
# Bison and Flex likewise copy their absolute input names into generated #line
# directives; MinGW keeps those names in sdcc.exe even after debug stripping.
# Compiler prefix-map flags cannot rewrite these generator-owned text files, so
# normalize them before rebuilding the affected host tools.
cpp_configargs="$BUILD_DIR/support/cpp/gcc/configargs.h"
generated_path_files=(
  "$BUILD_DIR/src/SDCCy.c"
  "$BUILD_DIR/src/SDCCy.h"
  "$BUILD_DIR/src/SDCClex.c"
)
for generated_path_file in "${generated_path_files[@]}"; do
  test -f "$generated_path_file"
done
if [[ -f "$cpp_configargs" ]]; then
  generated_path_files+=("$cpp_configargs")
fi
host_path_args=()
# macOS ships Bash 3.2: an empty array is "unset" under nounset there.
for host_path_root in ${host_path_roots[@]+"${host_path_roots[@]}"}; do
  host_path_args+=("--host-prefix=$host_path_root")
done
python3 "$SUPPORT_ROOT/tools/sanitize_generated_paths.py" \
  --source-root "$ROOT" --build-root "$BUILD_DIR" \
  ${host_path_args[@]+"${host_path_args[@]}"} \
  "${generated_path_files[@]}"
# COMPILER_PATH is required by the already-built native sdcpp.exe so it can
# find cc1 on Windows.  It must not leak into either host-GCC rebuild below:
# GCC would otherwise select support/cpp/gcc/as (its in-tree wrapper), whose
# original assembler is unset in this standalone build, and try to execute
# the first -I option as a command.
restore_compiler_path=0
if [[ "$(uname -s)" == MINGW* && -n "${COMPILER_PATH+x}" ]]; then
  saved_compiler_path="$COMPILER_PATH"
  unset COMPILER_PATH
  restore_compiler_path=1
fi
if [[ -f "$cpp_configargs" ]]; then
  make -C "$BUILD_DIR/support/cpp" -j"$JOBS"
fi
make -C "$BUILD_DIR/src" -j"$JOBS"
if ((restore_compiler_path)); then
  export COMPILER_PATH="$saved_compiler_path"
fi
if [[ "$(uname -s)" == MINGW* ]]; then
  # Refresh the extensionless copies used by the Windows target-library and
  # regression harnesses after rebuilding both sdcc.exe and sdcpp.exe.
  bash "$SUPPORT_ROOT/scripts/windows-build-fixups.sh" post-host-tools
fi

# Device-library objects do not depend on the compiler executable, so an
# ordinary incremental make can silently reuse libraries produced by an older
# backend.  The engineering contract requires all four MCS-251 variants to be
# rebuilt with the current compiler.  Refresh the model-specific generated
# Makefile explicitly because legacy configure.in dependencies can prevent an
# incremental top-level make from noticing Makefile.in changes.  Then -B
# propagates through the recursive model-mcs251 makes and forces every library
# object to be regenerated.
(
  cd "$BUILD_DIR"
  ./config.status device/lib/mcs251/Makefile
)
library_jobs="$JOBS"
if [[ "$(uname -s)" == MINGW* ]]; then
  # Recursive GNU make can exhaust its MSYS jobserver while -B remakes the
  # generated dependency files for all four models.  A serial forced rebuild
  # is slower but deterministic, and still proves every library was refreshed.
  library_jobs=1
fi
make -B -C "$BUILD_DIR/device/lib" -j"$library_jobs" model-mcs251
# Bypass a caller-provided rm function/alias.  Some developer shells define
# rm as a wrapper that mishandles option-first invocations; the release driver
# must always execute the platform utility directly.
command rm -rf "$INSTALL_STAGE"
make -C "$BUILD_DIR" install DESTDIR="$INSTALL_STAGE"
make -C "$BUILD_DIR/device/lib" -j"$JOBS" install DESTDIR="$INSTALL_STAGE"

staged_prefix="$INSTALL_STAGE$CONFIGURE_PREFIX"
test -d "$staged_prefix"
# Libtool archives are build-time metadata rather than runtime inputs.  Their
# dependency_libs fields can retain the native build directory even when the
# host binaries use the stable configure prefix, so exclude them from the
# relocatable installation before its complete-file manifest is generated.
find "$staged_prefix" -type f -name '*.la' -delete
# Keep the build tree debuggable, but remove host debug sections from the
# relocatable installation.  GCC/Clang prefix maps cover __FILE__ and DWARF
# source paths; nested binutils builds can still retain their absolute build
# directory in platform-specific debug records.  Detect host executables,
# libraries, and standard ar archives by magic so scripts and ASxxxx target
# runtime archives are never passed to the host strip tool.  SDCC target
# archives use the standard ar container too, but have a .lib suffix; only
# native .a archives are eligible here.
python3 - "$staged_prefix" <<'PY'
from pathlib import Path
import platform
import shutil
import subprocess
import sys

prefix = Path(sys.argv[1])
strip = shutil.which("strip")
if not strip:
    raise SystemExit("host strip tool is required for a relocatable installation")

binary_magics = {
    b"\x7fELF",
    b"\xfe\xed\xfa\xce", b"\xce\xfa\xed\xfe",
    b"\xfe\xed\xfa\xcf", b"\xcf\xfa\xed\xfe",
    b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca",
    b"\xca\xfe\xba\xbf", b"\xbf\xba\xfe\xca",
}
options = ["-S"] if platform.system() == "Darwin" else ["--strip-debug"]
stripped = 0
for path in sorted(candidate for candidate in prefix.rglob("*") if candidate.is_file()):
    with path.open("rb") as stream:
        magic = stream.read(4)
    suffix = path.suffix.lower()
    is_native_archive = magic == b"!<ar" and suffix == ".a"
    is_pe_image = magic.startswith(b"MZ") and suffix in {".exe", ".dll"}
    if magic not in binary_magics and not is_native_archive and not is_pe_image:
        continue
    subprocess.run([strip, *options, str(path)], check=True)
    stripped += 1
if not stripped:
    raise SystemExit("relocatable installation contains no strippable host binaries")
print(f"Stripped debug sections from {stripped} installed host binaries")
PY
if [[ -e "$PREFIX" ]]; then
  if [[ -n "$(find "$PREFIX" -mindepth 1 -print -quit 2>/dev/null)" ]]; then
    echo "refusing to replace non-empty install prefix: $PREFIX" >&2
    exit 1
  fi
  rmdir "$PREFIX"
fi
mkdir -p "$(dirname "$PREFIX")"
mv "$staged_prefix" "$PREFIX"
command rm -rf "$INSTALL_STAGE"

if [[ "$(uname -s)" == MINGW* ]]; then
  bash "$SUPPORT_ROOT/scripts/windows-build-fixups.sh" post-install
fi

python3 "$SUPPORT_ROOT/tools/install_notices.py" --source-root "$ROOT" --prefix "$PREFIX"

# Fail immediately on the installed bytes, including third-party DLLs. This
# must precede the multi-hour regression lanes; package validation still runs
# its independent check after archiving. The MSYS dependency root is forbidden
# even on local Windows, where it does not happen to live under RUNNER_TEMP.
hygiene_args=()
for hygiene_root in "$ROOT" "$BUILD_DIR" "$PREFIX" "${RUNNER_TEMP:-}" \
                    "$msys_root_native" ${host_path_roots[@]+"${host_path_roots[@]}"}; do
  [[ -z "$hygiene_root" ]] || hygiene_args+=("--forbid-path=$hygiene_root")
done
python3 "$SUPPORT_ROOT/tools/check_install_hygiene.py" "$PREFIX" \
  "${hygiene_args[@]}"

SDCC="$PREFIX/bin/sdcc"
HEADER="$PREFIX/share/sdcc/include/mcs251/stc32g12k128.h"
LIB="$PREFIX/share/sdcc/lib/mcs251-small/libsdcc.lib"
test -x "$SDCC"
test -f "$HEADER"
test -f "$LIB"

identity_args=(--source-root "$ROOT" --prefix "$PREFIX")
if [[ "$(uname -s)" == Darwin ]]; then
  identity_args+=(--source-timestamp)
fi
python3 "$SUPPORT_ROOT/tools/install_identity.py" "${identity_args[@]}"

echo "STC32 toolchain ready: $PREFIX"
echo "SDCC: $SDCC"
echo "Manifest: $PREFIX/share/openstc32/toolchain.json"
