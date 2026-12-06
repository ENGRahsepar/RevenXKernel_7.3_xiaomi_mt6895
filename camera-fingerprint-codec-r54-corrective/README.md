# xaga R54 camera/fingerprint/codec corrective patch series

This directory contains four small, independent review patches against the **live** RevenX 7.3 worktree used by the preceding audit.

- Current source repository: `/home/akali/Documents/RevenX-android18-7.3`
- Current branch/HEAD: `revenx-main` at `a2713e5ad9f62f09f8ba9c6f308ec317b3834cdf`
- R54 reference repository: `/home/akali/Documents/Default Project/android_kernel_xiaomi_mt6895`
- R54 baseline: `17.0-r54` at `9598a04349e616806c487bc772b9ec61ebac25f7`
- The current tree also has unrelated live modifications, including `mtk_vcodec_dec_drv.c`, `mtk_vcodec_util.c`, and `mtk_vcodec_enc_drv.c`. The pristine copies here preserve the live state; those unrelated files are not changed by this series.

No remote file or git state was changed. No build, commit, or push was performed.

## Layout

- `pristine/`: read-only-source copies fetched from the live 7.3 worktree.
- `resolved/`: the same sources with all four patches applied.
- `r54-reference/`: R54 files used for comparison/restoration.
- `validation/`: a second pristine copy patched locally to verify the series; it is identical to `resolved/`.
- `patches/series`: patch application order.
- `patches/*.patch`: patches rooted at the 7.3 repository top level.

Apply the patches in `patches/series` order from the 7.3 repository root. They are `git apply` patches, not commits.

## 0001 — Restore HM2 EEPROM and S5K4H7 CUSTOM1 geometry

**Patch:** `patches/0001-camera-restore-r54-hm2-eeprom-and-s5k4h7-custom1.patch`

### Exact source files

1. `vendor/mediatek/kernel_modules/platform/mt6895/camera-eeprom/Kbuild`
   - Adds `custom/layout/xagaofilms5khm2_mtk_eeprom.o` to `camera_eeprom-y`.
   - Adds `E(xagaofilms5khm2_mtk_eeprom)` to all 30 `CAM_CAL_CONFIG_LIST` definitions.
   - Gives HM2 the GW1 per-object compilation flags through one inherited `CFLAGS` assignment, matching the existing pattern used for the HM2 sensor object.
2. `vendor/mediatek/kernel_modules/platform/mt6895/camera-eeprom/custom/layout/xagaofilms5khm2_mtk_eeprom.c`
   - New effective-source copy, byte-identical to the R54 implementation.
   - Restores the HM2 sensor ID, header/layout checks, I2C write ID `0xA2`, calibration offsets, 0x4000 maximum size, and 0x2000 preload.
3. `vendor/mediatek/kernel_modules/platform/mt6895/imgsensor/common/xagas5k4h7_mipi_raw/xagas5k4h7mipiraw_Sensor.c`
   - Restores CUSTOM1 `hsize = 2460` and `vsize = 1844` instead of 2400x1800.

### Validation still required

- Build `camera_eeprom.ko` and `imgsensor.ko`; verify the HM2 object is linked and no undefined calibration symbols remain.
- Inspect the generated compile command for HM2 and confirm all nine layouts are present in `CAM_CAL_CONFIG_LIST` and HM2 receives the intended include paths/defines.
- On HM2 hardware, confirm EEPROM header/layout matching and read module version, part number, LSC, 2A, PDAF, and preload data without substituting another sensor's layout.
- On S5K4H7, query CUSTOM1 VC information and confirm 2460x1844 is used for metadata/buffer sizing and streaming.
- Check the other five native sensor drivers for regressions, although no other sensor source is changed here.

## 0002 — Restore Goodix R54 key and navigation ABI

**Patch:** `patches/0002-goodix-restore-r54-key-and-navigation-abi.patch`

### Exact source files

1. `vendor/mediatek/kernel_modules/platform/mt6895/gf-spi-tee/gf_spi_tee.h`
   - Restores R54 numeric order: `GF_KEY_NONE=0`, `GF_KEY_POWER=1`, `GF_KEY_MENU=2`, `GF_KEY_BACK=3`, `GF_KEY_CAMERA=4`.
   - Removes `GF_KEY_HOME`, `GF_KEY_HOME_DOUBLE_CLICK`, and `GF_KEY_INPUT_HOME` from the active ABI.
   - Restores the commented-out `GF_NAV_KEY_INPUT_SUPPORT` default and its guards around navigation types and ioctls.
2. `vendor/mediatek/kernel_modules/platform/mt6895/gf-spi-tee/gf_spi_tee.c`
   - Restores `GF_KEY_POWER -> GF_KEY_INPUT_POWER -> KEY_POWER` inside the R54 navigation guard.
   - Restores guards around navigation locals, ioctl cases, and input keybit registration.
   - Leaves IRQ wake, wakeup sources, DPMS notifier handling, netlink IRQ/screen messages, and early display resume code untouched.

### Validation still required

- Build `gf_spi_tee.ko` with the default disabled navigation guard and confirm there are no references to the removed HOME symbols.
- Verify the R54 enum values and POWER mapping at the userspace ioctl boundary when navigation is explicitly enabled in a test configuration.
- Verify navigation ioctls/keybits are absent by default, as in R54.
- Exercise screen-off finger-down and confirm IRQ wake, netlink notification, and display early resume still work; this patch does not claim a runtime FOD test.
- If Android 18 userspace requires the newer HOME/double-click contract, treat that as a separate versioned ABI requirement; this patch intentionally selects R54 compatibility.

## 0003 — Restore decoder/encoder VCP state semantics

**Patch:** `patches/0003-vcodec-restore-r54-vcp-state-semantics.patch`

### Exact source files

1. `vendor/mediatek/kernel_modules/platform/mt6895/mtk-vcodec-common/vdec/vdec_vcp_if.c`
   - Restores `ctx->state = MTK_STATE_INIT` after a successful decoder INIT acknowledgment.
   - Restricts suspend backup to contexts with `MTK_STATE_FREE < state < MTK_STATE_ABORT`.
2. `vendor/mediatek/kernel_modules/platform/mt6895/mtk-vcodec-enc-v2/venc/venc_vcp_if.c`
   - Restores the successful encoder INIT assignment.
   - Restores the same strict suspend guard.
   - Restores `vcu_inst.failure = VENC_IPI_MSG_STATUS_FAIL` and `vcu_inst.abort = 1` for a non-NULL encoder instance during `VCP_EVENT_STOP`, before lock release/error queuing.

The current effective encoder is built by `mtk-vcodec-enc-v2`. The duplicate encoder source under `mtk-vcodec-common/venc/` is deliberately not changed in this round; it is not the effective encoder selected by the current final `obj-m` rules. Revisit it only if module selection changes.

### Validation still required

- Build decoder and encoder modules and inspect the VCP INIT, STOP, and suspend paths.
- Start decoder and encoder sessions and verify successful INIT sets `MTK_STATE_INIT` before dependent work.
- Suspend/resume with no active contexts, with an initialized context, and after an aborted context; ensure FREE contexts are never passed to backup and initialized contexts still back up correctly.
- Trigger VCP STOP while encoder IPI is pending and verify waiters fail/abort promptly instead of waiting only for the timeout.
- Check for NULL/uninitialized `drv_handle` dereferences and IOMMU/IPI faults. No suspend or STOP runtime test was performed here.

## 0004 — Select R54 userspace codec UAPI

**Patch:** `patches/0004-vcodec-select-r54-userspace-uapi.patch`

### Exact source files

1. `vendor/mediatek/kernel_modules/platform/mt6895/mtk-vcodec-common/Kbuild`
2. `vendor/mediatek/kernel_modules/platform/mt6895/mtk-vcodec-enc-v2/Kbuild`

Every `CONFIG_VIDEO_MEDIATEK_NATIVE_UAPI=1`, including the global setting and all per-object overrides, becomes `CONFIG_VIDEO_MEDIATEK_NATIVE_UAPI=0`. There are 21 replacements in each Kbuild and no remaining `=1` in either resolved file. Valid 7.3 API compatibility headers and migrations remain unchanged.

### Validation still required

- Build common, decoder, and encoder modules and inspect preprocessor output or control registration to ensure R54 IDs are exposed instead of the partial native-only map.
- Verify the R54 decoder controls restored by the old registration path, including frame interval, frame size, aspect ratio, FIX_BUFFERS_SVP, and codec type.
- Verify color description remains 17 words, fixed-max-frame-buffer uses sequential scalar width/height calls, and max/min QP remain scalar controls.
- Run R54 userspace decoder and encoder tests, including VCP-backed formats and suspend/resume. Native Android 18-only controls are intentionally not selected by this patch.

## Validation completed locally (not a build)

- All four patches passed `git apply --check` against `pristine/`.
- Applying the complete series to a second pristine copy succeeded.
- `diff -qr resolved validation` reported no differences.
- The restored HM2 implementation is SHA-256 identical to the R54 file.
- Static checks confirmed 30 HM2 config-list insertions, the HM2 object and compilation flags, no residual native-UAPI `=1`, disabled Goodix navigation guard, both strict suspend guards, both INIT assignments, and encoder STOP failure/abort assignments.

These checks establish patch applicability and source consistency only; they do not establish compilation, probe, firmware, or hardware success.

## Remote compile validation added after patch preparation

- `./build.sh check` passed before `JOBS=8 ./build.sh modules` in `vendor-modules-082.log`.
- `camera-eeprom/camera_eeprom.o`, `imgsensor/imgsensor.o`, `mtk-vcodec-common/mtk-vcodec-common.o`, `mtk-vcodec-common/mtk-vcodec-dec-v2.o`, and `mtk-vcodec-enc-v2/mtk-vcodec-enc-v2.o` linked. The single-object `gf-spi-tee/gf_spi_tee.o` compiled; no Goodix HOME symbols remain in its effective source.
- The actual HM2 compile command contains all nine EEPROM layouts, including `xagaofilms5khm2_mtk_eeprom`, and the HM2 object exists as an AArch64 relocatable object.
- Decoder and encoder compile commands both select `CONFIG_VIDEO_MEDIATEK_NATIVE_UAPI=0`.
- The only errors in pass 082 are the four pre-existing gen4m SHA/HMAC declaration collisions. Full gen4m linking, final modpost, symbol/dependency validation, packaging, and all runtime hardware/HAL checks remain incomplete.
