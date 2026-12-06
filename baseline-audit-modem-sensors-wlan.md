# xaga baseline audit: modem, sensors, WLAN/BT and module loading

Date: 2026-12-05  
Mode: read-only source/artifact audit; no compilation, packaging, commits, checkouts, or remote file changes.

## Scope and source of truth

The following abbreviations are used below:

- **B5.10**: `/home/akali/Documents/Default Project/android_kernel_xiaomi_mt6895`, branch `17.0-r54`, HEAD `9598a04349e616806c487bc772b9ec61ebac25f7`, Linux 5.10.274. This is the authoritative working hardware/userspace baseline.
- **W7.3**: `/home/akali/Documents/RevenX-android18-7.3`, branch `revenx-android18-7.3`, HEAD `029e719a9ee2d6e833db53970bcd587f13cb7851`, Linux 7.3.0. Live worktree contents were audited; the worktree already had unrelated and connectivity modifications reported by `git status`.
- **R6.12**: `origin/revenx-6.12.119` at `8333076a7b7f25a61ce0a7535c8a994ebb291ef9`. It is unbooted and was used only to establish API/source provenance.
- **Builder**: `/home/akali/Documents/Default Project/revenx-builder`.
- **Active manifests**: `/home/akali/infinity/device/xiaomi/xaga/modules/`. Their SHA-256 hashes exactly match the seed copies in `/home/akali/esk_builder/modules/load/`, so these are not inferred manifests.

The current `modules.xaga` is unchanged from R6.12. Relevant W7.3 changes from R6.12 are predominantly timer migrations; the required 7.3 cfg80211 migration has not been done. Several build metadata files are stale alternative paths rather than the active `build.sh` path: `build.config.mtk.aarch64*` still says `kernel-5.15`, while `build.config.mtk_kernel_device_modules` and `fake_manifest.xml` still say `kernel-6.12`. They must not be used as 7.3 build instructions without correction.

No staged `out/dist/modules` inventory exists. Existing output contains generic kernel modules such as `mac80211.ko`, but no completed modem/WLAN/BT vendor module set. Therefore the 316 names in `modules.xaga` are a source manifest, not evidence of a successful build or package.

## Executive result

W7.3 is **not source-complete or load-compatible with the working xaga baseline** in these subsystems. The highest-impact findings are:

1. **Modem:** `ccci_md_clk.ko`, `ccci_rtc.ko`, and `ccci_fsm_scp.ko` are absent from both the active build selection and `modules.xaga`. The first two source files are absent; the SCP source exists under a new name but is not built. The `ccci_scp` DT node consequently has no selected driver. There is also an active malformed `hrtimer_setup()` call in `port_smem.c`.
2. **WLAN:** the active gen4m code is the much larger, unbooted 6.12 driver, not the 5.10 driver. Its cfg80211 callbacks are still 6.12-era and conflict with 7.3 in multiple active paths. A second malformed `hrtimer_setup()` remains in `hal_pdma.c`.
3. **Userspace-visible module names:** W7.3 produces `wmt_chrdev_wifi_connac2.ko`, but active userspace inserts `wmt_chrdev_wifi.ko`. It produces `gps_drv_dl_v050.ko`, while active userspace expects `gps_drv.ko`. The current three-entry alias file does not address either mismatch.
4. **Load ordering:** the builder puts every non-vendor_boot module into vendor_dlkm `modules.load`. This defeats the stock property-triggered loading of WLAN, BT and GPS after `vendor.connsys.driver.ready=yes` and can load them before conninfra/WMT is ready.
5. **First-stage completeness:** `mac80211.ko` is a vendor_boot and recovery seed in the working manifests but is omitted from `modules.xaga`. The builder silently skips unavailable seeds, so this omission does not reliably fail packaging.
6. **BT configuration:** the working baseline has BT core, RFCOMM, HIDP, HCI UART/SDIO and rfkill built in. W7.3 makes them modular but does not stage the complete modular set. Restoring the baseline built-in configuration is the simplest ABI/load-order-preserving option.
7. **Sensors:** `hf_manager.ko` and `sensorhub.ko` remain selected, but W7.3 changes baseline behavior unrelated to kernel APIs: FOD/AOD/NONUI wakeups are removed, and a sensor READY timeout now merely logs instead of performing the baseline SCP recovery action.
8. **Native firmware:** the default native GPUEB/SSPM/VCP payload hashes match the builder manifest. Do not mix the new modem/connectivity source with the other source revision's DTS. In particular, WLAN and DPMAIF property names/capabilities are source-version-specific.

## 1. Source-version comparison

The active platform directories under `vendor/mediatek/kernel_modules/platform/mt6895/` mostly mirror the newer canonical vendor copies; they are not preserved 5.10 sources.

| Subsystem | B5.10 -> W7.3 evidence | Assessment |
|---|---|---|
| ECCCI | 128 vs 136 files; 83 common paths, only 12 identical; 45 baseline-only and 53 W7.3-only files | New 6.12 CCCI/DPMAIF implementation, with substantive IPC/IMS changes |
| conninfra | 179 vs 422 files; only 14 common paths and 4 identical files | New connv2/connv3 framework, not a narrow 7.3 API port |
| gen4m | 485 vs 1,178 files; 411 common paths, **none identical**; 767 W7.3-only files | Wholesale newer driver; high firmware ABI and cfg80211 risk |
| BT mt66xx | 69 vs 160 files; 65 common paths, 41 identical | New per-platform driver layout and implementation |
| sensorhub | Active copy has 20 common files with the legacy copy, 15 identical; compared with B5.10, important functional files differ | Mostly 5.10-derived, but contains unvalidated behavioral changes |

Git history ties these sources to `RevenX: import 6.12.119 driver baseline` (`da420896fadb`) and the earlier KuruKurunel 6.12 import. The 7.3 branch did not make them a validated hardware baseline.

The high-level chip choices are at least pointed at xaga: gen4m uses `SOC7_0`, connac2x, no connv3 WLAN, no 802.11BE/MLO and no 6 GHz; conninfra includes the MT6895 connv2 platform. This does not make the newer source revision compatible with the native firmware.

## 2. Modem / CCCI / IMS

### 2.1 Missing modules and active Kbuilds

The working vendor_dlkm sequence contains:

```text
ccci_util_lib.ko
ccci_auxadc.ko
ccci_md_clk.ko
ccci_rtc.ko
ccci_md_all.ko
ccci_fsm_scp.ko
ccci_ccif.ko
ccci_dpmaif.ko
ccmni.ko
```

W7.3's `modules.xaga` omits `ccci_md_clk.ko`, `ccci_rtc.ko`, and `ccci_fsm_scp.ko`.

- `drivers/misc/mediatek/eccci/ccci_md_clk.c`: present in B5.10, absent in W7.3.
- `drivers/misc/mediatek/eccci/ccci_rtc.c`: present in B5.10, absent in W7.3.
- B5.10 `fsm/ccci_fsm_scp.c` became W7.3 `fsm/ccci_fsm_scp_c.c`, but W7.3's `eccci/Kbuild` does not include it in `ccci_md_all` or as `ccci_fsm_scp.ko`.
- W7.3 still exports `ccci_fsm_scp_register()` from `fsm/ccci_fsm.c`; without the SCP consumer, that registration path is unused.
- W7.3's DTS still has `ccci_scp` with compatible `mediatek,ccci_md_scp`, and W7.3's excluded `ccci_fsm_scp_c.c` has the matching platform driver. This is a concrete missing probe, not a renamed entry in `modules.xaga` alone.

`ccci_cldma.ko` is also absent from `modules.xaga`, but it is absent from the working xaga load list too; xaga uses CCIF + DPMAIF (`mdhif_type = 6`). It should not be added merely because the newer source can build it.

There are duplicate active providers: in-tree `eccci/Kbuild` and `eccci/hif/Kbuild` build `ccci_auxadc`, `ccci_ccif`, and `ccci_dpmaif`, while external platform directories also build them. `stage_modules.py` prefers the external copy when duplicates exist. Keep exactly one authoritative implementation per module; duplicate exports and a staging-time preference are not a safe dependency model. Also, `eccci/Kbuild` takes precedence over the legacy `eccci/Makefile`, so auditing only the Makefile gives a false picture.

### 2.2 Active 7.3 API blocker

`drivers/misc/mediatek/eccci/port/port_smem.c:142` currently has the old three-argument form after a mechanical rename:

```c
hrtimer_setup(&smem_port->notify_timer, CLOCK_MONOTONIC, HRTIMER_MODE_REL);
smem_port->notify_timer.function = smem_tx_timer_func;
```

Linux 7.3 declares `hrtimer_setup(timer, callback, clock_id, mode)`. The callback must be the second argument (`smem_tx_timer_func`) in the setup call. This file is part of `ccci_md_all`, so it is active, not dead test code.

### 2.3 IPC/RIL/IMS compatibility is not preserved merely by keeping module names

There is no separate baseline `ims.ko`. IMS/VoLTE depends on the CCCI char/IPC/RPC/network paths, modem boot, CCIF/DPMAIF, CCMNI and MDDP. Thus the missing CCCI modules are also IMS blockers.

The three compared IPC ID headers (`ccci_ipc_msg_id.h`, `ccci_ipc_el1_msg_id.h`, `ccci_ipc_task_ID.h`) are unchanged, which is useful. However, the W7.3 driver makes substantive non-API changes:

- `port/port_ipc.c` removes the `CCCI_IPC_WAIT_TIME_UPDATE` ioctl handling and the baseline `ccci_get_emi_info()` implementation.
- `port/port_rpc.c` rewrites CCMNI queue remapping, including the explicitly commented IMS queue path.
- `port/port_smem.c` changes CCB/shared-memory sizing and layout tables.
- CCCI platform/DPMAIF files and the DT properties changed together, rather than retaining the working modem ABI and adapting only kernel interfaces.

These are RIL/IMS compatibility risks, not safe 7.3 mechanical migrations. Rebaseline from B5.10 and audit every userspace-visible ioctl, device node, queue and shared-memory layout before accepting the newer implementation.

### 2.4 Required dependency/order references

The working depmod graph provides these minimum relationships:

- `ccci_md_clk` and `ccci_rtc` require `ccci_util_lib`.
- `ccci_md_all` requires `ccmni`, `ccci_auxadc`, `ccci_util_lib` and power/EMI providers.
- `ccci_ccif` and `ccci_dpmaif` require `ccci_md_all` and their power/EMI providers.
- `ccci_fsm_scp` requires `ccci_md_all`, `scp`, the IPI/mailbox chain and the common CCCI providers.
- `mddp` requires the CCCI core chain.

Regenerate the actual 7.3 graph from complete in-tree + external `Module.symvers`; do not infer that alphabetical `modules.xaga` order is a load order.

## 3. Sensors / sensorhub

The working vendor_dlkm list loads `hf_manager.ko` before `sensorhub.ko`. The working depmod graph makes `sensorhub.ko` depend on `hf_manager.ko`, `scp.ko`, `mtk_tinysys_ipi.ko`, `mtk_rpmsg_mbox.ko`, `clk-common.ko`, `mtk-afe-external.ko`, `mtk-mbox.ko`, and `emi-mpu.ko`. Both modules remain in W7.3's source manifest.

Positive API-specific changes in the active external `hf-manager` include the four-argument `hrtimer_setup()` and one-argument `class_create()`. Similar malformed hrtimer calls in the in-tree `sensor/2.0/core` and sensorhub test files are currently dormant because those in-tree selections are commented out or `CONFIG_MTK_HF_TEST_CASE` is unset. They should not be mistaken for the active external modules.

### Behavioral regressions to revert or justify with device evidence

1. **Wakeup sources removed:** B5.10 `transceiver_wakeup_check()` includes `SENSOR_TYPE_FOD`, `SENSOR_TYPE_AOD`, and `SENSOR_TYPE_NONUI`; W7.3 `sensorhub/transceiver.c:149` drops all three. This can directly affect fingerprint-on-display, AOD and non-UI sensor wakeups.
2. **READY failure masked:** B5.10 `ready.c` calls `scp_wdt_reset(0)` when SCP is ready but sensor READY never arrives. W7.3 `ready.c:127` only sets `readiness_timed_out` and logs that the shared SCP is left running. That converts a recovery action into a diagnostic no-op and can leave every sensor unavailable without a hard failure.
3. **Permanent module self-pin:** W7.3 `transceiver.c:994` adds `__module_get(THIS_MODULE)` with no corresponding put. If callback lifetime needs protection, implement balanced lifetime management rather than a permanent diagnostic workaround.
4. **Timesync:** the renamed fields in `sensor_comm_timesync` retain the baseline widths/order and total packed size (48 bytes), and W7.3 adds size/offset assertions. This is not automatically an ABI break, but all fields and the SCP command payload should be compared with the native firmware before accepting the rewrite.
5. **IPI payload:** `ipi_comm.c` now copies byte payloads into aligned slot buffers. This is a plausible safety fix, but the allowed IPI IDs, lengths and `mtk_ipi_send()` slot count need validation against the native SCP ABI.

## 4. WLAN gen4m / conninfra / BT

### 4.1 Userspace-visible filename regressions

Active properties and init scripts in `/home/akali/infinity/device/xiaomi/mt6895-common/` and the proprietary vendor init scripts establish:

| Function | Working userspace request | W7.3 source manifest | Result |
|---|---|---|---|
| WLAN WMT chrdev | `wmt_chrdev_wifi.ko` (`ro.vendor.wlan.chrdev`) | `wmt_chrdev_wifi_connac2.ko` | Stock `init.wlan_drv.rc` cannot find its requested file |
| WLAN main driver | `wlan_drv_gen4m_6895.ko` | same | Name preserved |
| BT platform driver | `bt_drv_6895.ko` | same | Name preserved |
| GPS chrdev | `gps_drv.ko` (`ro.vendor.gps.chrdev`) | `gps_drv_dl_v050.ko` | Stock `init.gps_drv.rc` cannot find its requested file |

Prefer preserving the stock filenames in the xaga Kbuild/manifest and depmod data. A seed-resolution alias alone does not fix an init-script `insmod` path, and copying the same built module under two filenames can confuse module identity/dependency audits.

`wlan_page_pool.ko` is a new addition. Current gen4m flags disable dynamic page pool/RX page pool, so include it only if the final symbol graph proves it is required; do not auto-load every newly available driver.

### 4.2 Generic BT core was made modular without a complete manifest

The working `gki_defconfig` and the active Infinity `.config` have:

```text
CONFIG_BT=y
CONFIG_BT_RFCOMM=y
CONFIG_BT_HIDP=y
CONFIG_BT_HCIBTSDIO=y
CONFIG_BT_HCIUART=y
CONFIG_RFKILL=y
```

W7.3 changes these to `m` (and also makes BCM/QCA helpers modular), while `modules.xaga` includes only `bluetooth.ko` and `rfkill.ko`, not `rfcomm.ko`, `hidp.ko`, `btsdio.ko`, `hci_uart.ko`, `btbcm.ko`, or `btqca.ko`. Restore the baseline built-in settings and remove impossible built-in names from the module manifest, or explicitly stage and order the entire modular dependency set. The former is narrower and matches the working userspace ABI.

### 4.3 Firmware and source-specific DTS pairing

The effective B5.10 base DTS has `&wifi { flavor_bin = "b_t"; }`; the current native vendor firmware contains `WIFI_RAM_CODE_soc7_0_1b_t_1.bin` and `soc7_0_ram_wmmcu_1b_t_1_hdr.bin`. Thus the **`b_t` value is intentional** and should be preserved.

The property key changed in W7.3 to `flavor-bin`, matching the new gen4m parser. B5.10 gen4m reads `flavor_bin`. Consequently:

- New gen4m + old DTS can lose the firmware flavor.
- Old gen4m + current DTS can also lose the firmware flavor.
- Revert/property-convert source and DTS as one audited unit; do not mix them independently.

The modem DT changed similarly: B5.10 has `mediatek,dpmaif_cap = <4>`, whereas W7.3 has `dpmaif-cap = <0x4a>`, adds DPMAIF cache/no-cache reservations and adds interconnect/net-speed properties for the newer driver. These changes must be reviewed with the selected CCCI implementation, not carried forward as generic 7.3 conversions.

Active `mgmt/rlm_domain.c` also differs from its canonical W7.3 copy by forcing `prCmd->ucRegCat = 0` under `SOC7_0` in three regulatory-command paths. B5.10 assigns `prDomainInfo->eRegCat`. This is a firmware command ABI change, not a 7.3 API requirement; prove the byte is reserved for the exact native firmware or restore the baseline assignment.

### 4.4 Exact Linux 7.3 cfg80211 concerns

R6.12-to-W7.3 callback changes are still unaddressed in active gen4m. The main assignments are in `os/linux/gl_init.c:1307` and wrappers/implementations are in `gl_cfg80211.c` and `gl_p2p_cfg80211.c`. Update declarations in `os/linux/include/gl_cfg80211.h` and `gl_p2p_ioctl.h` at the same time, and keep canonical/platform copies from diverging.

| 7.3 API | Current active code | Required concern |
|---|---|---|
| `add_key`, `get_key`, `del_key` now take `struct wireless_dev *wdev` instead of `struct net_device *` | `mtk_cfg_add/get/del_key` and the STA/P2P implementations still take `ndev` | Active incompatible prototypes. Convert through the wrapper and implementation; use `wdev->netdev`, retain `link_id` |
| `set_default_mgmt_key` now takes `wdev` | `mtk_cfg_set_default_mgmt_key` still takes `ndev` | Active incompatible prototype. `set_default_beacon_key` has the same issue but is disabled by current BCN_PROT flags |
| `add_station`, `change_station`, `del_station`, `get_station` now take `wdev` | `mtk_cfg_*station` and underlying implementations still take `ndev` | Active when TDLS/P2P paths are enabled; convert all layers rather than casting a function pointer |
| `remain_on_channel` gains trailing `const u8 *rx_addr` | `mtk_cfg_remain_on_channel`, `mtk_cfg80211_remain_on_channel`, and `mtk_p2p_cfg80211_remain_on_channel` all stop at `u64 *cookie` | Active incompatible prototype. Thread `rx_addr` through; implement filtering or reject it, and only advertise `NL80211_EXT_FEATURE_ROC_ADDR_FILTER` if supported |
| `set_wiphy_params` gains `int radio_idx` | `mtk_cfg_set_wiphy_params` and P2P implementation only have `u32 changed` | Active incompatible prototype |
| `set_tx_power` gains `int radio_idx` | `mtk_cfg_set_txpower` and P2P implementation lack it | Active incompatible prototype |
| `get_tx_power` gains `int radio_idx` before `link_id` | current wrapper has only the 6.14 `link_id` branch and no `radio_idx`; P2P implementation has neither | Active incompatible prototype and argument-order hazard |
| `start_radar_detection` includes `link_id` | outer `mtk_cfg_start_radar_detection` has the 6.12 argument but drops it when calling the P2P implementation, which lacks it | Already broken in the unbooted 6.12 reference; forward the ID through both layers |
| `tx_control_port` changes from `u64 *cookie` to caller-assigned `u64 cookie` | `mtk_cfg80211_tx_control_port:2183` still takes a pointer, increments its own cookie, writes `*cookie`, and truncates through a 32-bit packet cookie | Currently dormant because `CFG_SUPPORT_CONTROL_PORT_OVER_NL80211=0`, but a direct enabling blocker. Preserve the caller's full 64-bit cookie and zero means no requested TX status; do not generate or truncate it |

`mgmt_tx` still uses `u64 *cookie`; it should not be mechanically converted with `tx_control_port`. The notification helpers `cfg80211_mgmt_tx_status()` and `cfg80211_control_port_tx_status()` retain their call signatures, although the former is now an inline wrapper around `struct cfg80211_tx_status`.

`probe_client` was renamed to `probe_peer`, and `cfg80211_probe_status()` gained `link_id`, but active gen4m does not assign that callback. New `dump_station` `wdev` semantics and radio-index antenna callbacks likewise are not current blockers because those ops are not assigned.

### 4.5 Other exact 7.3 API issue

`os/linux/hif/common/hal_pdma.c:2275` has the same malformed conversion as modem `port_smem.c`:

```c
hrtimer_setup(&prHifInfo->rTxDelayTimer, CLOCK_MONOTONIC, HRTIMER_MODE_REL);
prHifInfo->rTxDelayTimer.function = halTxDelayTimeout;
```

It must supply `halTxDelayTimeout` as the second setup argument. The active `CFG_SUPPORT_HRTIMER=1` path makes this relevant.

No remaining `from_timer()`, `del_timer*()`, old `alarm_start()`, or three-argument `hrtimer_init()` calls were found in the active relevant sources after the current timer patches. `alarm_start_timer()` and void alarm callbacks match 7.3. The NULL callback in `kalHrtimerInit()` is later assigned before timer start and is not the same argument-count bug as the two calls above.

## 5. vendor_boot / vendor_dlkm load ordering

### 5.1 Working staging that must remain visible

- `cfg80211.ko` and `mac80211.ko` are in both `modules.load.vendor_boot` and `modules.load.recovery`; `mac80211` depends on `cfg80211`.
- Modem, sensorhub, connadp, connscp, and btif are in normal vendor_dlkm `modules.load`.
- `conninfra.ko` and `connfem.ko` are explicitly inserted by their init scripts on boot.
- `bt_drv_6895.ko`, WLAN chrdev/main, and GPS drivers are inserted after `vendor.connsys.driver.ready=yes` (BT also has a `no` trigger), not by the stock generic `modules.load`.

`init.insmod.sh` expands the stock `modprobe` action using `/vendor/lib/modules/modules.load`. This confirms that adding deferred modules to that file changes real load behavior.

### 5.2 Current builder breaks the deferred model

`package_second_stage()` computes `remaining` as every staged module not in vendor_boot and writes all of them into a dependency-sorted vendor_dlkm `modules.load`. There is no deferred/RC-managed exclusion list. This will eagerly load at least:

- `bt_drv_6895.ko`;
- `wmt_chrdev_wifi_connac2.ko` and `wlan_drv_gen4m_6895.ko`;
- `gps_drv_dl_v050.ko`, `gps_pwr.ko`, `gps_scp.ko`;
- conninfra/connfem/FM drivers that stock init manages separately.

The most important expected dependency chain for the final deferred scripts is:

```text
connadp -> conninfra -> WMT ready
btif_drv + connfem + conninfra -> bt_drv_6895
connfem + mddp + cfg80211 + WMT chrdev + conninfra -> wlan_drv_gen4m_6895
```

Preserve an explicit RC-managed module set in the package while leaving the files available in vendor_dlkm. If conninfra/connfem are moved into generic loading intentionally, prove the generic load point is equivalent and prevent duplicate init-script insertion; the safest baseline action is to preserve all stock RC-managed exclusions.

### 5.3 Missing seed handling is unsafe

`module_graph.py:resolve_manifest()` prints `Skipping unavailable xaga seed` and continues. This contradicts the builder's requirement to fail on missing graph modules. It is particularly harmful for `mac80211.ko`: the kernel did build it, but `stage_modules.py` never stages it because it is absent from `modules.xaga`, and the seed resolver can silently discard it from first stage.

Make every non-optional seed failure fatal. Only explicitly audited optional modules should be skippable, and never a modem/sensor/WLAN/BT provider without a recorded replacement.

## 6. Native firmware and DTS findings

- Default `XAGA_VCP_FIRMWARE=native` selects `vcp-native`, `vcp-native-bridge`, and legacy v2 codec modules in the platform Kbuild. The staged native names are `vcp_native.ko` and `vcp_native_bridge.ko`; B5.10 used `vcp.ko`. Ensure all final dependencies use the selected native names and do not mix `vcp-modern`.
- Native payload hashes match `config/firmware-hashes.txt` exactly:
  - `gpueb.img`: `a5fd2cddc3f0b5847ef49e434cd89f4c7bfd9fbd24ac5e707b6e427360bcfcba`
  - `sspm.img`: `796ea1cba8732bdc9e03f086e817961611ff46f12031d58595bdbcf6179431cf`
  - `vcp.img`: `be89010a0affa22af588e700c1865c9fc5023d769cedb85ca77d86eb10d04a4e`
- W7.3's native DTS has the fixed GPUEB address `0x7c600000`, size `0x200000`, the legacy table keys, and a VCP shared reservation of `0x201000` with `no-map`. Preserve these unless an effective B5.10 DTB comparison proves a difference. B5.10 source DTS alone is not enough to rule out bootloader-populated/effective values.
- Current DTS contains `__symbols__`, so the direct `dtc` invocation does not inherently lose the symbol section.
- The current `chosen/bootargs` contains `initcall_debug ignore_loglevel loglevel=8 printk.time=1` and differs substantially from B5.10. Remove experimental/debug arguments from VNL after comparing the effective working boot configuration.
- The alternate Aristotle path is currently inconsistent: `build.sh dtbs` always compiles `xaga.dts`, no `xaga-aristotle.dts` exists, despite builder documentation claiming profile-based DTS selection. This does not alter the default native payload, but the alternate profile must not be presented as working.

## 7. Concrete next actions

### P0 — establish one compatible source/DTS baseline

1. Rebaseline active xaga modem, gen4m, conninfra and BT sources from B5.10, keeping the ACK 7.3 core. Use R6.12 only for individual API examples; do not continue treating its complete vendor stacks as hardware-compatible.
2. Generate one authoritative Kbuild per module and remove duplicate in-tree/external providers. Preserve B5.10 IPC/ioctl/shared-memory/IMS behavior unless a change is separately justified.
3. Restore and build `ccci_md_clk.ko`, `ccci_rtc.ko`, and `ccci_fsm_scp.ko`; add them to the module/dependency manifests. Do not add unused `ccci_cldma.ko` just because it is available.
4. Pair source and DTS changes. Preserve native `b_t` firmware selection with the correct key for the chosen gen4m source, and restore matching DPMAIF capabilities/reservations for the chosen CCCI source. Recheck the SOC7 regulatory `ucRegCat` change against native firmware.
5. Revert the sensor FOD/AOD/NONUI wakeup removal and READY no-op, or provide explicit device evidence for a replacement recovery design. Remove the permanent sensorhub self-pin after fixing callback ownership.

### P0 — fix source-level 7.3 blockers

6. Fix the two malformed hrtimer calls in `eccci/port/port_smem.c` and gen4m `hal_pdma.c` by passing the callback as argument two.
7. Perform the cfg80211 migration listed in section 4.4 across wrapper, implementation and headers. Pay special attention to `wireless_dev`, `radio_idx` argument order, ROC `rx_addr`, and the caller-owned 64-bit control-port cookie. Do not claim completion while only fixing the two cookie-related lines.
8. Keep the canonical and platform copies consistent, or delete the unused duplicate route so one copy cannot silently remain unported.

### P0 — repair manifests and packaging semantics

9. Add `mac80211.ko` and the three missing CCCI modules to the actual staged inventory. Restore baseline BT/rfkill built-ins or stage every modular BT dependency. Remove any manifest entries that become built-ins.
10. Preserve userspace-visible `wmt_chrdev_wifi.ko` and `gps_drv.ko` names in Kbuild, staged files and depmod data. Do not rely on the existing three aliases to solve them.
11. Add an explicit RC-managed/deferred module set to packaging. Keep those `.ko` files in vendor_dlkm but out of generic `modules.load`, especially BT, WLAN and GPS. Regenerate normal and recovery first-stage lists independently with shared required providers.
12. Make unresolved non-optional vendor_boot/recovery seeds fatal. Validate the final dependency graph using combined in-tree and external symbol data, including non-symbol probe/firmware dependencies.

### P1 — verification after changes (not performed in this audit)

13. Build only after the source audit is closed, then inspect actual `.ko` filenames, `modinfo`, `Module.symvers`, `modules.dep`, both first-stage load lists and deferred vendor_dlkm contents. Check that every stock init-script `insmod` target exists exactly once.
14. Decompile/compare the resulting DTB with the effective working B5.10 base+overlay for CCCI, SCP/SSPM/VCP/GPUEB, conninfra and WiFi/BT nodes. Verify native firmware hashes again and keep Aristotle out of the native package.
15. Only after static/package validation, use read-only device evidence for modem ports/RIL/IMS, sensor READY and FOD/AOD/NONUI wakeups, conninfra/WMT readiness, WLAN firmware names and BT probe order. No flashing is implied or authorized by this audit.
