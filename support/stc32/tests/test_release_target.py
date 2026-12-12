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


if __name__ == "__main__":
    unittest.main()
