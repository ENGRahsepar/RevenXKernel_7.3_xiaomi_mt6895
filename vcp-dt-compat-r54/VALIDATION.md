# Validation

## Completed locally (source-only)

- Live remote source SHA-256 was `7c91811360145cad050a2d2c91294b13e99e98a6cbc5a3c7c7cae70eed6585c1` both before patching and at the final read-only check. It is byte-identical to the previously prepared integrated probe/init-cleanup `resolved/vcp_helper.c`.
- `patch -p1` applied the repository-relative patch to a second pristine copy. The result is byte-identical to `resolved/vcp_helper.c`; a dry-run against pristine also passed.
- Static assertions confirmed all four spelling pairs, native-name precedence, one selected legacy-table name for presence plus all six indexed reads, and no added whitespace errors.
- The patch touches only `vcp_helper.c`. Native board-profile inclusion/values, mailbox `enable = 0` ownership initialization, READY/IPI setup and cleanup, and the integrated probe/init error handling were not edited.
- The current `of.h` was checked read-only and provides `of_property_present()`.

No build, modpost, DT compilation, remote modification, or runtime test was run, as requested. These source checks do not establish hardware correctness.

## Remaining build/runtime validation

1. Build the native VCP profile and run modpost; confirm no new undefined symbols and that only the intended native VCP module is loaded.
2. Probe with the existing hyphenated DT and verify unchanged success: native mailbox count/routing, core 0 enablement, READY completion, mailbox IRQ ownership, decoder/encoder IPI, and native-profile VDEC/VENC memory IDs.
3. Probe using an existing R54-style underscore-only DT description and verify `mbox_count`, `core_0`, and valid `legacy_table` now produce the same values as their native aliases. Do not infer success solely from module loading.
4. Test precedence/error cases with a DT test harness or controlled test image: when both names exist, the hyphenated value must win; a malformed hyphenated property with a valid underscore alias must retain the original error behavior rather than silently falling back.
5. Verify all legacy-table cases: absent table remains optional; a valid six-cell table initializes wrapper IPI; short/malformed entries retain the documented log-and-continue behavior; allocation failures still unwind with `-ENOMEM` through the integrated probe cleanup.
6. Exercise the `vcp_mem_key` fallback in a non-IOMMU configuration. The default native IOMMU configuration compiles this read out, so a default-profile boot cannot validate that branch.
7. Repeat probe deferral and failure-injection checks from the integrated probe/init cleanup, then test READY/error/logger callbacks, decoder/encoder operation, IOMMU mappings, suspend/resume, reset/recovery, and unbind/removal with KASAN/lockdep where available.
