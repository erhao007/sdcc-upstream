#!/usr/bin/env python3
"""校验 OpenSTC32 开源发布合规清单与维护者自审签署绑定（fail-closed）。

本脚本执行确定性的模式、文件哈希、链接例外与边界校验。
它严格区分维护者自审签署（公开发行开源工具链）与独立外部律师审查
（商业闭源固件担保）；在缺乏外部律师签署时，商业闭源门禁始终拒绝放行。
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

from install_identity import NOTICE_ROOT, notice_payload


ROOT = Path(__file__).resolve().parents[3]
SCOPE_FILE = "doc/stc32/LEGAL_REVIEW_SCOPE.json"
DEFAULT_SCOPE = ROOT / SCOPE_FILE
# Independent reference for the 2026-12-26 record, including the document
# digest, reviewer, reviewed commit and six decisions. Change only on review.
REVIEWED_SCOPE_SHA256 = "26967a5298e5e704f0ccdd5ef2ad699dbb46faba04f1938298be192d084df3b2"
RUNTIME_FILES = {
    "device/lib/mcs251/atomic_flag_clear.asm",
    "device/lib/mcs251/atomic_flag_test_and_set.asm",
    "device/lib/mcs251/crtxclear.asm",
    "device/lib/mcs251/crtxinit.asm",
}
DEVICE_HEADER = "device/include/mcs251/stc32g12k128.h"
SIGNOFF_DOCUMENT = "doc/stc32/MAINTAINER_RELEASE_SIGNOFF.md"
EXCEPTION_TEXT = "As a special exception"
RUNTIME_EXCEPTION = (
    EXCEPTION_TEXT + ", if you link this library with other files, some of which are "
    "compiled with SDCC, to produce an executable, this library does not by itself "
    "cause the resulting executable to be covered by the GNU General Public License."
)
HEADER_EXCEPTION = (
    RUNTIME_EXCEPTION + " This exception does not however invalidate any other reasons "
    "why the executable file might be covered by the GNU General Public License."
)
EXPECTED_SCHEMA = "openstc32.legal-review-scope.v2"
EXPECTED_STATUS = "maintainer-self-review-approved-for-public-oss"
EXPECTED_REPOSITORY = "erhao007/sdcc-upstream"
EXPECTED_IMPORT_COMMIT = "6962481"
EXPECTED_DELTA_COMMAND = "git diff --name-status 6962481..HEAD"
EXPECTED_CLASSIFICATION_STATUS = "maintainer-self-reviewed-pending-external-counsel"
EXPECTED_COMPONENT_REVIEW_STATUS = "maintainer-self-reviewed-pending-external-counsel"
EXPECTED_EVIDENCE_FILES = {
    "COPYING",
    "LICENSE",
    "sdas/COPYING3",
    "CONTRIBUTING.md",
    "doc/README.txt",
    "doc/stc32/SOURCE_PROVENANCE.json",
    "doc/stc32/THIRD_PARTY.yml",
    "doc/stc32/UPSTREAM_SYNC.md",
    "doc/stc32/LEGAL_REVIEW_CHECKLIST.md",
    SIGNOFF_DOCUMENT,
}
EXPECTED_COMPONENT_IDS = {
    "sdcc-inherited-mixed-license-baseline",
    "mcs251-compiler-backend",
    "mcs251-assembler-linker",
    "mcs251-simulator",
    "mcs251-runtime-with-linking-exception",
    "stc32g12k128-device-header",
    "stc32-isa-tests-tools-and-scripts",
    "stc32-documentation-and-release-metadata",
}
EXPECTED_DECISION_IDS = {
    "rights-chain",
    "device-header-firmware-boundary",
    "isa-and-manual-provenance",
    "binary-notices-and-source-offer",
    "names-and-trademarks",
    "contribution-policy",
}
EXPECTED_RELEASE_POLICY = {
    "public_toolchain_source_maintenance": "approved-maintainer-self-review",
    "public_binary_releases": "approved-with-conditions-maintainer-self-review",
    "noncommercial_sdk_source": "approved-with-conditions-maintainer-self-review",
    "closed_commercial_firmware_distribution": "blocked-pending-external-legal-counsel",
}
REQUIRED_NOTICE_STAGED = {
    "COPYING",
    "LICENSE",
    "sdas/COPYING3",
    "doc/README.txt",
    "doc/stc32/THIRD_PARTY.yml",
    "doc/stc32/SOURCE_PROVENANCE.json",
    SCOPE_FILE,
    SIGNOFF_DOCUMENT,
}
HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def fail(message: str) -> None:
    """统一抛出可捕获的校验失败异常。"""
    raise ValueError(message)


def unique_json_object(pairs: list[tuple[str, object]]) -> dict:
    """解析 JSON 对象时拒绝任意层级的重复键。"""
    result: dict = {}
    for key, value in pairs:
        if key in result:
            fail(f"duplicate JSON key: {key!r}")
        result[key] = value
    return result


def require_string(item: dict, key: str, context: str) -> str:
    """确认字典字段为非空字符串。"""
    value = item.get(key)
    if not isinstance(value, str) or not value.strip():
        fail(f"{context}: {key} must be a non-empty string")
    return value


def matched_files(root: Path, pattern: str) -> list[Path]:
    """安全展开仓库内相对 glob，禁止绝对路径和父目录逃逸。"""
    candidate = Path(pattern)
    if candidate.is_absolute() or ".." in candidate.parts:
        fail(f"unsafe path glob: {pattern}")
    return sorted(path for path in root.glob(pattern) if path.is_file())


def verify_git_commit(root: Path, commit: str, label: str) -> None:
    """核实指定提交 ID 在仓库 Git 对象库中为真实 commit 对象。"""
    object_type = subprocess.check_output(
        [
            "git",
            "-c",
            "safe.directory=*",
            "--no-replace-objects",
            "cat-file",
            "-t",
            commit,
        ],
        cwd=root,
        stderr=subprocess.DEVNULL,
        text=True,
    ).strip()
    if object_type != "commit":
        fail(f"{label} is not a commit: {commit} ({object_type})")


def verify_notice_declaration(root: Path) -> None:
    """Inspect the declaration without executing a script supplied via --root."""
    script = root / "support/stc32/tools/install_identity.py"
    if not script.is_file():
        fail("missing install_identity.py NOTICE_FILES declaration")
    try:
        module = ast.parse(script.read_text(encoding="utf-8"))
    except SyntaxError as error:
        fail(f"cannot parse install_identity.py NOTICE_FILES: {error}")
    writes = [
        node for node in ast.walk(module)
        if isinstance(node, ast.Name) and node.id == "NOTICE_FILES"
        and not isinstance(node.ctx, ast.Load)
    ]
    if len(writes) != 1:
        fail("install_identity.py must define NOTICE_FILES exactly once")
    for node in module.body:
        if isinstance(node, ast.Assign) and node.targets == writes:
            if isinstance(node.value, ast.Tuple) and all(
                isinstance(item, ast.Constant) and isinstance(item.value, str)
                for item in node.value.elts
            ):
                names = [item.value for item in node.value.elts]
                missing = REQUIRED_NOTICE_STAGED.difference(names)
                if missing:
                    fail(f"NOTICE_FILES missing required notices: {sorted(missing)}")
                if len(names) != len(REQUIRED_NOTICE_STAGED):
                    fail("NOTICE_FILES contains duplicate or unexpected notices")
                return
    fail("NOTICE_FILES must be a top-level tuple of string literals")


def verify_exception(root: Path, relative: str) -> None:
    """Match the full grant in the leading comment, including the header-only sentence."""
    text = (root / relative).read_text(encoding="utf-8")
    if relative == DEVICE_HEADER:
        comment = text.partition("*/")[0].rstrip("-")
        expected, label = HEADER_EXCEPTION, "device header"
    else:
        lines = text.partition("\n\n")[0].splitlines()
        comment = " ".join(line.removeprefix(";") for line in lines).rstrip("-")
        expected, label = RUNTIME_EXCEPTION, "runtime"
    normalized = " ".join(comment.split())
    if normalized.count(EXCEPTION_TEXT) != 1 or not normalized.endswith(expected):
        fail(f"{label} linking exception missing or changed: {relative}")


def validate_scope(
    scope_path: Path,
    require_binary_release_approval: bool = False,
    require_commercial_counsel_approval: bool = False,
    root: Path = ROOT,
) -> tuple[int, int]:
    """执行完整合规清单与维护者自审签署强校验。"""
    root = root.resolve()
    scope_bytes = scope_path.read_bytes()
    if (require_binary_release_approval and scope_path.resolve() != root / SCOPE_FILE
            and scope_bytes != (root / SCOPE_FILE).read_bytes()):
        fail("binary approval requires the packaged scope")
    data = json.loads(
        scope_bytes.decode("utf-8"),
        object_pairs_hook=unique_json_object,
    )
    if not isinstance(data, dict):
        fail("legal-review scope must be a JSON object")

    if data.get("schema") != EXPECTED_SCHEMA:
        fail("unexpected legal-review schema")
    if data.get("status") != EXPECTED_STATUS:
        fail("unexpected legal-review status")
    if data.get("not_legal_advice") is not True:
        fail("not_legal_advice must be true")
    if data.get("external_legal_counsel_reviewed") is not False:
        fail("external_legal_counsel_reviewed must remain false without external counsel")
    if data.get("repository") != EXPECTED_REPOSITORY:
        fail(f"repository must remain {EXPECTED_REPOSITORY}")

    # 校验维护者自审签署记录与文档 SHA-256 强绑定。
    signoff = data.get("signoff")
    if not isinstance(signoff, dict):
        fail("signoff must be an object")
    if signoff.get("type") != "maintainer-self-review":
        fail("signoff.type must be maintainer-self-review")
    require_string(signoff, "reviewer", "signoff")
    qualification = require_string(signoff, "qualification", "signoff")
    if "not external legal counsel" not in qualification.lower():
        fail("signoff.qualification must explicitly state not external legal counsel")
    reviewed_commit = require_string(signoff, "reviewed_commit", "signoff")
    if not HEX40.fullmatch(reviewed_commit):
        fail("signoff.reviewed_commit must be a 40-character lowercase SHA-1")
    verify_git_commit(root, reviewed_commit, "signoff reviewed_commit")
    signoff_date = require_string(signoff, "date", "signoff")
    if not ISO_DATE.fullmatch(signoff_date):
        fail("signoff.date must use YYYY-MM-DD format")
    signoff_doc = require_string(signoff, "document", "signoff")
    if signoff_doc != SIGNOFF_DOCUMENT:
        fail(f"signoff.document must be {SIGNOFF_DOCUMENT}")
    expected_sha256 = require_string(signoff, "document_sha256", "signoff")
    if not HEX64.fullmatch(expected_sha256):
        fail("signoff.document_sha256 must be a 64-character lowercase SHA-256")
    signoff_path = root / signoff_doc
    if not signoff_path.is_file():
        fail(f"missing signoff document: {signoff_doc}")
    signoff_bytes = signoff_path.read_bytes()
    actual_sha256 = hashlib.sha256(signoff_bytes).hexdigest()
    if actual_sha256 != expected_sha256:
        fail(
            f"signoff document SHA-256 mismatch: expected={expected_sha256} "
            f"actual={actual_sha256}"
        )
    signoff_text = signoff_bytes.decode("utf-8")
    if "external_legal_counsel_reviewed: false" not in signoff_text:
        fail("signoff document must preserve non-counsel boundary marker")
    if "pending-external-counsel" not in signoff_text:
        fail("signoff document must keep commercial warranty pending-external-counsel")

    # 校验审计基线提交与增量比较命令。
    baseline = data.get("audit_baseline")
    if not isinstance(baseline, dict):
        fail("audit_baseline must be an object")
    import_commit = require_string(baseline, "sdcc_import_commit", "audit_baseline")
    if import_commit != EXPECTED_IMPORT_COMMIT:
        fail(f"audit baseline must remain {EXPECTED_IMPORT_COMMIT}")
    verify_git_commit(root, import_commit, "audit baseline")
    if baseline.get("reviewed_head_commit") != reviewed_commit:
        fail("audit_baseline.reviewed_head_commit must match signoff.reviewed_commit")
    if baseline.get("delta_command") != EXPECTED_DELTA_COMMAND:
        fail("audit baseline delta command changed")
    if baseline.get("classification_status") != EXPECTED_CLASSIFICATION_STATUS:
        fail("audit baseline classification_status is invalid")

    # 校验四类分发策略及外部律师阻断门禁。
    release_policy = data.get("engineering_release_policy")
    if not isinstance(release_policy, dict):
        fail("engineering_release_policy must be an object")
    if set(release_policy) != set(EXPECTED_RELEASE_POLICY):
        fail("engineering_release_policy keys mismatch expected distribution matrix")
    for key, expected_value in EXPECTED_RELEASE_POLICY.items():
        if release_policy.get(key) != expected_value:
            fail(f"engineering_release_policy.{key} must be {expected_value}")
    if require_commercial_counsel_approval:
        fail(
            "commercial closed-firmware distribution and warranties remain "
            "blocked pending independent external legal counsel review"
        )

    # 校验必备证据文件与关键条款内容。
    evidence_files = data.get("evidence_files")
    if not isinstance(evidence_files, list) or not evidence_files:
        fail("evidence_files must be a non-empty list")
    if not all(isinstance(item, str) for item in evidence_files):
        fail("invalid evidence file entry: expected a string")
    if len(evidence_files) != len(set(evidence_files)):
        fail("evidence_files contains duplicate entries")
    if set(evidence_files) != EXPECTED_EVIDENCE_FILES:
        fail("evidence_files must cover the complete compliance evidence set")
    for relative in evidence_files:
        file_path = root / relative
        if not file_path.is_file() or not file_path.read_bytes().strip():
            fail(f"missing or empty evidence file: {relative!r}")

    copying3_text = (root / "sdas/COPYING3").read_text(encoding="utf-8")
    if "GNU GENERAL PUBLIC LICENSE" not in copying3_text or "Version 3" not in copying3_text:
        fail("sdas/COPYING3 does not contain GNU GPL v3 notice text")

    contributing_text = (root / "CONTRIBUTING.md").read_text(encoding="utf-8")
    if "Developer Certificate of Origin" not in contributing_text or "Signed-off-by" not in contributing_text:
        fail("CONTRIBUTING.md must document Developer Certificate of Origin (Signed-off-by)")

    readme_en = root / "README.md"
    readme_zh = root / "README.zh-CN.md"
    if not readme_en.is_file() or "trademark" not in readme_en.read_text(encoding="utf-8").lower():
        fail("README.md must include trademark non-endorsement notice")
    if not readme_zh.is_file() or "商标" not in readme_zh.read_text(encoding="utf-8"):
        fail("README.zh-CN.md must include Chinese trademark non-endorsement notice")

    # 校验随包声明配置已纳入全部必备许可证与签署文件。
    verify_notice_declaration(root)

    # 校验八大组件覆盖与链接例外源码落地。
    components = data.get("components")
    if not isinstance(components, list) or not components:
        fail("components must be a non-empty list")
    ids: set[str] = set()
    component_files: dict[str, set[str]] = {}
    components_by_id: dict[str, dict] = {}
    for component in components:
        if not isinstance(component, dict):
            fail("component entries must be objects")
        component_id = require_string(component, "id", "component")
        if component_id in ids:
            fail(f"duplicate component id: {component_id}")
        ids.add(component_id)
        components_by_id[component_id] = component
        for field in (
            "declared_license",
            "linking_exception",
            "review_status",
            "required_action",
        ):
            require_string(component, field, component_id)
        if component["review_status"] != EXPECTED_COMPONENT_REVIEW_STATUS:
            fail(f"{component_id}: unexpected review_status {component['review_status']!r}")
        globs = component.get("path_globs")
        if not isinstance(globs, list) or not globs:
            fail(f"{component_id}: path_globs must be a non-empty list")
        files: set[str] = set()
        for pattern in globs:
            if not isinstance(pattern, str) or not pattern:
                fail(f"{component_id}: invalid path glob")
            matches = matched_files(root, pattern)
            if not matches:
                fail(f"{component_id}: path glob matched no files: {pattern}")
            files.update(path.relative_to(root).as_posix() for path in matches)
        component_files[component_id] = files

    if ids != EXPECTED_COMPONENT_IDS:
        fail("component inventory is incomplete or contains an unknown component")

    runtime_id = "mcs251-runtime-with-linking-exception"
    if component_files.get(runtime_id) != RUNTIME_FILES:
        fail("runtime exception component must cover exactly the four runtime sources")
    if components_by_id[runtime_id]["linking_exception"] != "present":
        fail("runtime component must record its linking exception as present")
    for relative in sorted(RUNTIME_FILES):
        verify_exception(root, relative)

    header_id = "stc32g12k128-device-header"
    if component_files.get(header_id) != {DEVICE_HEADER}:
        fail("device-header component must cover exactly stc32g12k128.h")
    if components_by_id[header_id]["linking_exception"] != "present":
        fail("device header must record its linking exception as present")
    verify_exception(root, DEVICE_HEADER)

    # 校验六项合规决定均已完成维护者自审且保留外部律师待审状态。
    decisions = data.get("open_decisions")
    if not isinstance(decisions, list) or not decisions:
        fail("open_decisions must be a non-empty list")
    decision_ids: set[str] = set()
    for decision in decisions:
        if not isinstance(decision, dict):
            fail("open decision entries must be objects")
        decision_id = require_string(decision, "id", "open_decision")
        if decision_id in decision_ids:
            fail(f"duplicate open decision id: {decision_id}")
        decision_ids.add(decision_id)
        if decision.get("status") != "maintainer-self-reviewed":
            fail(f"{decision_id}: decision status must be maintainer-self-reviewed")
        if decision.get("external_counsel_status") != "pending":
            fail(f"{decision_id}: external_counsel_status must remain pending")
        require_string(decision, "question", decision_id)
        require_string(decision, "resolution", decision_id)

    if decision_ids != EXPECTED_DECISION_IDS:
        fail("open-decision inventory is incomplete or contains an unknown decision")

    # Keep specific diagnostics above, then check all remaining fields against
    # the reviewed record. Rehashing a replacement document alone is insufficient.
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)
    if hashlib.sha256(canonical.encode("ascii")).hexdigest() != REVIEWED_SCOPE_SHA256:
        fail("record differs from the reviewed scope")
    history = subprocess.run(
        ["git", "--no-replace-objects", "merge-base", "--is-ancestor", reviewed_commit, "HEAD"],
        cwd=root, stderr=subprocess.PIPE, text=True,
    )
    if history.returncode:
        fail(f"reviewed commit is not a verified ancestor of HEAD: {reviewed_commit}")
    if require_binary_release_approval:
        # The packager reads Git blobs. Reject a worktree-only fix, a symlink
        # to the reviewed text, or a payload missing one of the eight notices.
        try:
            payload = notice_payload(root, "HEAD")
        except SystemExit as error:
            fail(str(error))
        for name in sorted(REQUIRED_NOTICE_STAGED):
            path = root / name
            if path.is_symlink() or payload.get(f"{NOTICE_ROOT}/{name}") != path.read_bytes():
                fail(f"committed notice differs from reviewed file: {name}")

    return len(components), len(decisions)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scope", type=Path)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument(
        "--require-binary-release-approval",
        action="store_true",
        help="fail unless the hash-bound compliance sign-off permits public OSS binary releases",
    )
    parser.add_argument(
        "--require-commercial-counsel-approval",
        action="store_true",
        help="fail unless independent external legal counsel approved commercial closed-firmware distribution",
    )
    args = parser.parse_args()
    try:
        component_count, decision_count = validate_scope(
            (args.scope or args.root / SCOPE_FILE).resolve(),
            require_binary_release_approval=args.require_binary_release_approval,
            require_commercial_counsel_approval=args.require_commercial_counsel_approval,
            root=args.root.resolve(),
        )
    except (OSError, ValueError, json.JSONDecodeError, subprocess.CalledProcessError) as error:
        print(f"legal-review-check: FAIL: {error}", file=sys.stderr)
        return 1
    approval_mode = (
        "maintainer-self-review" if args.require_binary_release_approval else "inventory-verified"
    )
    print(
        "legal-review-check: PASS "
        f"components={component_count} decisions={decision_count} "
        f"approval={approval_mode} "
        f"status={EXPECTED_STATUS} "
        "commercial_counsel=pending"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
