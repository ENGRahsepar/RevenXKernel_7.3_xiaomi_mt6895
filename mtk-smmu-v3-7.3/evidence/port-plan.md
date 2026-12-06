# Bounded MediaTek SMMUv3 / Linux 7.3 provider-port plan

> **Status:** superseded by the implemented patch series in `patches/` and the results in `evidence/implementation-notes.md`. This file is retained only as investigation history.

## Decision

A complete provider port is not a safe bounded patch. The external provider is almost identical to the unbuilt core MediaTek copy, but the actual 7.3 generic driver differs from that MediaTek driver by 1,995 insertions and 1,671 deletions. There are also independent attach/PASID, domain-allocation, implementation-hook, and custom page-table-allocator API gaps. Enabling the old source after only cosmetic `iommu_ops` edits would not produce a supportable provider.

The safe next patch is therefore source-only preparation; it deliberately does **not** add the Kbuild target or claim to resolve modpost by itself.

## Source and build selection

Use the external vendor copy as the single provider implementation:

`vendor/mediatek/kernel_modules/platform/mt6895/mtk-iommu/arm/arm-smmu-v3/`

Reasons:

- The active configuration already has `CONFIG_DEVICE_MODULES_ARM_SMMU_V3=m` and leaves the core `CONFIG_ARM_SMMU_V3` disabled.
- The external `arm-smmu-v3.c` differs from the unbuilt core MediaTek copy only by its local header name.
- The external `mtk-smmu-v3.c` differs from the core copy by that header name and the missing direct feature wrappers.
- Selecting the external provider avoids wiring a second core driver and makes the external `arm_smmu_v3.ko` the sole provider of `iommu_dev_disable_feature`.

Do not enable both core and external drivers. The current core MediaTek files remain references, not a second implementation to link.

The eventual Kbuild target should follow the existing `arm_smmu_v3` Bazel source list, with these seven C objects:

1. `arm-smmu-v3.c`
2. `arm-smmu-v3-common.c`
3. `arm-smmu-v3-impl.c`
4. `io-pgtable-arm-common.c`
5. `mtk-io-pgtable-arm.c`
6. `mtk-smmu-ssid.c`
7. `mtk-smmu-v3.c`

The Kbuild addition is deferred until Phases 2–4 are complete. No defconfig change is needed. `CONFIG_ARM_SMMU_V3` must remain off while the external provider is selected.

## Phase 1 — ready preparatory patch

`patches/0001-mtk-smmu-v3-feature-provider-preparation.patch` makes only these evidence-backed changes:

- Remove the obsolete public `iommu_ops` initializers `remove_dev_pasid`, `dev_enable_feat`, `dev_disable_feat`, and `pgsize_bitmap`.
- Remove both writes that aggregate page sizes into the deleted `arm_smmu_ops.iommu_ops.pgsize_bitmap` member. The valid per-domain assignment `smmu_domain->domain.pgsize_bitmap = pgtbl_cfg.pgsize_bitmap` remains unchanged, matching the current 7.3 generic driver, which has no global ops bitmap.
- Keep `arm_smmu_remove_dev_pasid()` and its direct MediaTek SSID caller. Only the removed core callback is detached; SSID teardown is not deleted.
- Delete the now-unreferenced legacy `arm_smmu_dev_enable_feature()` and `arm_smmu_dev_disable_feature()` entry points. Their public callback slots and the generic `IOMMU_DEV_FEAT_IOPF`/`IOMMU_DEV_FEAT_SVA` identifiers no longer exist in current 7.3. This is not used as a reason to remove the MediaTek private implementation callbacks.
- Copy the existing direct `iommu_dev_disable_feature()` wrapper verbatim from the current unbuilt core MediaTek source into the selected external source. Its chain remains exactly:
  `iommu_dev_disable_feature` → `mtk_smmu_dev_disable_feature` → `set_dev_bypass_smmu_s1(dev, false)`.
  No return values, feature-bit updates, STE updates, or unsupported-feature handling are changed.

This patch changes no active build because no Kbuild target is added. It does not produce `arm_smmu_v3.ko` and does not clear the DRM modpost error alone.

## Phase 2 — domain allocation and nesting

Use the current generic 7.3 implementation as the behavioral reference, while retaining MediaTek-specific finalization and implementation callbacks:

- Replace separate legacy `domain_alloc_paging` / `domain_alloc_user` handling with the current `domain_alloc_paging_flags` model.
- Rework `arm_smmu_domain_alloc_user()` into a flags-aware allocator supporting the required dirty-tracking, PASID, and nesting cases. Preserve MediaTek `arm_smmu_domain_finalise()`, stage selection, SSID state, RPM handling, and error unwinding.
- Remove the obsolete `domain_ops.enable_nesting` initializer only after folding its S2 transition into the new allocation path. Do not merely delete nesting behavior.
- Keep page-size policy on `iommu_domain.pgsize_bitmap`; do not recreate the removed global `iommu_ops` member.
- Compare release-domain and domain-free behavior with current `arm_smmu_domain_free()` / blocked-domain handling before enabling the provider.

Reference: current `arm-smmu-v3.c:3205` (`arm_smmu_domain_alloc_paging_flags`) and the current ops table at `3494`.

## Phase 3 — attach and PASID/SSID lifecycle

Port the whole lifecycle together rather than changing only prototypes:

- Add the current `old_domain` argument to `arm_smmu_attach_dev()`, identity/blocked attach paths, and their callers.
- Add the current `old` argument to `arm_smmu_s1_set_dev_pasid()` and `arm_smmu_set_pasid()`.
- Use the supplied old domain in attach state instead of re-querying attachment state. Where the current driver uses `iommu_driver_get_domain_for_dev()`, preserve that driver-only distinction; do not blindly rename unrelated MediaTek SSID users of the still-existing `iommu_get_domain_for_dev()` API.
- Port current attach-release/old-domain invalidation handling while retaining MediaTek RPM and implementation hooks.
- Rework the private `arm_smmu_remove_dev_pasid()` / `arm_smmu_remove_dev_ssid()` path using the current blocking-PASID teardown as reference, including safe STE downgrade and the now-required `attach_dev(..., old)` argument.

Reference: current `arm-smmu-v3.c:2889`, `2963`, `2989`, and `3064`.

## Phase 4 — associated sources and allocator

These are independent blockers, not optional cleanup:

- `io-pgtable-arm-common.c` uses `arm_lpae_iopte`, `struct arm_lpae_io_pgtable`, and related internals that are absent from the actual current `drivers/iommu/io-pgtable-arm.h`. Either port the MediaTek contiguous-PTE behavior to the current `drivers/iommu/io-pgtable-arm.c` implementation or carry a complete, matching private allocator implementation. The small debug-only decoder header is not evidence of a complete allocator port.
- Audit the custom `arm-smmu-v3-common.c` against its matched MediaTek header and the current public IOMMU registration APIs. It is not interchangeable with the current generic common source.
- The current generic `arm_smmu_impl_ops` is a useful reference but currently probes the Tegra implementation only. The old `arm-smmu-v3-impl.c` is not a drop-in MediaTek implementation for the current generic driver. Preserve the matched MediaTek implementation/common stack unless deliberately rebasing all custom hooks.
- Keep the still-valid MediaTek SSID APIs and runtime-PM/feature behavior. No API replacement is justified solely by a similar name in the generic driver.

## Phase 5 — build, link, and verification gate

Only after Phases 2–4 have a reviewed source result:

1. Add the seven-object `arm_smmu_v3` Kbuild target under `CONFIG_DEVICE_MODULES_ARM_SMMU_V3`, with the existing Bazel include requirements (`drivers/iommu` private headers and MediaTek headers) and dependency closure (`iommu_debug`, `mtk_iommu_util`, `smmu_secure`, and `mtk-smi-dbg` as applicable).
2. Keep core `CONFIG_ARM_SMMU_V3` disabled so the direct wrapper is linked exactly once from external `arm_smmu_v3.ko`.
3. In a separately authorized build, compile the provider before enabling it in the full vendor build. Then run modpost with combined core/external symbol data and require one `iommu_dev_disable_feature` provider and no exported-twice diagnostic.
4. Only after link success, audit module order/dependency packaging. Runtime validation must separately prove MediaTek probe/RPM behavior and the bypass-S1 transition back to S1 translation; a successful modpost is not runtime evidence.

## R54 boundary

R54 has the old generic `iommu_dev_disable_feature()` dispatch through `iommu_ops.dev_disable_feat`, but its ARM SMMU callback handles SVA only. No `IOMMU_DEV_FEAT_BYPASS_S1` implementation exists in R54 `drivers/iommu` or `include/linux`. Therefore R54 establishes the old dispatch model, not the bypass-S1 semantics. Those semantics must come from the current MediaTek `mtk-smmu-v3.c`, which the preparatory patch leaves unchanged.
