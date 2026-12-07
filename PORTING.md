# RevenX Android 18 / Linux 7.3 porting log

## Status

This branch is a **work in progress**. The exact Android 6.12.119-to-7.3.0 upstream delta has been applied to the stable RevenX 6.12.119 tree with a three-way merge. All 24 merge conflicts are resolved. `kernel-030.log` built the 7.3 kernel and 165 in-tree modules with `JOBS=8`; `vendor-modules-068.log` staged 377 unique modules, and `validate-013.log` passed package, normal/recovery symbol, stock-coverage, and no-flash rehearsal checks. Device boot and hardware validation remain separate open gates. No 7.3 boot or release claim is made.

The original 5.10.274 R54 branch and the published RevenX 6.12 branch remain unchanged. The source-merge checkpoint is `b590f4f34a8a`; the initial successful kernel build is based on `22a0ed0a21ed`, followed by the Kconfig warning cleanup `38fdad2d3661`.

## Authoritative hardware baseline

**The working 5.10.274/R54 source is authoritative for device behavior and userspace ABI.** RevenX/KuruKurunel 6.12 is unbooted and has known display/GPU failures and repeated Android userspace restarts. It is used only to identify API changes, never as evidence of correct hardware behavior.

Before display/GPU validation, compare and selectively port the working 5.10 implementations for:

- Mali r54, GED, GPUEB, MFG clocks/power domains, and Vulkan/HWC-facing behavior;
- panel/DSI/DRM initialization, LK handoff, AFBC, fences, brightness, and refresh handling;
- native DTS memory reservations and firmware profile;
- first-stage modules, module ordering, dependency providers, and userspace-visible interfaces.

Do not debug Android/zygote failures by changing unrelated userspace or security settings. Establish kernel/display evidence first and keep VNL unchanged. The working 5.10 R54 commits after `03889a9b047f` require explicit review; they were not validated by the unbooted 6.12 tree and must not be assumed present.

### Corrective work derived from the 5.10 audits

- [x] Restore `clk-mt6895-mfgcfg.o` in the active clock Kbuild and `clk-mt6895-mfgcfg.ko` in `modules.xaga`.
- [x] Restore coherent GPUEB/PMA `no-map` reservations and R54 PMA sizes with the active dashed properties.
- [x] Add the explicit `gpueb.ko` → `mtk_gpueb.ko` builder alias.
- [x] Restore pinned `st21nfc.ko` and `st54spi.ko`, preserve R54 SPI delay behavior with the 7.3 `spi_delay` API, and verify both modules with a targeted JOBS=8 build.
- [x] Restore the R54 `mt_irtx` character-device implementation and stock `mtk_irtx_pwm.ko`, add the missing public PWM declarations, and pass targeted modpost with the real `mtk-pwm.ko` provider symbols.
- [ ] Validate NFC, secure-element, IR transmit, and their Android services on device; targeted compilation does not establish probing or runtime behavior.
- [x] Restore `ccci_md_clk`, `ccci_rtc`, `ccci_fsm_scp`, and `mac80211` to the staged inventory with complete dependencies, including the real `libarc4` provider.
- [x] Preserve stock `wmt_chrdev_wifi.ko` and `gps_drv.ko` filenames and RC-managed BT/WLAN/GPS load ordering; make unresolved first-stage seeds fatal.
- [x] Rebaseline modem, gen4m, conninfra, and BT sources from working 5.10 instead of accepting the larger unbooted 6.12 stacks.
- [x] Restore R54 Mali PM/core-mask/CSG behavior and make the Arm-devfreq versus MTK DVFS policy path coherent.
- [x] Remove the unvalidated synthetic boot-mode, LK framebuffer remapping, and first-enable experiments from the first display candidate.
- [x] Restore sensor FOD/AOD/NONUI wakeups, READY recovery, and stock BT built-in configuration.
- [x] Complete cfg80211 `wireless_dev`, `radio_idx`, ROC `rx_addr`, radar link ID, and caller-owned 64-bit control-port cookie migration.
- [x] Validate the effective DTB, all module aliases/dependencies, stock-normal coverage, and actual package contents before any device test.

Current validation completed the matched kernel/external symbol bootstrap and all source-selected outputs. `kernel-030.log` and `vendor-modules-068.log` have no unresolved-symbol or missing-namespace failures. Focused audits cover the five display seeds, four MMC/CQHCI modules, 14 platform modules, the four-module SLBC split, the `system_heap`/`mtk_mm_heap` shared-engine split, RPMB/MASP, and the three power/EMI outputs. `dtbs-006.log` retains identical warning classes/counts while adding all 25 R54 power-domain contracts. `validate-013.log` passes 368 normal and 362 recovery symbol checks with zero errors, verifies all 174 stock-normal entries, and completes the no-flash Infinity rehearsal. The independent `out-clean-validate010` run repeated all gates from a fresh output directory after guarding the initial module clean against a missing Kbuild/Makefile; warning suppression was limited to the initial symbol bootstrap and excluded from every final output. These results supersede the earlier incomplete `kernel-009`/`vendor-modules-085` state; runtime validation has not started.

Final integration adds only the standard 32x8 split/YTR AFBC layout, field-wise legacy MML/CHIST translation, real kshrink/USB-net/DVFSRC providers, and the stock ISP70 DPE owner. Legacy MML mode 4 maps by value to native mode 5, and CHIST_CAPS is repacked without exposing LCM dimensions as channel data. These are source/build/ABI checks, not evidence of successful rendering, MML composition, DPE probing, or kshrink reclaim under pressure. Power cleanup is intentionally split by boot mode: recovery uses first stage, normal mode uses second stage, with both lists ending in clock cleanup before PM cleanup. MML context acquisition failures return `-ENODEV`, AFBC is excluded from the legacy secure-GEM path, and the backlight trigger uses the exported non-sleeping API.

The build worktree is `/home/akali/Documents/RevenX-android18-7.3`. Linux 7.3 Kbuild rejects paths containing spaces, so the original `Default Project` worktree path could not be used. The original 5.10 source remains in place and clean.

## Phase 0 — source integration

- [x] Preserve the 5.10.274 R54 baseline in a separate worktree and new branch.
- [x] Import the exact stable RevenX 6.12.119 tree.
- [x] Import and verify Android 6.12.119 and Android 7.3.0 source archives.
- [x] Perform a three-way merge using the exact Android 6.12.119 base.
- [x] Resolve all 24 Android merge conflicts and review the conflict-specific diffs.
- [ ] Remove two inherited camera EEPROM comment-marker remnants in a separate cleanup commit.
- [x] Update RevenX documentation and record the upstream merge checkpoint.

Conflict policy: retain RevenX/xaga changes where they are still required, prefer canonical Android 7.3 implementations for generic code, and review every manually resolved hunk. Do not resolve conflicts by selecting an entire vendor or mainline tree.

## Phase 1 — reproducible VNL build

- [x] Run the builder input check with the verified native firmware profile.
- [x] Generate a fresh xaga configuration and explicitly disable MGLRU after new Android defaults are applied.
- [x] Build the kernel with `JOBS=8`; `kernel-030.log` produced `7.3.0-RevenX`, `Image.gz`, `Module.symvers`, and 165 in-tree modules.
- [x] Build all source-selected vendor modules and the xaga DTB; `vendor-modules-068.log` staged 377 unique modules and `dtbs-006.log` generated the 403,910-byte DTB.
- [x] Restore required build fixes for out-of-tree `O=` module builds, including `$(src)` path handling and non-recursive DTB rules.
- [x] Audit the active vendor `tinysys-scmi` and `mtk-mbox-mailbox` Kbuild modules without duplicate in-tree modules or stubs. Private SCMI headers, provider-error propagation, remove cleanup, and OF aliases/module unregister support are retained.

Required API audits identified from the xaga 7.3 reference:

- Convert two-argument trace `__assign_str(field, source)` uses to the new API where required.
- Replace removed GPIO/syscore APIs with descriptor-based GPIO and `struct syscore` registration.
- Update ASoC component DAPM access and deferred card binding, including devres-safe retry cleanup.
- Convert linear IRQ-domain creation to fwnode-based creation where required.
- Use `eth_hw_addr_set()` for gen4m MAC assignment.
- Propagate pre-assigned cfg80211 management-TX/ROC cookies by value and carry the new RX-address argument through gen4m implementation and headers.
- Preserve camera request-format `fmt.pix_mp.reserved[]` data, preferably through the ACK vendor-hook mechanism.
- Review DRM fence declarations and exported dma-buf mmap behavior for 7.3; migrate `drm_atomic_state` users to `drm_atomic_commit` without changing the guarded AFBC/HWC behavior.
- Update removed common helpers used by Xiaomi drivers: `sk_uid()`, `timer_container_of()`, `timer_delete_sync()`, and `netns_immutable`; add shared prototypes required by the 7.3 compiler.

## Phase 2 — boot-critical platform correctness

- [ ] Audit DSI probe ordering: no MMIO access before power/clocks/PHY; check runtime-PM, PHY, and clock errors; unwind in reverse order; do not assume LK left a running display stream.
- [ ] Preserve the validated EoT/pixclk, SPR-compatible, virtual-route, and guarded AFBC behavior.
- [ ] Audit PMIF managed bulk clocks, IRQ properties, optional IRQ registration, and error propagation.
- [ ] Preserve real UFS supplies, reset-supplier defer, UFS clocks, and the UFS0 power domain; do not restore direct-probe or stub workarounds.
- [ ] Port the real MediaTek SMMUv3/bypass-S1 provider to Linux 7.3, including domain allocation/nesting, attach/PASID lifetime, implementation hooks, and ARM LPAE allocator compatibility. Do not enable the old provider unchanged or hide DRM's `iommu_dev_disable_feature` dependency with a stub.
- [ ] Qualify and build the real tinysys SCMI provider and mailbox cleanup paths; handle absent providers and negative IRQs correctly.
- [ ] Audit parent PLL ownership and SCPSYS power-domain references before using any `clk_ignore_unused` or always-on workaround.
- [ ] Preserve LK calibration/devinfo handoff and review ramoops/WDT reset evidence capture without changing normal device security settings.

Gate: kernel and DTB build cleanly, UFS/PMIC/SCPSYS/mailbox/SCMI/DSI sources have real probe behavior, and no hidden stub or indefinite-wait workaround is introduced.

## Phase 3 — hardware driver adaptation

- [ ] Display/touch: refresh-rate programming, panel identity, suspend/recovery, explicit in-fences, plane mapping, bounded fence waits, and HWC deadlock fixes.
- [ ] GPU/GPUEB: retain r54 UK 1.38, native memory layout, MFG ownership, DVFS, and Vulkan 1.3 ABI.
- [ ] Connectivity: conninfra bounded handshake, NVRAM/probe ordering, gen4m cfg80211 API, and power-on races.
- [ ] Audio: deferred ASoC card instantiation, TFA98xx control creation, routing, microphone/MTKAIF lifetime.
- [ ] Camera/VCP: bounded GCE waits, all six native sensor variants, request-format preservation, CCD session IOVA, codec buffer semantics, PDAF paths, camera EEPROM, imaging/ISP pipelines, and userspace camera behavior.
  - Restore the R54 ISP6S/camera-memory modules and exact artifact names; restore resource `hw_mode`, SET/TRY PDE controls, metadata sizing, and the small sensor-lock ioctl without dropping valid 7.3 subdev-state adaptations.
  - Restore the HM2 EEPROM layout and S5K4H7 CUSTOM1 2460×1844 dimensions; retain the other five sensor implementations where the R54 comparison found no substantive regression.
- [ ] Fingerprint/FOD: native fingerprint driver, panel/FOD coordination, SPI/TEE dependencies, wakeup sources, and Android fingerprint HAL behavior.
  - Restore the Goodix R54 key-event numeric order and `GF_KEY_POWER`/`KEY_POWER` mapping without changing the retained IRQ-wakeup, netlink, and early-display-resume paths.
- [ ] Hardware codecs: video encoder/decoder modules, VCP firmware and IPI, IOMMU/reserved-memory layout, buffer lifetime, and userspace media encoding/decoding behavior.
  - Restore the complete R54 codec control ABI, native VCP suspend/INIT/STOP state handling, and real initialization/probe-deferral error propagation; do not treat a linked VCP bridge or codec module as proof of runtime encode/decode support.

The source-level comparison and prioritized evidence are in `../camera-fingerprint-codec-audit.md`. No camera HAL, fingerprint HAL, or hardware codec runtime claim is made.
- [ ] Charging, USB, modem/IMS, Bluetooth, sensors, and xaga/xagapro variants.
- [ ] Consumer/device-specific I/O: IR blaster, NFC, 3.5 mm headset/headphone jack detection and audio routing, 144 Hz and every advertised panel mode, touch, haptics, buttons, LEDs, and accessory detection. Compare each effective driver, DT node, firmware/interface, and userspace-visible name with working R54 rather than assuming the larger platform modules cover them.

Apply fixes only after source evidence or captured failures justify them. Mainline Panthor changes are not interchangeable with RevenX's Mali-r54/kbase stack.

## Phase 4 — packaging and controlled validation

- [x] Regenerate the actual module inventory and update explicit aliases only after filename review.
- [x] Derive dependency-closed normal-boot and recovery manifests from the complete module graph, including 14 audited normal-first-stage supplements.
- [x] Validate both symbol suites using combined in-tree and external-vendor `Module.symvers` data; also require stock-normal reachability so recovery-first union staging cannot hide normal omissions.
- [x] Package with the existing AnyKernel3 layout and matching native GPUEB/VCP/SSPM images.
- [x] Run the no-flash Infinity boot, vendor_boot, vendor_dlkm, DTBO, and identity rehearsal.
- [x] Inspect archive contents, hashes, module counts, vermagic, and VNL security flags.
- [ ] Flash only after explicit user confirmation, verified backups, and a rollback path; test recovery before normal Android.
- [ ] Collect read-only device evidence and validate display (including 144 Hz), GPU, touch, camera, charging, speaker/3.5 mm headset audio, IR blaster, NFC, connectivity, IMS, sensors, suspend/resume, and recovery. Compilation alone cannot establish a bug-free or fully working kernel.

Rooted, LXC/NoMount, and debug-permissive variants remain separate from the initial VNL candidate.
