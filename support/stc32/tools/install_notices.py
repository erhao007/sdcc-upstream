#!/usr/bin/env python3
"""Stage the committed SDCC notices before scanning and indexing a fresh install."""

from __future__ import annotations

import argparse
import os
import stat
import subprocess
from pathlib import Path

from install_identity import NOTICE_ROOT, notice_payload


def install_notices(source_root: Path, prefix: Path) -> None:
    commit = subprocess.check_output(
        ["git", "--no-replace-objects", "rev-parse", "--verify", "HEAD"],
        cwd=source_root, text=True).strip()
    requested = os.environ.get("STC32_SOURCE_COMMIT")
    if requested and requested != commit:
        raise SystemExit("STC32_SOURCE_COMMIT does not match notice source HEAD")
    payload = notice_payload(source_root, commit)

    # Reject redirected parents and stale files before creating the private subtree.
    if not prefix.is_dir():
        raise SystemExit(f"missing install prefix: {prefix}")
    parents = tuple((prefix / NOTICE_ROOT).parents)
    for dest in reversed(parents[:len(Path(NOTICE_ROOT).parts)]):
        dest.mkdir(exist_ok=True)
        attrs = getattr(dest.lstat(), "st_file_attributes", 0)
        if dest.is_symlink() or attrs & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise SystemExit(f"unsafe notice directory: {dest}")
    (prefix / NOTICE_ROOT).mkdir()
    for relative, data in payload.items():
        path = prefix / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--prefix", required=True, type=Path)
    args = parser.parse_args()
    try:
        install_notices(args.source_root, args.prefix)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"cannot install SDCC notices: {exc}") from exc


if __name__ == "__main__":
    main()
