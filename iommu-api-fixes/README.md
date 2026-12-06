# RevenX Android 18 / Linux 7.3 IOMMU API fixes

## Source and scope

Analyzed remotely, read-only:

- Tree: `/home/akali/Documents/RevenX-android18-7.3`
- Kernel: `VERSION=7`, `PATCHLEVEL=3`, `SUBLEVEL=0`
- HEAD: `34544faf82043ffb7c5cd33bc25146008f38770a`
- Reported sources:
  - `vendor/mediatek/kernel_modules/platform/mt6895/mtk-iommu/mtk_iommu.c`
  - `vendor/mediatek/kernel_modules/platform/mt6895/iommu-debug/iommu-debug.c`

Original SHA-256 hashes:

```text
b3165dafb9af0be660811ff25e469e85c3c9f74fd339c20fcd8c65bd0ba95375  mtk_iommu.c
dd3a77b90722cb5cb4490b323ad4b076a24162745affabd1c8c8b14f0a63a736  iommu-debug.c
```

The patch is intentionally limited to the two reported translation units and one private debug decoder header. No remote files were edited, and no builds, commits, or pushes were performed.

## Resolved artifacts

- `iommu-api-fixes.patch`: combined repository-root `patch -p1` patch for a pristine source tree; includes the `UNMAP_INVAL` follow-up.
- `iommu-debug-quirk.patch`: incremental patch for a tree that already received the original header/IOMMU API patch.
- `resolved/vendor/...`: complete resolved files, ready to copy into the matching source paths.

For a pristine tree, apply the combined patch from the RevenX kernel repository root:

```sh
patch -p1 < /home/ubuntu/Projects/RevenX-android18-port/iommu-api-fixes/iommu-api-fixes.patch
```

If the original IOMMU patch is already applied, use only:

```sh
patch -p1 < /home/ubuntu/Projects/RevenX-android18-port/iommu-api-fixes/iommu-debug-quirk.patch
```

## Exact 7.3 API semantics and changes

### 1. Page-size bitmap belongs to `iommu_domain`

Current `include/linux/iommu.h` has `iommu_domain.pgsize_bitmap`, while `struct iommu_ops` has no `pgsize_bitmap` member. Current `include/linux/io-pgtable.h` still has `io_pgtable_cfg.pgsize_bitmap`; `alloc_io_pgtable_ops()` may restrict that configuration to what the selected allocator actually provides.

The in-tree 7.3 `drivers/iommu/mtk_iommu.c` therefore:

1. Sets the supported bitmap in `mtk_iommu_domain_alloc_paging()`.
2. Initializes `io_pgtable_cfg.pgsize_bitmap` from `dom->domain.pgsize_bitmap`.
3. Has no `iommu_ops.pgsize_bitmap` initializer.

The vendor fix follows that flow without changing the supported mask:

```text
SZ_4K | SZ_64K | SZ_1M | SZ_16M
```

The existing vendor post-allocation assignment from `dom->cfg.pgsize_bitmap` back to `dom->domain.pgsize_bitmap` is retained, as is the shared-domain copy. Thus allocator restriction and shared-table behavior remain intact. No quirks, IAS/OAS values, mapping operations, or supported page sizes are changed.

### 2. `attach_dev` receives the old domain

Current `include/linux/iommu.h` declares:

```c
int (*attach_dev)(struct iommu_domain *domain, struct device *dev,
                  struct iommu_domain *old);
```

The core calls this operation through `__iommu_attach_device(domain, dev, old)`. Both vendor callbacks now have the required third parameter:

- `mtk_iommu_attach_device()` accepts `old`, matching the in-tree MediaTek driver; its attach logic is otherwise unchanged.
- `mtk_iommu_identity_attach()` tests `old == identity_domain || !old` and disables the previous M4U configuration only when replacing a real prior domain. This matches the in-tree 7.3 MediaTek identity callback and avoids re-querying device attachment state during the attach operation.

### 3. ARM LPAE internals are no longer a public header

Linux 7.3 removed `include/linux/io-pgtable-arm.h`. The remaining `drivers/iommu/io-pgtable-arm.h` contains TCR constants and allocation helpers, not the ARM LPAE decoder types used by this debug module. Those implementation details now live in `drivers/iommu/io-pgtable-arm.c`.

Changing only the include path would therefore leave `arm_lpae_iopte`, `struct arm_lpae_io_pgtable`, the walk types, and ARM LPAE macros undefined. Replacing the walkers with the public single-IOVA `pgtable_walk` operation would also lose the existing raw stage-1/stage-2 recursive dump.

The fix adds `iommu-debug/arm-lpae-debug.h`, a module-private decoder header matching the 7.3 ARM LPAE layout and constants. It includes the current public `linux/io-pgtable.h` and supplies only the types/macros required by the existing debug walkers. The removed include is replaced with this local header; the separate visitor migration is described below.

This preserves the single-IOVA lookup, configuration dump, recursive raw stage-1 dump, and raw stage-2 dump. It does not include allocator C code, export new core symbols, stub debug operations, or alter page-table allocation/map/unmap behavior. The local header is specific to this raw debug decoder and is not a replacement public core header.

### 4. `IO_PGTABLE_QUIRK_UNMAP_INVAL` was removed, not renamed

In the 6.12 source, `IO_PGTABLE_QUIRK_UNMAP_INVAL` was `BIT(8)` and meant “only invalidate PTE on unmap, don't clear it.” In 7.3, `BIT(8)` is `IO_PGTABLE_QUIRK_ARM_S2FWB`, which controls stage-2 forced-write-back memory attributes. It has no unmap or walk semantics and must not be substituted.

The behavior did not become unconditional. Current `drivers/iommu/io-pgtable-arm.c` clears every unmapped PTE to zero in `__arm_lpae_clear_pte()`, and its `io_pgtable_visit()` classifies the actual PTE without setting `ARM_LPAE_PTE_VALID` artificially.

The former user also explains the replacement. In 6.12, the pKVM SMMU driver set `UNMAP_INVAL` on non-identity domains so `smmu_iotlb_sync()` could walk invalidated leaves after unmap and release their page references. In 7.3 that driver instead sets `io_pgtable_cfg.put_pages = smmu_put_pages`. The generic unmap path clears the PTE and queues invalidation first, then calls `put_pages` with the physical address saved from the old PTE; TLB sync drains the deferred-unuse list. The post-unmap invalid-leaf walk is gone.

No current MediaTek S1/S2 domain initializer sets the old quirk. Its remaining occurrences in MediaTek's private allocator are stale references outside this debug-only patch, not evidence of a replacement debug flag.

Accordingly, `iommu-debug.c` now uses only:

```c
is_table = iopte_table(pte, lvl);
is_leaf = iopte_leaf(pte, lvl, iop->fmt);
```

The now-unused `cfg` local is removed. The existing debug policy of skipping an invalid entry rather than failing the whole walk is retained, as are all raw dump routines. Invalidated nonzero entries are no longer reinterpreted as live tables/leaves and dereferenced. No private flag is needed, and making the old `pte | ARM_LPAE_PTE_VALID` behavior unconditional would be unsafe.

## Validation performed

- Checked all bitmap and attach changes against the remote 7.3 headers and in-tree MediaTek implementations with static assertions.
- Checked that every ARM LPAE type/macro used by `iommu-debug.c` is supplied by the local decoder or current `linux/io-pgtable.h`.
- Traced `UNMAP_INVAL` through the 6.12 pKVM user and the 7.3 generic unmap/`put_pages` replacement; verified that the resolved debug visitor uses valid-PTE classification and still skips invalid entries.
- Ran the combined patch with `patch --dry-run -p1` against an unmodified local copy of the remote sources, applied it, and recursively compared it with `resolved/`; the trees matched exactly.
- Independently dry-ran and applied `iommu-debug-quirk.patch` to a scratch copy representing the original patch's output; the result matched the resolved `iommu-debug.c` exactly.
- No kernel or module build was run, as requested. The unrelated `strncpy` diagnostics were not analyzed or changed.
