# RevenX 7.3 display corrective against working R54

This directory contains a **source-only, read-only corrective candidate** for the active MT6895 display stack. It removes the synthetic pre-registration boot modeset, the experimental LK framebuffer identity mapping, the MT6895-specific first-enable reorder, and the regulator-derived LK panel-ownership gate. It restores the working R54 panel prepared-state and HS EoT flags without replacing the 7.3 display stack with 5.10 sources.

No remote file or Git state was changed. No build, device test, commit, or push was performed.

## Artifacts

- `display-r54-corrective.patch` — six-file patch against the captured current worktree; 18 insertions and 219 deletions.
- `resolved/` — complete resolved copies of exactly those six modified files, at their repository-relative paths.
- `current/` — read-only snapshots of the current sources used to produce the patch, including the reviewed DTS/config and preserved AFBC/HWC files.
- `r54/` — corresponding working R54 sources. R54 uses `drivers/gpu/drm/mediatek/mediatek_v2/` and `drivers/gpu/drm/panel/`; RevenX uses the active external modules under `vendor/mediatek/kernel_modules/platform/mt6895/`.
- `evidence/file-specific.md` — per-file rationale and source references.
- `evidence/static-validation.txt` — static invariants and pre-experiment function-equivalence checks.
- `evidence/patch-dry-run.txt`, `evidence/git-apply-check.txt` — forward/reverse application checks.
- `evidence/commits/` — read-only `git show` output for the relevant experimental and preservation commits.
- `evidence/remote-provenance.txt`, `evidence/remote-sha256.txt` — final remote provenance and hashes.

## Source provenance

- Working baseline: `/home/akali/Documents/Default Project/android_kernel_xiaomi_mt6895`, branch `17.0-r54`, commit `9598a04349e616806c487bc772b9ec61ebac25f7` (5.10.274/R54).
- Current source: `/home/akali/Documents/RevenX-android18-7.3`, branch `revenx-main`, commit `34544faf82043ffb7c5cd33bc25146008f38770a`.
- The older audit's `029e719a9ee2` and line numbers are not the current HEAD. In particular, the effective MT6895 DSI data at current lines 19269–19288 has **no** `.keep_hs_eotp` override; the only such initializer is in the unrelated MT6991 data at line 19128. This is why the R54 panel EoT flags are restored rather than assumed redundant.
- The six patched target files, `xaga.dts`, and `xaga_defconfig` had no staged or unstaged target diff when captured. Unrelated API-fix work in the worktree is not included. Eleven captured current/preservation files still matched the remote SHA-256 hashes at final verification.

## Resulting behavior

1. `mtk_drm_bind()` goes directly from successful KMS initialization to `drm_dev_register()`, as in R54. There is no synthetic atomic commit and no late-init flush added solely to serialize that commit.
2. Native LK framebuffer discovery and `mtk_gem_vmap_pa()` remain. Only the extra physical-address `iommu_map()` into the rebuilt OVL domain and its diagnostic log are removed.
3. `mtk_drm_crtc_first_enable()` starts the trigger/event/SODI loops before datapath register configuration, then performs normal-stage clock/APSRC/module preparation. The resolved function is byte-identical to the current stack immediately before experiment `78aa6f9d34ab`.
4. The native `dsi->output_en` handoff fast path remains. ATAG display selection, PHY/clock adoption, `output_en = true`, and DRM panel prepared/enabled adoption remain. Only the regulator-derived `lk_panel_ready` gate and experimental log are removed.
5. Both active L16 panels again use R54's `ctx->prepared = true`, `ctx->enabled = true`, and `MIPI_DSI_MODE_NO_EOT_PACKET`. Current regulator error handling and the current raw ESD GPIO parser remain intact.
6. `xaga.dts` and `xaga_defconfig` are unchanged. The `xaga,dt-ver` marker, ESD bindings, external-panel module selection, and disabled DRM fbdev emulation are preserved.

## Deliberately preserved

- The 64-bit legacy xaga HWC ioctl adapter and `xaga_hwc_abi.h`.
- The xaga-DT-gated legacy modifier declarations in `mtk_drm_plane.c`, and the existing `zpos` code (a separate follow-up, not part of this boot-handoff corrective).
- The narrow RGB888 AFBC legacy-pitch correction in active `mtk_disp_ovl.c`.
- Native LK framebuffer/GEM import, native DSI handoff, and ATAG-based selection.
- All unrelated 7.3 API migrations, including those in `mtk_drm_fbconsole.c`, `mtk_drm_lowpower.c`, `mtk_drm_writeback.c`, and other concurrently modified files.
- Current ESD raw-flag parsing and DT bindings. No PMA, GPU, clock, module-order, MML, or secondary-display work is folded into this patch.

## Review/application

From the current repository root, after reviewing the evidence:

```sh
git apply --check /home/ubuntu/Projects/RevenX-android18-port/display-r54-corrective/display-r54-corrective.patch
```

The patch was checked forward against `current/` and reverse against `resolved/`, with `git apply --whitespace=error-all`; `patch --dry-run` also passed in both directions. The resolved copies were not compiled, per instruction. This is a carefully scoped hardware-baseline candidate, not a claim of a validated display boot fix.
