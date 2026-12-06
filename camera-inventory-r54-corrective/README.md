# xaga R54 camera/ISP artifact-inventory corrective series

Prepared on 2026-12-06 as a **local-only, narrowly scoped source and staging correction**. No remote file or Git state was changed. No kernel/module build, package creation, commit, push, flash, or runtime test was performed.

## Source of truth and preservation rules

- Current source: `/home/akali/Documents/RevenX-android18-7.3`, branch `revenx-main`, HEAD `a2713e5ad9f62f09f8ba9c6f308ec317b3834cdf`.
- R54: `/home/akali/Documents/Default Project/android_kernel_xiaomi_mt6895`, branch `17.0-r54`, commit `9598a04349e616806c487bc772b9ec61ebac25f7` (clean).
- Builder inspected read-only: `/home/akali/Documents/Default Project/revenx-builder`, branch `main`, HEAD `b9b39b024a2ef69adeb67b79a5fa77254c08b81c`.
- `pristine/` contains the **live** current files, not HEAD-only versions. Existing defconfig, module-inventory, camera/fingerprint/codec, and other unrelated live edits are outside this series and are not reverted.
- The effective pinned vendor source and `cp -aL` build model in `build.sh` are unchanged. The default `XAGA_VCP_FIRMWARE=native`, native firmware payloads/profile, existing AnyKernel3 layout, and normal/recovery package separation are unchanged.
- No legacy parent Makefile, camera resource/PDE UAPI, C implementation, firmware request, ISP70 selection, or builder file is patched.

## Layout and application

- `pristine/`: live 7.3 input copies.
- `resolved/`: final files after all three patches.
- `r54-reference/`: R54 files used for object-rule and provider comparison.
- `evidence/`: active provider Kbuilds, packaging code, and an R54 stock dependency excerpt.
- `validation/`: sequential patch-application copy and local static/synthetic staging results.
- `patches/series`: application order. Every patch is rooted at the 7.3 repository top level.

For an authorized later application, check and apply each patch sequentially from the current repository root:

```bash
SERIES=/home/ubuntu/Projects/RevenX-android18-port/camera-inventory-r54-corrective
git -C "$KERNEL_SRC" apply --check "$SERIES/patches/0001-camera-restore-r54-isp6s-selections.patch"
git -C "$KERNEL_SRC" apply "$SERIES/patches/0001-camera-restore-r54-isp6s-selections.patch"
git -C "$KERNEL_SRC" apply --check "$SERIES/patches/0002-camera-restore-archcounter-timesync-provider.patch"
git -C "$KERNEL_SRC" apply "$SERIES/patches/0002-camera-restore-archcounter-timesync-provider.patch"
git -C "$KERNEL_SRC" apply --check "$SERIES/patches/0003-camera-stage-r54-module-artifacts.patch"
git -C "$KERNEL_SRC" apply "$SERIES/patches/0003-camera-stage-r54-module-artifacts.patch"
```

Do not check all three against the same untouched tree and do not use three-way application to bypass live-worktree context.

## 0001 — Restore the requested R54 ISP6S object selections

**Patch:** `patches/0001-camera-restore-r54-isp6s-selections.patch`

This patch restores only the active per-directory rules for:

- `camera_mem.ko`
- `camera_isp.ko` and `cam_qos.ko`
- `camera_mfb_isp6s.ko`
- `camera_wpe_isp6s.ko`
- `camera_rsc_isp60.ko` (not the stale commented `camera_rsc_isp6s` name)
- `camera_fdvt_isp51.ko`
- `camera_dip_isp6s.ko`

The current `cameraisp/dpe/Makefile` already has the exact R54 `camera_dpe_isp60.o` composite rule, so it is intentionally unchanged. Its selection is restored in `xaga_defconfig` instead.

The only defconfig changes required are:

```text
CONFIG_MTK_CAMERA_DPE_ISP6S=m
CONFIG_MTK_CAMERA_WPE_ISP6S=m
CONFIG_MTK_CAMERA_MFB_ISP6S=m
```

`MTK_CAMERA_MEM_SUPPORT`, `MTK_CAMERA_ISP_RAW_SUPPORT`, `MTK_CAMERA_RSC_ISP6S`, `MTK_CAMERA_FD_ISP6S`, `MTK_CAMERA_DIP_ISP6S`, and `MTK_CAM_TIMESYNC` were already `=m`. `CONFIG_MTK_CAMERA_DPE_ISP7=m`, the existing `camera_dpe_isp70.ko` inventory entry, and the disabled dual-DIP option remain untouched. ISP70 is not treated as an ISP60 substitute.

## 0002 — Restore the required camera-ISP timesync provider

**Patch:** `patches/0002-camera-restore-archcounter-timesync-provider.patch`

The audit's requested `camera_isp.ko` restoration exposes one additional disabled provider: current `camera_isp.c` references `archcounter_timesync_init`, `archcounter_timesync_to_monotonic`, and `archcounter_timesync_to_boot`, while `drivers/misc/mediatek/cam_timesync/Makefile` comments out `archcounter_timesync.o`.

This separate one-line patch restores the R54 object selection. `CONFIG_MTK_CAM_TIMESYNC=m` already exists and `archcounter_timesync.c` is SHA-256 identical to R54. The provider is then staged as `archcounter_timesync.ko` by 0003. Omitting 0002 is a known modpost/staging blocker, not a valid way to narrow the series.

## 0003 — Stage restored modules and exact R54 artifact names

**Patch:** `patches/0003-camera-stage-r54-module-artifacts.patch`

`modules.xaga` adds the nine requested legacy outputs plus `archcounter_timesync.ko`. All other R54 symbol providers found in the stock dependency snapshot were already present. The resolved manifest has 331 unique text entries; this is not a successful-build module count.

The five compatibility names are handled as **canonical staging names, not extra loadable aliases**:

| R54/staged name | Active implementation and Kbuild output | Correction |
|---|---|---|
| `vcp.ko` | Native was `vcp-native/vcp_native.ko`; Aristotle is `vcp-modern/vcp.ko` | Rename the native composite to `vcp.o`/`vcp-y` in Kbuild and select the profile-specific `vcp.ko` path during staging. |
| `mtk-cam-isp.ko` | `mtk-cam-isp/Kbuild` already outputs `mtk-cam-isp.ko` | Replace only the old underscore staged name. |
| `mtk-cam-plat-util.ko` | `mtk-cam-plat-mt6895/Kbuild` already outputs the dash name | Replace only the old underscore staged name. |
| `mtk-cam-plat-mt6895.ko` | `mtk-cam-plat-mt6895/Kbuild` already outputs the dash name | Replace only the old underscore staged name. |
| `mtk-ipesys-me.ko` | `mtk-ipesys-me/Kbuild` already outputs `mtk-ipesys-me.ko` | Replace only the old underscore staged name. |

The four camera modules need no Kbuild rename because their active outputs already have the R54 names. Native VCP is different: the builder's `check_syms.py` reads raw `out/vendor-modules/Module.symvers` and normalizes only dash/underscore differences. A staging-only `vcp_native.ko` → `vcp.ko` rename would leave symbol ownership named `vcp_native` while the packaged load list names `vcp`, causing a false missing-provider/ordering failure. The three-line native Kbuild composite rename makes raw modpost ownership and the packaged artifact agree.

Both profiles now intentionally emit `vcp.ko` in different directories. `stage_modules.py` selects exactly `vendor-modules/vcp-native/vcp.ko` for native or `vendor-modules/vcp-modern/vcp.ko` for Aristotle. This profile-aware path check avoids ambiguity when an incremental output directory contains both providers and fails rather than selecting the inactive profile.

`stage_modules.py` also removes these obsolete destination files before copying the canonical set:

```text
vcp_native.ko
mtk_cam_isp.ko
mtk_cam_plat_util.ko
mtk_cam_plat_mt6895.ko
mtk_ipesys_me.ko
```

This cleanup is required for incremental staging because the builder packages every `dist/modules/*.ko`, not merely names in the new manifest. An older output tree can also retain an intermediate `vcp-native/vcp_native.ko`; it is not selected by the new profile-aware `vcp.ko` lookup, and the obsolete staged destination is removed.

### One-load semantics

- Load only `vcp.ko` for the selected profile. Do not add a second `vcp_native.ko` copy, symlink, manifest entry, or load action.
- Native `vcp_native_bridge.ko` remains a separate GCE adapter, and `vcp_status.ko` remains the separate modern callback-table provider; neither is replaced or loaded as another VCP implementation. Native compile definitions rename overlapping callback exports, while standalone status provides its distinct interface.
- Load each dash-named camera artifact once. The old underscore filenames are retired rather than shipped alongside them.
- Active camera Kbuilds partition implementations: `mtk-cam-isp` selects only the ISP composite, while `mtk-cam-plat-mt6895` selects only platform util and MT6895. Their duplicate pinned source files are therefore not linked into duplicate outputs by this series.

## Dependency and package behavior

R54's relevant provider relationships are saved in `evidence/r54-stock-camera-excerpt.txt`. In summary:

- `camera_isp.ko`: `archcounter_timesync.ko`, `cam_qos.ko`, `mtk-icc-core.ko`, `mtk-smi.ko`.
- `cam_qos.ko`: `mtk-icc-core.ko`.
- `camera_mem.ko`: `mtk-smi.ko`.
- MFB additionally uses `mtk-icc-core.ko`; DIP/WPE additionally use `cmdq_helper_inf.ko`.
- DPE60/RSC/FDVT and the other legacy engines use the already staged CMDQ, SMI, EMI, VCP-status, IOMMU, mmprofile, and EMI-MPU providers as recorded in the excerpt.
- Native VCP's R54 providers (`vcp_status.ko`, SMI/EMI, IPI/RPMSG/mailbox, and clock common) are already present. Camera platform util/MT6895 and IPEsys providers are already present; `v4l2-fwnode` is built in. Existing current-name equivalents `imgsensor_glue.ko` and `cmdq_sec_drv.ko` are intentionally not renamed by this scoped patch.

`modules.xaga` is the staging inventory, **not** the runtime load-order file. The inspected builder runs `depmod`, adds only audited non-symbol dependencies, and topologically orders normal and recovery lists separately. Consequently no manifest-order or builder alias/dependency change is made here. No unproven non-symbol `camera_mem` edge is invented. Actual 7.3 `modules.dep` must be checked after compilation because R54 dependencies are a baseline, not a substitute for current modpost.

## Validation completed locally (not a build)

- All three patches passed sequential `git apply --check` and application to a second pristine copy; that copy matches `resolved/` byte-for-byte.
- All 13 pristine input files remained SHA-256 identical to the live remote versions when checked after patch preparation.
- Static assertions cover the exact object rules, three defconfig changes, preserved ISP70/dual-DIP state, manifest names/providers, and scope of changed files.
- `stage_modules.py` passed Python AST parsing.
- Synthetic staging passed for native, Aristotle, then native again in the same output directory with both profile-specific `vcp.ko` build providers present. It verified correct VCP bytes, exact canonical names, old-name cleanup, inactive-profile rejection, and bridge removal only for Aristotle. Empty fixture `.ko` files were used; no kernel compilation occurred.

See `validation/patch-application.txt`, `validation/static-assertions.txt`, and `validation/staging-tests.txt`.

## Required build, modpost, and package validation

No compile or runtime success is claimed. After authorized application:

1. Run builder `./build.sh check`, then use `JOBS=8` for the kernel and module builds. Keep native and Aristotle DTS/firmware profiles matched; native remains the default.
2. Confirm the exact in-tree outputs for all nine restored modules and `archcounter_timesync.ko`. Confirm both `camera_dpe_isp60.ko` and the pre-existing ISP70 output without treating either as an alias of the other.
3. Inspect in-tree and external `Module.symvers`/modpost diagnostics. In particular, resolve the three timesync exports, `cam_qos` providers, legacy CMDQ/SMI/EMI/VCP-status users, VCP/native bridge/codec exports, and camera platform/IPEsys dependencies. Check for duplicate exported symbols as well as undefined symbols.
4. Confirm native `vcp-native/vcp.ko` and Aristotle `vcp-modern/vcp.ko` select the correct profile and stage as `dist/modules/vcp.ko`. Confirm raw vendor `Module.symvers` names the active provider `vcp`, so `check_syms.py` agrees with the packaged load list. The four existing dash-named camera outputs must stage under those same R54 names, and all five old staged names must be absent from `dist/modules`, vendor_boot, and vendor_dlkm.
5. Run package `depmod` and inspect global and per-stage `modules.dep`, `modules.symbols`, `modules.alias`, `modules.load`, and `modules.load.recovery`. Verify one canonical entry per implementation, providers before consumers, and no deferred/eager conflict. Do not infer success from manifest counts.
6. Run builder `./build.sh validate` with combined in-tree/external symbol data and inspect the AnyKernel payload. Normal and recovery lists must remain separate and dependency-closed; shared first-stage providers must be present in both modes where selected by the existing algorithm.
7. Runtime testing still needs legacy character-device creation and memory allocation, camera/ISP probe and userspace compatibility, native VCP READY/IPI/IOMMU operation, and verification that no init script attempts an old-name second load. These are not covered by source or synthetic staging checks.

## Blockers and exclusions

There is no unresolved patch-preparation blocker. The formerly hidden timesync-provider blocker is explicitly fixed by 0002. Compilation, modpost, package, and hardware results remain outstanding and must not be assumed.

The separate camera resource/PDE ABI, native codec control/state issues, Goodix ABI, EEPROM/sensor corrections, and other audit findings are deliberately outside this series. Existing small corrective patches for those areas must be retained when this series is applied.
