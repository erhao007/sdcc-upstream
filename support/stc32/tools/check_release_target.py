#!/usr/bin/env python3
"""Check release identity before creation, after draft upload and after publication."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from pathlib import Path

from install_identity import same_json_value, unique_json_object
from verify_release_assets import PLATFORMS, expected_asset_names


def matching_releases(repository: str, tag: str) -> list[dict]:
    # Use the publishing job's contents:write token so the list includes drafts.
    # A failed 'gh release view' alone cannot establish absence.
    try:
        pages = json.loads(subprocess.check_output([
            "gh", "api", "--paginate", "--slurp",
            f"repos/{repository}/releases?per_page=100",
        ]), object_pairs_hook=unique_json_object)
    except (OSError, subprocess.CalledProcessError, ValueError) as exc:
        raise SystemExit("cannot read complete GitHub release list") from exc
    if not isinstance(pages, list) or not pages:
        raise SystemExit("missing GitHub release pages")
    matches = []
    for page in pages:
        if not isinstance(page, list):
            raise SystemExit("invalid GitHub release page")
        for release in page:
            name = release.get("tag_name") if isinstance(release, dict) else None
            if not isinstance(name, str) or not name:
                raise SystemExit("missing GitHub release tag")
            if name == tag:
                matches.append(release)
    return matches


def check_remote_tag(tag: str, commit: str, checkout: Path) -> None:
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


def check_target(repository: str, tag: str, commit: str, checkout: Path) -> None:
    if matching_releases(repository, tag):
        raise SystemExit(f"refusing to mutate existing release: {tag}")
    check_remote_tag(tag, commit, checkout)


def read_checksums(path: Path, tag: str) -> dict[str, str]:
    # The preceding job step validated these exact files with --require-validation.
    names = expected_asset_names(tag, list(PLATFORMS), require_validation=True)
    result = {}
    for line in path.read_text(encoding="ascii").splitlines():
        digest, sep, name = line.partition("  ")
        if (not sep or not re.fullmatch(r"[0-9a-f]{64}", digest)
                or name not in names or name in result):
            raise SystemExit("invalid or duplicate verified asset checksum")
        result[name] = f"sha256:{digest}"
    if set(result) != names:
        raise SystemExit("missing verified asset checksums")
    return result


def check_upload(repository: str, tag: str, commit: str, checkout: Path,
                 checksums: Path, body: str, published: Path | None = None) -> dict:
    """Bind the draft to this attempt, then require its IDs to survive publication."""
    expected = read_checksums(checksums, tag)
    matches = matching_releases(repository, tag)
    if len(matches) != 1:
        raise SystemExit(f"expected one release for {tag}, found {len(matches)}")
    release = matches[0]
    base = f"https://api.github.com/repos/{repository}/releases"
    release_id = release.get("id")
    draft = published is None
    if (type(release_id) is not int or release_id <= 0
            or release.get("url") != f"{base}/{release_id}"
            or release.get("name") != f"OpenSTC32 toolchain {tag}"
            or not body or release.get("body") != body
            or release.get("draft") is not draft
            or release.get("prerelease") is not False):
        raise SystemExit("unexpected release identity, body or state")
    when = release.get("published_at")
    if published is None and when is not None:
        raise SystemExit("draft already has a publication time")
    if published is not None and (not isinstance(when, str) or not when.strip()):
        raise SystemExit("missing publication time")

    assets = release.get("assets")
    if not isinstance(assets, list) or len(assets) != len(expected):
        raise SystemExit("incorrect number of uploaded assets")
    ids = {}
    for asset in assets:
        if not isinstance(asset, dict):
            raise SystemExit("invalid uploaded asset")
        name, ident = asset.get("name"), asset.get("id")
        if (not isinstance(name, str) or name not in expected or name in ids
                or type(ident) is not int or ident <= 0 or ident in ids.values()
                or asset.get("url") != f"{base}/assets/{ident}"
                or asset.get("state") != "uploaded"
                or asset.get("digest") != expected[name]):
            raise SystemExit(f"unexpected, incomplete or changed release asset: {name!r}")
        ids[name] = ident

    receipt = {"id": release_id, "repository": repository, "commit": commit, "tag": tag,
               "assets": ids, "digests": expected}
    if published is not None:
        prior = json.loads(published.read_bytes(), object_pairs_hook=unique_json_object)
        if not same_json_value(prior, receipt):
            raise SystemExit("published release differs from the checked draft")
    # Fetch after all uploads and API reads, as close to publication as possible.
    check_remote_tag(tag, commit, checkout)
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checksums", type=Path)
    parser.add_argument("--body")
    parser.add_argument("--published", type=Path, metavar="DRAFT_RECEIPT")
    args = parser.parse_args()
    target = (os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_REF_NAME"],
              os.environ["GITHUB_SHA"], Path.cwd())
    if args.checksums is None and args.body is None and args.published is None:
        check_target(*target)
        return
    if args.checksums is None or not args.body:
        parser.error("upload verification requires --checksums and --body")
    try:
        receipt = check_upload(*target, args.checksums, args.body, args.published)
    except (OSError, ValueError) as exc:
        raise SystemExit(f"cannot read release verification evidence: {exc}") from exc
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
