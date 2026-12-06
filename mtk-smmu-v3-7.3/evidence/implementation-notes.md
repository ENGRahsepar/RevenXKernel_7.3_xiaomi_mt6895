# Implemented Linux 7.3 external MediaTek SMMUv3 provider

## Source and build selection

The resolved tree keeps the implementation in the external vendor module and adds a seven-object `arm_smmu_v3` target to `vendor/mediatek/kernel_modules/platform/mt6895/mtk-iommu/Kbuild` under `CONFIG_DEVICE_MODULES_ARM_SMMU_V3`:

- `arm-smmu-v3.c`
- `arm-smmu-v3-common.c`
- `arm-smmu-v3-impl.c`
- `io-pgtable-arm-common.c`
- `mtk-io-pgtable-arm.c`
- `mtk-smmu-ssid.c`
- `mtk-smmu-v3.c`

The existing defconfig already selects that option as `m`. No defconfig or native-profile source is changed. Core `CONFIG_ARM_SMMU_V3` remains disabled, so the external module is the only selected provider and the only linked source of `iommu_dev_disable_feature`.

The existing M4U include set is now directory-wide as `ccflags-y`, allowing the SMMUv3 objects to find the same MediaTek headers plus `drivers/iommu` private headers. The object list follows the existing Bazel `arm_smmu_v3` target.

## Domain allocation and nesting

`arm-smmu-v3.c` now registers `domain_alloc_paging_flags` using the actual 7.3 callback signature. Its allocator accepts the current dirty-tracking, PASID, and nest-parent flags, selects S1/S2 as the current generic driver does, and preserves the MediaTek `arm_smmu_domain_finalise()` path and implementation-specific allocator callbacks.

The old `domain_alloc_user` and `domain_ops.enable_nesting` registrations are gone. Nesting is represented by `IOMMU_HWPT_ALLOC_NEST_PARENT`, with S2 selection and `nest_parent` state. The matching `ARM_SMMU_FEAT_S2FWB` bit and current nested-parent `IO_PGTABLE_QUIRK_ARM_S2FWB` configuration are included. The existing normal `domain_alloc_paging` path remains available for ordinary kernel DMA domains.

The private SSID allocator now uses `domain_alloc_paging` / `domain_alloc_paging_flags` and no longer reads removed `iommu_ops.domain_alloc` or `iommu_ops.pgsize_bitmap` members. Per-domain page sizes remain in `iommu_domain.pgsize_bitmap`.

## Attach and PASID/SSID lifecycle

The normal, identity, and blocked attach operations now accept the current `old_domain` argument and use it in `arm_smmu_attach_state` instead of discarding it for a second attachment query.

`arm_smmu_s1_set_dev_pasid()` and `arm_smmu_set_pasid()` accept the current `old` argument and pass it through attachment bookkeeping. Their public-header declaration matches. Driver-domain queries in the PASID paths use `iommu_driver_get_domain_for_dev()`, while unrelated users of the still-existing `iommu_get_domain_for_dev()` API are untouched.

PASID removal is exposed through the current blocked-domain `set_dev_pasid` operation. The implementation reuses the real MediaTek teardown helper, including CD clearing, ATC invalidation, old-domain bookkeeping, and STE downgrade. The private `arm_smmu_remove_dev_ssid()` path remains present; the removed `iommu_ops.remove_dev_pasid` callback is not recreated.

The legacy global ops feature callbacks and global page-size aggregation are not reintroduced.

## MediaTek implementation hooks

The matched MediaTek implementation/common sources remain together; the old implementation was not incorrectly dropped onto the current generic driver's incompatible `arm_smmu_impl_ops` layout. `arm-smmu-v3-impl.c` retains the real `arm_smmu_v3_impl_init()` → `mtk_smmu_v3_impl_init()` selection and now includes the declaration header it needs when compiled independently. `arm-smmu-v3-common.c` includes `<linux/msi.h>`, matching the current generic MSI implementation's declarations.

No MediaTek probe, runtime-PM, SSID, or feature callback is stubbed or replaced with a generic no-op.

## ARM LPAE allocator

The external contiguous-PTE allocator now uses the actual 7.3 public APIs:

- A module-private `arm-lpae-private.h` supplies the complete matching ARM LPAE types/macros that Linux 7.3 keeps inside `io-pgtable-arm.c`; no public core header is fabricated and no core internals are exported.
- Page-table walking uses the current `pgtable_walk(ops, iova, void *wd)` signature and current public `arm_lpae_io_pgtable_walk_data` output. Private walker payloads are `void *`, as in the current generic allocator.
- Unmap/free uses `io_pgtable_put_pages()` with the active gather, including recursive free and final teardown. The removed `io_pgtable_free_leaf()` and `IO_PGTABLE_QUIRK_UNMAP_INVAL` paths are not recreated.
- Invalid-walk handling retains the MediaTek skip-invalid-entry policy rather than replacing it with a generic failure.
- Dirty tracking and contiguous-PTE logic remain intact.
- The removed `io_pgtable_init_fns.configure` initializer is gone; the MediaTek allocator already directly calls `fns->alloc()`.
- Host allocation uses `iommu_alloc_pages_node_sz()` and matching one-argument `iommu_free_pages()` calls. Retry, DMA mapping, and coherence logic is preserved.

## Bypass-S1 wrapper

The direct wrapper in external `mtk-smmu-v3.c` is byte-identical to the unbuilt core reference and appears exactly once in the selected provider:

`iommu_dev_disable_feature` → `mtk_smmu_dev_disable_feature` → `set_dev_bypass_smmu_s1(dev, false)`.

No other selected object exports this symbol. No DRM source or feature implementation is edited.

## Static verification actually performed

A local mirror of the current source headers and generated output headers was used with the matching Android clang 22 binary. `validation/syntax-check.sh` runs `-fsyntax-only` and emits no objects. All seven translation units return status 0 with no compiler errors; see `validation/syntax-summary.txt` and the individual logs under `validation/syntax/`.

The remaining warnings are the existing packed-member and two pointer-sign diagnostics in MediaTek code; no new visibility, incompatible-pointer, missing-member, or implicit-declaration warnings remain.

`validation/patch-application.txt` proves the four repository-relative patches apply in series and recursively match `resolved/`. `validation/static-assertions.txt` checks the API migrations, wrapper uniqueness, allocator conversions, and duplicate external-definition source audit.

No object compilation, Kbuild invocation, module linking, modpost run, or runtime test was performed. Those remain required verification steps; the static result is not a claim of successful final linking, device probe, or bypass-S1 runtime behavior.
