# OpenSTC32 Maintainer Release & Compliance Sign-Off

> **Status**: Project Owner / Maintainer Self-Review Sign-Off for Public Open-Source Distribution
> **Not Legal Advice**: This record is signed by the project owner and sole author.
> It is **not** an opinion from external legal counsel (`external_legal_counsel_reviewed: false`).
> Commercial closed-firmware warranties and commercial licensing remain `pending-external-counsel`.

## 1. Sign-Off Identity

- **Reviewer**: `zhangerhao <251819788@qq.com>`
- **Organization / Qualification**: `OpenSTC32 Project Owner & Sole Author (maintainer self-review; not external legal counsel)`
- **Repository & Baseline Commit Reviewed**: `erhao007/sdcc-upstream` (`stc32` @ `199834fa3fd004876d9e5ef104a77fd3a3ae324c`, tree `d7c2c25eb3506974ac5fb20efa6ac39446f76df4`)
- **Import Baseline**: `696248181a376550c9a0bdcd5eb32b09c182de76` (SDCC 4.6.0)
- **Date**: `2026-12-26`

## 2. Maintainer Self-Review Decisions

1. **`rights-chain` (`maintainer-self-reviewed`)**:
   - The project owner confirms that all original additions and modifications authored by `zhangerhao <251819788@qq.com>` across `6962481..199834fa` (274 commits) are independent personal works without employer work-for-hire or third-party rights conflicts.
   - Files ported from `gevico/sdcc-c251` (formerly `zevorn/sdcc-c251`, comparison snapshot `912a589d4080c9cd5c5c1faf871c62dd5023580d`) and upstream SDCC retain all original copyright holders (`Chao Liu`, `Alan R. Baldwin`, SDCC/uCsim contributors), license notices, and linking exception texts verbatim.
   - Local changes to `device/lib/mcs251/crtxinit.asm` (`3e73fae`, `e344a28`) are contributed under the file's existing GPL-2.0-or-later with SDCC linking exception.

2. **`device-header-firmware-boundary` (`maintainer-self-reviewed`)**:
   - As sole author of `device/include/mcs251/stc32g12k128.h` (all 16 commits `ee03ca3..8e77260`, clean-room written from public STC32G12K128 and Intel 8XC251SB documentation), `zhangerhao` explicitly grants the standard SDCC linking exception (`As a special exception...`) under `GPL-2.0-or-later`, matching `device/lib/mcs251/*.asm`.
   - `device/include/stdatomic.h` is an inherited SDCC 4.6.0 standard header (1-line `__SDCC_mcs251` macro addition) governed by SDCC's existing `device/include/` licensing terms in `doc/README.txt`.

3. **`isa-and-manual-provenance` (`maintainer-self-reviewed`)**:
   - Confirmed based strictly on public Intel MCS-251 and STC32G documentation and public open-source references (`gevico/sdcc-c251` `instruction-forms.tsv` under GPL-2; `zerog2k/stc_diyclock` de-businessized migration fixture under MIT with `LICENSE.upstream`, `PROVENANCE.md`, and `AUTHORIZATION.md`).
   - Confirmed zero proprietary Keil C251 headers, libraries, startup files, or reverse-engineered code entered the repository.

4. **`binary-notices-and-source-offer` (`maintainer-self-reviewed`)**:
   - Every Linux, macOS, and Windows binary package stages `share/openstc32/licenses/sdcc/` containing `COPYING`, `LICENSE`, `sdas/COPYING3`, `doc/README.txt`, `doc/stc32/THIRD_PARTY.yml`, `doc/stc32/SOURCE_PROVENANCE.json`, `doc/stc32/LEGAL_REVIEW_SCOPE.json`, `doc/stc32/MAINTAINER_RELEASE_SIGNOFF.md`, and `SOURCE.txt` (verified by both `verify_install.py` and `verify_release_assets.py`).
   - Windows packages additionally stage the UCRT64 runtime DLLs and their owning packages' notices. The per-build inventory in `share/openstc32/windows-runtime-components.tsv` lists the packages, versions, license directories and DLLs.
   - **Factual erratum for `stc32-mt3-support-20261227` (Windows x86_64).** The published ZIP contains 4 DLLs from 4 MSYS2 packages (`libgcc_s_seh-1.dll`, `libstdc++-6.dll`, `libwinpthread-1.dll` and `libiconv-2.dll`). Its `share/openstc32/licenses/msys2-ucrt64/` directory contains 9 files (8 `COPYING*` files and `libiconv/README`). This count corrects the packaging record only. The original review date, source baseline and decisions remain unchanged.
   - Tagged public releases must provide the exact public Git source tag and corresponding-source availability for both SDCC and the bundled MSYS2 UCRT64 runtime dependencies.

5. **`names-and-trademarks` (`maintainer-self-reviewed`)**:
   - `README.md`, `README.zh-CN.md`, and release notes state clearly that OpenSTC32 is an independent community port and not an official SDCC, Intel, or STC release, and include explicit trademark attribution disclaimers.

6. **`contribution-policy` (`maintainer-self-reviewed`)**:
   - Public toolchain repository adopts **Developer Certificate of Origin (DCO) 1.1** (`Signed-off-by`) documented in `CONTRIBUTING.md`.

## 3. Distribution Decisions (Separate Per Use Form)

| Distribution Form | Decision | Conditions & Boundaries |
| --- | --- | --- |
| `public source maintenance` | `approved` | Maintainer self-review; preserve upstream notices and `THIRD_PARTY.yml`. |
| `public binary releases` | `approved-with-conditions` | Maintainer self-review; gated on full four-platform CI/release verification, staged notices including `sdas/COPYING3`, and exact corresponding-source availability (including MSYS2 UCRT64 runtime dependency sources for Windows releases). |
| `noncommercial SDK source` | `approved-with-conditions` | Maintainer self-review; permitted with the `stc32g12k128.h` SDCC linking exception in place; SDK itself remains governed by `PolyForm Noncommercial 1.0.0`. |
| `closed commercial firmware` | `pending-external-counsel` | **Not approved by this self-review.** Formal commercial warranties, indemnity, or paid commercial SDK licensing remain blocked pending independent external legal counsel review. |

## 4. Machine Verification Binding

This document is hash-bound into `doc/stc32/LEGAL_REVIEW_SCOPE.json` (`signoff.document_sha256`) and validated fail-closed by `support/stc32/tools/check_legal_review.py`. Any modification to this file, removal of the linking exception in `stc32g12k128.h` or the four MCS-251 runtime assembly files, or removal of `sdas/COPYING3` or `CONTRIBUTING.md` causes release validation to fail.
