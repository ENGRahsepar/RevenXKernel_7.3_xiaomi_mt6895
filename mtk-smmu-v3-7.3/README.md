# External MediaTek SMMUv3 provider for Linux 7.3

## Implemented result

The resolved tree now contains the complete external provider source changes and Kbuild selection, not just the earlier preparatory work. Apply these repository-relative patches in order:

1. `patches/0001-mtk-smmu-v3-feature-provider-preparation.patch`
2. `patches/0002-mtk-smmu-v3-7.3-domain-pasid.patch`
3. `patches/0003-mtk-smmu-v3-7.3-associated-sources.patch`
4. `patches/0004-mtk-smmu-v3-7.3-kbuild.patch`

If the preparatory patch is already present, apply only 0002–0004.

The final Kbuild adds the seven-source `arm_smmu_v3` module under the already-enabled `CONFIG_DEVICE_MODULES_ARM_SMMU_V3=m`. Core `CONFIG_ARM_SMMU_V3` stays disabled, leaving one external provider and one direct `iommu_dev_disable_feature` export. No defconfig, DRM, camera, native-profile, or R54 source is changed.

## Addressed gaps

- Current flags-based paging-domain allocation, PASID and dirty-tracking flags, nest-parent state, and S2FWB configuration.
- Current `old_domain` / `old` attach and PASID signatures, including blocked-domain PASID removal while preserving the MediaTek SSID teardown path.
- Removed `domain_alloc`, global `pgsize_bitmap`, `remove_dev_pasid`, generic feature callbacks, `domain_alloc_user`, and `enable_nesting` usages.
- MediaTek implementation/common selection and standalone include dependencies; no replacement of the real MediaTek hooks with generic stubs.
- Current ARM LPAE walk, `put_pages`, init-fns, and page-allocation APIs, with a complete module-private LPAE type header and the contiguous-PTE/dirty-tracking logic retained.
- Exactly one unchanged direct bypass-S1 wrapper in the selected provider.

Detailed per-area semantics and verification boundaries are in `evidence/implementation-notes.md`.

## Local validation

- All seven provider translation units pass local Android clang 22 `-fsyntax-only` checks using current source and generated headers. See `validation/syntax-summary.txt` and `validation/syntax/`.
- The four patches dry-run and apply in series, and the result matches `resolved/` exactly. See `validation/patch-application.txt`.
- Static assertions cover the current ops signatures, allocator conversions, Kbuild object list, and single direct wrapper. See `validation/static-assertions.txt`.

No objects were emitted and no Kbuild, module link, modpost, or runtime test was run. Final symbol linking and runtime SMMU behavior must therefore still be validated separately; this work does not claim device probe or bypass-S1 runtime success.

## Layout

- `pristine/`: full original external provider sources and Kbuild fetched read-only.
- `resolved/`: complete final sources and Kbuild.
- `patches/`: incremental repository-relative patch series and checksums.
- `reference/current/`: current generic/core API references used for the migrations.
- `validation/`: patch, syntax, and static-check evidence.
- `mirror/`, `toolchain/`: local-only inputs for the syntax checks; not part of the patch.

No remote files or git state were changed. No integration-tree files, commits, pushes, or remote builds were made.
