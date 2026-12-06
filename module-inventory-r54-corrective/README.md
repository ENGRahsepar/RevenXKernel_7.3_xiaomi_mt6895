# xaga R54 module-inventory corrective series

Prepared on 2026-12-05 as a **read-only, narrowly scoped source/packaging correction**. No remote file or Git state was changed. No kernel/module build, package creation, commit, push, flash, or runtime test was performed.

## Source of truth

- R54: `/home/akali/Documents/Default Project/android_kernel_xiaomi_mt6895`, branch `17.0-r54`, commit `9598a04349e616806c487bc772b9ec61ebac25f7` (Linux 5.10.274).
- Current kernel: `/home/akali/Documents/RevenX-android18-7.3`, branch `revenx-main`, HEAD `34544faf82043ffb7c5cd33bc25146008f38770a`. Patches are based on the **live worktree files**, not on HEAD alone, and preserve unrelated uncommitted API work.
- Builder: `/home/akali/Documents/Default Project/revenx-builder`, branch `main`, HEAD `b9b39b024a2ef69adeb67b79a5fa77254c08b81c`. Its live documentation/config edits were likewise preserved.
- Audit: `../baseline-audit-modem-sensors-wlan.md`.
- Stock loading evidence: the active `modules.load*` seeds, stock connectivity init RC files, and R54 `modules.dep` are saved under `evidence/snapshots/stock/`.

## Patch series

Apply the patches within each repository in numeric order. The two repositories are independent.

| Patch | Requested correction |
|---|---|
| `patches/kernel/0001-restore-r54-ccci-module-outputs.patch` | Add exact R54 `ccci_md_clk.c` and `ccci_rtc.c`; select `ccci_md_clk.ko`, `ccci_rtc.ko`, and `ccci_fsm_scp.ko`; add the three staged-inventory names. |
| `patches/kernel/0002-preserve-stock-wlan-gps-output-names.patch` | Produce `wmt_chrdev_wifi.ko` and `gps_drv.ko` directly from their active composite Kbuild rules and use those names in `modules.xaga`. No copied aliases are added. |
| `patches/kernel/0003-stage-mac80211-and-restore-r54-bt-builtins.patch` | Add `mac80211.ko`; restore R54 BT/RFCOMM/HIDP/HCI UART/SDIO/rfkill built-ins in both active defconfig files; remove impossible `bluetooth.ko` and `rfkill.ko` inventory entries. |
| `patches/builder/0001-add-r54-ccci-dependencies-and-fatal-seeds.patch` | Add the exact R54 CCCI provider relationships and make every unresolved seed, including normal/recovery first-stage seeds, fatal. |
| `patches/builder/0002-preserve-stock-rc-managed-module-loading.patch` | Add the explicit deferred inventory, keep deferred `.ko` files in vendor_dlkm but out of generic `modules.load`, and reject eager dependency paths that would reload them through `modprobe`. |

Final repo-relative resolved files are under `resolved/kernel/` and `resolved/builder/`. `resolved/builder/config/module-aliases.txt` is intentionally unchanged and contains no WLAN/GPS aliases.

For an authorized later application, set `SERIES` to this directory and run a check/apply pair for each patch in turn. For example, the first two steps are:

```bash
git -C "$KERNEL_SRC" apply --check "$SERIES/patches/kernel/0001-restore-r54-ccci-module-outputs.patch"
git -C "$KERNEL_SRC" apply "$SERIES/patches/kernel/0001-restore-r54-ccci-module-outputs.patch"
git -C "$KERNEL_SRC" apply --check "$SERIES/patches/kernel/0002-preserve-stock-wlan-gps-output-names.patch"
git -C "$KERNEL_SRC" apply "$SERIES/patches/kernel/0002-preserve-stock-wlan-gps-output-names.patch"
```

Continue with kernel patch 0003, then use the same check/apply sequence for builder patches 0001 and 0002 from `$BUILDER`. Each patch must be checked against the result of the preceding patch; running every `--check` against the same untouched tree is not a valid series check. To keep the source read-only, reproduce the validation in a temporary copy instead. Do not use a three-way apply to bypass the live-worktree context. None of these application commands was run remotely for this deliverable.

## CCCI scope and dependencies

`ccci_md_clk.c` and `ccci_rtc.c` are byte-identical to R54. Their Kbuild flags reuse the active `ccci_auxadc` compilation context.

The current `fsm/ccci_fsm_scp_c.c` is retained and linked as the composite output `ccci_fsm_scp.ko`, using the active `ccci_fsm` compilation context. This restores the **R54 userspace-visible module name and probe selection**, not the R54 SCP implementation. The R54 SCP source uses incompatible older FSM/IPI interfaces and cannot be dropped into the current CCCI core safely.

`config/module-dependencies.txt` records the R54 graph relationships:

- `ccci_md_clk.ko` and `ccci_rtc.ko` require `ccci_util_lib.ko`.
- `ccci_fsm_scp.ko` requires the R54 CCCI core/common providers, `scp.ko`, IPI/RPMSG/mailbox/clock/AFE providers, power/EMI providers, and `ccmni.ko`.

`ccci_cldma.ko` is deliberately not added.

## Deferred loading policy

`config/modules.deferred` contains nine names:

- Direct stock RC loading: `conninfra.ko`, `connfem.ko`, `bt_drv_6895.ko`, `wmt_chrdev_wifi.ko`, `wlan_drv_gen4m_6895.ko`, `gps_drv.ko`, `gps_pwr.ko`, and `gps_scp.ko`.
- `fmradio_drv_connac2x.ko`, which is absent from the R54 generic load list and depends on RC-managed `conninfra.ko`.

All nine files remain installed in vendor_dlkm. Generic `btif_drv.ko`, `connadp.ko`, and `connscp.ko` providers are not deferred. The builder computes the eager dependency closure and fails if it contains any deferred module, preventing an eager consumer from bypassing the exclusion through `modprobe`.

The existing AnyKernel3 directory/image layout and native firmware selection/payloads are untouched.

## Static validation performed

See `evidence/patch-application.txt`, `evidence/static-assertions.txt`, and `evidence/r54-deferred-analysis.txt`.

- All five patches passed sequential `git apply --check` and actual application to disposable **local** snapshots.
- Every resolved file matched the sequentially patched snapshot byte-for-byte.
- `bash -n` passed for the resolved builder shell files; Python `ast.parse` passed for `module_graph.py`.
- The resolved manifest has 319 source entries, with each restored/renamed name exactly once and no old WLAN/GPS names, `bluetooth.ko`, `rfkill.ko`, or `ccci_cldma.ko`.
- R54 stock generic loading has no direct or transitive path to any of the nine deferred modules. This is baseline evidence only, not a substitute for the future 7.3 graph.

## Not completed and not claimed

1. **No modem/RIL/IMS runtime compatibility claim.** The current CCCI/DPMAIF/IPC/SCP implementation and DTS are still the newer, unvalidated stack. A full R54 behavioral restoration requires a separate audited source/DTS port, including the active 7.3 API fixes; this series intentionally does not rebase that stack.
2. **No WLAN runtime support claim.** The active gen4m/cfg80211 and timer source issues in the audit remain. Only output naming and load policy are corrected here.
3. **No compile or artifact proof.** Actual `.ko` output, duplicate providers, `Module.symvers`, `modules.dep`, normal/recovery lists, module counts, and stock `insmod` targets must be inspected after a later authorized build. The 319-line manifest is not a successful module count.
4. **Deferred-symbol validation needs follow-up.** The existing `validate_symbols.sh` reads only generic load lists and therefore does not model stock RC triggers or check the deferred sequence. An RC-aware validation pass is still required; this series does not invent an unproven cross-script trigger order.
5. **Pre-existing audit items remain out of scope.** These include duplicate CCCI provider selection, the unproven `wlan_page_pool.ko` requirement, sensor behavior, native DTS/source pairing, and the remaining modem/WLAN API migrations. Do not bypass the new fatal seed or deferred-conflict checks to force a package.
