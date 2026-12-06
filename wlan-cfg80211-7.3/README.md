# xaga gen4m Linux 7.3 cfg80211 migration

This directory contains a narrow migration for the active MT6895 gen4m driver and its byte-identical canonical counterpart. The main remote worktree and git state were not modified. No commits or pushes were made.

## Final patches

Apply from the kernel source root, in order:

```sh
patch -p1 < 0001-gen4m-cfg80211-7.3.patch
patch -p1 < 0002-gen4m-hal-pdma-hrtimer-legacy.patch
```

SHA-256:

```text
d2c62dc7c84b7c0dbb6f809b4a425d5596ea981aae74c77fdc71bbd225308813  0001-gen4m-cfg80211-7.3.patch
221323f944089c1ee9c8600ed07c516d8bb8be99bb7da4ed0b01cc62aa4eb408  0002-gen4m-hal-pdma-hrtimer-legacy.patch
```

`resolved/` contains the complete post-patch copies of every changed file. `original/` contains the read-only pre-patch snapshots. Both platform and canonical resolved copies are synchronized.

## Validated result

- Final patches pass `patch --dry-run` and `git apply --check --whitespace=error`.
- Freshly applied files match `resolved/` byte-for-byte; platform and canonical files are identical for every changed path.
- Static checks pass for all 7.3 signatures, unchanged ROC/management-TX pointer cookies, full-width control-port storage, cleanup, hrtimer branches, and canonical synchronization (`evidence/static-validation.txt`, 33 checks).
- Six modified C objects compiled with `JOBS=8` in both the default and extended coverage configurations:
  - `os/linux/gl_cfg80211.o`
  - `os/linux/gl_p2p_cfg80211.o`
  - `os/linux/gl_init.o`
  - `os/linux/gl_kal.o`
  - `nic/nic_tx.o`
  - `os/linux/hif/common/hal_pdma.o`
- Coverage enabled control port, TX-data-delay hrtimer, and beacon-protection paths. The compiled active sources are byte-identical to the final resolved sources (`evidence/local-final-source-sha256.txt` and `evidence/remote-compiled-source-sha256.txt`).

This is a **source and target-object validation**, not a completed vendor-module link or hardware test. Full build blockers and the validation-only compatibility measures are documented precisely in `evidence/build-validation.md`.

## Important behavior decisions

- ROC and management TX retain `u64 *cookie`; the incorrect reference conversion to value cookies was not applied.
- Control-port TX uses the caller's full 64-bit cookie. A separate 32-bit token is only an xarray key and is never reported as the cookie.
- Non-NULL ROC `rx_addr` is rejected because filtering is neither implemented nor advertised.
- Radar `link_id` reaches link-aware P2P role selection.
- The active 7.3 hrtimer branch was already correct; the malformed pre-6.15 branch now uses `hrtimer_init()`.

See:

- `evidence/cfg80211-api.md` — exact contracts and migration decisions.
- `evidence/control-port-cookie-review.md` — representation and lifetime/error/unload analysis.
- `evidence/build-validation.md` — commands, successful object checks, and remaining build blockers.
- `evidence/build-logs/` — captured logs from the disposable remote copy.
