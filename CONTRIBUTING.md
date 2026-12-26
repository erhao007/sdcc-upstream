# Contributing to OpenSTC32 Toolchain

Thank you for your interest in contributing to the OpenSTC32 MCS-251 / STC32G
Source Mode toolchain port.

## Developer Certificate of Origin (DCO 1.1)

All contributions to this repository must certify rights to submit the work
under the [Developer Certificate of Origin 1.1](https://developercertificate.org/)
by adding a `Signed-off-by` line to every commit message:

```text
Signed-off-by: Your Name <you@example.com>
```

You can add this line automatically with `git commit -s`. By signing off a
commit, you certify that:

1. The contribution was created in whole or in part by you and you have the
   right to submit it under the open-source license indicated in the file; or
2. The contribution is based upon previous work that, to the best of your
   knowledge, is covered under an appropriate open-source license and you have
   the right under that license to submit that work with modifications; or
3. The contribution was provided directly to you by someone who certified (1),
   (2), or (3) and you have not modified it; and
4. You understand and agree that this project and the contribution are public
   and that a record of the contribution (including all personal information
   you submit with it, including your sign-off) is maintained indefinitely and
   may be redistributed consistent with this project or the open-source
   license(s) involved.

## Clean-Room & Licensing Rules

1. Base all MCS-251 and STC32G work strictly on public Intel MCS-251
   documentation, public STC32G documentation, and SDCC / public FOSS source.
2. Never copy, decompile, disassemble, or reverse engineer Keil C251
   proprietary headers, libraries, startup code, or tools.
3. Preserve all existing upstream copyright headers, license notices, and
   linking exception texts (`COPYING`, `LICENSE`, `sdas/COPYING3`,
   `doc/README.txt`, and per-file headers).
4. Target runtime libraries and target device headers intended for firmware
   builds must clearly document their applicable license and linking exception
   status (see `doc/stc32/LEGAL_REVIEW_SCOPE.json`).
5. Keep patches small, upstream-friendly, and accompanied by automated
   assembler, simulator, or compiler regression tests.
