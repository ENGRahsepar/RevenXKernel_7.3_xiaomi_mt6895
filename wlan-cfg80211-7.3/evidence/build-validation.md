# Build and patch validation record

## Isolation

Validation used a disposable remote source copy created by `mktemp`; its path is recorded in `remote-validation-path.txt`. The copy excluded `.git` and `out`, then received a separate copy of the existing `out/kernel` for configuration/generated inputs. No main-worktree source or git state was changed. Final compiled active sources were hash-compared with the local resolved files and are identical. The disposable copy was removed after logs were captured; `main-remote-unchanged.diff` is empty, confirming that all audited main-worktree files retained their original hashes.

The normal script was invoked as required with `JOBS=8 ./build.sh check`. It returned 2 because this `build.sh` has no `check` target:

```text
Usage: ./build.sh [config|prepare|kernel|modules|dtbs|all]
```

See `build-logs/build-check.txt`.

## Patch validation

For both final patches:

- `patch --dry-run` succeeded against the pristine snapshots.
- `git apply --check --whitespace=error` succeeded.
- Actual application to a fresh disposable local tree succeeded.
- Every applied file matches the corresponding resolved copy byte-for-byte.
- Every changed platform file matches its canonical counterpart byte-for-byte.

Logs: `patch-0001-dry-run.txt`, `patch-0002-dry-run.txt`, `patch-0001-apply.txt`, and `patch-0002-apply.txt`. Patch hashes are in `final-patch-sha256.txt`.

## Object compilation

The build used the same essential toolchain variables as `build.sh`, including `ARCH=arm64`, `LLVM=1`, `LLVM_IAS=1`, the xaga module include paths, and `make -j8`. Instead of building every unrelated vendor module, the following changed objects were built directly:

```text
os/linux/gl_cfg80211.o
os/linux/gl_p2p_cfg80211.o
os/linux/gl_init.o
os/linux/gl_kal.o
nic/nic_tx.o
os/linux/hif/common/hal_pdma.o
```

Two source configurations passed:

1. **Default:** the active Kbuild flags, with control port and TX-data-delay disabled.
2. **Coverage:** `CFG_SUPPORT_CONTROL_PORT_OVER_NL80211=1`, `CFG_SUPPORT_TX_DATA_DELAY=1`, and `CFG_SUPPORT_BCN_PROT=1`.

The latter compiles the new value-cookie/xarray handoff, unload drain, beacon-key callback, and active hrtimer setup. Both logs end successfully with all six objects built and no cfg80211 prototype errors:

- `build-logs/gen4m-target-objects-default-shim.txt` — return code 0.
- `build-logs/gen4m-target-objects-coverage-shim.txt` — return code 0.
- `build-logs/coverage-flags.txt` — exact coverage flags.

### Validation-only compatibility measures

These measures are not in the final patches:

- `LD=ld.bfd`, `HOSTLD=ld.bfd`, `AR=ar`, `HOSTAR=ar`, and `KBUILD_HOSTLDFLAGS=-fuse-ld=bfd` worked around absent host `ld.lld`/`llvm-ar` tools for object compilation.
- `KCFLAGS=-Wno-error=missing-prototypes` retained the driver's legacy missing-prototype diagnostics as warnings rather than fatal errors. They were not treated as proof of API correctness.
- `KCFLAGS` also included `-include .../validation-strncpy-shim.h`. That header only declares the removed kernel `strncpy()` so the changed translation units can be type-checked. It is not a source fix, does not restore an implementation, and cannot support a final link. The declaration used is preserved in `validation-strncpy-shim.h`.

No implicit-function diagnostic was suppressed. The final AP-settings fix was compiled into the source before the successful runs.

## Remaining full-build blockers (not hidden)

A full normal `modules_prepare` did not complete in this environment:

- `ld.lld` was initially unavailable; `llvm-ar` was also unavailable in the host tools path.
- `scripts/gendwarfksyms/gendwarfksyms.h` includes missing host dependency `dwarf.h`.

Evidence:

- `build-logs/modules-prepare.txt`
- `build-logs/modules-prepare-bfd.txt`
- `build-logs/modules-prepare-bfd-hostld.txt`

A whole-gen4m build also encounters pre-existing source issues outside this migration:

- many legacy missing-prototype diagnostics are fatal under the current flags;
- multiple sources still call the kernel's removed `strncpy()` API. `Documentation/process/deprecated.rst` in this tree states that `strncpy()` has been removed; a declaration-only validation shim is not a linkable replacement.

The initial full/target build logs retain these failures rather than hiding them:

- `build-logs/gen4m-default-build.txt`
- `build-logs/gen4m-target-objects-default.txt`

The same initial target build exposed the removed AP fields `ht_required`, `vht_required`, `he_required`, and `sae_h2e_required`. The final patch addresses those diagnostics-only reads as described in `cfg80211-api.md`; they are absent from the successful post-fix logs.

Therefore the result is **validated final source patches plus successful changed-object compilation**, not a completed `wlan_drv_gen4m_6895.ko`, full vendor build, package, boot, or hardware validation. No broader `strncpy` or missing-prototype migration was folded into this narrow cfg80211 patch set.
