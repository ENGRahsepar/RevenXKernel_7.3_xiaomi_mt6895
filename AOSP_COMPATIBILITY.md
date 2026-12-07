# RevenX Infinity X/AOSP compatibility

## Scope

RevenX keeps the Infinity X vendor and its restored camera userspace. The compatibility work is in the kernel, device tree, module manifests, and AnyKernel3 packaging. KuruKurunel's customized vendor is a reference, not an input to copy wholesale.

This document describes source and local-image validation only. RevenX has not yet completed a controlled Infinity X device boot.

## Android 18 / 7.3 port status

The compatibility design below retains the RevenX 6.12.119 baseline's userspace constraints, but earlier references to 316 modules and completed local checks were historical 6.12 evidence. The current 7.3 results are independently rebuilt: `kernel-030.log` produced 163 in-tree modules, `vendor-modules-068.log` staged 377 unique modules, and `validate-013.log` passed package, normal/recovery symbol, stock-normal coverage, and no-flash Infinity rehearsal checks. The separate `out-clean-validate010` run reproduced all gates from fresh output directories. The 6.12 tree remains unbooted and is not a hardware-behavior reference; working 5.10.274/R54 remains authoritative. No 7.3 device boot or runtime compatibility is claimed.

The same native-firmware, r54 UK 1.38, Vulkan 1.3, camera, guarded AFBC, legacy HWC, and no-MGLRU requirements remain mandatory for 7.3. The fresh xaga configuration has no duplicate in-tree clock/pinctrl providers and keeps Arm `MALI_DEVFREQ` disabled. R54 SPI delay behavior, the R54 IR character-device ABI, gen4m/Mali linkage, native VCP/codec paths, and the restored camera EEPROM/sensor interfaces are build-validated. NFC, secure-element, IR transmit, WLAN, GPU, camera, codec, and Android service behavior still require device validation.

## Native xaga compatibility changes

### Android init

The xaga DTS must not set `androidboot.init_rc=/vendor_dlkm/etc/init.android-headless.rc`. Infinity X does not provide that file, and a nonempty `ro.boot.init_rc` makes Android init parse only the selected script instead of the normal init scripts. Removing the override restores normal AOSP startup without a vendor modification.

### Native GPUEB firmware profile

Infinity X supplies native xaga GPUEB firmware, not KuruKurunel's Aristotle A16 firmware. RevenX therefore uses the legacy GPUEB DT property family and wire tables and does not select `mediatek,mt6895-a16-firmware`.

The native profile retains the firmware-paired `0x1000` GPUFREQ region and `0x180000` log region, with `gpueb_mem_addr = 0x7c600000` and `gpueb_mem_size = 0x200000`. Modern dashed and legacy underscore memory properties must not be mixed: the RevenX GPUEB driver deliberately rejects duplicate families. Runtime probe and r54 behavior still require device validation.

VCP remains in the builder's `native` profile with one profile-selected `vcp.ko` implementation and the separate `vcp_native_bridge.ko` GCE adapter. The retired `vcp_native.ko` artifact name is not packaged or loaded alongside it. Infinity's GPUEB, VCP, and SSPM partition images are not renamed or replaced. No SSPM incompatibility has been established statically.

### Camera sensors

RevenX selects the six native xaga sensors used by the validated configuration:

- `xagas5khm2_mipi_raw`
- `xagas5k4h7_mipi_raw`
- `xagaov16a1_mipi_raw`
- `xagas5kgw1_mipi_raw`
- `xagagc02m1_mipi_raw`
- `xagaov02b10_mipi_raw`

The HM2 driver comes from the native source shared by the validated 5.10 tree and BkaNeko's 6.12 reference, with only the required fallthrough annotation and 64-bit log-format correction. It is built through the active pinned `vendor/mediatek/kernel_modules/platform/mt6895/imgsensor` module, not merely added to the legacy reference copy. The R54 HM2 EEPROM layout is present in the actual nine-layout `camera-eeprom` build; S5K4H7 CUSTOM1 is restored to 2460×1844. Legacy ISP/memory artifacts are built and packaged. NORMAL one-exposure direct-coupled mode also restores the R54 RAWI_5 format, CAMSV allocation/routing, frame sync, buffer lifetime, PDE reset, and QoS paths without changing imgsys/HCP or userspace ioctl layouts. No MiuiCamera APK or vendor camera experiment is part of this work. Camera preview, NORMAL direct-coupled captures, EEPROM reads, CUSTOM1 allocation, legacy ISP interfaces, and every sensor variant still require device validation.

### Legacy Composer/HWC ABI

Infinity X retains Composer HIDL 2.3, Allocator HIDL 4.0, and Mapper HIDL 4.0. Its Composer uses the legacy private layering request `0xc0806445`, with three displays and 60-byte layer entries. KuruKurunel's native 6.12 request has a different layout.

RevenX includes a narrow adapter in the active `vendor/mediatek/kernel_modules/platform/mt6895/mediatek-drm` module, based on BkaNeko's xaga work:

- intercept only the 128-byte legacy layering ioctl;
- translate its request into the native 6.12 layering structure;
- allocate and translate native layer entries without exposing the larger native request to legacy HWC;
- leave native DRM ioctls and the existing 32-bit compat path unchanged.

Infinity's Composer is a 64-bit AArch64 blob and no 32-bit Composer is installed. The legacy adapter is intentionally scoped to that 64-bit HWC; a legacy 32-bit HWC would need a separate compat layout and is not claimed as supported.

The guarded RGB888 AFBC legacy-pitch correction in `4bf51f0c4bd7` remains separate and unchanged. Standard AFBC is enabled only for the 32x8 sparse/split/YTR layout required by the actual gralloc blob, while all private xaga modifiers remain accepted. AFBC GEMs are not marked secure, and MML context acquisition failures return `-ENODEV` instead of reaching a NULL dereference. Legacy MML and CHIST requests use field-wise conversion with exact size/offset assertions and mode-4→5 translation; there is no native-layout prefix copy or fake PQ success path. ISP70 is the sole DPE provider, matching Infinity/R54 and avoiding the ISP60/ISP70 node conflict.

### Mali, GED, and Vulkan

RevenX preserves the r54p1-11eac0 kernel driver with UK version 1.38 and Infinity's matching r54/Vulkan 1.3 userspace. The inspected Mali and GED UAPI files match the validated/reference implementations. An NDK allocator library dependency in the Mali blob is not evidence that Infinity needs an AIDL allocator service.

## Packaging and boot-chain validation

The RevenX builder:

- builds with `JOBS=8` and isolated toolchain/libelf inputs;
- packages all 377 source-selected modules with 7.3.0-RevenX vermagic;
- resolves only the explicit audited xaga module aliases;
- derives separate normal-boot and recovery first-stage lists from the complete depmod graph;
- includes all shared providers needed by vendor_dlkm and preserves 12 audited normal-first-stage supplements plus two recovery-first/normal-second cleanup modules, whose intentional duplicate files restore stock probe timing without loading twice in one mode;
- preserves audited non-symbol MediaTek probe dependencies and checks stock-normal reachability in addition to symbol resolution;
- installs 215 vendor_boot files and 164 vendor_dlkm files with no physical overlap.

`validate-013.log` reports zero unresolved or ordering errors for 368 normal and 362 recovery modules using combined in-tree and external-vendor `Module.symvers` data. Stock-normal coverage passes for all 174 stock entries, and independent layout checks confirm every supplement's singular placement and required provider order.

The stock Infinity DTBO contains one 78,417-byte overlay at offset 64. Packaging retains the original DTBO bytes and uses the RevenX DTB as the vendor_boot base. The local no-flash rehearsal successfully repacked Infinity's actual boot, vendor_boot, and vendor_dlkm images. The platform vendor ramdisk contains the shared first-stage modules; the recovery fragment has no `lib/modules` and is correctly left unchanged. The rehearsed vendor_dlkm EROFS image is smaller than the original image. Infinity's top-level vbmeta already sets the hashtree-disabled flag; no broad new AVB-disable step has been added.

Strict locked/verified AVB boot is **unsupported**. Rehearsal does not re-sign boot/vendor_boot descriptors or construct a signed vendor_dlkm hash tree/FEC/footer, and Infinity's supplied top-level boot digest already disagrees with its actual image. The current package therefore requires an unlocked/verification-relaxed installation; `PATCH_VBMETA_FLAG` and `HASHTREE_DISABLED` alone are not evidence of signed-boot compatibility. Device lock/verification state must be checked explicitly before any controlled test.

## Open runtime compatibility items

- **PQ:** Infinity's required DRM startup calls (`GET_MASTER_INFO` and `GET_PQ_CAPS`) are native and layout-compatible, and the PQ service can register without legacy feature adapters. Rich color/gamma/C3D/AAL/frame-programming features are not claimed compatible; add only narrowly translated operations if runtime logs prove they are needed. Do not use unsafe aliases or fake success.
- **DisplayFeature:** verify `/dev/mi_display/disp_feature`, `brightness_clone`, `panel_info`, and AVC denials before changing the HAL or sepolicy.
- **GPUEB/SSPM:** verify native firmware probe, IPI, shared-memory, suspend/resume, and frequency behavior.
- **Camera:** verify preview, video, all sensor variants, and restored MiuiCamera behavior.
- **Graphics:** verify stable HWC frame takeover, AFBC/video layers, EGL, Vulkan 1.3, and actual 3D rendering.
- **Panel modes:** verify every advertised refresh rate, including 144 Hz, plus dynamic refresh switching, brightness, doze/AOD, and suspend/resume.
- **Consumer I/O:** verify the IR blaster, NFC, 3.5 mm headset audio and jack detection, touch, haptics, buttons, LEDs, and accessory detection against working R54 interfaces and userspace behavior.
- **Fingerprint/FOD:** verify fingerprint SPI/TEE, panel/FOD wake handling, unlock behavior, and Android fingerprint HAL compatibility.
- **Hardware codecs:** verify VCP firmware/IPI, video encoder and decoder modules, IOMMU and buffer handling, and userspace media encode/decode behavior.

## Controlled validation sequence

1. Keep verified backups of Infinity's boot, vendor_boot, vendor_dlkm, DTBO, and current working configuration.
2. Test recovery first: kernel start, UFS, first-stage mounts, module errors, L16 panel, backlight, and touch.
3. Test normal vanilla RevenX only after the required source corrections are built and reviewed.
4. Collect kernel and Android logs before changing anything else. Check init scripts, GPUEB/VCP/SSPM, HRT translation, HWC/SurfaceFlinger, Mali, charging, touch, camera, and IMS.
5. Test EGL/Vulkan, suspend/resume, screen off/on, every panel refresh mode including 144 Hz, charging, and recovery reboot.
6. Test the IR blaster, NFC, 3.5 mm headset output/input and jack events, touch, haptics, buttons, LEDs, and accessories; collect read-only evidence before changing drivers or userspace.
7. Address PQ or DisplayFeature only from captured failures and focused source evidence.
8. Keep any future BakaSU/SUSFS/LXC/NoMount variant separate from this vanilla path.

Successful compilation and local repacking are not proof of device boot or hardware compatibility. No OTA or validated release is published by this process.
