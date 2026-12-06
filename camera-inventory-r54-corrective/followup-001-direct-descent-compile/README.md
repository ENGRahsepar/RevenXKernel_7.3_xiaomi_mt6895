# Camera inventory follow-up 001: direct-descent 7.3 compile corrections

This is a local-only follow-up to the integrated camera inventory series and its three direct descents in `drivers/misc/Makefile`. It addresses the real failures in `out/logs/kernel-011.log`; it does not alter those descents or restore the legacy `drivers/misc/mediatek/Makefile` parent.

No remote file or Git state was changed. No build, package, commit, push, flash, or runtime test was performed. All patches are based on the live current worktree at `revenx-main` HEAD `a2713e5ad9f62f09f8ba9c6f308ec317b3834cdf`, including unrelated live edits.

## Layout and application

- `pristine/`: the six live input files.
- `resolved/`: final sources after both patches.
- `patches/series`: repository-relative patch order.
- `evidence/`: the failure log, integrated direct descents, effective public headers, provider mirrors, and implementation signatures.
- `validation/`: sequential application and static consistency checks.

Apply after the already integrated camera inventory series, from the current repository root:

```bash
SERIES=/home/ubuntu/Projects/RevenX-android18-port/camera-inventory-r54-corrective/followup-001-direct-descent-compile
git -C "$KERNEL_SRC" apply --check "$SERIES/patches/0001-camera-fix-direct-descent-headers-and-prototypes.patch"
git -C "$KERNEL_SRC" apply "$SERIES/patches/0001-camera-fix-direct-descent-headers-and-prototypes.patch"
git -C "$KERNEL_SRC" apply --check "$SERIES/patches/0002-cameraisp-keep-legacy-prototype-warnings-nonfatal.patch"
git -C "$KERNEL_SRC" apply "$SERIES/patches/0002-cameraisp-keep-legacy-prototype-warnings-nonfatal.patch"
```

## 0001 — Restore public header context and real declarations

**Patch:** `patches/0001-camera-fix-direct-descent-headers-and-prototypes.patch`

### Include paths

`drivers/misc/mediatek/cameraisp/Makefile` gains only:

```text
subdir-ccflags-y += -I$(srctree)/include/mediatek
```

This cameraisp-local root resolves all of the following effective providers, including nested includes that would otherwise fail next:

| Consumer | Effective public header(s) below `include/mediatek` |
|---|---|
| FDVT, DIP, RSC, MFB, WPE, DPE60 | `linux/soc/mediatek/mtk-cmdq-ext.h`, directly or through `cmdq_helper_ext.h` |
| CMDQ header itself | `linux/mailbox/mtk-cmdq-mailbox-ext.h` |
| `camera_isp`, FDVT, MFB | `soc/mediatek/mmdvfs_v3.h` and `soc/mediatek/mmdvfs_public.h` |
| MMDVFS header itself | `linux/remoteproc/mtk_ccu.h` |
| `cam_qos` | `dt-bindings/interconnect/mtk,mmqos.h` |

`drivers/misc/mediatek/camera_mem/Makefile` gains only:

```text
ccflags-y += -I$(DEVICE_MODULES_PATH)/drivers/misc/mediatek/trusted_mem/public
```

This selects the existing in-tree public `trusted_mem_api.h`. It is SHA-256 identical to both the effective pinned `trusted-mem/public` copy and the `compat/stack-integrated-modules/trusted-mem/public` mirror. No provider implementation or substitute header is added.

### Prototypes

- `archcounter_timesync.c` now includes its own `archcounter_timesync.h`. That existing public header already declares all four exported functions, including `mtk_get_archcounter_time`; no duplicate declarations or implementation changes are introduced.
- RSC `engine_request.h` declares `set_ring_size()` and `init_frame()`.
- MFB `engine_request.h` declares the corresponding `mfb_set_ring_size()` and `mfb_init_frame()` latent failures.
- DPE60 `engine_request.h` declares `dpe_set_ring_size()` and `dpe_init_frame()` for the same reason.

Every added signature was checked against the actual implementation. The helpers retain their existing linkage and behavior; no no-op stubs, static conversions, exported-symbol changes, or UAPI edits are made.

The in-tree DPE Makefile still comments out ISP70, and the separate external ISP70 provider is untouched. Its source was reviewed but is deliberately outside this patch.

## 0002 — Keep unrelated legacy cameraisp prototype warnings non-fatal

**Patch:** `patches/0002-cameraisp-keep-legacy-prototype-warnings-nonfatal.patch`

A source-wide review of all restored camera objects found the same request-engine issue fixed above, plus many pre-existing legacy cameraisp callback/helper definitions without public prototypes. Mass-editing those functions or changing their linkage would be a separate invasive cleanup and would not preserve the current porting scope.

The cameraisp parent therefore adds:

```text
subdir-ccflags-y += -Wno-error=missing-prototypes
```

This exactly matches the existing pinned vendor parent policy. It is scoped only to `drivers/misc/mediatek/cameraisp`, and it is **not** `-Wno-missing-prototypes`: warnings remain visible in logs but no longer abort the direct in-tree build. The reported timesync and request-engine declarations are still fixed properly in 0001 rather than being hidden by this flag.

No compiler diagnostic is disabled globally, and no camera implementation, API migration, R54 behavior, or UAPI is changed.

## Static validation completed

- Both patches passed sequential `git apply --check` and application to a second pristine copy; the result matches `resolved/` byte-for-byte.
- Only six existing files are changed. No new headers, providers, source copies, or stubs exist.
- The failure signatures in `kernel-011.log` were checked against the corresponding corrections.
- All effective and nested MediaTek provider headers were located and saved as evidence.
- All three trusted-memory public copies are byte-identical.
- Every added request-engine declaration was matched to its implementation signature.
- ISP70, direct descents, object selections, staging files, and provider implementations remain untouched.

See `validation/patch-application.txt`, `validation/static-assertions.txt`, and `validation/live-source-check.txt`. These are source checks, not compilation results.

## Exact validation required after authorized application

The previous manifest/static checks were insufficient because no camera `.ko` was produced before the direct descents. A real kernel build is mandatory for this follow-up.

1. From the builder, run:

   ```bash
   ./build.sh check
   JOBS=8 ./build.sh kernel
   JOBS=8 ./build.sh modules
   JOBS=8 ./build.sh dtbs
   ./build.sh validate
   ```

   Use a fresh output or otherwise ensure stale objects cannot be mistaken for successful products. Do not treat an earlier failed log as validation.

2. Inspect the new kernel log. The five reported failure classes must be gone: timesync prototypes, request-engine prototypes, CMDQ header lookup, trusted-memory header lookup, and MMDVFS header lookup. Other legacy missing-prototype messages may remain as warnings under 0002, but there must be no cameraisp `-Werror=missing-prototypes` failure.

3. Verify the generated command files, not just the source Makefiles:

   - Cameraisp object `.cmd` files contain the effective `include/mediatek` root and `-Wno-error=missing-prototypes`.
   - `camera_mem/.camera_mem.o.cmd` contains `drivers/misc/mediatek/trusted_mem/public`.
   - Nested CMDQ mailbox, CCU, MMDVFS-public, and MMQOS binding includes resolve from that same provider root.

4. Require nonempty outputs for all ten restored in-tree modules:

   ```text
   $KERNEL_OUT/kernel/drivers/misc/mediatek/cam_timesync/archcounter_timesync.ko
   $KERNEL_OUT/kernel/drivers/misc/mediatek/camera_mem/camera_mem.ko
   $KERNEL_OUT/kernel/drivers/misc/mediatek/cameraisp/src/isp_6s/camera_isp.ko
   $KERNEL_OUT/kernel/drivers/misc/mediatek/cameraisp/src/isp_6s/cam_qos.ko
   $KERNEL_OUT/kernel/drivers/misc/mediatek/cameraisp/mfb/camera_mfb_isp6s.ko
   $KERNEL_OUT/kernel/drivers/misc/mediatek/cameraisp/wpe/isp_6s/camera_wpe_isp6s.ko
   $KERNEL_OUT/kernel/drivers/misc/mediatek/cameraisp/dpe/camera_dpe_isp60.ko
   $KERNEL_OUT/kernel/drivers/misc/mediatek/cameraisp/rsc/camera_rsc_isp60.ko
   $KERNEL_OUT/kernel/drivers/misc/mediatek/cameraisp/fdvt/camera_fdvt_isp51.ko
   $KERNEL_OUT/kernel/drivers/misc/mediatek/cameraisp/dip/isp_6s/camera_dip_isp6s.ko
   ```

   Do not substitute the separately built external `camera_dpe_isp70.ko` for DPE60.

5. Inspect in-tree modpost and `Module.symvers`, followed by external modpost. Resolve the four timesync exports, request-engine exports within each composite, trusted-memory users, CMDQ/MMDVFS/ICC/SMI providers, and native VCP-status users. Check both undefined and duplicate symbols. The two newly declared helpers per engine are not new exported interfaces and must not create new cross-module dependencies.

6. Confirm `modules.xaga` stages the exact ten in-tree outputs with providers before consumers in generated `modules.dep`. Then inspect the AnyKernel payload and normal/recovery load lists, run the combined in-tree/external symbol checker, and verify the five canonical R54 compatibility names remain one-load-only.

7. Runtime testing still requires legacy camera character-device creation, memory allocation, ISP/engine probing, VCP/IPI/IOMMU health, and camera HAL tests. Successful compilation and packaging alone do not establish hardware or R54 userspace compatibility.

There is no unresolved patch-preparation blocker. Compiler, modpost, package, and hardware results remain outstanding until the steps above are run.
