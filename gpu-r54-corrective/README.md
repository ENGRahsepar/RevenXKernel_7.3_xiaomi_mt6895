# MT6895/xaga R54 Mali PM/DVFS/CSG corrective patch

## Result

This directory contains a **read-only, unbuilt corrective series** for the active RevenX Android 18 / Linux 7.3 sources. It restores the requested working-R54 behavior in three small, coherent units:

| Patch | Restoration | Files |
|---|---|---:|
| `patches/0001-restore-r54-mtk-dvfs-core-mask.patch` | Disable Arm Mali devfreq, keep MTK DVFS, restore the no-Arm-devfreq core-mask implementation, and make the generated Kbuild devfreq object conditional | 3 |
| `patches/0002-restore-r54-mt6895-pm-timestamp-bus-idle.patch` | Return `GPU_STATE_INTACT` after normal power-on, restore timestamp programming and pre-power-off bus-idle polling through the active GPUFREQ wrapper/platform | 5 |
| `patches/0003-restore-r54-csg-suspend-abort-cleanup.patch` | Restore the complete R54 CSG suspension preparation/revert implementation and both abort call sites | 3 |
| `patches/r54-pm-dvfs-csg-combined.patch` | Concatenation of the three patches above | 11 |

`resolved/` contains the exact post-patch copies of all 11 files. The combined patch is **161 insertions and 6 deletions**. No full-driver replacement is hidden in the series.

The complete R54 AP GPUFREQ implementation is **not** blindly ported. It is entangled with incompatible current OPP/callback/GPUPPM interfaces. See [`AP-FALLBACK-NOT-PATCHED.md`](AP-FALLBACK-NOT-PATCHED.md) for the exact blocker analysis and the required future work. Normal xaga remains in its native GPUEB mode; this series does not substitute AP stubs for EB operation.

## Authoritative inputs and worktree state

- Working source: `/home/akali/Documents/Default Project/android_kernel_xiaomi_mt6895`
  - branch `17.0-r54`
  - commit `9598a04349e616806c487bc772b9ec61ebac25f7`
- Current source: `/home/akali/Documents/RevenX-android18-7.3`
  - branch `revenx-main`
  - HEAD at capture: `34544faf82043ffb7c5cd33bc25146008f38770a`
  - comparison used the **current working-tree files**, not just HEAD
- Existing audit reviewed: `../baseline-audit-gpu-display.md`
- The current HEAD is newer than the HEAD recorded by that audit. In particular, the active GPUFREQ wrapper now contains additional legacy/A16 firmware handling; this series preserves it rather than replacing it with the older R54 wrapper.

At capture, none of the 11 target files had an uncommitted diff. The unrelated current modifications, including `mali_kbase_fence_ops.c` and the staged/unstaged `mali_kbase_mem_migrate.c` API work, were not copied into `resolved/` or altered. No remote file or Git state was changed.

## Effective files, not duplicate copies

The following active paths were established from final Kbuild selections and include paths:

- Mali: `vendor/mediatek/kernel_modules/platform/mt6895/mali-kbase/`
  - not the `out/vendor-modules/` generated copy and not the other Mali releases under `vendor/mediatek/kernel_modules/gpu/`
  - R54 comparison source: `drivers/gpu/mediatek/mali-r54-test/`, not `mali-valhall`
- GPUFREQ MT6895 platform: `vendor/mediatek/kernel_modules/platform/mt6895/mtk-gpufreq-mt6895/gpufreq_mt6895.c`
- GPUFREQ wrapper: `vendor/mediatek/kernel_modules/platform/mt6895/mtk-gpufreq-wrapper/gpufreq_v2.c`
  - its final `obj-m := mtk_gpufreq_wrapper.o` selects this module
  - the same-named `gpufreq_v2.c` under `mtk-gpufreq-mt6895/` is not the wrapper built by that directory's final rule
- GPUFREQ public/internal headers: `drivers/gpu/mediatek/gpufreq/v2/include/`
  - `build.sh` sets `DEVICE_MODULES_PATH="$XAGA_ROOT"`
  - the active external-module CFLAGS therefore resolve these in-tree headers before the byte-identical compat copies
  - `drivers/gpu/mediatek/gpufreq/mtk_gpufreq.h` also includes `<v2/include/gpufreq_v2.h>` from this same in-tree family
  - the compat and module-local header duplicates are deliberately **not** patched

The raw comparisons in `analysis/` are evidence only. Apply patches from `patches/`, not files in `analysis/`.

## Patch rationale

### 0001: MTK-owned DVFS and core-mask policy

R54 has `# CONFIG_MALI_DEVFREQ is not set` while retaining `CONFIG_MALI_MIDGARD_DVFS=y`. The current source enables both Arm Mali devfreq and MTK DVFS. The patch:

1. changes only `CONFIG_MALI_DEVFREQ` in `xaga_defconfig`;
2. restores R54's `!CONFIG_MALI_DEVFREQ` `kbase_devfreq_set_core_mask()` implementation, which rejects zero/invalid masks, takes `hwaccess_lock`, applies `PM_CA_COREMASK_TYPE_SYSFS`, and updates PM state; and
3. moves `backend/gpu/mali_kbase_devfreq.o` out of the generated unconditional object list into `mali_kbase-$(CONFIG_MALI_DEVFREQ)`.

The Kbuild change is required for fidelity to R54: R54's source Kbuild makes this object conditional, whereas the active generated Kbuild had flattened it into `mali_kbase-y`. Leaving it unconditional would retain unnecessary Arm-devfreq code after disabling the policy. IPA and MTK governor objects are otherwise left unchanged.

This patch must be applied as one unit. Disabling the config without the fallback would leave MTK's core-mask request path without the R54 implementation.

### 0002: normal power-on state and PM register sequence

The current normal MT6895 power-on path returns `2`, which is `GPU_STATE_IN_RESET`; R54 returns `0`, which is `GPU_STATE_INTACT`. The patch changes only that normal success return. Error handling remains unchanged.

After successful power control it restores R54's timestamp write:

- `MFG_TIMESTAMP` at MFG-top offset `0x130`, value `0x3`;
- before marking MFG active and committing the resumed frequency.

Before power-off it restores R54's MFG Q-channel/debug selection and bus-idle poll at offsets `0xb4`, `0x170`, and `0x178`, and restores footprint steps `A` before power-off and `B` after it.

The active wrapper exports `gpufreq_set_timestamp()` and `gpufreq_check_bus_idle()` and dispatches to the MT6895 platform callbacks, matching R54's module boundary. The two callback fields are **appended** to `struct gpufreq_platform_fp` to preserve every pre-existing callback offset. Nevertheless, the wrapper, MT6895 platform, and headers form one internal kernel-module interface and must be deployed together. This does not change the GPUEB shared-memory/IPI wire layout.

The bus-idle loop deliberately retains R54's exact no-timeout behavior; no speculative timeout or fake success was added. Runtime validation must watch for a bus-idle wait that does not complete.

### 0003: complete CSG abort cleanup

The current source lacks more than the PM-backend call identified in the earlier audit: the scheduler function definition, its public declaration, the R54 preparation block, and the scheduler SoI abort cleanup are also absent. Adding only the PM-backend call would therefore be incomplete and would not link.

The patch restores the matching R54 unit:

- `prepare_all_csg_suspension()` disables hardware counters/CoreSight where required;
- `kbase_csf_scheduler_revert_all_csg_suspension_preparation()` and its header declaration are restored;
- scheduler SoI-disable abort and post-suspend activity/failure abort paths invoke the revert; and
- `mali_kbase_pm_backend.c` invokes the revert only when GPU-level suspend is supported and the scheduler suspend itself returned no error.

The current-only reset-time hardware-counter/CoreSight block in `kbase_csf_scheduler_reset()` is deliberately not removed. It overlaps this area and must be covered by reset/resume validation, but removing it would be an additional behavior change rather than a minimal restoration of the R54 abort path. The current `CONFIG_MALI_MTK_BRINGUP` sleep-on-idle policy is also untouched.

## Deliberate preservation

- No unbooted 6.12 source or behavior was used as a donor. Every restored runtime hunk comes from working R54 at the commit above.
- `CONFIG_MALI_MIDGARD_DVFS=y` remains enabled.
- MGLRU remains disabled: `# CONFIG_LRU_GEN is not set` and its dependent options are unchanged.
- Mali release remains `r54p1-11eac0`.
- UK/UAPI remains 1.38 (`BASE_UK_VERSION_MAJOR 1`, `BASE_UK_VERSION_MINOR 38`). No UAPI or Vulkan userspace file is touched, preserving the R54 Vulkan 1.3 compatibility baseline without claiming runtime validation.
- Native GPUEB, its firmware/property family, DTS layout, and current legacy/A16/native wrapper paths are preserved. `gpueb-support = <0x01>` is unchanged.
- No display, PMA, module-order, MGLRU, firmware, or unrelated API fix is bundled.

## Application and review

Apply either the three numbered patches in order or the combined patch from the RevenX repository root. Do not apply both. For example, after a separate review and backup:

```sh
patch -p1 < /home/ubuntu/Projects/RevenX-android18-port/gpu-r54-corrective/patches/r54-pm-dvfs-csg-combined.patch
```

The `resolved/` tree is provided for inspection or exact file replacement only after confirming that the target worktree still matches the capture. It is not a full kernel tree.

## Verification performed (no build)

- Each numbered patch and the combined patch passed `patch --dry-run -p1` against the captured current files.
- The combined patch passed `git apply --check --whitespace=error-all`.
- Applying the combined patch to a temporary local copy produced byte-identical results to every file under `resolved/`.
- The final patch contains exactly the 11 paths listed above.
- No compilation, device test, commit, push, or remote edit was performed.

Runtime bring-up still needs to verify normal power-on does not request a reset, timestamp progression, bus-idle completion, repeated runtime/system suspend-resume, CSG abort/reset behavior, core-mask changes, MTK DVFS operation, and GPUEB IPI/shared-memory health.

## Integration corrections and compile evidence

- `vendor-modules-083.log` proved that the pinned Mali objects include the `a16w` scheduler header rather than the platform-local copy. The missing revert declaration was therefore added to the actual `a16w` header; no include-order or wholesale Mali-tree change was made.
- `vendor-modules-084.log` linked `mali-kbase/mali_kbase.o` after that correction. The R54 unbounded bus-idle loop was not retained: the integrated PM unit uses the bounded/error-returning variant documented in `../gpu-r54-pm-bounded/README.md`.
- Pass 084 also proved that `olddefconfig` had retained `CONFIG_MALI_DEVFREQ=y`. The source build now regenerates `xaga_defconfig` before each target. `kernel-009.log` rebuilt with `# CONFIG_MALI_DEVFREQ is not set`, MGLRU disabled, and duplicate in-tree clock/pinctrl providers removed. A later vendor build must verify that `mali_kbase_devfreq.o` is no longer linked before the DVFS policy correction can be considered fully validated.
