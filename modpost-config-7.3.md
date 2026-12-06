# 7.3 provider/configuration corrections

## Duplicate clock and pinctrl providers

`vendor-modules-085.log` reached final modpost and reported that `clk-common.ko` and `pinctrl-mtk-v2.ko` exported symbols already present in `vmlinux`.

The existing `out/kernel/.config` still had:

- `CONFIG_COMMON_CLK_MEDIATEK=y`;
- `CONFIG_PINCTRL_MTK_V2=y`;
- `CONFIG_PINCTRL_MTK_PARIS=y`;
- `CONFIG_MALI_DEVFREQ=y`.

The source defconfig corrections alone were insufficient because `olddefconfig` retains old values. `build.sh config` now regenerates `xaga_defconfig` before each source target.

Kconfig select-chain analysis identified the enabled selectors that had to be disabled to retain one pinned external provider: `COMMON_CLK_MT8196`, `PINCTRL_MT7988`, `PINCTRL_MT6858`, `PINCTRL_MT6878`, `PINCTRL_MT6893`, `PINCTRL_MT8189`, `PINCTRL_MT8196`, and the common V2/PARIS/MOORE helpers. R54 BT built-ins and the no-MGLRU policy remain intact.

`kernel-009.log` then completed successfully with:

- 17,663,901-byte `Image.gz`;
- 148 in-tree modules;
- `# CONFIG_MALI_DEVFREQ is not set`;
- no `mtk_alloc_clk_data` or `mtk_paris_pinctrl_probe` export in `Module.symvers`.

`kernel-010.log` also completed, but the subsequent artifact audit showed no restored camera outputs. Three direct descents were added in `drivers/misc/Makefile` for only `cameraisp`, `camera_mem`, and `cam_timesync`; the entire legacy MediaTek parent was not restored. `kernel-011.log` is the first build to expose the actual camera include/prototype migration work and is not yet a successful camera build.

## IR output conflict

Pass 084 stopped at `modules_check` because both `irtx/` and `mtk-pwm/` emitted `mtk_irtx_pwm.ko`. The `mtk-pwm/Kbuild` selection now emits only `mtk-pwm.ko`; the pinned `irtx/` directory remains the sole producer of R54 `mtk_irtx_pwm.ko`.

## Remaining gates

Namespace imports and the real dumpability/rbtree exports are applied. Camera compilation and a real 7.3 MediaTek SMMUv3/bypass-S1 provider remain open. No complete vendor modpost or package result is claimed.
