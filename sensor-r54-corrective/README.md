# RevenX 7.3 xaga sensorhub corrective against working R54

This directory contains a **minimal, read-only, unbuilt corrective candidate** for the active MT6895 `sensorhub.ko` sources. It restores three working 5.10.274/R54 behaviors without replacing the 7.3 driver stack:

1. `SENSOR_TYPE_FOD`, `SENSOR_TYPE_AOD`, and `SENSOR_TYPE_NONUI` again request the existing 250 ms wakeup for `DATA_ACTION` reports.
2. The existing five-second sensor READY timeout again executes `scp_wdt_reset(0)` when the SCP is ready but the sensor READY acknowledgement is absent.
3. The permanent `__module_get(THIS_MODULE)` self-pin and its diagnostic comment are removed. No replacement pin or changed callback policy is introduced.

The patch touches exactly two files and contains **6 insertions and 9 deletions**. No remote file or Git state was changed. No compilation, device test, commit, or push was performed.

## Source provenance

- Working baseline: `/home/akali/Documents/Default Project/android_kernel_xiaomi_mt6895`
  - branch `17.0-r54`
  - commit `9598a04349e616806c487bc772b9ec61ebac25f7`
  - Linux 5.10.274
- Current source: `/home/akali/Documents/RevenX-android18-7.3`
  - branch `revenx-main`
  - commit `34544faf82043ffb7c5cd33bc25146008f38770a`
  - Linux 7.3.0
  - comparison used the live worktree, not only HEAD

Both current target files had empty status, staged diff, and unstaged diff at final capture. The many unrelated worktree modifications, including existing SCP/SSPM work, are recorded in `evidence/remote-provenance.txt` and are not included in this corrective.

## Artifacts

- `sensor-r54-corrective.patch` — two-file patch against the captured current worktree.
- `resolved/` — complete post-patch copies of `transceiver.c` and `ready.c` at their repository-relative paths.
- `current/` — exact current target snapshots plus the active sensorhub `Kbuild`.
- `r54/` — corresponding working R54 target sources and sensorhub `Makefile`.
- `evidence/r54-to-current-*.diff` — complete baseline-to-current differences for both targets and the relevant sensor-type header.
- `evidence/file-specific.md` — per-change rationale and preservation boundaries.
- `evidence/native-scp-reset.txt` — active module selection, reset declaration/provider, configuration, exact function bodies, and matching current/R54 function-stream hash.
- `evidence/static-validation.txt` — source-level invariants and exact R54 equivalence checks.
- `evidence/patch-dry-run.txt` — forward/reverse `git apply --check` and `patch --dry-run` results.
- `evidence/local-apply-result.txt` — actual temporary local application and byte-comparison with resolved copies.
- `evidence/remote-git-apply-check.txt` — final read-only remote application check, HEAD/branch, and target hashes.
- `evidence/snapshot-hash-check.txt` — final remote hashes checked against all six local source/Kbuild captures.
- `evidence/patch-stat.txt`, `evidence/resolved-sha256.txt` — patch accounting and result hashes.

## Exact restoration and preservation

- Resolved `ready.c` is **byte-identical** to working R54 `ready.c`. The diagnostic-only `readiness_timed_out` module parameter, its now-unneeded `<linux/module.h>` include, and the no-reset log path are removed with the recovery restoration.
- Resolved `transceiver.c` differs from working R54 **only** in retaining the current `uint8_t data[] __aligned(4);` flexible-array spelling instead of R54's zero-length `data[0]`. All other current transceiver code is returned to R54 exactly.
- The native SCP reset provider is not replaced or stubbed. Active `scp_helper.c` exports `scp_wdt_reset(int)`, has `SCP_RECOVERY_SUPPORT=1`, and its complete reset function stream is byte-identical to R54 (SHA-256 `0f3097d31c7725798727a1fb60a8a151e72ab9daefb501f6ddd287dc229ca28d`). Argument `0` therefore follows the existing native core-0 reset path.
- Existing READY notification/cancellation logic, timeout duration, sensor IPI/shared-memory/timesync code, module init/exit teardown, callback unregistration, and worker shutdown are unchanged.
- No SCP, SSPM, firmware, DTS, Kbuild, manifest, module-order, or unrelated API-migration file is patched.

See `evidence/file-specific.md` for the narrow rationale. This is a source corrective, not a claim of runtime sensor validation.

## Review/application

From the current repository root, after confirming that the target files still match the captured hashes:

```sh
git apply --check /home/ubuntu/Projects/RevenX-android18-port/sensor-r54-corrective/sensor-r54-corrective.patch
```

The patch passed forward application checks against `current/`, reverse checks against `resolved/`, and an actual local temporary application whose two results were byte-identical to `resolved/`. It was also checked remotely with `git apply --check` only; nothing was applied remotely.

## Integration compile result

The two resolved files were subsequently applied to the integration source. `sensorhub/sensorhub.o` linked in `vendor-modules-083.log` with `JOBS=8`. This establishes compilation of the restored FOD/AOD/NONUI wakeups and READY reset path only. Sensor enumeration, wakeup delivery, READY-timeout recovery, FOD behavior, and suspend/resume still require device validation.
