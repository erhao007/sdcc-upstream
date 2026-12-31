#!/usr/bin/env python3
"""OpenSTC32 合规清单与维护者自审签署校验器（fail-closed）专项单元测试。"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


STC32_ROOT = Path(__file__).resolve().parents[1]
TOOLS = STC32_ROOT / "tools"
REPOSITORY = STC32_ROOT.parents[1]
sys.path.insert(0, str(TOOLS))

import check_legal_review  # noqa: E402


class LegalReviewCheckTests(unittest.TestCase):
    """验证 check_legal_review.py 在真实仓库和各类篡改场景下的确定性行为。"""

    def _run_cli(self, *extra_args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(TOOLS / "check_legal_review.py"), *extra_args],
            cwd=REPOSITORY,
            text=True,
            capture_output=True,
            check=False,
        )

    def _stage_repo_copy(self) -> Path:
        """在临时目录构造只含受检文件且共享主仓 Git 对象库的最小副本。"""
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)

        # 复用真实仓库的公共 Git 对象库，由 git 自行输出原生绝对路径，兼容 MSYS2/POSIX。
        git_common_dir = subprocess.check_output(
            ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
            cwd=REPOSITORY,
            text=True,
        ).strip()
        git_dir = root / ".git"
        (git_dir / "objects" / "info").mkdir(parents=True)
        (git_dir / "refs" / "heads").mkdir(parents=True)
        # MSYS2 Git treats CR in an alternates entry as a path byte. Never
        # apply native Python's Windows text-mode translation to Git files.
        (git_dir / "HEAD").write_bytes(b"ref: refs/heads/stc32\n")
        (git_dir / "refs/heads/stc32").write_bytes(subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=REPOSITORY,
        ).strip() + b"\n")
        (git_dir / "objects" / "info" / "alternates").write_bytes(
            f"{git_common_dir}/objects\n".encode("utf-8")
        )

        # 复制全部证据文件、运行时源文件、设备头文件、README 与随包声明配置。
        copied_files = [
            *check_legal_review.EXPECTED_EVIDENCE_FILES,
            *check_legal_review.RUNTIME_FILES,
            check_legal_review.DEVICE_HEADER,
            "doc/stc32/LEGAL_REVIEW_SCOPE.json",
            "README.md",
            "README.zh-CN.md",
            "support/stc32/tools/install_identity.py",
        ]
        for relative in sorted(set(copied_files)):
            src = REPOSITORY / relative
            dst = root / relative
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

        # 为其余组件的 path_globs 写入最小占位文件，满足 glob 非空校验。
        placeholders = [
            "src/mcs251/main.c",
            "sdas/as251/mcs251mch.c",
            "sdas/as251/tests/placeholder.asm",
            "sim/ucsim/src/sims/s51.src/uc251.cc",
            "sim/ucsim/src/sims/s51.src/test/placeholder.asm",
            "support/stc32/isa/mcs251.yaml",
            "support/stc32/tests/placeholder.py",
            "support/stc32/scripts/placeholder.sh",
            ".github/workflows/ci.yml",
        ]
        for relative in placeholders:
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("placeholder\n", encoding="utf-8")

        return root

    def test_real_repository_passes_inventory_and_oss_binary_release(self) -> None:
        """真实仓库应通过默认模式和公开开源二进制发布门禁。"""
        default_run = self._run_cli()
        self.assertEqual(default_run.returncode, 0, default_run.stderr)
        self.assertIn("approval=inventory-verified", default_run.stdout)
        self.assertIn("commercial_counsel=pending", default_run.stdout)

        binary_run = self._run_cli("--require-binary-release-approval")
        self.assertEqual(binary_run.returncode, 0, binary_run.stderr)
        self.assertIn("approval=maintainer-self-review", binary_run.stdout)
        self.assertIn(
            "status=maintainer-self-review-approved-for-public-oss",
            binary_run.stdout,
        )
        self.assertIn("commercial_counsel=pending", binary_run.stdout)

    def test_windows_packaging_erratum_is_release_specific(self) -> None:
        text = (REPOSITORY / check_legal_review.SIGNOFF_DOCUMENT).read_text(encoding="utf-8")
        self.assertNotIn("5 UCRT64 runtime DLLs", text)
        self.assertNotIn("10 owning-package license texts", text)
        self.assertIn("windows-runtime-components.tsv", text)
        line = next(line for line in text.splitlines()
                    if "Factual erratum for `stc32-mt3-support-20261227`" in line)
        self.assertIn("4 DLLs from 4 MSYS2 packages", line)
        self.assertIn("9 files (8 `COPYING*` files and `libiconv/README`)", line)

    def test_commercial_counsel_gate_remains_fail_closed(self) -> None:
        """未获外部执业律师复核前，商业闭源门禁必须始终拒绝放行。"""
        result = self._run_cli("--require-commercial-counsel-approval")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("external legal counsel", result.stderr)

    def test_staged_copy_passes_baseline_validation(self) -> None:
        """临时最小副本在未篡改时应完整通过校验。"""
        root = self._stage_repo_copy()
        scope = root / "doc/stc32/LEGAL_REVIEW_SCOPE.json"
        components, decisions = check_legal_review.validate_scope(
            scope,
            require_binary_release_approval=True,
            root=root,
        )
        self.assertEqual(components, 8)
        self.assertEqual(decisions, 6)

    def test_git_alternates_survives_windows_text_newlines(self) -> None:
        # Exercise the Windows default even on POSIX. Git reads alternates as
        # LF-delimited paths, so a trailing CR becomes part of the directory.
        def windows_write(path, text, **kwargs):
            kwargs.setdefault("newline", "\r\n")
            with path.open("w", **kwargs) as stream:
                return stream.write(text)

        with mock.patch.object(Path, "write_text", windows_write):
            root = self._stage_repo_copy()
        self.assertNotIn(b"\r", (root / ".git/objects/info/alternates").read_bytes())
        self.assertEqual(check_legal_review.validate_scope(
            root / "doc/stc32/LEGAL_REVIEW_SCOPE.json", True, root=root,
        ), (8, 6))

    def test_tampered_signoff_document_fails_sha256_binding(self) -> None:
        """篡改维护者签署文档任意字节后必须触发哈希不匹配失败。"""
        root = self._stage_repo_copy()
        signoff_doc = root / check_legal_review.SIGNOFF_DOCUMENT
        signoff_doc.write_text(
            signoff_doc.read_text(encoding="utf-8") + "\nextra line\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            check_legal_review.validate_scope(
                root / "doc/stc32/LEGAL_REVIEW_SCOPE.json",
                require_binary_release_approval=True,
                root=root,
            )

    def test_review_cannot_be_rebound_to_different_metadata_or_decisions(self) -> None:
        root = self._stage_repo_copy()
        scope = root / "doc/stc32/LEGAL_REVIEW_SCOPE.json"
        original = scope.read_bytes()
        # Formatting and JSON key order are not part of the decision.
        scope.write_text(json.dumps(json.loads(original), sort_keys=True), encoding="utf-8")
        self.assertEqual(check_legal_review.validate_scope(scope, root=root), (8, 6))
        for field, value in (
            ("reviewer", "another reviewer"),
            ("date", "2026-12-27"),
            ("reviewed_commit", subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=REPOSITORY, text=True,
            ).strip()),
            ("resolution", "REJECTED"),
            ("document_sha256", None),
        ):
            with self.subTest(field=field):
                data = json.loads(original)
                if field == "document_sha256":
                    doc = root / check_legal_review.SIGNOFF_DOCUMENT
                    doc.write_bytes(b"external_legal_counsel_reviewed: false\npending-external-counsel\n")
                    value = hashlib.sha256(doc.read_bytes()).hexdigest()
                if field == "reviewed_commit":
                    data["audit_baseline"]["reviewed_head_commit"] = value
                if field == "resolution":
                    data["open_decisions"][0][field] = value
                else:
                    data["signoff"][field] = value
                scope.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "reviewed scope"):
                    check_legal_review.validate_scope(scope, True, root=root)

    def test_reviewed_commit_must_be_in_candidate_history(self) -> None:
        root = self._stage_repo_copy()
        scope = root / "doc/stc32/LEGAL_REVIEW_SCOPE.json"
        # Both objects are in the store, but this checkout predates the review.
        (root / ".git/refs/heads/stc32").write_bytes(subprocess.check_output(
            ["git", "rev-parse", "6962481"], cwd=REPOSITORY,
        ).strip() + b"\n")
        with self.assertRaisesRegex(ValueError, "ancestor"):
            check_legal_review.validate_scope(scope, True, root=root)

    def test_alternate_scope_cannot_mask_packaged_scope(self) -> None:
        root = self._stage_repo_copy()
        scope = root / "doc/stc32/LEGAL_REVIEW_SCOPE.json"
        scope.write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "packaged scope"):
            check_legal_review.validate_scope(check_legal_review.DEFAULT_SCOPE, True, root=root)

    def test_binary_approval_compares_the_actual_committed_notices(self) -> None:
        root = self._stage_repo_copy()
        scope = root / "doc/stc32/LEGAL_REVIEW_SCOPE.json"
        (root / "LICENSE").write_bytes(b"working copy differs from the packaged blob\n")
        with self.assertRaisesRegex(ValueError, "committed notice.*LICENSE"):
            check_legal_review.validate_scope(scope, True, root=root)

    def test_invalid_evidence_entry_is_a_controlled_cli_error(self) -> None:
        root = self._stage_repo_copy()
        scope = root / "doc/stc32/LEGAL_REVIEW_SCOPE.json"
        data = json.loads(scope.read_bytes())
        data["evidence_files"][0] = []
        scope.write_text(json.dumps(data), encoding="utf-8")
        result = self._run_cli("--root", str(root), "--scope", str(scope))
        self.assertEqual(result.returncode, 1)
        self.assertIn("legal-review-check: FAIL: invalid evidence", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_forged_external_counsel_or_legal_advice_flags_rejected(self) -> None:
        """严禁将维护者自审伪装为外部律师审查或法律意见。"""
        for field, bad_value, pattern in (
            ("external_legal_counsel_reviewed", True, "external_legal_counsel_reviewed"),
            ("not_legal_advice", False, "not_legal_advice"),
        ):
            with self.subTest(field=field):
                root = self._stage_repo_copy()
                scope = root / "doc/stc32/LEGAL_REVIEW_SCOPE.json"
                data = json.loads(scope.read_text(encoding="utf-8"))
                data[field] = bad_value
                scope.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, pattern):
                    check_legal_review.validate_scope(scope, root=root)

    def test_removed_non_counsel_qualification_marker_rejected(self) -> None:
        """删除签署资质中的非外部律师声明必须被拒绝。"""
        root = self._stage_repo_copy()
        scope = root / "doc/stc32/LEGAL_REVIEW_SCOPE.json"
        data = json.loads(scope.read_text(encoding="utf-8"))
        data["signoff"]["qualification"] = "OpenSTC32 Project Owner"
        scope.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "not external legal counsel"):
            check_legal_review.validate_scope(scope, root=root)

    def test_missing_device_header_or_runtime_linking_exception_rejected(self) -> None:
        """移除设备头文件或运行时汇编中的 SDCC 链接例外必须失败。"""
        for relative, pattern in (
            (check_legal_review.DEVICE_HEADER, "device header linking exception"),
            ("device/lib/mcs251/crtxinit.asm", "runtime linking exception"),
        ):
            with self.subTest(file=relative):
                root = self._stage_repo_copy()
                target = root / relative
                text = target.read_text(encoding="utf-8").replace(
                    check_legal_review.EXCEPTION_TEXT, "Removed exception"
                )
                target.write_text(text, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, pattern):
                    check_legal_review.validate_scope(
                        root / "doc/stc32/LEGAL_REVIEW_SCOPE.json",
                        require_binary_release_approval=True,
                        root=root,
                    )

    def test_linking_exception_text_cannot_be_reversed_or_cut_short(self) -> None:
        for name in (check_legal_review.DEVICE_HEADER, *sorted(check_legal_review.RUNTIME_FILES)):
            with self.subTest(name=name):
                root = self._stage_repo_copy()
                path = root / name
                original = path.read_text(encoding="utf-8")
                changed = original.replace("does not by itself", "does by itself")
                self.assertNotEqual(original, changed)
                path.write_text(changed, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "linking exception"):
                    check_legal_review.validate_scope(
                        root / "doc/stc32/LEGAL_REVIEW_SCOPE.json", True, root=root,
                    )

    def test_notices_must_be_present_in_the_actual_declaration(self) -> None:
        root = self._stage_repo_copy()
        scope = root / "doc/stc32/LEGAL_REVIEW_SCOPE.json"
        path = root / "support/stc32/tools/install_identity.py"
        original = path.read_text(encoding="utf-8")
        entry = '"sdas/COPYING3",'
        for label, text in (
            ("comment", original.replace(entry, "# " + entry)),
            ("duplicate", original.replace(entry, entry + entry)),
            ("reassigned", original + "\nNOTICE_FILES = ()\n"),
            ("nonliteral", original.replace("NOTICE_FILES = (", "NOTICE_FILES = tuple(")),
            ("invalid", original + "\nif ?\n"),
            ("missing", None),
        ):
            with self.subTest(label=label):
                if text is None:
                    path.unlink()
                else:
                    path.write_text(text, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "NOTICE_FILES"):
                    check_legal_review.validate_scope(scope, True, root=root)

    def test_missing_or_corrupted_copying3_and_contributing_rejected(self) -> None:
        """缺失或损坏 sdas/COPYING3 与 CONTRIBUTING.md（DCO 1.1）必须失败。"""
        cases = [
            ("sdas/COPYING3", None, "missing or empty evidence file"),
            ("sdas/COPYING3", "not gpl v3\n", "GNU GPL v3"),
            ("CONTRIBUTING.md", "No DCO policy here.\n", "Developer Certificate of Origin"),
            ("README.md", "No disclaimer.\n", "trademark"),
            ("README.zh-CN.md", "无声明\n", "Chinese trademark"),
        ]
        for relative, replacement, pattern in cases:
            with self.subTest(file=relative, missing=replacement is None):
                root = self._stage_repo_copy()
                target = root / relative
                if replacement is None:
                    target.unlink()
                else:
                    target.write_text(replacement, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, pattern):
                    check_legal_review.validate_scope(
                        root / "doc/stc32/LEGAL_REVIEW_SCOPE.json",
                        require_binary_release_approval=True,
                        root=root,
                    )

    def test_duplicate_json_key_rejected(self) -> None:
        """合规清单 JSON 中出现重复键时必须 fail-closed 拒绝。"""
        root = self._stage_repo_copy()
        scope = root / "doc/stc32/LEGAL_REVIEW_SCOPE.json"
        text = scope.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("{"))
        scope.write_text(
            '{"not_legal_advice": false, ' + text[1:],
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            check_legal_review.validate_scope(scope, root=root)

    def test_policy_tampering_and_missing_staged_notice_rejected(self) -> None:
        """篡改分发策略或从随包列表移除 sdas/COPYING3 必须失败。"""
        root = self._stage_repo_copy()
        scope = root / "doc/stc32/LEGAL_REVIEW_SCOPE.json"
        data = json.loads(scope.read_text(encoding="utf-8"))
        data["engineering_release_policy"]["closed_commercial_firmware_distribution"] = (
            "approved"
        )
        scope.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(
            ValueError, "closed_commercial_firmware_distribution"
        ):
            check_legal_review.validate_scope(scope, root=root)

        root2 = self._stage_repo_copy()
        identity = root2 / "support/stc32/tools/install_identity.py"
        identity.write_text(
            identity.read_text(encoding="utf-8").replace('"sdas/COPYING3"', '"REMOVED"'),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "sdas/COPYING3"):
            check_legal_review.validate_scope(
                root2 / "doc/stc32/LEGAL_REVIEW_SCOPE.json",
                require_binary_release_approval=True,
                root=root2,
            )


if __name__ == "__main__":
    unittest.main()
