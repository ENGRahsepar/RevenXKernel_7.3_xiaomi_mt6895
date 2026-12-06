# R54 camera resource/PDE corrective (local source patch)

This directory contains a focused, **unbuilt** restoration candidate for the R54 camera resource/PDE userspace ABI identified in `camera-fingerprint-codec-audit.md`. It also contains a separate, optional patch for the small Xiaomi setting-work-queue ioctl ABI.

## Provenance and safety

- Current source: `/home/akali/Documents/RevenX-android18-7.3`
- Current branch/HEAD: `revenx-main` at `a2713e5ad9f62f09f8ba9c6f308ec317b3834cdf`
- R54 reference: `/home/akali/Documents/Default Project/android_kernel_xiaomi_mt6895`
- R54 commit: `9598a04349e616806c487bc772b9ec61ebac25f7`
- The final targeted remote status was empty, and all ten remote target hashes match `pristine/`; see `evidence/remote-provenance.txt` and `evidence/snapshot-hash-check.txt`.
- SSH was used only for reads. No remote file or Git state was changed. No build, device test, commit, or push was performed.

## Artifacts

- `pristine/`: captured live 7.3 source files.
- `resolved/`: post-patch files, including both patches.
- `r54-reference/`: source used for comparison at the pinned R54 commit.
- `patches/0001-camera-resource-pde-r54.patch`: resource/PDE patch, rooted at the 7.3 repository top level.
- `patches/0002-sensor-lock-setting-work-queue-r54.patch`: independent optional ioctl patch.
- `evidence/`: baseline diffs, static checks, hashes, and patch-application results.

Apply from the current repository root only after confirming that the targets still match `pristine/`:

```sh
git apply --check /home/ubuntu/Projects/RevenX-android18-port/camera-resource-pde-r54-corrective/patches/0001-camera-resource-pde-r54.patch
git apply /home/ubuntu/Projects/RevenX-android18-port/camera-resource-pde-r54-corrective/patches/0001-camera-resource-pde-r54.patch
```

The second patch can be checked/applied independently; it does not depend on 0001.

## 0001: resource/PDE restoration

Seven repository-relative files are changed.

### UAPI declarations

`legacy-mt6895-camera/drivers/media/platform/mtk-isp/mtk_camera-v4l2-controls.h` restores the exact R54 declarations:

- `mtk_cam_resource_raw.hw_mode`
- `enum mtk_cam_ctrl_type`: `CAM_SET_CTRL`, `CAM_TRY_CTRL`, `CAM_CTRL_NUM`
- `mtk_cam_pde_info.meta_cfg_size` and `meta_0_size`

On the LP64 kernel/userspace layout this restores `sizeof(struct mtk_cam_resource_raw)` to 32 bytes, `sizeof(struct mtk_cam_resource)` to 88 bytes, and `status` to offset 80. `mtk_cam_pde_info` is again 20 bytes. The PDE control has ten u32 elements (two 20-byte entries), not the removed single three-u32 entry.

### Raw hardware-mode state and negotiation

`vendor/mediatek/kernel_modules/platform/mt6895/mtk-cam-isp/mtk_cam-raw.h` and `.c` restore:

- R54 IDs `HW_MODE_DEFAULT=0`, `HW_MODE_ON_THE_FLY=1`, `HW_MODE_DIRECT_COUPLED=2`, `HW_MODE_OFFLINE=3`, and `HW_MODE_M2M=4`.
- `RAW_STATS_CFG_VARIOUS_SIZE=ALIGN(0x10000, SZ_1K)` instead of the reduced `0x7500` input to `ALIGN`.
- `mtk_cam_resource_config.hw_mode`, `mtk_raw_pipeline.hw_mode_pending`, and SET/TRY PDE storage.
- Resource/test-pattern copies into active and pending pipeline modes, resource negotiation into `res_config.hw_mode`, the R54 direct-coupled feature-mask fallback, pending-mode control writes, stream-on propagation, initialization, and request activation.
- R54 hardware-mode values in the stagger plan and mode-conflict checks. Explicit offline and M2M selections are converted to the current `STAGGER_OFFLINE`/`STAGGER_M2M` path values instead of falling back to on-the-fly mode.

The current `stagger_path` and `stagger_path_pending` consumers are retained. Conversion helpers keep those consumers synchronized with the restored R54 mode selection without changing `struct mtk_raw_stagger_select` or its request-data layout. Active `mtk_cam.c` receives two narrow adaptations: it promotes `hw_mode_pending` at the same request-activation point that already promotes the current stagger path, and it limits the M2M RAWI format branch to `STAGGER_M2M` so restored offline mode is not misrouted through M2M buffer setup.

### Enlarged SET+TRY PDE behavior

The current separate PDE control-ops organization is retained, but its callbacks now implement the R54 behavior:

- GET returns both SET and TRY entries, including both enlarged sizes.
- TRY updates only `CAM_TRY_CTRL`; SET updates only `CAM_SET_CTRL`.
- `meta_cfg_size = default_meta_in_size + pdi_max_size`.
- `meta_0_size = default_meta_out_0_size + pdo_max_size`.
- Only SET changes active meta-input/meta-output-0 buffer sizes. Zero PDO/PDI resets the selected entry and, for SET, restores default active sizes.
- `V4L2_CTRL_FLAG_EXECUTE_ON_WRITE` and the two-entry `.dims` declaration are restored.

Both MT6895 platform copies of `mtk_cam-plat-mt6895.c` use `pde_info[CAM_SET_CTRL]` for PDO metadata payload sizing. Each resolved helper is byte-identical to its R54 counterpart, avoiding divergent platform copies. The existing `out/vendor-modules/modules.order` identifies `mtk-cam-plat-mt6895/` as the effective platform/util module directory and `mtk-cam-isp/` as the ISP module directory. Accordingly, the platform directory's `mtk_cam-raw.h` also receives the one-line SET/TRY PDE-array declaration needed to compile its effective helper against the same layout; its inactive raw implementation is not patched.

### Preserved 7.3/current compatibility

The patch does not revert `v4l2_subdev_state`, `media_entity_is_streaming`, current format types, request-format `reserved[]` pointer handling, vendor-hook adaptations, native CCD pixel-mode descriptions, or the current stagger-path consumers. `mtk_cam-legacy-abi.h` and its reserved-tail adaptation are untouched. No sensor EEPROM/geometry, Goodix, codec, module inventory, or legacy camera compile-fix file is included.

## Exact remaining direct-coupled boundary

This is the safe resource/PDE and raw-stagger restoration, **not a claim that every R54 non-stagger direct-coupled path has been recreated**. The current surrounding implementation replaced R54 `hw_mode` consumers with `stagger_path` consumers and also removed normal one-exposure direct-coupled branches. In particular, current `mtk_cam.c` still has feature-only gates in `update_hw_mapping`, the `config_img_in_fmt_stagger` call, and `check_stagger_buffer`; it also lacks the two R54 `config_pipe && mtk_cam_hw_is_dc(ctx)` camSV-allocation branches. The R54 `sink_fmt_for_dc_rawi`/`tgo_pxl_mode_before_raw` path is not present in the retained current pipeline.

Recreating normal non-stagger DC behavior would therefore require a broader, hardware-specific port across those paths. It must not be simulated by inventing a format or pixel-mode substitute. That work is deliberately excluded here. Stagger OTF/DCIF/offline/M2M negotiation in the requested raw files is restored, while normal one-exposure DC remains a runtime-validation/follow-up blocker.

## 0002: optional Xiaomi lock-setting work-queue ABI

This small independent restoration is interface-compatible and does not expand the resource/PDE implementation:

- `imgsensor-user.h`: restores `VIDIOC_XIAOMI_S_LOCK_SETTING_WORK_QUEUE` as `_IOW('M', BASE_VIDIOC_PRIVATE + 301, __u32)`.
- `kd_imgsensor_define_v4l2.h`: appends the R54 lock/unlock feature IDs after the existing Xiaomi IDs, restoring R54 numbering before `SENSOR_FEATURE_MAX`.
- Active `imgsensor/adaptor-ioctl.c`: restores the R54 handler and ioctl-list entry under `__XIAOMI_CAMERA__`.

No xaga sensor implements these feature IDs in the reviewed source. Consequently this removes the legacy `-ENOIOCTLCMD` ABI gap and reproduces the R54 dispatch, but does not claim that a sensor actually locks its work queue. That sensor-specific behavior requires separate runtime verification. No sensor driver is modified.

## Local validation completed

- Both patches passed forward `git apply --check` against `pristine/` and reverse checks against `resolved/`.
- Actual application of both patches to a second pristine copy produced files byte-identical to `resolved/`.
- R54 declaration and PDE helper-function comparisons, hardware-ID/state checks, SET/TRY sizing checks, and preservation checks passed (`evidence/static-validation.txt`).
- Both resolved MT6895 PDE helpers are SHA-256 identical to the R54 helper.
- The main patch changes seven files; the optional patch changes three files (26 insertions). Exact final accounting is in `evidence/patch-stat.txt`.

These are source/patch checks only, not compilation or hardware validation.

## Required runtime and integration validation

1. **ABI/control registration:** build the active camera modules and run modpost; compile R54 userspace UAPI static assertions for the sizes/offsets above. Query `V4L2_CID_MTK_CAM_PDE_INFO` and confirm one dimension of ten u32 elements/40 bytes. Verify resource GET/SET uses the restored `hw_mode` and `status` locations rather than the old shortened layout.
2. **PDE SET versus TRY:** with a PDAF-capable sensor, supply real PDO/PDI maxima. Confirm TRY changes only entry 1 and no active format; SET changes only entry 0 and enlarges active meta input/output 0 by exactly PDI/PDO. Read back both entries, then reset each with zero sizes and verify default active sizes and zeroed returned entries.
3. **PDAF data integrity:** exercise the largest supported PDI table, including the restored 0x10000 various-size capacity. Check PD table offset, PDO payload offset/size, meta allocation, queue setup, and decoded PDAF output. Look for underruns, corruption, DMA/IOMMU faults, and regressions when PDAF is disabled/reset.
4. **Mode negotiation:** exercise both the resource control and `V4L2_CID_MTK_CAM_CAMSYS_HW_MODE` for default, OTF, direct-coupled, offline, and M2M. Verify pending versus active state across S_CTRL, TRY/SET format, STREAMON, and request activation. Verify unsupported forced-mode features return to `HW_MODE_DEFAULT` as in R54.
5. **Stagger:** test two-exposure LE_SE and SE_LE in OTF, DCIF, offline, and M2M, plus default-plan three-exposure operation. Confirm the selected R54 `hw_mode`, current `stagger_path`, IPI hardware scenario, RAWI ports, raw A/B/C allocation, camSV allocation, exposure count, and frame output. Run concurrent stagger contexts to exercise mode-conflict masks and ensure engines are not double allocated.
6. **Direct-coupled boundary:** explicitly test normal one-exposure DC before treating it as supported. The missing branches listed above must be addressed if that mode is required; stagger DC success is not evidence for normal DC.
7. **Compatibility:** repeat request-format negotiation with the reserved-tail resource pointer, media requests, and the Android 18 vendor hooks. Retain and verify the current SENINF/RAW pixel-mode behavior rather than assuming R54 `tgo_pxl_mode_before_raw` semantics.
8. **Optional ioctl:** with `__XIAOMI_CAMERA__`, verify private+301 reaches the adaptor for both zero and nonzero arguments and no longer returns `-ENOIOCTLCMD`. Check sensor feature-control logs/callback behavior separately; absence of a sensor implementation must not be reported as a successful work-queue lock.

No runtime/stagger/PDAF result is claimed by this source-only corrective.

## Integration compile update

Both patches were subsequently applied. `mtk-cam-video.c` also required an explicit `pde_info[CAM_SET_CTRL]` selection at its two active-format sites because the restored PDE storage is a two-entry array. With that correction, `mtk-cam-isp/mtk-cam-isp.o` links in `vendor-modules-024.log`; the only modpost error in that pass is the separate MediaTek SMMUv3 `iommu_dev_disable_feature` provider gap. This is compiler/link evidence only. LP64 userspace layout checks, SET/TRY behavior, normal one-exposure direct-coupled operation, stagger/PDAF, and all camera-HAL tests remain outstanding.
