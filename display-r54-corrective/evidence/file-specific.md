# File-specific evidence

Line numbers below refer to the captured current HEAD `34544faf8204` unless marked R54 or resolved. `vendor/...` abbreviates `vendor/mediatek/kernel_modules/platform/mt6895/`. R54 display sources are under `drivers/gpu/drm/mediatek/mediatek_v2/`; current active sources are under `vendor/.../mediatek-drm/`.

## 1. `vendor/.../mediatek-drm/mtk_drm_drv.c`

**Current-only experiment**

- Current lines 11987–12101 define `xaga_drm_publish_boot_mode()`. It selects a DSI mode, allocates an atomic commit, sets the CRTC/connector/mode/active state, and commits before DRM registration.
- Current lines 12121–12126 flush `private->lateinit.work` and invoke that synthetic modeset before `drm_dev_register()`.
- R54 `mtk_drm_bind()` at lines 4919–4957 goes directly from `mtk_drm_kms_init()` to `drm_dev_register()` at line 4937. It contains neither a synthetic modeset nor a late-init flush.
- Focused history proves provenance: `563e86c637df` added the boot-mode commit, `ee3aa86eb4b5` added its late-init serialization, and `35cd223ac4f5` only migrated that flush to the newer kthread API.

**Resolution**

- Delete only the synthetic function, its call, and the flush added for it. Resolved `mtk_drm_bind()` is byte-identical to the current stack's pre-`563e86c637df` function (see `mtk_drm_drv.pre-563e.c` and `static-validation.txt`).
- Do not revert the 7.3 atomic API migration elsewhere. The deleted function's `struct drm_atomic_commit` usage is not copied back to R54's old `struct drm_atomic_state` API.
- Preserve the narrow legacy adapter: `xaga_drm_ioctl()` at resolved line 11925 and its `xaga_hwc_abi.h` include are byte-identical before/after. The adapter is adjacent to, but independent of, the removed boot-mode function.

## 2. `vendor/.../mediatek-drm/mtk_drm_crtc.c`

**Current-only experiments**

- Current lines 12980–12981 add a `RevenX: LK framebuffer` log. `2e1c26fe8c8e` introduced this log together with the GEM IOMMU experiment.
- Current lines 19524–19532 power/prepare MT6895 before first-frame register access.
- Current lines 19541–19552 exclude MT6895 from the native early trigger-loop start; lines 19600–19611 start those loops later instead. Current lines 19573–19584 also restrict the normal power/APSRC/prepare block to non-MT6895 SoCs.
- All of the first-enable reorder is from `78aa6f9d34ab` (`drm/mediatek: prepare xaga display before first frame`). R54 instead starts trigger handling at lines 6593–6599, configures the datapath at line 6602, and enters normal-stage power/preparation at lines 6604–6610.

**Resolution**

- Remove the experiment log but retain `_parse_tag_videolfb()`, `fb_info` population, and native `mtk_drm_fb_gem_insert()` creation at current/resolved `mtk_crtc_fill_fb_para()`.
- Reverse exactly the `78aa6f9d34ab` control-flow changes using the current function signatures. Resolved ordering is early trigger/SODI/event loops (resolved line 19529), datapath configuration (19557), then normal power/APSRC/prepare (19560 onward).
- Resolved `mtk_drm_crtc_first_enable()` is byte-identical to `78aa6f9d34ab^` (see `mtk_drm_crtc.pre-78aa.c`). Thus no 5.10 clock API or older CRTC body was substituted for the current one.

## 3. `vendor/.../mediatek-drm/mtk_drm_gem.c`

**Current-only experiment**

- Current lines 200–220 find the OVL0 IOMMU domain and identity-map physical `fb_base` for `vramsize`, ignoring failure except for a log. This creates a second mapping/ownership path with no matching unmap in the experiment.
- `2e1c26fe8c8e` is the exact introducing commit. R54 `mtk_drm_fb_gem_insert()` at lines 136–166 uses `mtk_gem_vmap_pa()` and the existing `fb_base`/`fb_pa` selection and has no manual `iommu_map()`.

**Resolution**

- Remove only the added identity map and its RevenX logs.
- Retain native `mtk_gem_vmap_pa()` at resolved line 187, the existing `MTK_DRM_OPT_USE_M4U` `dma_addr` selection, GEM size/attributes, SG/cookie ownership, and the existing release path.
- Resolved `mtk_drm_fb_gem_insert()` is byte-identical to `2e1c26fe8c8e^` (see `mtk_drm_gem.pre-2e1c.c`). No new IOMMU behavior was invented.

## 4. `vendor/.../mediatek-drm/mtk_dsi.c`

**Current-only experiment and native behavior distinction**

- Current line 6837 logs the LK fast-path skip. The surrounding `if (dsi->output_en)` route itself is **not** the experiment to remove: R54 has the same ownership model at lines 2682–2700, returning without rewriting an already-active DSI/panel.
- Current lines 19504–19513 add `mtk_dsi_lk_panel_ready()`, which calls the panel's `get_panel_initialized()` callback. Current lines 19527, 19717, 19721, and 19730 use that result to gate runtime-PM adoption and the entire LK handoff.
- The active L16 callback returns `ctx->prepared`; in current panel probe that value was inferred solely from `regulator_is_enabled(disp_vddi)`. A supply being enabled does not establish DDIC initialization. The `lk_panel_ready`/`lk_panel_prepared` symbols are absent from R54 and enter current history through the `7212e60f413f` import, then `da420896fadb` and the 7.3 root import.
- R54 probe adopts DSI0 with `dsi->output_en = true` at lines 8691–8707, without a regulator-derived readiness gate. Current additionally has native ATAG selection and pwr-handle handling; those are orthogonal current-platform handoff behavior and are retained.

**Resolution**

- Remove the experimental fast-path log and the `lk_panel_ready` helper/variable/gates.
- Preserve `if (dsi->output_en)` at resolved line 6836, normal `pm_runtime_get_sync()` adoption, ATAG selection at resolved line 19715, PHY/clock adoption, `output_en = true`, and DRM `panel->prepared/enabled = true` at resolved lines 19736–19740.
- Do not reintroduce `full_dsi_init`: `348c4f83f97a` added it, and `8967c50fb911` already removed it before the captured current source. Likewise `3e4953a62e7c`'s forced LK panel refresh was already reverted by `3b8825010f5a`. This patch removes their residual experimental log, not the native fast path.
- Keep `get_panel_initialized` in panel ext/callback infrastructure; R54 also has that callback. Only its new use as a regulator-derived probe gate is removed.

**EoT evidence**

- The effective `mt6895_dsi_driver_data` at current lines 19269–19288 has no `.keep_hs_eotp` member. The only current `.keep_hs_eotp = true` is MT6991 at line 19128 and cannot replace an MT6895 panel flag.
- `506d3c7a65e6` added an MT6895 host override and `a42b66420353` removed that experiment. The captured effective MT6895 block confirms the override is absent.
- Therefore there is no host override to remove in this patch, and the R54 L16 `MIPI_DSI_MODE_NO_EOT_PACKET` flags are restored in the two active panel drivers rather than assumed redundant.

## 5. Active L16 panel files

Files:

- `vendor/.../panel-l16-36-02-0b-dsc-vdo/panel-l16-36-02-0b-dsc-vdo.c`
- `vendor/.../panel-l16-42-02-0a-dsc-vdo/panel-l16-42-02-0a-dsc-vdo.c`

**Current versus R54**

- Current 36 panel: `lk_panel_prepared` at line 1406, regulator inference at 1465–1472, state assignment at 1498–1499, and no EoT flag at 1431–1432.
- Current 42 panel: corresponding lines 1438, 1496–1503, 1529–1530, and 1463–1464.
- R54 36 panel: EoT at lines 1393–1394 and `ctx->prepared/enabled = true` at 1443–1444.
- R54 42 panel: EoT at lines 1424–1425 and prepared/enabled state at 1474–1475.

**Resolution in both active files**

- Remove only the `lk_panel_prepared` variable, the pre-enable regulator read used to derive it, and its log.
- Restore R54 `ctx->prepared = true`, `ctx->enabled = true`, consistent with the retained DSI LK ownership model.
- Restore `MIPI_DSI_MODE_NO_EOT_PACKET` alongside the existing video/sync-pulse/LPM flags.
- Preserve current regulator-init/enable return checking rather than reverting to R54's older error handling.
- Preserve current `of_parse_phandle_with_args()` raw ESD-flag handling, current remove/detach behavior, mode tables, refresh-rate support, and all other 7.3 panel changes.
- Edit only these active external-module files. Their Kbuild line 9 selects each panel with `obj-m := ...`; inert duplicate panel sources are not patched.

## 6. `arch/arm64/boot/dts/mediatek/xaga.dts`

**Compared with R54 `arch/arm64/boot/dts/vendor/mediatek/xaga.dts`, `xaga-mt6895.dtsi`, and `xiaomi-mt6895-xaga-display.dtsi`. No patch hunk is warranted.**

- R54 includes the xaga display overlay through `xaga-mt6895.dtsi:623`; its `dsi0` overlay is at `xiaomi-mt6895-xaga-display.dtsi:113–154`.
- Current `dsi0` at lines 9097–9160 retains the same two compatibles/reg values, reset/DVDD/camera/LED-enable GPIO numbers, VRF18 supply, and `panel_in1`/`panel_in2` to `dsi_out` graph roles as R54. Current is flattened and uses numeric phandles, so a raw whole-file diff is not meaningful.
- Current adds `mi,esd-err-irq-gpio` at lines 9123 and 9143. This is not a synthetic boot-mode/framebuffer/first-enable property; it and the current raw-flag parser are deliberately preserved.
- Current `mtkfb`/`dispsys_config` pinctrl lists add `err_flag_init` (lines 4745–4757 and 8815–8826), and the bias node has an additional gate-power GPIO. These are ESD/platform differences, not evidence for a handoff rewrite, and are left untouched.
- Current root `xaga,dt-ver = <1>` at line 7 is consumed by the narrow legacy-modifier gate in active `mtk_drm_plane.c:964`. Removing it would disable required Infinity-buffer compatibility, so it is preserved.
- No DTS property implements the removed C experiments. No unrelated PMA, SSMR, or GPU-memory change is included.

## 7. `arch/arm64/configs/xaga_defconfig`

**Compared with R54 `gki_defconfig`, `vendor/xiaomi_mt6895.config`, and `vendor/xaga.config`. No patch hunk is warranted.**

| Setting/path | Working R54 evidence | Current evidence | Decision |
|---|---|---|---|
| DRM fbdev emulation | `gki_defconfig:453`: disabled | `xaga_defconfig:4392`: disabled | Keep disabled. The synthetic modeset's “without fbdev” premise also describes working R54; enabling fbdev is not an R54 corrective. |
| MediaTek V2 | `xiaomi_mt6895.config:205`: `y` | `xaga_defconfig:8788`: `y` | Keep. |
| MediaTek panel module | `xiaomi_mt6895.config:203`: `m` | `xaga_defconfig:8908`: `m` | Keep. |
| L16 panel selection | `xaga.config:22–23`: both `m` | Active external panel Kbuild line 9 selects both objects | Keep the 7.3 external-module selection; do not invent missing in-tree Kconfig symbols. |
| MI DISP ESD | `xaga.config:25`: `y` | `xaga_defconfig:8810`: `y` | Keep; no ESD policy change. |
| `CONFIG_MTK_DISP_NO_LK` | No enabling entry in reviewed R54 config inputs | No enabling entry in current defconfig | Keep native LK handoff compiled; do not force full initialization as a substitute. |

Other configuration drift, including GPU devfreq, belongs to the separate GPU corrective and is intentionally outside this display-only patch.

## 8. Preserved AFBC/HWC compatibility and unrelated API work

- Active `mtk_disp_ovl.c:3795–3830` contains the narrow RGB888 AFBC legacy-pitch correction. The file is absent from the patch and its captured hash is recorded.
- Active `mtk_drm_plane.c:48–60` and `643+` contain legacy modifier support; lines 964–965 gate declarations on `xaga,dt-ver`. Existing `zpos` code at 979 is not changed or endorsed as boot-handoff validation; it remains a separate follow-up.
- `xaga_hwc_abi.h` is included from `drivers/gpu/drm/mediatek/mediatek_v2/` through active Kbuild's `XAGA_ROOT`/`-iquote` include path. It is unchanged. The current HWC ioctl function is byte-identical in current and resolved `mtk_drm_drv.c`.
- `mtk_drm_fbconsole.c`, `mtk_drm_lowpower.c`, `mtk_drm_writeback.c`, and all other unrelated modified/uncommitted files are absent from the patch.
- Evidence for the preservation commits is retained under `commits/`: `8630676ddfb1` (active AFBC guard), `c7422f992aa5` (xaga modifiers), `2275375b081e` and `6c5b2e039c70` (legacy HWC adapter).

## Validation limits

All checks are source/static checks. Forward and reverse patch application passed, the three central functions match their immediate pre-experiment versions, native handoff markers remain, and experimental markers are absent from resolved files. No compiler or device validation was requested or performed, so these results do not claim a successful hardware boot.
