"""Exercise the publish guard using local Git repositories and a simulated gh API."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import check_release_target  # noqa: E402


TAG = "stc32-mt3-support-test"


class ReleaseTargetTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.origin = Path(temporary.name) / "origin"
        self.checkout = Path(temporary.name) / "checkout"
        self.origin.mkdir()
        self.git("init", "-q")
        self.git("commit", "-qm", "source", "--allow-empty")
        self.commit = self.git("rev-parse", "HEAD")
        self.git("tag", TAG)
        self.git("clone", "-q", "--no-hardlinks", ".", str(self.checkout))
        api = mock.patch.object(subprocess, "check_output", return_value=b"[[]]")
        self.gh = api.start()
        self.addCleanup(api.stop)

    def git(self, *args):
        return subprocess.run([
            "git", "-c", "user.name=Release Test", "-c", "user.email=test@example.org",
            "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args,
        ], cwd=self.origin, stdout=subprocess.PIPE, check=True, text=True).stdout.strip()

    def verify(self):
        check_release_target.check_target("test/repo", TAG, self.commit, self.checkout)

    def test_lightweight_tag_no_releases(self):
        self.verify()
        self.gh.assert_called_once_with([
            "gh", "api", "--paginate", "--slurp", "repos/test/repo/releases?per_page=100",
        ])

    def test_annotated_tag_and_unrelated_releases(self):
        self.gh.return_value = b'[[{"tag_name":"old"}],[{"tag_name":"other","draft":true}]]'
        self.git("tag", "-af", TAG, "-m", "release")
        self.verify()

    def test_stale_checkout_cannot_hide_moved_tag(self):
        self.git("commit", "-qm", "moved", "--allow-empty")
        self.git("tag", "-af", TAG, "-m", "changed")
        with self.assertRaisesRegex(SystemExit, "points to"):
            self.verify()

    def test_tag_must_reference_a_commit(self):
        self.git("tag", "-f", TAG, self.git("write-tree"))
        with self.assertRaisesRegex(SystemExit, "does not name a commit"):
            self.verify()

    def test_deleted_tag_and_same_named_branch(self):
        self.git("tag", "-d", TAG)
        self.git("branch", TAG)
        with self.assertRaisesRegex(SystemExit, "cannot resolve remote"):
            self.verify()

    def test_existing_release_or_draft_on_later_page(self):
        for draft in (False, True):
            self.gh.return_value = json.dumps([
                [{"tag_name": "old"}], [{"tag_name": TAG, "draft": draft}],
            ])
            with self.subTest(draft=draft), self.assertRaisesRegex(
                    SystemExit, "refusing to mutate existing release"):
                self.verify()

    def test_api_failure_is_not_absence(self):
        self.gh.side_effect = subprocess.CalledProcessError(1, ["gh", "api"], output=b"[[]]")
        with self.assertRaisesRegex(SystemExit, "cannot read complete"):
            self.verify()

    def test_malformed_or_incomplete_response(self):
        for data in ("", "[]", "{}", "[null]", "[[{}]]", '[[{"tag_name":""}]]', "[[1]]"):
            self.gh.return_value = data
            with self.subTest(data=data), self.assertRaises(SystemExit):
                self.verify()

    def prepare_upload(self):
        self.index = self.checkout.parent / "assets.sha256"
        self.receipt = self.checkout.parent / "draft.json"
        self.base = "https://api.github.com/repos/test/repo/releases"
        assets = []
        lines = []
        for platform in ("linux-x86_64", "linux-arm64", "macos-arm64", "windows-x86_64"):
            ext = ".zip" if platform.startswith("windows") else ".tar.gz"
            for suffix in (ext, ext + ".sha256", ".toolchain.json", ".artifacts.json",
                           ".release.json", ".validation.json"):
                name = f"openstc32-toolchain-{TAG}-{platform}{suffix}"
                ident = len(assets) + 1
                digest = f"{ident:064x}"
                lines.append(f"{digest}  {name}\n")
                assets.append({"id": ident, "url": f"{self.base}/assets/{ident}",
                               "state": "uploaded", "name": name, "digest": "sha256:" + digest})
        self.index.write_text("".join(lines), encoding="ascii")
        self.release = {
            "id": 77, "url": self.base + "/77", "tag_name": TAG,
            "name": f"OpenSTC32 toolchain {TAG}", "body": "this attempt",
            "draft": True, "prerelease": False, "published_at": None, "assets": assets,
        }

    def check_upload(self, published=False):
        self.gh.return_value = json.dumps([[{"tag_name": "older"}], [self.release]]).encode()
        return check_release_target.check_upload(
            "test/repo", TAG, self.commit, self.checkout, self.index,
            "release notes" if published else "this attempt", self.receipt if published else None)

    def publish_fixture(self):
        draft = self.check_upload()
        self.receipt.write_text(json.dumps(draft), encoding="utf-8")
        self.release.update(draft=False, body="release notes", published_at="2026-01-01T00:00:00Z")
        self.release["assets"].reverse()
        return draft

    def test_checked_draft_survives_publication(self):
        self.prepare_upload()
        self.git("tag", "-af", TAG, "-m", "release")
        draft = self.publish_fixture()
        self.assertEqual(draft["id"], 77)
        self.assertEqual(len(draft["assets"]), 24)
        self.assertEqual(self.check_upload(published=True), draft)

    def test_move_during_upload_stops_publication(self):
        self.prepare_upload()
        self.verify()
        self.git("commit", "-qm", "after check", "--allow-empty")
        self.git("tag", "-f", TAG)
        with self.assertRaisesRegex(SystemExit, "points to"):
            self.check_upload()

    def test_only_this_attempt_can_publish(self):
        self.prepare_upload()
        for key, value in (("draft", 1), ("draft", False), ("prerelease", True),
                           ("id", True), ("url", self.base + "/9"),
                           ("body", "earlier attempt"), ("name", "other"),
                           ("published_at", "2026-01-01")):
            prior = self.release[key]
            self.release[key] = value
            with self.subTest(field=key, value=value), self.assertRaises(SystemExit):
                self.check_upload()
            self.release[key] = prior

    def test_missing_or_ambiguous_upload_is_rejected(self):
        self.prepare_upload()
        for pages in ([[]], [[self.release], [self.release]]):
            self.gh.return_value = json.dumps(pages).encode()
            with self.subTest(pages=len(pages)), self.assertRaisesRegex(
                    SystemExit, "expected one release"):
                check_release_target.check_upload(
                    "test/repo", TAG, self.commit, self.checkout, self.index, "this attempt")
        self.gh.return_value = b'[[{"tag_name":"old","tag_name":"new"}]]'
        with self.assertRaisesRegex(SystemExit, "cannot read complete"):
            self.verify()

    def test_uploaded_records_are_exact_and_complete(self):
        self.prepare_upload()
        assets = self.release["assets"]
        for key, value in (("id", True), ("id", 2), ("state", "starter"),
                           ("url", self.base + "/assets/5"), ("name", "extra"),
                           ("name", assets[1]["name"]), ("digest", None),
                           ("digest", assets[1]["digest"])):
            first = dict(assets[0])
            assets[0][key] = value
            with self.subTest(field=key, value=value), self.assertRaisesRegex(
                    SystemExit, "changed release asset"):
                self.check_upload()
            assets[0] = first
        assets.pop()
        with self.assertRaisesRegex(SystemExit, "incorrect number"):
            self.check_upload()

    def test_checksum_index_requires_the_exact_platform_set(self):
        self.prepare_upload()
        rows = self.index.read_text(encoding="ascii").splitlines(keepends=True)
        for last in ("", rows[0], "x" + rows[-1][1:],
                     rows[-1].replace("windows-x86_64", "another-target")):
            self.index.write_text("".join(rows[:-1]) + last, encoding="ascii")
            with self.subTest(last=last), self.assertRaisesRegex(SystemExit, "checksum"):
                self.check_upload()

    def test_new_ids_do_not_inherit_draft_validation(self):
        self.prepare_upload()
        self.publish_fixture()
        self.release.update(id=78, url=self.base + "/78")
        with self.assertRaisesRegex(SystemExit, "differs from the checked draft"):
            self.check_upload(published=True)
        self.release.update(id=77, url=self.base + "/77")
        self.release["assets"][0].update(id=45, url=self.base + "/assets/45")
        with self.assertRaisesRegex(SystemExit, "differs from the checked draft"):
            self.check_upload(published=True)

    def test_changed_checksum_index_cannot_rebind_a_published_asset(self):
        self.prepare_upload()
        self.publish_fixture()
        asset = self.release["assets"][0]
        new = "a" * 64
        self.index.write_text(self.index.read_text(encoding="ascii").replace(
            asset["digest"][7:], new), encoding="ascii")
        asset["digest"] = "sha256:" + new
        with self.assertRaisesRegex(SystemExit, "differs from the checked draft"):
            self.check_upload(published=True)

    def test_workflow_checks_upload_before_one_id_scoped_publish(self):
        workflow = (Path(__file__).resolve().parents[3] /
                    ".github/workflows/release.yml").read_text(encoding="utf-8")
        job = workflow.split("  publish-release:", 1)[1]
        notes = job.split('notes="', 1)[1].split('"', 1)[0]
        self.assertIn("independent community", notes)
        self.assertIn("trademarks", notes)
        self.assertIn("external legal counsel", notes)
        order = ("--require-binary-release-approval", "--require-validation",
                 "sha256sum -- *", "check_release_target.py", "gh release create",
                 "--verify-tag --draft", '--body "$marker"', "gh api --method PATCH",
                 'releases/$release_id"', '--field draft=false', '--published "$receipt"')
        offsets = [job.index(step) for step in order]
        self.assertEqual(offsets, sorted(offsets))
        self.assertEqual(job.count("gh api --method PATCH"), 1)
        self.assertNotIn("gh release edit", job)
        self.assertNotIn("gh release delete", job)


if __name__ == "__main__":
    unittest.main()
