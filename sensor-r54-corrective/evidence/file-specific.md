# File-specific evidence and scope

## Active source selection

Current `vendor/mediatek/kernel_modules/platform/mt6895/sensorhub/Kbuild` selects `sensorhub.o` and lists both `ready.o` and `transceiver.o` in `sensorhub-y`; its final device selection is `obj-m := sensorhub.o`. R54 `drivers/misc/mediatek/sensor/2.0/sensorhub/Makefile` lists the same objects under `CONFIG_MTK_SENSORHUB`. Thus these are the active source files, not dormant in-tree test copies.

The complete R54-to-current target diffs are saved as:

- `r54-to-current-transceiver.c.diff`: only the flexible-array spelling, the three removed wakeup types, and the added self-pin differ.
- `r54-to-current-ready.c.diff`: only the diagnostic module parameter/include and replacement of the R54 reset action differ.

These diffs establish that a narrow restoration is sufficient; a wholesale R54 file/driver import is unnecessary.

## `transceiver.c`

### Wakeup handling

R54 `transceiver_wakeup_check()` ends its `DATA_ACTION` condition with:

```c
sensor_type == SENSOR_TYPE_FLAT ||
sensor_type == SENSOR_TYPE_FOD ||
sensor_type == SENSOR_TYPE_AOD ||
sensor_type == SENSOR_TYPE_NONUI))
```

Current ends that condition immediately after `SENSOR_TYPE_FLAT`. The corrective restores only the three missing disjuncts. `transceiver_report()` still calls the same check and still uses the existing `__pm_wakeup_event(dev->wakeup_src, 250)` before `manager->report()`. No new wakeup source, timeout, sensor ID, or userspace policy is invented.

Current `hf-manager/hf_sensor_type.h` defines all three identifiers at the same lines as R54's core header. The saved complete header diff shows that the only current/R54 header difference is removal of later `ID_TRAFFIC_DETECT` and `ID_BASEMENT_DETECT` IDs, after the sensor-type values used here; this patch does not alter that unrelated header difference.

### Permanent module self-pin

Current successful `transceiver_init()` adds:

```c
/* Published SCP callbacks and worker threads retain this diagnostic owner. */
__module_get(THIS_MODULE);
```

There is no corresponding `module_put()` in the active sensorhub sources. This increments the module's own reference count after successful initialization and prevents normal unload; adding a put only in `module_exit` would not make that permanent pin a useful lifetime mechanism because exit cannot be reached through ordinary ref-counted unload while the pin remains held.

R54 has no such pin. The corrective removes the two added lines and preserves the existing native teardown: notify/share-memory handler unregistration, kthread stop, PM notifier removal, READY teardown, sensor communication teardown, HF device unregistration, and wakeup-source cleanup. No new callback ownership design is guessed.

### Retained 7.3 source migration

The current flexible-array member `uint8_t data[] __aligned(4);` is retained. Static validation substitutes only this spelling with R54's `uint8_t data[0] __aligned(4);` in memory and then obtains byte-for-byte equality with the complete R54 transceiver. Therefore no other current transceiver difference is hidden by the patch.

## `ready.c`

R54 `sensor_rescure_work_fn()` retains the existing lock and condition and executes:

```c
if (scp_platform_ready && !scp_sensor_ready) {
	pr_alert("rescure sensor by scp reset due to no ready ack\n");
	scp_wdt_reset(0);
}
```

Current instead sets `readiness_timed_out` and logs that the shared SCP is left running. The corrective restores the exact R54 two-line action and removes the diagnostic variable, read-only module parameter/description, and the include needed only for that parameter. The five-second `queue_delayed_work()` delay, successful-READY cancellation, SCP stop handling, and all notifier logic remain unchanged.

This is not a new reset policy: it is the working R54 action under the same condition and delay. The resolved complete file is byte-identical to R54.

## Native SCP/SSPM boundary

`evidence/native-scp-reset.txt` records the active `scp.ko` selection and exact native provider evidence:

- active `scp-y` includes `scp_helper.o`;
- `scp.h` declares `scp_wdt_reset(int cpu_id)`;
- active `scp_feature_define.h` sets `SCP_RECOVERY_SUPPORT` to `1`;
- active `scp_helper.c` defines and exports `scp_wdt_reset`;
- the complete active current function, from definition through `EXPORT_SYMBOL`, has the same SHA-256 as R54;
- CPU ID `0` follows the native core-0 paths (`scp_do_wdt_set(0)` for the secure-dump case or `R_CORE0_WDT_CFG` otherwise), exactly as in R54.

No SCP or SSPM source is modified, copied, or replaced. Existing unrelated uncommitted `scp_excep.c`, `scp_logger.c`, and `sspm_timesync.c` work remains outside this patch. No firmware, SSPM reset behavior, IPI payload, timesync layout, or shared-memory policy is changed.

## Validation boundary

Validation is static/source-only. Forward and reverse patch checks and exact resolved-copy comparisons passed. No compiler, build, module load, device reset, or runtime sensor test was performed. Runtime validation still needs to confirm FOD/AOD/NONUI wakeups and intentional READY-timeout recovery without regressing native SCP/SSPM operation.
