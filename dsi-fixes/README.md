# MT6895 DSI fixes for Android 7.3

## Deliverables

- `mtk_dsi.c`: resolved replacement for
  `vendor/mediatek/kernel_modules/platform/mt6895/mediatek-drm/mtk_dsi.c`.
- `mtk_drm_ddp_comp.c`: resolved replacement for the adjacent file of the same
  name.
- `android-7.3-dsi-api-fixes.patch`: both changes as a patch relative to the
  kernel source root.
- `original/`: pre-fix comparison copies. The DDP comparison copy intentionally
  omits `drm_print.h` to represent the reported pre-fix state.

Apply either the two resolved files **or** the patch, not both. For the patch,
run `patch -p1 < android-7.3-dsi-api-fixes.patch` from the kernel source root.
No remote source file, remote build output, or Git state was modified.

## Required changes

Line numbers below refer to the original source unless a resolved line is
shown explicitly.

### 1. Terminate the panel name with `strscpy`

At original `mtk_dsi.c:16910`, replace the deprecated `strncpy(...,
GET_PANELS_STR_LEN - 1)` with:

```c
strscpy(panel_ctx->panel_name[dsi_cnt], panel_name, GET_PANELS_STR_LEN);
```

This is resolved at line 16902. `panel_name` is a `char **`, and each selected
entry points to a separately allocated `GET_PANELS_STR_LEN` (64-byte) buffer.
Therefore the size must remain `GET_PANELS_STR_LEN`; using
`sizeof(panel_ctx->panel_name[dsi_cnt])` would incorrectly produce pointer
size. The full size also gives `strscpy` room to guarantee NUL termination.
The same size convention is already used by `mtk_virt_output_guest.c` in this
source tree.

### 2. Adapt all five public DRM panel power-helper calls to `void`

Android 7.3 declares these helpers as `void` in `include/drm/drm_panel.h`:

- `drm_panel_prepare()`
- `drm_panel_unprepare()`
- `drm_panel_enable()`
- `drm_panel_disable()`

Do not test their values, assign them to `ret`, cast them to `int`, or add a
compatibility wrapper that invents a return status. Make the following focused
changes while retaining the existing power-flow conditions:

| Original site | Resolved site | Recommendation |
| --- | --- | --- |
| 6892, `drm_panel_prepare` in the enable path | 6894-6895 | Keep `(!doze_enabled && !pending_switch) || force_lcm_update` as a standalone guard and call `drm_panel_prepare()` inside it. Remove the value test, error branch, and its `goto out`. |
| 7118, `drm_panel_enable` | 7118-7119 | Keep `!pending_switch` as a standalone guard and call the helper inside it. Remove the value test and error branch. |
| 7351, `drm_panel_disable` | 7349 | Call it directly inside the existing panel/doze/force-update guard. Remove the value test and early `return`. |
| 7438, `drm_panel_unprepare` | 7433-7435 | Call it directly after the existing custom deinit callbacks. Under `CONFIG_MI_DISP`, run `mi_dsi_panel_mi_cfg_state_update(...POWERDOWN)` unconditionally after the call, replacing the old success-only `else`. |
| 20549, Panel Master `drm_panel_prepare` | 20540-20541 | Keep the existing `dsi->panel` guard and call the helper directly. This fifth call must be fixed too, even though it was not in the initial line list. |

The public wrappers no longer propagate their internal panel callback errors,
so there is no status for these callers to preserve. In contrast, MediaTek's
custom `panel_init`, `panel_init_v2`, `panel_deinit`, and `panel_deinit_v2`
callbacks still return `int`; their `ret` checks and logging remain unchanged.

Also leave `ret = drm_panel_get_modes(...)` unchanged: that public helper still
returns `int` in Android 7.3.

### 3. Handle `MIPI_DSI_FMT_RGB101010` in the switch that lacks a default

In `mtk_dsi_ps_control_vact()`, original switch line 3074, add this case before
`MIPI_DSI_FMT_RGB888` (resolved lines 3075-3077):

```c
case MIPI_DSI_FMT_RGB101010:
	SET_VAL_MASK(value, mask, 4, DSI_PS_SEL);
	break;
```

Selector `4` is the value already used by this function's existing 10-bit
output branch. This supplies enum coverage without changing RGB565/RGB666/
RGB888 behavior or the existing DSC/10-bit word-count logic. The other
`dsi->format` switches in this file already have `default` handling; do not
rewrite them speculatively or claim that this compile fix is a new generic
10-bit panel enablement.

### 4. Provide `DRM_INFO` to `mtk_drm_ddp_comp.c`

Add:

```c
#include <drm/drm_print.h>
```

after the Linux includes in `mtk_drm_ddp_comp.c`. In the resolved file it is at
line 13, and the original failing `DRM_INFO` call has moved from line 1908 to
1909. Do not replace `DRM_INFO` with an unrelated MediaTek logging macro.

## Panel/vblank and handoff audit

- All five public panel power-helper calls in `mtk_dsi.c` were checked against
  the actual Android 7.3 declarations and implementations.
- `drm_panel_get_modes()` remains an `int`-returning API and is untouched.
- The custom MediaTek panel init/deinit callbacks remain `int`-returning APIs
  and are untouched.
- `mtk_dsi.c` has no direct `drm_crtc_vblank_on()`/`off()` calls to migrate.
  Its vblank sites use the existing `mtk_crtc_vblank_irq()` wrapper. That
  wrapper calls `drm_crtc_handle_vblank()` as a statement, which is valid even
  though that helper returns `bool`; no replacement is needed.
- The `dsi->output_en` LK-handoff fast path is unchanged, including its skip of
  DSI timing/DSC/panel setup. Existing doze, pending-switch, and force-update
  guards are preserved.
- No 6.12 synthetic-display experiment or unrelated display rewrite was added.

## Validation

- Checked the complete diff for whitespace errors: clean.
- Dry-run applied `android-7.3-dsi-api-fixes.patch`: passed for both files.
- Applied the patch to temporary pre-fix copies and compared the results with
  the resolved files: byte-for-byte match.
- Confirmed no `strncpy` remains in the resolved DSI file, all five void panel
  power helpers are now statements, and the LK-handoff text/block remains.
- A full kernel/module build was **not** run because the remote connection was
  read-only. Run the normal Android 7.3 build after applying these local
  recommendations, then continue with any later unrelated compiler diagnostics.
