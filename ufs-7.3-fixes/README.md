# MT6895 UFS MediaTek Android 18 / Linux 7.3 migration

## Deliverables

- `ufs-mediatek.c`: resolved source copy.
- `ufs-mediatek-dbg.c`: resolved related debug source copy.
- `ufs-mediatek.h`: resolved companion header copy. The one-field header change is required to preserve per-host nested SCSI request blocking; it is not optional.
- `ufs-7.3-fixes.patch`: unified `a/`/`b/` patch for all three files, relative to the RevenX kernel root.
- `*.orig`: pristine inputs fetched from RevenX.
- `evidence/`: the R54 reference, 7.3 API references, and `vendor-modules-059.log`.

The patch addresses the ten diagnostics reported for `ufs-mediatek-dbg/ufs-mediatek.c` and the eighteen related diagnostics reported for `ufs-mediatek-dbg/ufs-mediatek-dbg.c` in `vendor-modules-060.log`. No remote files or Git state were changed, and no build was run.

## Exact changes and rationale

### 1. Replace the removed VCC-off quirk without shortening the hardware delay

`UFS_DEVICE_QUIRK_DELAY_AFTER_LPM` is removed from the all-device fixup. `UFS_DEVICE_QUIRK_DELAY_BEFORE_LPM` remains unchanged.

Linux 7.3 replaces the old conditional delay with `ufs_hba.vcc_off_delay_us`, applied whenever VCC is actually switched off and is not `always_on`. Its core default is 2000 us, while both the RevenX pre-7.3 core and the authoritative R54 implementation slept for 5000--5100 us under the removed quirk. The resolved driver therefore sets:

```text
hba->vcc_off_delay_us = 5000
```

in `ufs_mtk_fixup_dev_quirks()`. This deliberately preserves R54 behavior rather than silently reducing the delay to the 7.3 default.

For broken-VCC models, `always_on = true` now supplies the old suppression of the after-off delay, so the removed quirk test is dropped and only `UFS_DEVICE_QUIRK_DELAY_BEFORE_LPM` is cleared. This matches the 7.3 MediaTek API pattern while retaining the original regulator behavior.

### 2. Migrate both trace callbacks to the new command-based hook ABI

The 7.3 declarations of `android_vh_ufs_send_command` and `android_vh_ufs_compl_command` pass `struct scsi_cmnd *`, not `struct ufshcd_lrb *`. Merely removing `lrbp->cmd` would leave a runtime callback ABI mismatch that the void-pointer trace registration does not diagnose.

Both callbacks now accept `struct scsi_cmnd *cmd`, skip NULL and reserved device-management requests with `ufshcd_is_scsi_cmd()`, and recover the existing helper argument using `scsi_cmd_priv(cmd)`. This preserves the old `lrbp->cmd == NULL` filtering semantics; normal BTAG/RPMB handling is not stubbed or broadened to device-management commands.

### 3. Preserve nested SCSI request blocking with per-host storage

`ufs_hba.scsi_block_reqs_cnt` no longer exists, and `scsi_block_requests()` itself is still non-counting. Directly calling block/unblock would be wrong: `ufs_mtk_dynamic_clock_scaling()` blocks requests around `ufs_mtk_config_pwr_mode()`, which performs a nested block/unblock pair. A direct inner unblock could restart I/O before the outer operation finishes.

A new `atomic_t scsi_block_reqs_cnt` in `struct ufs_mtk_host` preserves the old reference counting independently for each UFS host (including multi-host systems). It is initialized in `ufs_mtk_init()` and used by the existing helpers without changing their control flow.

The related helpers in `ufs-mediatek-dbg.c` are migrated to this same field in this patch. Any other UFS MediaTek translation unit that still references `hba->scsi_block_reqs_cnt` must use this same host field in its respective migration so nested blocks remain balanced across subsystems.

### 4. Split power negotiation from final-parameter notification

The 7.3 core calls `ufs_hba_variant_ops.negotiate_pwr_mode` before `pwr_change_notify`; the latter now receives only the negotiated/final `struct ufs_pa_layer_attr`.

The old host-capability negotiation is moved intact into `ufs_mtk_negotiate_pwr_mode()`, registered as `.negotiate_pwr_mode`. `ufs_mtk_pre_pwr_change()` and `ufs_mtk_pwr_change_notify()` now consume only the final parameters. Auto-hibernate disable/restore, FASTAUTO handling, adaptation, and the vendor-specific `max_gear` initialization remain in the power-change path.

The explicit clock-scaling call uses `UFSHCD_PMC_POLICY_DONT_FORCE`, equivalent to the old normal `!hba->force_pmc` behavior. The 7.3 core's error-recovery path independently uses `UFSHCD_PMC_POLICY_FORCE` where required.

### 5. Replace fixed RTT field with the callback API

`.max_num_rtt = MTK_MAX_NUM_RTT` becomes `.get_hba_nortt = ufs_mtk_get_hba_nortt`, with the callback returning the same `MTK_MAX_NUM_RTT` value (2). Thus the MT6895 hardware limit is unchanged; no newer-platform dynamic RTT policy is imported into this vendor driver.

### 6. Migrate the related debug command-history probes

`ufs-mediatek-dbg.c` now includes `ufs_trace_types.h`, restoring the complete `enum ufs_trace_str_t` and the unchanged `UFS_CMD_*`/`UFS_TM_*` values without recreating trace events.

Its send/completion vendor hooks use the same command-based ABI as the main driver and retain their original device-management-only filtering. Device-command history takes the tag from the new `hba->dev_cmd.tag`; MCQ queue history follows the command request's `mq_hctx` to `hba->uhq[queue_num].id`, matching the 7.3 core's queue lookup without relying on the unexported MCQ helper. Normal command history replaces removed `hba->lrb[tag]` storage with `ufshcd_tag_to_cmd()` plus `scsi_cmd_priv()`, exactly as in the 7.3 core. The debug file's request-block helpers use the shared per-host counter described above.

## Remaining errors in vendor-modules-060.log

This patch intentionally does not modify unrelated files. The remaining diagnostics are:

- `ufs-mediatek-dbg/ufs-mediatek-mimic.c:88,94`: two old `hba->scsi_block_reqs_cnt` accesses. These should use the new `host->scsi_block_reqs_cnt` field, but that file was outside the requested main/debug scope.
- `ufs-mediatek-dbg/ufs-mediatek-sysfs.c:49-55`: seven `expected identifier` errors; these are a separate syntax/API migration and were not analyzed here.
- `mtk-slbc/slbc_trace.c:121`: one implicit `strncpy` declaration error, unrelated to UFS.

No claim is made that the entire vendor-modules build is error-free after this patch.

## Source identity and validation

- Authoritative reference branch: `17.0-r54`, HEAD `9598a04349e616806c487bc772b9ec61ebac25f7`.
- R54 `ufs-mediatek.c` SHA-256: `4988f885c1b57cc59792acf42bf42645785cf47fb569694830b0408af1113d24`.
- RevenX input `ufs-mediatek.c` SHA-256: `ff9518f2911613a2415bd1d3e2bfb4af867f16253059783358033caf679a933b`.
- RevenX input `ufs-mediatek.h` SHA-256: `31062d89913f5bfcc03c155b077725b398fd659e2241e3922d907e70f07b030d`.
- RevenX input `ufs-mediatek-dbg.c` SHA-256: `bd7fa6b9c42112f17b4696eb96f1f00f6bda7de978f619232fbc62d2cc3cd324`.
- `vendor-modules-060.log` SHA-256: `4763e34d2898b4da224d18f359d8cabe2ef2d0f3d4b0332a9f6b654d16940888`.
- The local pristine copies match the remote source hashes.
- Static checks confirm no remaining `UFS_DEVICE_QUIRK_DELAY_AFTER_LPM`, `lrbp->cmd`, `hba->scsi_block_reqs_cnt`, `.max_num_rtt`, `hba->lrb`, `lrbp->task_tag`, or `hba->dev_cmd_queue` in the resolved files.
- `git diff --no-index --check` reports no whitespace errors in any resolved file.
- Patch application/reconstruction was checked locally; this was not a compile or build.

To apply in a separate writable RevenX checkout:

```sh
patch -p1 < /home/ubuntu/Projects/RevenX-android18-port/ufs-7.3-fixes/ufs-7.3-fixes.patch
```
