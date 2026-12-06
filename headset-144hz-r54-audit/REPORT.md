# Xaga headset/audio and L16 144 Hz R54 comparison

## Scope and provenance

Read-only source comparison of:

- **R54 baseline:** `/home/akali/Documents/Default Project/android_kernel_xiaomi_mt6895`, branch `17.0-r54`, commit `9598a04349e616806c487bc772b9ec61ebac25f7`.
- **Current:** `/home/akali/Documents/RevenX-android18-7.3`, branch `revenx-main`, HEAD `34544faf82043ffb7c5cd33bc25146008f38770a`, including the existing uncommitted worktree contents in the requested audio paths.
- Current files were hashed again after analysis and matched the local evidence snapshots. No remote files or git state were changed.

This is a **static source/API audit only**. No build or device test was performed, and nothing below claims working runtime headset, accessory, audio, or 144 Hz support. IR/NFC were not examined or changed.

## Effective pinned sources and userspace-facing selection

The effective current implementations are the platform-vendor copies selected by `vendor/mediatek/kernel_modules/platform/mt6895/Kbuild`, not the similarly named in-tree or compatibility copies.

| Function | Effective current source | Output / selection notes |
|---|---|---|
| MT6368 codec + ACCDET | `vendor/mediatek/kernel_modules/platform/mt6895/mt6368-accdet/` | Its `Kbuild` builds `snd-soc-mt6368.ko` and `mt6368-accdet.ko`; both are in `modules.xaga`. |
| MT6895 machine driver | `vendor/mediatek/kernel_modules/platform/mt6895/mt6895-mt6368/mt6895-mt6368.c` | Builds `mt6895-mt6368.ko`, listed at `modules.xaga:129`. |
| MT6895 AFE | `vendor/mediatek/kernel_modules/platform/mt6895/snd-soc-mt6895-afe/` | Builds `snd-soc-mt6895-afe.ko` from the AFE/DAI objects. The later `obj-m := snd-soc-mt6895-afe.o` means its duplicate `mt6895-mt6368.c` is **not** the effective machine source. |
| TFA98xx | `vendor/mediatek/kernel_modules/platform/mt6895/snd-soc-tfa98xx/` | Builds `snd-soc-tfa98xx.ko`; the nested `mt6368-accdet/tfa98xx` and other in-tree copies are not this pinned target. |
| L16-36 | `vendor/mediatek/kernel_modules/platform/mt6895/panel-l16-36-02-0b-dsc-vdo/` | Builds the same-named panel module, listed in `modules.xaga`. |
| L16-42 | `vendor/mediatek/kernel_modules/platform/mt6895/panel-l16-42-02-0a-dsc-vdo/` | Builds the same-named panel module, listed in `modules.xaga`. |

Relevant DT behavior is retained in the checked sources:

- The standalone `arch/arm64/boot/dts/mediatek/xiaomi-mt6895-xaga-display.dtsi` is text-equivalent to R54 apart from final whitespace. The flattened `arch/arm64/boot/dts/mediatek/xaga.dts` also retains both L16 compatibles, register indices, GPIOs, supplies, and graph linkage.
- The flattened sound node links `mediatek,headset-codec` to the ACCDET node phandle. ACCDET retains mic voltage 8, mic mode 2, the R54 three/four-key thresholds, IIO channel, and NVMEM references.
- `spk1`/`Left` remains at I2C `0x34` with speaker-switch GPIO 160; `spk2`/`Right` remains at `0x35`. The sound node references both amplifier nodes.
- `modules.xaga` contains all checked codec, ACCDET, machine, AFE, TFA, and panel modules. No module-list removal was found for this scope.

## Concrete findings

### 1. Critical: sixteen duplex DAI links are forced to have no streams

In R54, duplex links set both `dpcm_playback` and `dpcm_capture`. The current machine driver converted those pairs to both `playback_only = 1` **and** `capture_only = 1`.

These fields are not synonyms for the old capability bits. Current `sound/soc/soc-pcm.c:soc_get_playback_capture()` does this:

1. `playback_only` clears `has_capture`.
2. `capture_only` clears `has_playback`.
3. If both are clear, link setup returns `-EINVAL` with `substream ... has no playback, no capture`.

The affected links are:

- `Hostless_LPBK`, `Hostless_FM`, `Hostless_Speech`, `Hostless_Sph_Echo_Ref`, `Hostless_Spk_Init`
- `Hostless_SRC_1`, `Hostless_SRC_Bargein`, `Hostless_SRC_AAudio`
- `Primary Codec`, `Primary Codec CH34`
- `HW Gain 1`, `HW Gain 2`, `HW_SRC_1`, `HW_SRC_2`
- `PCM 1`, `PCM 2`

This includes the primary analog-codec links, so it is a concrete card/headset-audio registration regression, not a cosmetic API migration difference.

**Resolution:** patch 0001 removes both overrides only from those 16 R54-duplex links, allowing 7.3 to derive both directions from the DAIs. Genuine one-way links retain their one-way override.

### 2. ACCDET reads but no longer applies the per-device AUXADC efuse offset

R54 `accdet_get_auxadc()` subtracts `accdet->auxadc_offset` and clamps the result to zero. Current `mt6368-accdet.c:695-712` only clamps negative raw readings. Yet current `accdet_get_efuse()` still reads and computes the signed offset from NVMEM byte 91, and the checked auxadc driver does not apply this ACCDET offset on its behalf.

Consequently, current cable/button decisions compare uncalibrated millivolts against the unchanged R54 thresholds. This can shift headset type and button detection on units with a nonzero factory offset.

**Resolution:** patch 0001 restores the exact R54 offset-correction block.

### 3. Headset button input ABI was changed

R54 reports:

- button 0 as `KEY_MEDIA`
- button 1 as `MEDIA_NEXT_SCAN_CODE` (257)
- button 2 as `MEDIA_PREVIOUS_SCAN_CODE` (258)

Current instead uses `KEY_PLAYPAUSE`, `KEY_VOLUMEDOWN`, and `KEY_VOLUMEUP`. That is a userspace-visible input mapping change and does not preserve the R54 Android keylayout contract.

**Resolution:** patch 0001 restores the R54 constants and jack key assignments.

### 4. XAGA Type-C analog-audio accessory reporting was removed

R54 enables `USB_3_5_UNSUPPORT` for XAGA, creates the userspace-visible **USB_3_5 Jack**, registers a `type_c_port0` notifier, and reports `TYPEC_ATTACHED_AUDIO` plug-in/plug-out transitions. Current removed all of that code.

The required 7.3 Type-C enums and notifier APIs remain present. This is separate from the physical 3.5 mm ACCDET path but is part of the R54 3.5 mm accessory-detection surface.

**Resolution:** patch 0001 restores the XAGA jack/notifier using the 7.3 four-argument `snd_soc_card_jack_new()` API and enables the product macro only for the pinned ACCDET object. This is a source-level API port, not a runtime validation claim.

### 5. The pinned audio modules do not receive `CONFIG_TARGET_PRODUCT_XAGA`

R54 `arch/arm64/configs/vendor/xaga.config` sets `CONFIG_TARGET_PRODUCT_XAGA=y`. Neither checked current defconfig (`xaga_defconfig` or `mgk_64_k612_defconfig`) defines it, and the pinned audio Kbuilds did not add it.

For TFA98xx this concretely disables XAGA behavior:

- `inc/tfa98xx.h:180-185` reverses the calibration-address roles to left `0x35`, right `0x34`, contrary to the xaga DT labels (left `0x34`, right `0x35`).
- The XAGA speaker-switch GPIO handling in profile and mute paths is compiled out.
- The XAGA `fw_name` module parameter is compiled out.

The same missing product define would also keep restored ACCDET XAGA code disabled, so patch 0001 adds targeted defines to both pinned module Kbuilds rather than changing global product configuration.

### 6. TFA capture-mute suppression was removed even though 7.3 still supports it

R54 sets `.no_capture_mute = 1` in `tfa98xx_dai_ops`; current removed it. The field still exists in 7.3, and `sound/soc/soc-dai.c` uses it to avoid calling `mute_stream` for capture. Its removal therefore changes behavior and is not required by the API.

**Resolution:** patch 0001 restores `.no_capture_mute = 1`.

### 7. L16 lost the R54 no-EoT mode bit during the 7.3 flag rename

Both R54 panel sources set `MIPI_DSI_MODE_EOT_PACKET`; despite its old name, the R54 header documents it as **disable EoT packets in HS mode**. In 7.3 the corresponding flag is named `MIPI_DSI_MODE_NO_EOT_PACKET`.

Current dropped the bit entirely rather than migrating the name, changing the DSI mode flags for every advertised refresh mode, including 144 Hz.

**Resolution:** patch 0002 restores the bit with the 7.3 name in both effective panel sources. No timing-table change is made.

### 8. Diagnostic ABI removed but deliberately not included in the minimal runtime patches

R54 creates `/sys/kernel/debug/accdet/headset_status` and updates its plug/key counters. Current removed the complete `HEADSET_STATUS_RECORD` implementation. This is a real debug/test-facing ABI removal, but it is not required for cable detection itself. The supplied patches keep scope narrow and do **not** restore this diagnostic interface.

## Refresh and 144 Hz verification

The two panel drivers have identical DRM timing values. Every mode initializer and every `mtk_panel_params` block is unchanged from R54. Calculated refresh is `clock_kHz * 1000 / (htotal * vtotal)`.

| Advertised mode | Clock (kHz) | H total | V total | Calculated Hz | Rounded by DRM |
|---:|---:|---:|---:|---:|---:|
| 30 | 326941 | 1430 | 7621 | 30.000009 | 30 |
| 48 | 326933 | 1430 | 4763 | 48.000100 | 48 |
| 50 | 326898 | 1430 | 4572 | 50.000000 | 50 |
| 60 (preferred) | 326898 | 1430 | 3810 | 60.000000 | 60 |
| 90 | 326898 | 1430 | 2540 | 90.000000 | 90 |
| 120 | 375514 | 1232 | 2540 | 120.000128 | 120 |
| 144 | 414040 | 1132 | 2540 | 143.999889 | 144 |

For both L16-36 and L16-42:

- `lcm_get_modes()` still advertises 30/48/50/60/90/120/144 in the R54 order, with 60 Hz preferred.
- `mtk_panel_ext_param_set()` still selects the matching parameter block, including `ext_params_144hz`.
- The 144 Hz block still has dynamic switching enabled, `vact_timing_fps = 144`, and VFP-low-power 3620.
- `mode_switch()` still calls `mode_switch_to_144()` for a 144 Hz destination. Its DCS sequence is unchanged: `FF 25`, `FB 01`, `18 20`, `FF 10`, `FB 01`.
- The 120/90 command values remain `18 21` and `18 22`. Low-rate `mode_switch()` rejection and the 90 Hz `vact_timing_fps` values in low-rate parameter blocks are inherited R54 behavior, not new regressions.
- Functional switch code is unchanged; logging-only `pr_debug` to `pr_info` conversions were excluded from the comparison.

Thus, **no 144 Hz timing, mode-advertisement, parameter-selection, or DCS-switch regression was found**. The concrete panel regression is the separate no-EoT mode-bit loss described above.

## Artifacts and checks

- `patches/0001-restore-r54-headset-audio.patch` — findings 1–6.
- `patches/0002-restore-l16-no-eot.patch` — finding 7.
- `resolved/` — full resolved copies of only the files changed by those patches, laid out relative to the current repository root.
- `evidence/static-validation.txt` — static assertions and full per-panel timing results.
- `evidence/current-config-and-api.txt` — current config and 7.3 core/API evidence.
- `evidence/diffs/` — focused R54/current diffs used for the audit.
- `validate_static.py` — repeatable read-only source checker.

Validation performed locally:

- Both patches pass `patch --dry-run -p1` against the captured current tree.
- `python3 validate_static.py` passes all source assertions, including all 14 panel timing initializers, all parameter blocks, switch functions, 16 duplex-link corrections, ACCDET/TFA repairs, DT linkages, and module-list entries.
- The patches and resolved copies have **not** been compiled or run on hardware.
