# xaga display/GPU baseline audit: working 5.10 R54 vs RevenX 6.12 and 7.3

## Scope and bottom line

Read-only source comparison; no build, device test, remote file change, or Git mutation was performed.

- **Authoritative:** `17.0-r54` at `9598a04349e616806c487bc772b9ec61ebac25f7` (5.10.274), range `03889a9b047f..9598a04349e6` (**18 commits**).
- **Unbooted 6.12:** `origin/revenx-6.12.119` at `8333076a7b7f25a61ce0a7535c8a994ebb291ef9`; the earlier `origin/17.0-6.12` import checkpoint `47607b7e017e` was also checked where relevant.
- **Current 7.3:** `/home/akali/Documents/RevenX-android18-7.3` at `029e719a9ee2d6e833db53970bcd587f13cb7851` (clean worktree).

The 7.3 history contains the R54 commits through linkage merges, but `da420896fadb` then imported the 6.12 tree on top of R54. **Ancestry therefore does not mean that R54 behavior survives.** The effective build uses `vendor/mediatek/kernel_modules/platform/mt6895/*`, `arch/arm64/boot/dts/mediatek/xaga.dts`, `arch/arm64/configs/xaga_defconfig`, and `modules.xaga`; duplicate sources under `drivers/gpu/...` are not interchangeable with the active copies. Below, `vendor/.../` abbreviates `vendor/mediatek/kernel_modules/platform/mt6895/`, and `mediatek-drm/` refers to the active module at that same root.

The strongest static failure candidates are:

1. **The MFG clock module is selected but omitted by the active final Kbuild rule and by `modules.xaga`.**
2. **The current DTS has no GPUEB/PMA `no-map` reservations while the active PMA driver requires one; its PMA sizes also differ from working R54.** This is both a deterministic PMA probe failure and a firmware-memory corruption risk.
3. **The module manifest is not a dependency-closed load order and the R54 `gpueb` to current `mtk_gpueb` alias is not present in module source.** Mali/display providers appear after their clients.
4. **GPU power/DVFS behavior is not the working R54 behavior:** Arm devfreq is enabled, MT6895 power-on returns `GPU_STATE_IN_RESET` rather than `GPU_STATE_INTACT`, timestamp/bus-idle calls are absent, a CSG abort cleanup is missing, and active GPUFREQ is an EB-only reduced implementation with stubs and no AP fallback.
5. **The active display contains unvalidated 6.12-only LK handoff, synthetic initial modeset, first-frame ordering, and framebuffer-IOMMU experiments that do not exist in working R54.** These are direct blank-screen candidates and should not be mixed into the first 7.3 hardware bring-up.

R54 Mali itself is not wholly absent: the active 6.12/7.3 Mali has 415 byte-identical files at the same relative paths, the same `r54p1-11eac0` release, and the same UK 1.38 UAPI header. The necessary work is **selective platform/PM/DTS/module/display porting**, not an indiscriminate replacement of ACK 7.3 or the entire Mali core.

## 1. Every R54 commit after `03889a9b047f`

“6.12 / 7.3” below describes behavior in `8333076a7b7f` and `029e719a9ee2`. Build-only 5.10 shims are distinguished from runtime hardware behavior.

| Commit | Subject | Status in unbooted 6.12 / current 7.3 |
|---|---|---|
| `e570fb0b8af9` | gpu: add Arm Mali R54P1 CSF stack for MT6895 | **Partial.** R54 CSF, GED, GPUEB, base allocators, and UK 1.38 exist under active names; 415 active Mali files are byte-identical. Missing exact R54 build integration and some runtime behavior, notably the `#ifndef CONFIG_MALI_DEVFREQ` core-mask fallback in `mali_kbase_pm_ca.c` and the MT6895 PM behavior detailed below. |
| `64b0fdfff48b` | gpu: fix R54P1 Kconfig conditional syntax | **Not applicable as a runtime port.** `MTK_GPU_R54P1` and `mali-r54-test` are absent; active generated Kbuild files select CSF directly. |
| `08dfa323f07d` | gpu: adapt R54P1 CSF sources to Linux 5.10 | **Mostly N/A.** Active builds include CSF objects and do not need the 5.10 GED shim or `rt_mutex_destroy` workaround. No hardware behavior here needs blind porting. |
| `3daaca34e7a9` | gpu: complete R54P1 Linux 5.10 compatibility shims | **Mostly N/A.** MTK DVFS policy is enabled through native configuration. The old GED declarations and `MTK_INLINE` compatibility are build plumbing, not a display/GPU runtime fix. |
| `e5cb2755ffef` | gpu: align R54P1 MTK platform layer with a16w source | **Partial.** The full a16w platform layer exists and is often newer, but active MT6895 PM is materially different: power-on returns 2, no `gpufreq_set_timestamp()` / `gpufreq_check_bus_idle()`, and more unvalidated policy code. |
| `fd702f169eb7` | gpu: use matching OPPO a16w R54P1 core source | **Partial.** Most core files match, but R54’s `kbase_csf_scheduler_revert_all_csg_suspension_preparation()` abort cleanup in `mali_kbase_pm_backend.c` is absent from both targets. |
| `23fa811b0b18` | gpu: fix R54P1 Kconfig source paths | **N/A build plumbing.** Active external-module paths are different. |
| `767ff230963e` | gpu: align R54P1 base modules and 5.10 configuration | **Partial and high risk.** MGM/PMA and LTR PMU calls exist, but R54 has `# CONFIG_MALI_DEVFREQ is not set` while both targets set `CONFIG_MALI_DEVFREQ=y`. Current PMA/DTS is additionally inconsistent (P0 below). |
| `d3478444a0a9` | gpu: avoid R54P1 MIN/MAX macro collision on Linux 5.10 | **N/A on 6.12/7.3.** The old 5.10 macro guard is not runtime behavior to port. |
| `12dae68ccb9b` | gpu: isolate R54P1 GED headers from R32 macros | **N/A include-path/build plumbing.** Active uses its own GED headers; no direct runtime action. |
| `17a482b7fda0` | gpu: deduplicate R54P1 GED compatibility declarations | **N/A compatibility cleanup.** Native declarations exist; do not recreate the 5.10 shim. |
| `70a52f7b3842` | gpu: separate GED and MTK R54P1 compatibility shims | **N/A compatibility cleanup.** Native GED/GPUFREQ interfaces exist. |
| `318b31cfa447` | gpu: add R54P1 dual-commit fallback for Linux 5.10 | **Present natively.** Both targets provide `gpufreq_dual_commit()`; the single-domain 5.10 fallback is not needed. |
| `e0a374ac75a5` | gpu: add R54P1 IRQ monitor compatibility hook | **Present natively.** `irq_mon_aee_period_set()` exists (with a disabled-config inline fallback). The R54 no-op hook is unnecessary. |
| `3f77cecbb62e` | gpu: fix R54P1 IRQ declaration order for Clang | **Still missing in both.** Active `mali_kbase_irq_linux.c:564` declares `const int result` after `irq_mon_aee_period_set()` instead of hoisting `int result` to function scope. This is a build fix, not an IRQ runtime change. |
| `b50c52c132cf` | gpu: export R54P1 MT6895 platform PM hooks | **Present.** Both use `mtk_platform_pm_init()` / `mtk_platform_pm_term()`, matching the final R54 symbol names. |
| `57b2e1d49f3c` | kernel: keep vanilla R54 branch free of LXC changes | **Do not port.** It was reverted by `9598a04349e6`; it is not part of final R54 behavior and has no display/GPU relevance. |
| `9598a04349e6` | Revert “kernel: keep vanilla R54 branch free of LXC changes” | **Reverts `57b2e1d49f3c`; no net behavior to port.** The add/revert pair is net zero relative to `b50c52c132cf` for this audit. |

## 2. Critical findings and exact porting actions

### P0 — restore the MFG clock producer and its manifest entry

**Evidence**

- Working R54 builds `drivers/clk/mediatek/clk-mt6895-mfgcfg.c` through `drivers/clk/mediatek/Makefile` and sets `CONFIG_COMMON_CLK_MT6895_MFG=m`.
- Active `vendor/mediatek/kernel_modules/platform/mt6895/clk-fmeter-mt6895/Kbuild:6` initially declares `obj-m += clk-mt6895-mfgcfg.o`, but its final selection at line 52 uses `obj-m := ...` and omits it. That assignment discards the earlier target.
- `arch/arm64/configs/xaga_defconfig` still selects `CONFIG_COMMON_CLK_MT6895_MFG=m`, but `modules.xaga` has no `clk-mt6895-mfgcfg.ko` (nor an mfg-named alternative).
- The normal in-tree `drivers/clk/mediatek/Makefile` / `Kconfig` do not provide the MT6895 fallback; those definitions live in `.mtk`/generated external-module files. Existing 7.3 output also contains no MT6895 clock objects (inspection only, not a new build).

**Action**

1. In active `clk-fmeter-mt6895/Kbuild`, include `clk-mt6895-mfgcfg.o` in the final `obj-m :=` set (and keep `clk-common`, top clock, MMSYS, and other required providers selected by their intended build route).
2. Add `clk-mt6895-mfgcfg.ko` to `modules.xaga` and the normal/recovery first-stage sets as required, before GPU/FHCTL consumers.
3. Use `drivers/clk/mediatek/clk-mt6895-mfgcfg.c` or the active copied source, not an MT8196/MT6983 substitute. The R54/current source delta is only the platform remove-callback API.

### P0 — make GPUEB/PMA memory layout coherent again

**Evidence**

| Property | Working R54 | Current 6.12/7.3 |
|---|---|---|
| GPUEB base / total | `0x7c600000` / `0x200000` | Same |
| GPUEB regions | GPUFREQ `0x1000`, log `0x180000` | Same |
| PMA GMPU table | `0x400000` | `0` |
| PMA protected reserve | `0x1000000` | `0x400000` |
| GPUEB/PMA `no-map` nodes | Native firmware layout requires the corresponding reservations | **Absent from current `xaga.dts`** |

Current `vendor/.../protected-memory-allocator/protected_memory_allocator.c:1019-1022` rejects a PMA range outside a reserved `no-map` node. With the present DTS it logs `PMA range outside reserved no-map memory` and fails probe. The single RAM range includes `0x78c00000` and `0x7c600000`, so leaving these firmware areas unreserved also permits kernel reuse and possible sporadic Android/GPU failures.

This regression is explicit in history: `7df0f546f1b2` added 20 MiB PMA and 2 MiB GPUEB `no-map` regions plus R54-sized PMA properties; `13867f3ce558` removed the nodes and restored zero/4 MiB properties while leaving the active range check intact.

There is a second legacy-property trap: R54’s source DTS uses underscore PMA names, while the a16w parser reads dashed names. Thus working R54 display does **not** prove that its protected-memory allocator probed successfully or that PMA is optional in every configuration. The actionable current defect is the explicit active range guard combined with missing reservations and inconsistent sizes; it must be fixed coherently rather than hidden.

Related flattened-DTS drift also needs review: current `ssmr-reserved-cma_memory` is 96 MiB and `ssheap-reserved-cma_memory` is 400 MiB, whereas the R54 source has 256 MiB for each (the xaga overlay changes feature sizes, not those two CMA sizes). Large graphics/secure allocations can therefore differ even after PMA is repaired.

**Action**

- As the first hardware-baseline candidate, revert the behavior of `13867f3ce558`, restoring the coherent `7df0f546f1b2` tuple:
  - `mblock-39-me_GPUmputab_PMA`: `0x78c00000`, size `0x1400000`, `no-map`;
  - `mblock-38-me_GPUEB_SHARED`: `0x7c600000`, size `0x200000`, `no-map`;
  - `gmpu-table-size = <0x400000>` and `protected-reserve-size = <0x1000000>`.
- Preserve the **dashed property names used by the active PMA driver**. Do not blindly copy R54’s underscore spellings (`gmpu_table_size`, etc.) without adding a deliberate legacy parser alias.
- Check the resulting PMA computed range against the 20 MiB reservation and confirm GPUEB IPI/shared-memory initialization before Mali. Do not bypass the range check or return fake success. Reconcile the R54 underscore/dashed parser mismatch explicitly and compare the effective SSMR/SSheap sizes before changing them.

### P0 — generate real module dependencies; provide the GPUEB alias

**Evidence**

- R54 deliberately keeps the module name **`gpueb.ko`** because GED/GPUFREQ/FHCTL depend on it. Active builds **`mtk_gpueb.ko`**, but active GPUEB source has `MODULE_DEVICE_TABLE` only and no `MODULE_ALIAS("gpueb")` or filename alias in this repository.
- `modules.xaga` has 316 entries but is not dependency ordered: `mali_kbase.ko` is line 100, `mediatek-drm.ko` line 111, GPUEB/GPUFREQ lines 199-201, IOMMU line 204, `mtk_panel_ext.ko` line 213, panels lines 234-235, and PMA line 247. Subsystem clocks precede the top clock, which is another non-symbol dependency.
- `scripts/stage_modules.py` only finds and copies `.ko` files. It does not run `depmod`, generate first-stage `modules.load`, or add non-symbol dependencies.

**Action**

1. Provide a reviewed alias mapping **`gpueb` → `mtk_gpueb`** in the actual packaged module alias/load metadata, or use the R54 filename with a corresponding module-name adjustment. Do not rename blindly and leave stock modprobe requests unresolved.
2. Generate normal and recovery first-stage lists from complete `modules.dep` plus explicit non-symbol edges: top/common/MFG/MMSYS clocks, SCPSYS/regulators/mailbox/SCMI/IOMMU, GPUEB, GPUFREQ wrapper and MT6895 platform, GED, MGM/PMA, Mali, panel/ext, then DRM as applicable.
3. Ensure `mali_kbase`’s `pre: memory_group_manager` soft dependency is satisfied by the intended built-in or packaged provider.
4. Treat `modules.xaga` as an inventory, not proof of load order. Verify final image `modules.alias`, `modules.dep`, and `modules.load`; current repository evidence alone does not prove them.

### P1 — port R54 Mali/GPUFREQ PM behavior as one coherent unit

**Mali and configuration deltas**

- R54: `# CONFIG_MALI_DEVFREQ is not set`; both targets: `CONFIG_MALI_DEVFREQ=y` (`xaga_defconfig:10113`). Active builds Arm devfreq/IPA alongside MTK DVFS, creating a second policy path rather than R54’s single MTK-owned policy.
- R54 has a `!CONFIG_MALI_DEVFREQ` `kbase_devfreq_set_core_mask()` fallback that validates the mask and applies `PM_CA_COREMASK_TYPE_SYSFS`. Current only has the Arm-devfreq implementation using `PM_CA_COREMASK_TYPE_DEVFREQ`. **Do not disable the config without porting this fallback.**
- Active MT6895 `pm_callback_power_on_nolock()` returns `2` (`GPU_STATE_IN_RESET`) after a normal successful power-on; R54 returns `0` (`GPU_STATE_INTACT`). Active also omits R54’s post-power-on `gpufreq_set_timestamp()` and pre-power-off `gpufreq_check_bus_idle()`.
- Active `mali_kbase_pm_backend.c` lacks R54’s `kbase_csf_scheduler_revert_all_csg_suspension_preparation()` when runtime suspend becomes active again/fails. That can leave CSGs in prepared-for-suspend state and contribute to GPU hangs/userspace restarts.
- R54’s IRQ declaration-order fix is absent, as noted above.

**GPUFREQ delta**

Active `vendor/.../mtk-gpufreq-mt6895/gpufreq_mt6895.c` is a reduced EB-only implementation (about 1.3k lines versus 4.4k in R54). It registers only a small `platform_eb_fp`, rejects AP mode at line 1271, has no R54 timestamp/bus-idle callbacks, and leaves multiple global operations returning `-1`, `0`, or `GPUFREQ_EINVAL`; `__gpufreq_power_control()` simply returns 1. EB firmware can legitimately own some operations, so the mere presence of stubs is not proof of failure, but **there is no working R54 AP fallback and no reason to treat this file as validated**.

**Action**

1. Port R54’s `mali_kbase_pm_ca.c` no-Arm-devfreq fallback and then set `# CONFIG_MALI_DEVFREQ is not set`, retaining `MALI_MIDGARD_DVFS` and MTK DVFS. Adapt only required 7.3 APIs.
2. In active `platform/mt6895/mali_kbase_config_mt6895.c`, restore the R54 success-state semantics and the timestamp/bus-idle sequence unless a runtime trace proves the new reset-on-every-power-on behavior is required.
3. Restore the CSG suspension-preparation revert in `mali_kbase_pm_backend.c`.
4. Port the complete R54 `gpufreq/v2/gpufreq_mt6895.c` behavior to active `mtk-gpufreq-mt6895/gpufreq_mt6895.c`, or produce a smaller explicit mapping showing that every omitted operation is unreachable on native xaga EB. At minimum restore the EB timestamp/bus-idle/infrastructure callbacks and retain real errors; no AP/EB success stubs.
5. Keep the existing r54 UK 1.38 UAPI and release string unchanged.

### P1 — remove unvalidated display handoff experiments from the first baseline

These current-only paths are absent from working R54:

- `mediatek-drm/mtk_drm_drv.c:11991`: `xaga_drm_publish_boot_mode()` performs a synthetic atomic modeset before `drm_dev_register()`; `mtk_drm_bind()` flushes late-init and calls it at line 12124.
- `mediatek-drm/mtk_drm_crtc.c:19523`: MT6895-specific first-frame clock/prepare ordering; trigger-loop start is moved until after datapath setup. Working R54 starts the trigger loop before register configuration and then prepares modules.
- `mediatek-drm/mtk_drm_gem.c`: an LK framebuffer is mapped into the rebuilt display IOMMU domain using physical `fb_base`, with failure merely logged.
- `mediatek-drm/mtk_dsi.c:6833`: LK fast path skips DSI timing/DSC/panel setup. Panel drivers independently infer `lk_panel_prepared` from `regulator_is_enabled()` and return that through `get_panel_initialized`; this mixes multiple LK ownership models rather than reproducing R54.

**Action**

1. For the first 7.3 display boot, remove/gate `xaga_drm_publish_boot_mode`, the late-init flush added solely for it, the MT6895-specific first-enable reorder, and the LK framebuffer remapping experiment. Restore the equivalent R54 `mtk_drm_crtc_first_enable()` and DSI probe/enable control flow using 7.3 APIs.
2. Make panel/DSI LK ownership consistent with R54 rather than inferring DDIC readiness solely from a regulator. Do not combine R54’s prepared-state assumption with 6.12 forced-reset/synthetic-modeset experiments.
3. Preserve valid HS EoT framing. Both active L16 panel drivers dropped R54’s `MIPI_DSI_MODE_EOT_PACKET`, while active MT6895 DSI now forces `.keep_hs_eotp = true` at `mtk_dsi.c:19135`. Prove that this host override fully replaces the panel flag; otherwise restore the flag. Do not carry the earlier add/remove EoT experiments forward as independent “fixes.”
4. Current `xaga.dts:9111/9131` adds `mi,esd-err-irq-gpio = <... 0x2002>` to both L16 panels, unlike the R54 xaga display overlay. If ESD/recovery loops occur, compare this binding and its raw flag handling before changing panel timings.
5. Edit the **active** panel files under `vendor/.../panel-l16-*`; fixes only in `drivers/gpu/drm/panel` do not affect the external-module build.

### P1/P2 — retain narrow HWC compatibility, but audit its missing behavior

- R54 UAPI is ioctl `0xc0806445`, 128-byte request, three displays, 60-byte layer entries. Active `xaga_hwc_abi.h` reproduces those sizes and offsets, and `xaga_drm_ioctl()` intercepts only that request. This is the correct general approach for Infinity HWC.
- Active translation rejects any secondary-display layers and does not propagate the legacy `mml_cfg[]` pointers into the native request. R54 has three displays and `mml_cfg[3]`; these omissions can affect video/MML or secondary-display use even if primary simple frames work.
- Current also adds standard plane `zpos` and private legacy modifier acceptance. Modifier acceptance is scoped to the xaga DT marker and is needed for Infinity-tagged buffers; standard `zpos` is an unvalidated policy change and should be gated if HWC composition regresses.
- The guarded RGB888 AFBC legacy-pitch correction in active `mtk_disp_ovl.c` is present and should remain narrow. It is not evidence that arbitrary AFBC modifiers or global format changes are safe.

**Action**

Keep the 64-bit legacy adapter, guarded AFBC correction, and legacy modifier declarations. Add a deliberate `mml_cfg` translation and either support secondary displays or document/gate their rejection. Re-evaluate `af42f2b19399` (standard `zpos`) after the R54 first-enable path works; do not debug blank display by globally changing formats/mappers.

## 3. What already matches and should not be “repaired”

- Mali release `r54p1-11eac0`, UK 1.38, and the CSF UAPI header match R54. Preserve Vulkan 1.3 userspace compatibility.
- Active GED has `GE_ALLOC_STRUCT_NUM = 18`, matching R54 and the `47607b7e017e` correction; the earlier value 22 is gone.
- Native GPUEB DT uses the legacy underscore property family and the expected `0x7c600000/0x200000`, `0x1000/0x180000` layout. Active GPUEB rejects mixed modern/legacy families and propagates probe failures; retain that behavior. The missing piece is reservation/module/memory coherence, not a firmware-name or property-family rewrite.
- Native dual-domain commit and IRQ-monitor APIs exist; the 5.10 compatibility stubs should not be reintroduced.
- The L16 mode tables are largely derived from R54. Do not replace them with Aristotle panels or firmware.

## 4. Recommended order of work

1. **Provider closure:** fix active MFG clock Kbuild, all intended MT6895 clock build rules, GPUEB aliasing, depmod/first-stage ordering.
2. **Memory safety:** restore coherent GPUEB/PMA reservations and R54 PMA sizes; verify PMA and GPUEB probes before Android graphics.
3. **GPU baseline:** port no-Arm-devfreq core-mask behavior, disable Arm devfreq, restore MT6895 PM and CSG abort behavior, and make GPUFREQ’s EB/AP contract explicit.
4. **Display baseline:** remove the synthetic boot-mode/first-frame/LK experiments, restore R54 control flow, then verify EoT, panel ownership, and ESD.
5. **HWC follow-up:** retain narrow ABI shims, complete MML/secondary translation, and only then evaluate `zpos`, refresh-rate changes, AFBC/video layers, and runtime tuning.
6. **Small cleanup:** apply the R54 IRQ declaration-order build fix. Do not spend time porting net-zero LXC commits or obsolete 5.10-only macro/header shims.

Future validation should confirm the actual artifacts contain `clk-mt6895-mfgcfg.ko`, `mtk_gpueb` plus the `gpueb` alias, and all dependency providers; then capture GPUEB memory/IPI, PMA range, Mali release/PM, DSI prepare/enable, and HWC ioctl evidence. A successful compile or module count alone is not evidence of a working xaga display or GPU.
