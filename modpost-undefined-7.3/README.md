# RevenX Android 18 / Linux 7.3: targeted modpost undefined symbols

Read-only investigation of `vendor-modules-085.log` produced two minimal patches and one evidence-backed blocker.

| Module / symbol | Result |
| --- | --- |
| `mediatek-drm.ko`: `iommu_dev_disable_feature` | **Blocked; no safe standalone patch.** No provider is built, and the available SMMUv3 provider still uses removed 7.3 APIs. See `evidence/iommu-blocker.md`. |
| `aee_aed.ko`: `task_exec_state_get_dumpable` | `patches/0001-task-dumpable-export.patch` |
| `mtk_xgf_estimator.ko`: `rb_first` | `patches/0002-rb-first-core-export.patch` |

## Baseline and scope

- Current source: `/home/akali/Documents/RevenX-android18-7.3`, HEAD `a2713e5ad9f62f09f8ba9c6f308ec317b3834cdf` when inspected.
- R54 reference: `/home/akali/Documents/Default Project/android_kernel_xiaomi_mt6895`, HEAD `9598a04349e616806c487bc772b9ec61ebac25f7`.
- `pristine/` contains the live source bytes fetched read-only, not `HEAD` reconstructions.
- `resolved/` contains the complete files for the two ready fixes. The inspected IOMMU files are unchanged there.
- Existing live edits in `xaga_defconfig`, `aee-aed/aed-main.c`, and `mtk-iommu/mtk_iommu.c` are not included or overwritten by either patch. In particular, the AED patch changes the core provider only and preserves all live AED `strscpy` and API-migration edits.
- No remote files or git state were changed. No kernel/module build, modpost rerun, commit, or push was performed.

## Ready fixes

### 1. Export the existing task dumpability helper

`out/kernel/kernel/exec_state.o` already has a global `task_exec_state_get_dumpable` definition, but `out/kernel/Module.symvers` has no export. The GPL-licensed AED module calls that helper after the live migration away from the removed mm-flags API.

The patch adds only `#include <linux/export.h>` and `EXPORT_SYMBOL_GPL(task_exec_state_get_dumpable)`. It leaves the helper body byte-identical, including `guard(rcu)()`, `rcu_dereference()`, and `READ_ONCE()`. It does not recreate old mm-flag reads, add a local wrapper, or bypass dumpability policy.

Searches of the actual current and R54 `include/trace/hooks`, `drivers/android`, and relevant vendor/core paths found no dumpability vendor hook. Thus there is no inspected hook to preserve by reimplementation; the patch preserves the exact current core helper behavior without adding or removing hook machinery. See `evidence/current-rbtree-exec-api.txt` and `evidence/r54-reference.txt`.

### 2. Restore the real core `rb_first` export for the binary XGF consumer

The undefined reference comes from `prebuilt/xgf_v3_ko_quark.o`, which is LLVM IR bitcode linked through `native_algorithm.o`; it is not C source that can be migrated to the inline API. Both the prebuilt and prepared object reference `rb_first`, `rb_next`, and `rb_erase`.

Current 7.3 makes `rb_first` inline in `include/linux/rbtree.h` and has no out-of-line definition/export in `lib/rbtree.c` or `Module.symvers`. Android's existing KMI XML and symbol lists still declare `rb_first`, and R54 has the real out-of-line implementation with `EXPORT_SYMBOL(rb_first)`.

The patch restores that exact implementation and export, and changes the header declaration to `extern`. This is a core ABI restoration, not a duplicate or stub: the algorithm is identical to the previous inline body, and `rb_last` is untouched.

## IOMMU blocker

The current core MediaTek source already contains the correct bypass-S1 wrapper, but neither that source nor the external vendor SMMUv3 source is built. Adding an export alone therefore cannot resolve modpost. Enabling the external `arm_smmu_v3` target is also not a valid minimal patch: its provider initializes `remove_dev_pasid`, `dev_enable_feat`, `dev_disable_feat`, and `pgsize_bitmap`, none of which exists in the actual 7.3 `struct iommu_ops`.

A Linux-7.3-compatible provider port must come first. No call removal, configuration shortcut, behavior stub, duplicate export, or unsupported runtime-correctness claim is supplied. Full evidence and the required resolution are in `evidence/iommu-blocker.md` and `evidence/current-iommu-api.txt`.

## Apply the two ready patches

From the current kernel repository root, after preserving its live edits:

```sh
patch -p1 < /home/ubuntu/Projects/RevenX-android18-port/modpost-undefined-7.3/patches/0001-task-dumpable-export.patch
patch -p1 < /home/ubuntu/Projects/RevenX-android18-port/modpost-undefined-7.3/patches/0002-rb-first-core-export.patch
```

These patches do **not** claim to clear the IOMMU error.

## Validation performed

- Each patch passed `patch --dry-run -p1` against the fetched live files.
- Both patches applied locally in `validation/repository`; the result recursively matches `resolved/` exactly.
- Static assertions prove that the dumpability helper body is unchanged and that the out-of-line `rb_first` algorithm is identical to the previous inline body.
- Exactly three source files differ between `pristine/` and `resolved/`: `kernel/exec_state.c`, `include/linux/rbtree.h`, and `lib/rbtree.c`.
- Logs: `validation/patch-application.txt`, `validation/static-assertions.txt`, and `validation/changed-files.txt`.

No compilation, final modpost result, KMI rebuild, or runtime behavior is claimed without a subsequent separately authorized build and validation.
