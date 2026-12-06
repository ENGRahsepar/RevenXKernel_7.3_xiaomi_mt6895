# `iommu_dev_disable_feature`: evidence and blocker

No IOMMU patch is presented as resolved. The inspected tree has no built provider for this symbol, and the available MediaTek SMMUv3 provider cannot simply be enabled as a minimal modpost fix.

## What is present

- `mediatek-drm.ko` really references `iommu_dev_disable_feature` in `mtk_disp_ovl.o` and `mtk_disp_ovl_exdma.o`.
- `out/kernel/.config` and the live `xaga_defconfig` have `CONFIG_IOMMU_API=y`, `CONFIG_DEVICE_MODULES_ARM_SMMU_V3=m`, and `CONFIG_DEVICE_MODULES_MTK_IOMMU=m`, but `# CONFIG_ARM_SMMU_V3 is not set` and `# CONFIG_MTK_IOMMU is not set`.
- `out/kernel/Module.symvers` has no `iommu_dev_disable_feature` export.
- The generated external `mtk-iommu/Kbuild` builds only `mtk_iommu.o`; it does not build `arm_smmu_v3.o` or any of the SMMUv3 sources.
- The unbuilt core MediaTek source `drivers/iommu/arm/arm-smmu-v3/mtk-smmu-v3.c` already contains the semantically correct direct wrapper and `EXPORT_SYMBOL_GPL(iommu_dev_disable_feature)`. The wrapper reaches `mtk_smmu_dev_disable_feature()`, which disables `IOMMU_DEV_FEAT_BYPASS_S1` through `set_dev_bypass_smmu_s1(dev, false)`. Adding another export to that file would have no effect on the active build.
- The external vendor copy lacks that wrapper, but adding it there alone would also have no effect because that source is not built.

## Why enabling the available provider is not a minimal fix

`drivers/iommu/arm/arm-smmu-v3/BUILD.bazel` describes an `arm_smmu_v3` target and its source list, so translating that target into Kbuild initially looks attractive. However, both available MediaTek SMMUv3 implementations still initialize members removed from the actual Linux 7.3 `struct iommu_ops`, including:

- `remove_dev_pasid`
- `dev_enable_feat`
- `dev_disable_feat`
- `pgsize_bitmap`

They also carry the associated old domain/provider implementation, not just a few stale initializers. The current 7.3 `include/linux/iommu.h` has none of those operations, and current `drivers/iommu/iommu.c` no longer provides the old generic `iommu_dev_disable_feature()` API. Enabling this provider would therefore introduce a separate SMMUv3 port/compile-debugging task before modpost could even run.

## Required resolution

Use a Linux-7.3-compatible MediaTek SMMUv3 provider and its real bypass-S1 disable operation, then expose the existing direct wrapper from that provider exactly once. Alternatively, a consumer migration requires an independently established current API with identical feature semantics; no such generic API exists in the inspected 7.3 tree.

Removing the DRM calls, compiling them out through configuration, returning success/a fixed error, or adding an unbacked export would hide the error or change feature behavior. None of those shortcuts is included here.

Exact command output is in `evidence/current-iommu-api.txt`; the old R54 generic implementation is included only as historical evidence in `evidence/r54-reference.txt`.
