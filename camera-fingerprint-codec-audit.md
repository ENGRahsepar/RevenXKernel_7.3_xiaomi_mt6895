# xaga camera / fingerprint / hardware-codec audit (read-only R54 comparison)

## Scope and method

- **Authoritative baseline:** `/home/akali/Documents/Default Project/android_kernel_xiaomi_mt6895`, branch `17.0-r54`, commit `9598a04349e616806c487bc772b9ec61ebac25f7`.
- **Compared worktree:** `/home/akali/Documents/RevenX-android18-7.3`, branch `revenx-main`, HEAD `a2713e5ad9f62f09f8ba9c6f308ec317b3834cdf`, including the live uncommitted files.
- Review was source-only over SSH. No build, DT compilation, boot test, commit, push, or remote file/git-state modification was performed. The only file created by this audit is this report.
- Presence of a source file, Kconfig symbol, DT node, or module name is **not** treated as proof of runtime support. Conversely, the R54 branch is accepted as the supplied working hardware/UAPI reference, not revalidated here.

## Effective sources actually selected by the 7.3 build

The default is `XAGA_VCP_FIRMWARE=native` (`build.sh`). `build.sh modules` dereferences `vendor/mediatek/kernel_modules/platform/mt6895` with `cp -aL`, builds that tree, and `scripts/stage_modules.py` stages only names in `modules.xaga`.

| Area | Effective implementation/source | Important consequence |
|---|---|---|
| Six sensors | `vendor/.../mt6895/imgsensor/Kbuild` and C files beside it | All six objects are explicitly linked into `imgsensor.ko` with `XAGA_CAM`; the similarly named legacy and compat copies are not the objects selected here. |
| EEPROM | `vendor/.../mt6895/camera-eeprom/` | Only eight layout objects and eight `CAM_CAL_CONFIG_LIST` entries are selected. The R54 HM2 layout is absent. |
| V4L2 camera/ISP | `mtk-cam-isp`, `mtk-cam-plat-mt6895`, `mtk-imgsys-v4l2`, `mtk-hcp`, `mtk-ccd-remoteproc`, `mtk-ccu`, `ccd-rpmsg`, `mtk-ipesys-me`, `camera-dpe-isp70`, `pda-drv-mt6895` | These are separate modules from the legacy ISP6S `cameraisp` character drivers. The legacy UAPI headers come from `legacy-mt6895-camera`. |
| Fingerprint | `vendor/.../gf-spi-tee` and `vendor/.../fpc1022-tee` | Goodix is built with `CONFIG_PRODUCT_RUBENS_FP` (the R54 xaga Goodix choice), FPC with `CONFIG_PRODUCT_XAGA_FP`. Both are in `modules.xaga`. |
| Decoder | `mtk-vcodec-common/Kbuild`: `mtk-vcodec-common.ko` + `mtk-vcodec-dec-v2.ko` | Native VCP objects (`vdec_vcp_if.o`) are linked. `vcu_func` starts NULL and DT has `mediatek,vcu-off = <1>`, so `CONFIG_VIDEO_MEDIATEK_VCU=m` does not select the VCU runtime path. |
| Encoder | `mtk-vcodec-enc-v2/Kbuild`: `mtk-vcodec-enc-v2.ko` | Uses `venc_vcp_if.o` and `native-enc-vcodec_dvfs.o`; it is not built by the decoder directory's final `obj-m :=` selection. |
| VCP | Default branch builds `vcp-native-bridge`, `vcp-native`, and native codec modules; `vcp-status` is also built elsewhere in the parent Kbuild | `vcp-native` supplies native callbacks with `native_` prefixes. `vcp_status.ko` supplies the modern callback table. The bridge is a GCE adapter, not proof that decoder/encoder IPI works. The Aristotle modern VCP branch is not the default. |
| DT | Only `arch/arm64/boot/dts/mediatek/xaga.dts`, passed directly to `dtc` by `build.sh dtbs` | `xiaomi_mt6895_common.dts` is not an input to this command. Findings below therefore use the flattened `xaga.dts`. |
| Packaging | `modules.xaga` + `stage_modules.py` | For the native profile the replacement map is not applied. Several R54 artifact names are consequently absent; this is a userspace module-loading compatibility issue, not a source-absence issue. |

## Prioritized findings

### P0 — R54 ISP6S and camera-memory modules are disabled and absent from staging

R54 enables and builds the following, but 7.3 does not provide equivalent artifacts:

- `camera_mem.ko`
- `camera_isp.ko` and `cam_qos.ko`
- `camera_mfb_isp6s.ko`
- `camera_wpe_isp6s.ko`
- `camera_dpe_isp60.ko` (the separately present `camera_dpe_isp70.ko` is not a substitute)
- `camera_rsc_isp60.ko`
- `camera_fdvt_isp51.ko`
- `camera_dip_isp6s.ko`

Concrete evidence:

- `drivers/misc/mediatek/camera_mem/Makefile:6` comments out `camera_mem.o` despite `CONFIG_MTK_CAMERA_MEM_SUPPORT=m`.
- `cameraisp/src/isp_6s/Makefile:25-26` comments out both `camera_isp.o` and `cam_qos.o` despite `CONFIG_MTK_CAMERA_ISP_RAW_SUPPORT=m`.
- `cameraisp/mfb/Makefile:31-33`, `wpe/isp_6s/Makefile:32-33`, `rsc/Makefile:28-30`, `fdvt/Makefile:59-60`, and `dip/isp_6s/Makefile:34-35` comment out their R54 objects.
- `xaga_defconfig:9011` disables DPE ISP6S. RSC/FD/DIP are `=m` at `9265-9276`, but their object rules are commented, so the symbols do not produce drivers.
- None of these R54 names occurs in `modules.xaga`.

This removes the legacy character interfaces and their memory provider even if the newer V4L2 camera modules load successfully. It cannot be inferred that the V4L2 stack covers every R54 userspace consumer.

**Minimal patch:** restore only the R54-named per-directory object rules and required `=m` selections; do not restore the whole legacy parent Makefile. Add the exact modules to `modules.xaga`, with `camera_mem.ko` and their symbol providers before consumers. Run modpost dependency validation before treating the new V4L2 and legacy paths as complete.

### P0 — Camera resource/PDE userspace ABI and behavior were removed

`legacy-mt6895-camera/drivers/media/platform/mtk-isp/mtk_camera-v4l2-controls.h` no longer matches R54:

- `mtk_cam_resource_raw.hw_mode` was deleted, shrinking the resource structure and changing `status` placement.
- `enum mtk_cam_ctrl_type` (`CAM_SET_CTRL`, `CAM_TRY_CTRL`, `CAM_CTRL_NUM`) was deleted.
- `mtk_cam_pde_info.meta_cfg_size` and `meta_0_size` were deleted.

This is not merely dead cleanup. The effective `mtk-cam-isp/mtk_cam-raw.c` also removes the corresponding behavior:

- `raw_res.hw_mode` is no longer copied into `pipeline->hw_mode`, `hw_mode_pending`, or `res_config.hw_mode`.
- `cfg_pde_info.dims` is now one small structure (`mtk_cam-raw.c:1117`) instead of SET+TRY entries with enlarged metadata sizes.
- `mtk_cam-raw.h:102-109` retains only default/on-the-fly/DCIF, dropping R54 offline and M2M IDs; `hw_mode_pending` and resource `hw_mode` state are gone.
- `RAW_STATS_CFG_VARIOUS_SIZE` fell from R54 `0x10000` to `0x7500` at line 143, while the code that enlarged PDE metadata buffers was removed.

The separate `V4L2_CID_MTK_CAMSYS_HW_MODE` control still present does not preserve the R54 resource-control ABI. R54 stagger/direct-coupled/offline/M2M negotiation and PDAF metadata sizing therefore regress even if basic preview works.

**Minimal patch:** restore the three R54 UAPI declarations first, then port the associated R54 logic in `mtk-cam-isp/mtk_cam-raw.c`, `mtk_cam-raw.h`, and the MT6895 platform PDE helpers. Restoring only the header would leave the behavior absent. Preserve the 7.3 `v4l2_subdev_state` and vendor-hook adaptations while restoring `hw_mode`, SET/TRY PDE sizing, and `RAW_STATS_CFG_VARIOUS_SIZE=0x10000`.

### P0 — Native codec UAPI is enabled, but the R54 control ABI is incomplete

Both native codec Kbuilds define `CONFIG_VIDEO_MEDIATEK_NATIVE_UAPI=1` globally and again per object. `mtk_vcodec_native_ctrls.h:23-25` silently declines registration when `mtk_vcodec_control_map.h` has no native equivalent.

R54 controls that are consequently not registered include, at least:

- decoder `V4L2_CID_MPEG_MTK_FRAME_INTERVAL` (+0)
- decoder `..._FRAME_SIZE` (+3)
- decoder `..._ASPECT_RATIO` (+8)
- decoder `..._FIX_BUFFERS_SVP` (+13)
- decoder `..._CODEC_TYPE` (+15)

Additional ABI changes are explicit:

- Native color description is exposed as 18 words; R54 used 17. The extra word is zeroed/rejected by the bridge.
- Fixed-max-frame-buffer is exposed as a three-word U32 control and rejects a nonzero third value; R54 used scalar integer calls for width and height, not a three-word control.
- Max/min QP are exposed as three values and the bridge requires all three to match; R54 exposed a single value.

Thus this is not a complete compatibility translation. A new native control map does not keep an R54 HAL working, and old-ID lookup fails even where a legacy switch case remains.

**Minimal patch:** for an R54-userspace target, change the native-UAPI selection to `0` consistently in both Kbuilds, including every per-object `=1`, so the existing old-ID registration and old dimensions are used. If native Android 18 controls are also required, expose them in addition to—not instead of—the full R54 set. Do not ship the present partial map as R54-compatible.

### P0 — VCP suspend can call backup on a FREE/uninitialized codec instance; encoder STOP no longer aborts waiters

In both native VCP files, the R54 suspend guard:

```c
ctx->state < MTK_STATE_ABORT && ctx->state > MTK_STATE_FREE
```

was changed to `ctx->state != MTK_STATE_ABORT`:

- `mtk-vcodec-common/vdec/vdec_vcp_if.c:801-807`
- `mtk-vcodec-enc-v2/venc_vcp_if.c:648-654` (same source also exists in `mtk-vcodec-common`)

A FREE context can therefore select `ctx->drv_handle` for `vdec_vcp_backup()`/`venc_vcp_backup()`. Those functions immediately dereference the instance (`inst->ctx`, `inst->vcu`), creating a suspend-time NULL/uninitialized dereference risk.

Also:

- Successful `VCU_IPIMSG_DEC_INIT_DONE` no longer assigns `ctx->state = MTK_STATE_INIT` (`vdec_vcp_if.c:574-582`).
- Successful `VCU_IPIMSG_ENC_INIT_DONE` no longer assigns it (`venc_vcp_if.c:450-456`).
- Encoder `VCP_EVENT_STOP` no longer sets `inst->vcu_inst.failure` and `inst->vcu_inst.abort` (`venc_vcp_if.c:621-630`), unlike R54. Decoder STOP still does this. Encoder waiters can therefore remain until timeout rather than being failed promptly. Later queue paths setting INIT do not restore these STOP/suspend semantics.

**Minimal patch:** restore the strict `> FREE && < ABORT` suspend guard in both paths, restore both successful INIT assignments, and restore encoder STOP failure/abort assignments before releasing the lock and queuing the error event. Keep the new thread/IPI registration error cleanup; it is independent of these state fixes.

### P0 — Native VCP initialization hides failures and is broken by probe deferral

`vcp-native/vcp_helper.c` introduces `native_probe_ready`, set only near the end of a successful `vcp_device_probe()` (`:2524`). `platform_driver_register()` can return success while actual probing is deferred. In that normal case `native_probe_ready` remains false and `vcp_init()` takes `:2694-2697`: it records `-ENODEV` and **returns 0**, skipping the remaining IPI/feature startup without a later retry.

Other startup errors likewise end at `:2812-2814` with `startup_error` logged but **return 0**. This turns an unavailable VCP into an apparently loaded provider and leaves codec users to fail later in IPI waits. It also violates the port rule requiring real probe errors to remain visible.

**Minimal patch:** remove the synchronous `native_probe_ready` gate and preserve the R54 startup flow; readiness already has a handshake/timeout. Return real registration/IPI/memory errors after complete partial-init cleanup. If diagnostic callbacks must remain resident, separate that ownership from the native provider rather than returning success for a failed provider. Do not simply flip the return value while leaving registered callbacks dangling.

### P0 — R54 module artifact names are missing or renamed in the native package

`stage_modules.py` applies its replacement map only for Aristotle (`:32-33`), then stages the literal `modules.xaga` names. The native build therefore lacks these R54-named artifacts:

| R54 artifact | Native 7.3 staged name |
|---|---|
| `vcp.ko` (R54 `drivers/misc/mediatek/vcp/rv/Makefile`) | `vcp_native.ko` |
| `mtk-cam-isp.ko` (R54 `camsys/isp7_1/cam/Kbuild:69`) | `mtk_cam_isp.ko` |
| `mtk-cam-plat-util.ko` (R54 line 70) | `mtk_cam_plat_util.ko` |
| `mtk-cam-plat-mt6895.ko` (R54 line 92) | `mtk_cam_plat_mt6895.ko` |
| `mtk-ipesys-me.ko` (R54 `mtk-ipesys-me/Makefile:29`) | `mtk_ipesys_me.ko` |

The stage key's dash/underscore normalization finds a source module but does not create an R54 alias. R54 init/module-load scripts using the old paths cannot load these artifacts. No such compatibility alias should be loaded twice as two independent modules.

**Minimal patch:** emit aliases with the exact R54 names from the native implementations, or update every userspace load reference explicitly and document the intentional ABI change. Preserve a single canonical module and one load operation per implementation.

### P1 — HM2 EEPROM support was dropped; S5K4H7 CUSTOM1 dimensions changed

#### Sensor/EEPROM findings across all six native sensors

All six objects are present in the effective `imgsensor.ko`; source comparison found only the following substantive changes:

| Sensor | Effective source/DT result | Missing or changed behavior |
|---|---|---|
| `xagas5khm2_mipi_raw` | Sensor object and current `sensor0` name are present; current DT lists HM2 and GW1. R54 sensor logic is otherwise preserved (the explicit `fallthrough` does not change the prior fallthrough). | **R54 `xagaofilms5khm2_mtk_eeprom.c` is absent from both effective source and Kbuild/list.** No current EEPROM config matches `XAGAS5KHM2_SENSOR_ID`. |
| `xagas5k4h7_mipi_raw` | `sensor3@2d` and both AAC/Sunny EEPROM layouts remain. | `frame_desc_cust1` changed from R54 **2460x1844** to **2400x1800** (`xagas5k4h7mipiraw_Sensor.c:1792-1793`), changing CUSTOM1 VC metadata/allocation despite the rest of the mode staying intact. Restore the two R54 values. |
| `xagaov16a1_mipi_raw` | `sensor1@10`; AAC and Ofilm layouts remain. | No substantive R54 sensor behavior difference found. |
| `xagas5kgw1_mipi_raw` | `sensor0`; Ofilm and Sunny layouts remain. | No substantive R54 sensor behavior difference found. |
| `xagagc02m1_mipi_raw` | `sensor2@37`; Ofilm layout remains. | No substantive R54 sensor behavior difference found. |
| `xagaov02b10_mipi_raw` | `sensor2@37` alternative; AAC layout remains. | No substantive R54 sensor behavior difference found; edits are formatting/logging/fallthrough annotation. |

The other eight R54 xaga EEPROM layouts have no substantive difference found. The HM2 layout has unique calibration data (including LSC/2A/PDAF offsets and 0x2000 preload), so another sensor's layout must not be reused.

**Minimal patch:** restore R54 `xagaofilms5khm2_mtk_eeprom.c` in effective `camera-eeprom/custom/layout`, add `custom/layout/xagaofilms5khm2_mtk_eeprom.o` to `camera_eeprom-y`, and append `E(xagaofilms5khm2_mtk_eeprom)` to every effective `CAM_CAL_CONFIG_LIST` definition. Keep the legacy mirror in sync if it is retained. Restore S5K4H7's two CUSTOM1 dimensions in the effective sensor source and its mirror.

### P1 — Goodix key-event enum and emitted key mapping break the R54 ABI

R54 `gf_key_event_t` starts with `GF_KEY_POWER`; current inserts `GF_KEY_HOME` before it (`gf_spi_tee.h:74-79`). This shifts POWER/MENU/BACK/CAMERA numeric values seen by userspace. In addition, current maps `GF_KEY_POWER` to `GF_KEY_INPUT_HOME` (`gf_spi_tee.c:1019-1020`), while R54 maps it to `GF_KEY_INPUT_POWER`. Current `GF_KEY_INPUT_HOME` is `KEY_SELECT`, so this is a real event-semantics change, not a rename.

Current also enables navigation ioctls/keybits unconditionally, whereas R54 has `GF_NAV_KEY_INPUT_SUPPORT` commented out. That widens the interface and must be an explicit decision, not assumed compatible.

**Minimal patch:** restore the R54 enum order and POWER mapping. Append genuinely new events only after the legacy values and use a new/versioned contract if necessary. Restore the R54 compile-time guard for navigation behavior unless the new interface is deliberately required.

### P1 — VCP DT property spellings are single-variant; profile and DT now contain conflicting tables

R54 uses `vcp_mem_key`, `mbox_count`, `core_0`, and `legacy_table`. Native 7.3 changed these reads to hyphen-only `vcp-mem-key`, `mbox-count`, `core-0`, and `legacy-table` (`vcp_helper.c:1554`, `2048`, `2167-2197`, `2354`). The flattened current DT has the new spellings, but an R54 source DT will not satisfy these reads. `vcp-mem-key` affects the non-IOMMU path; mailbox count/core selection affect the native path directly.

The flattened DT also has different send/recv tables and `VENC_MEM_ID=0x12000`. The default native code currently masks those particular differences with `native_board_profile.h`, which supplies the R54 tables, including `VENC_MEM_ID=0x8000`. Therefore:

- do **not** infer behavior from the DT table alone;
- do **not** delete the native profile while switching to R54 firmware;
- avoid maintaining two contradictory descriptions without documenting which one is authoritative.

**Minimal patch:** add hyphen/underscore fallback helpers for string/u32/property reads, and make the R54-native DT/profile the single documented source of IPI/memory values. Preserve the 7.3 mailbox ownership change (`minfo.enable=0` before `mtk_mbox_probe`): the 7.3 provider requires it and sets ownership only after successful IRQ setup.

### P2 — Two smaller compatibility/inventory gaps

- `VIDIOC_XIAOMI_S_LOCK_SETTING_WORK_QUEUE` (R54 private +301), its feature IDs, and `s_lock_setting_work_queue()` were removed from `imgsensor-user.h`, `kd_imgsensor_define_v4l2.h`, and `adaptor-ioctl.c`. No xaga sensor implementation of that feature was found, so this is an ABI gap rather than proof of a current sensor-mode failure. Restore the small R54 handler/list entry and enum/macro to avoid `-ENOIOCTLCMD` for legacy callers.
- `wl2868c.c` is present in effective `fan53870/`, and `CONFIG_REGULATOR_WL2868C=m`, but final selection is only `obj-m := fan53870.o` and `wl2868c.ko` is absent from `modules.xaga`. The in-tree Makefile can build it, but it is not staged. Restore/stage it for R54 inventory parity. No xaga DT consumer was found, so its absence alone is not evidence of a camera failure.

## Fingerprint/FOD wake path assessment

The important R54 behavior is still present in source:

- Goodix enables IRQ wake in its GPIO setup and takes a two-second `fp_wakesrc` event in the IRQ handler.
- FPC enables IRQ wake and takes `fpc_ttw_wl`; current adds error tracking and cleanup without removing that behavior.
- Both track `MI_DISP_DPMS_EVENT` through `mi_disp_register_client`; on finger-down while the panel is black they schedule work that calls `mtk_drm_early_resume(FP_UNLOCK_REJECTION_TIMEOUT)`.
- Goodix retains netlink IRQ/screen notifications; FPC retains `sysfs_notify` and `do_wakeup` KEY_POWER behavior.
- Current Goodix skips the resource-less `/soc/fingerprint` placeholder and selects the available root node with pinctrl/interrupts. Current FPC uses its own OF node. This addresses the duplicate-compatible-node problem visible in flattened `xaga.dts`.
- Required source/DT dependencies are present: `spi-mt65xx.ko`, both fingerprint modules, `mtk_disp_notify.ko`, `mediatek-drm.ko`, TEE providers, SPI3 `fingerprint@0`, root pinctrl/IRQ node, and `mt6368_vfp`/`mt6368_vibr` regulators. Their actual probe order and symbols still require validation.

**Do not change the FOD wake path while fixing the Goodix key ABI.** The clear regression is the key-event contract, not the IRQ/display wake sequence.

## Codec IPI, IOMMU, reserved memory, and firmware assessment

- Decoder/encoder VCP IPI IDs remain R54-compatible (`IPI_OUT/IN_VDEC_1` and `IPI_OUT/IN_VENC_0`). Native board profile supplies R54 mbox routing: VDEC mbox 0, VENC mbox 2, 18-word payloads.
- `xaga.dts` contains the VCP main node, five mailboxes, VDEC/VENC/work/UBE IOMMU clients, `mdp_iommu`/`disp_iommu`, and the VDEC/VENC device nodes. Current decoder/encoder OF matches include both the R54 `mt6895-vcodec-*` and flattened `vcodec-*` compatible strings.
- The VCP reserved block exists with R54 size `0x201000`. However `VCP_IOMMU_ENABLE=1`, so per-ID VDEC/VENC/logger/property/GCE areas are allocated with `dma_alloc_coherent`; the DT block alone is not proof of a usable shared-memory path. The VCP and codec IOMMU probes and VCP IO devices are mandatory dependencies.
- Current native codec code requires a non-NULL `iommu_get_domain_for_dev()` and propagates IPI registration failures. These are useful checks, but they do not repair the state-machine and initialization issues above.
- No new `request_firmware()` payload is required by the native R54 VCP path. It uses resident/native VCP state and the READY image-size handshake. R54 CCD `ccd_load()` only logged and did not program an ELF image; current detached/userspace-daemon CCD handling should not be “fixed” by inventing a dummy firmware request.
- The removed `vdec_vp9_if.c` is **not** reported as a regression: it was not linked by R54's Makefile either; R54 VP9 goes through the common VCU/VCP interface.

## 7.3 API notes (not proof of runtime correctness)

The worktree contains appropriate API migrations for one-argument `class_create`, void remove callbacks, new I2C probe signatures, SPI `delay.value/unit`, SPI controller helpers, `v4l2_subdev_state`, 7.3 `android_vh_*` hooks, `timer_delete`, reserved-memory ops, and unlocked DMA-buf attachment mapping. These changes should be retained.

In particular, the legacy camera reserved-tail translation in `mtk_cam-legacy-abi.h` matches the 7.3 layouts (`stream` plus seven reserved words), and 7.3 provides the `android_vh_v4l2subdev_set_*` hooks used by `mtk_cam.c`. This compatibility code does not compensate for the separate resource/PDE structure removals described above.

## Recommended patch order

1. Restore R54 artifact aliases and the missing ISP6S/camera-memory build/stage entries, with modpost dependency closure.
2. Restore the camera resource/PDE ABI, native codec R54 control mode, and Goodix enum/key mapping before any HAL test.
3. Fix VCP suspend guards/INIT/STOP behavior and remove successful-on-failure VCP initialization.
4. Restore HM2 EEPROM and S5K4H7 CUSTOM1 dimensions; add dual DT spelling compatibility.
5. Restore the small sensor lock ioctl and decide/stage `wl2868c.ko` for R54 inventory parity.

Validation after implementation must include artifact-name inspection, exported/undefined symbol checks for VCP/native bridge/codec, R54 UAPI registration checks, six-sensor EEPROM reads, S5K4H7 CUSTOM1 allocation, screen-off FOD wake, decoder and encoder init plus suspend/resume, and VCP IPI/READY/IOMMU fault inspection. None of those runtime results is claimed by this source-only audit.
