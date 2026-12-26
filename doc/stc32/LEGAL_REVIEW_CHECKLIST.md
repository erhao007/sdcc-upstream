# OpenSTC32 legal & release compliance checklist

This document tracks the open-source compliance inventory, maintainer
self-review sign-off, and remaining external-counsel boundaries. It is not
legal advice.

The machine-readable scope is
[`LEGAL_REVIEW_SCOPE.json`](LEGAL_REVIEW_SCOPE.json), hash-bound to
[`MAINTAINER_RELEASE_SIGNOFF.md`](MAINTAINER_RELEASE_SIGNOFF.md). Validate it
with:

```sh
python3 support/stc32/tools/check_legal_review.py
python3 support/stc32/tools/check_legal_review.py --require-binary-release-approval
```

Commercial closed-firmware legal warranty checks remain fail-closed blocked
until external counsel review is completed:

```sh
python3 support/stc32/tools/check_legal_review.py --require-commercial-counsel-approval
```

## Engineering inventory & maintainer self-review completed (2026-12-26)

- [x] Preserve `COPYING`, `LICENSE`, `sdas/COPYING3`, `doc/README.txt`, and
  per-file notices as the authoritative inherited license sources.
- [x] Record the SDCC import baseline (`6962481`) and a reproducible command
  for listing every changed path (`git diff --name-status 6962481..HEAD`).
- [x] Record the linking exception text in the four MCS-251 runtime assembly
  files (`atomic_flag_clear.asm`, `atomic_flag_test_and_set.asm`,
  `crtxclear.asm`, `crtxinit.asm`) and preserve `Chao Liu` attribution and
  `gevico/sdcc-c251` comparison snapshot provenance in `THIRD_PARTY.yml`.
- [x] Grant the standard SDCC `GPL-2.0-or-later` linking exception in
  `device/include/mcs251/stc32g12k128.h` by sole author `zhangerhao`
  (`2026-12-26`) and enforce its presence in `check_legal_review.py`.
- [x] Preserve source provenance and third-party review status in
  `SOURCE_PROVENANCE.json` and `THIRD_PARTY.yml`.
- [x] Keep SDK, EDU, bootloader, bridge firmware, private history, and raw
  hardware logs outside this public repository.
- [x] Stage `COPYING`, `LICENSE`, `sdas/COPYING3`, `doc/README.txt`,
  `doc/stc32/THIRD_PARTY.yml`, `doc/stc32/SOURCE_PROVENANCE.json`,
  `doc/stc32/LEGAL_REVIEW_SCOPE.json`, `doc/stc32/MAINTAINER_RELEASE_SIGNOFF.md`,
  and `SOURCE.txt` under `share/openstc32/licenses/sdcc/` in all platform
  packages, verified at both install and archive gates.
- [x] Publish Developer Certificate of Origin (DCO) 1.1 policy in
  `CONTRIBUTING.md` and trademark non-endorsement disclaimers in `README.md`
  and `README.zh-CN.md`.
- [x] Record maintainer self-review sign-off (`zhangerhao`, non-counsel) for
  public source maintenance, public open-source binary releases (with notices
  and corresponding-source offer), and noncommercial SDK usage in
  `doc/stc32/MAINTAINER_RELEASE_SIGNOFF.md`.

## Remaining external legal counsel items (required before commercial warranties)

- [ ] Engage independent external open-source legal counsel before issuing
  commercial closed-firmware warranties or paid commercial SDK licenses.
- [ ] Run a counsel-approved automated license scanner across the full
  `6962481..HEAD` delta and archive counsel's file-level resolution of the 574
  test/tooling/doc paths without explicit copyright headers.
- [ ] Confirm whether external counsel requires any additional corresponding
  source hosting mechanism beyond GitHub release source archives for the four
  bundled MSYS2 UCRT64 Windows runtime dependency packages.
- [ ] Review macOS signing/notarization and Windows Authenticode terms if
  code-signed installers are added in a future release.

## Sign-off summary

- **Maintainer self-review (public OSS releases)**: Signed `2026-12-26` by
  `zhangerhao <251819788@qq.com>` (`OpenSTC32 Project Owner & Sole Author`;
  not external legal counsel). Full record in
  [`MAINTAINER_RELEASE_SIGNOFF.md`](MAINTAINER_RELEASE_SIGNOFF.md).
- **External legal counsel (closed commercial firmware / commercial SDK)**:
  `pending-external-counsel`.
