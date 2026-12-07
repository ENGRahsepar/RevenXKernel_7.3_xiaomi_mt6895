# RevenX Kernel for xaga (MT6895)

RevenX is an independent kernel project for the Xiaomi Redmi Note 11T Pro / POCO X4 GT (`xaga`, MediaTek MT6895 / Dimensity 8100). This development branch forward-ports RevenX to **Android 18 / Linux 7.3** while retaining r54 graphics, Vulkan 1.3, and practical Infinity X/AOSP compatibility.

## Current source

- Target kernel: **7.3.0**, Google `android18-7.3`
- Active independent repository: **`ENGRahsepar/RevenXKernel_7.3_xiaomi_mt6895`**, default branch **`main`**
- Original device baseline: **5.10.274 R54**, commit `9598a04349e6`
- API reference only, **unbooted**: RevenX **6.12.119**, commit `47607b7e017e`
- Android 6.12.119 archive base: `073252999717`
- Android 7.3.0 archive import: `7163405b6243`
- Variant: **VNL (vanilla, non-rooted)**

The branch preserves the 5.10 development ancestry and applies Android's 6.12.119-to-7.3.0 delta with a three-way merge. The unbooted 6.12 port is used only to identify API changes. The working 5.10.274/R54 source is authoritative for drivers, hardware behavior, userspace interfaces, firmware, and validation; no 6.12 display/GPU behavior is presumed correct.

**This is a device-unvalidated development branch.** Successful compilation, modpost, dependency checks, packaging, and local image rehearsal do not constitute a device boot or hardware validation. Do not treat inherited 6.12 results as evidence for 7.3.

## RevenX goals

- Boot and operate correctly on **Infinity X/AOSP**, not only on a reference vendor configuration.
- Preserve the **r54 UK 1.38** Mali userspace ABI and **Vulkan 1.3** support.
- Retain the guarded **RGB888 AFBC legacy pitch** correction without changing mapper capabilities or unrelated formats.
- Preserve native xaga GPUEB/VCP/SSPM firmware selection, camera sensors, DTS properties, and module dependency behavior.
- Keep vanilla and future rooted variants separate.
- Add BakaSU/SUSFS, LXC, and NoMount only after the vanilla AOSP path is validated.
- Do not reintroduce MGLRU.

See [AOSP_COMPATIBILITY.md](AOSP_COMPATIBILITY.md) for the xaga compatibility design and [UPSTREAM.md](UPSTREAM.md) for exact source provenance and update policy.

## Build and package

Use the dedicated builder and AnyKernel3 repositories:

- <https://github.com/ENGRahsepar/revenx-builder>
- <https://github.com/ENGRahsepar/RevenX-AnyKernel3>

The required build sequence remains:

```bash
JOBS=8 ./build.sh check
JOBS=8 ./build.sh all
JOBS=8 ./build.sh validate
```

The builder uses AOSP Clang and isolated `kernel-build-tools` libelf headers/libraries. The existing xaga AnyKernel3 layout is retained, including `Image.zst`, dependency-ordered module archives, the xaga DTB, the stock Infinity DTBO, and the matching native firmware profile. Current 7.3 artifact counts and `validate-013` results are recorded below; they are local validation evidence, not a device-boot claim.

No package is flashed and no release is published automatically.

## Validation status

Established for 7.3 through 2026-12-06:

- `xaga_defconfig` is regenerated before source build targets; MGLRU, VNL serial-debug options, duplicate in-tree clock/pinctrl providers, and Arm `MALI_DEVFREQ` are disabled.
- `kernel-030.log` compiled `7.3.0-RevenX` and 165 in-tree modules with `JOBS=8`; in-tree modpost completed without unresolved symbols.
- `vendor-modules-068.log` completed external modpost and staged 377 unique source-selected modules with matched in-tree/external symbol data.
- The R54 MMC/CQHCI, platform, display-seed, heap, SLBC, RPMB/MASP, EMI/CQDMA, and power-domain restorations passed their focused artifact, export, dependency, and uniqueness checks. The heap and SLBC splits do not use stubs, aliases, duplicate exports, or duplicate platform providers.
- `dtbs-006.log` generated the 403,910-byte `xaga.dtb` with all 25 R54 unused-power-domain nodes. Its SHA-256 is `ecff4971dd5e0bd825c757f6590ff81541113e239ae8b8b584c8ef1893760d10`; DTS warning classes and counts are unchanged from `dtbs-005.log` and remain visible for review.
- `validate-013.log` created `RevenX-7.3.0-VNL-AnyKernel3.zip` and passed normal and recovery symbol/order checks with 368 and 362 modules respectively, each with zero errors. Stock-normal coverage passed for all 174 stock entries, including the 14 audited normal-first-stage supplements.
- The ZIP passes integrity testing and the local Infinity boot/vendor_boot/vendor_dlkm rehearsal. The package contains 215 vendor_boot and 164 vendor_dlkm module files with no physical overlap. DTB, kernel, and native firmware payloads were verified without writing device images or partitions.
- A separate `out-clean-validate010` build reproduced every gate from a fresh output directory. Its module-clean rule now skips `make clean` until an external Kbuild/Makefile exists; `KBUILD_MODPOST_WARN=1` was used only to create the initial cross-symbol metadata, and all final clean-build/modpost/package steps ran without it.
- Final `validate-013` candidate ZIP SHA-256: `90a3c16444c12e1559d7a9581a26731311c718cd520a9f255222fcca5ef85f0e`.
- Final integration also restores standard 32x8 split/YTR AFBC, field-wise legacy MML/CHIST translation, real USB-Ethernet/DVFSRC-start and kshrink providers, and a single stock ISP70 DPE owner. The AFBC scope and RGB888/BGR888 guard are unchanged, AFBC GEMs are not marked secure, MML context acquisition failures return `-ENODEV`, and the SSPM softdep is ASCII-only.
- Recovery and normal mode now preserve stock power cleanup timing: recovery loads clock/PM cleanup in vendor_boot, normal mode loads the same two files in vendor_dlkm, and both lists finish with clock cleanup before PM cleanup. This intentional two-file overlap is the only allowed duplicate placement and prevents display/power domains from being disabled before their consumers probe.

These are build, dependency, package, and local-image results only. No 7.3 device has been flashed or booted. They do not establish display/GPU operation, normal non-stagger direct-coupled camera behavior, RPMB I/O, CQDMA binding, or any other hardware compatibility. The restored CQDMA module retains R54's `mediatek,mt6765-cqdma` match, which does not bind the xaga `mediatek,cqdma` node; no unproven match-table change is hidden by the package checks.

Still required:

- Controlled device boot and read-only validation of display (including 144 Hz), GPU, touch, fingerprint/FOD, camera, charging, speaker/3.5 mm audio, IR, NFC, sensors, modem/IMS, Wi-Fi, Bluetooth, hardware codecs, and recovery.
- Runtime heap allocation/IOMMU, SLBC SCMI/SRAM, RPMB/TEE health, power-domain cleanup, suspend/resume, and normal-versus-recovery probe checks. Do not use destructive RPMB writes or fault injection as validation shortcuts.
- Separate rooted-variant integration and validation only after VNL is stable.

**Do not treat a successful build or rehearsal as proof of AOSP boot compatibility.** Strict locked/verified AVB boot is unsupported; installation requires an unlocked/verification-relaxed configuration. Nothing should be flashed without explicit user confirmation, verification of that state, and a verified rollback path.

## Credits and attribution

RevenX retains the applicable upstream licenses and copyright notices.

- Linux and Android Common Kernel contributors
- KuruKurunel / LordKryzen for the 6.12.38 reference implementation
- BkaNeko and ESK-Project for xaga bring-up, DT, packaging, and AOSP references
- MT6895-Mainline contributors for same-device 7.3 API and driver references
- MediaTek and Xiaomi for platform and vendor sources
- osm0sis, cyberknight777, and bachnxuan for AnyKernel3 work

RevenX-specific changes are maintained by **ENGRahsepar**.
