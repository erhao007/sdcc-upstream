#!/usr/bin/env python3
"""Check the publication target after the platform builds, before release creation."""

import json
import os
import subprocess
from pathlib import Path


def check_target(repository: str, tag: str, commit: str, checkout: Path) -> None:
    # Use the publishing job's contents:write token so the list includes drafts.
    # A failed 'gh release view' alone cannot establish absence.
    try:
        pages = json.loads(subprocess.check_output([
            "gh", "api", "--paginate", "--slurp",
            f"repos/{repository}/releases?per_page=100",
        ]))
    except (OSError, subprocess.CalledProcessError, ValueError) as exc:
        raise SystemExit("cannot read complete GitHub release list") from exc
    if not isinstance(pages, list) or not pages:
        raise SystemExit("missing GitHub release pages")
    for page in pages:
        if not isinstance(page, list):
            raise SystemExit("invalid GitHub release page")
        for release in page:
            name = release.get("tag_name") if isinstance(release, dict) else None
            if not isinstance(name, str) or not name:
                raise SystemExit("missing GitHub release tag")
            if name == tag:
                raise SystemExit(f"refusing to mutate existing release: {tag}")

    # A local tag may be stale. Fetch the exact remote ref and peel either
    # a lightweight or annotated tag to its commit, without updating local tags.
    try:
        subprocess.run(["git", "fetch", "--no-tags", "origin", f"refs/tags/{tag}"],
                       cwd=checkout, check=True)
        # UCRT64 can strip revision braces when Python invokes MSYS Git.
        actual = subprocess.run(
            ["git", "rev-list", "--max-count=1", "FETCH_HEAD", "--"],
            cwd=checkout, check=True, stdout=subprocess.PIPE, text=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"cannot resolve remote release tag: {tag}") from exc
    if not actual:
        raise SystemExit(f"remote release tag {tag} does not name a commit")
    if actual != commit:
        raise SystemExit(f"remote release tag {tag} points to {actual}, expected {commit}")


if __name__ == "__main__":
    check_target(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_REF_NAME"],
                 os.environ["GITHUB_SHA"], Path.cwd())
