# Native VCP probe-deferral and startup-error corrective patch

This directory contains a local-only corrective patch for the native VCP P0 finding in `camera-fingerprint-codec-audit.md`.

- Current repository: `/home/akali/Documents/RevenX-android18-7.3`
- Current HEAD: `a2713e5ad9f62f09f8ba9c6f308ec317b3834cdf` (the live worktree source was copied)
- R54 reference: `/home/akali/Documents/Default Project/android_kernel_xiaomi_mt6895`
- R54 HEAD: `9598a04349e616806c487bc772b9ec61ebac25f7`
- Patch: `patches/0001-native-vcp-probe-init-error-cleanup.patch`
- Apply from the 7.3 repository top level with `git apply`.

No remote file or git state was changed. No build, commit, push, firmware change, or device test was performed.

## Layout

- `pristine/`: copies of the live 7.3 sources used as patch input.
- `resolved/`: the patched sources.
- `r54-reference/`: the R54 VCP directory used for the startup-flow and hardware-baseline comparison.
- `patches/`: repository-relative patch and one-entry series file.
- `validation/applied/`: a second pristine copy with the patch applied locally; it is identical to `resolved/`.

## Why deleting only the gate is unsafe

`platform_driver_register()` does not report a deferred or failed device probe as a registration error. The old `native_probe_ready` check therefore rejected normal `-EPROBE_DEFER` ordering and returned module-init success without starting the provider. Simply deleting that check would make `vcp_init()` continue immediately through workqueue, IPI, logger, and feature initialization even though `vcp_device_probe()` had not created the mailbox/IPI device.

The patch moves the feature-start phase to the end of the successful main-device probe. The five VCP I/O drivers are registered before the main driver. This is the later probe handshake: a deferred probe performs feature initialization only after its resources and IPI device exist. There is no workqueue retry, polling loop, synthetic firmware request, or new firmware contract.

`vcp_helper_fp` is no longer published at module-entry time. It is published only after the complete probe/feature start succeeds, and is cleared before teardown. `driver_init_done` follows the same ownership. The old self-module-reference/`__module_get()` permanent-failure ownership is removed.

## Exact startup and failure behavior

### Driver registration

Every `platform_driver_register()` return is captured and returned. Already registered drivers are removed in reverse order, timers are stopped, and `startup_error` receives the real negative error. Registering the main driver last also ensures that a later deferred probe sees all I/O drivers.

After main-driver registration:

- No matching main-device probe attempt: unregister everything and return `-ENODEV`.
- Synchronous probe/feature failure: unregister everything and return the exact `startup_error`.
- `-EPROBE_DEFER`: retain the registered drivers and return only the successful driver-registration result. The normal driver-core deferred-probe mechanism owns the later attempt.
- DT `vcp-support == 0`: retain the existing intentional bypass behavior; no native provider is published.
- Successful synchronous probe: return success only with `driver_init_done=true` and the callback table published.

A failure during a later deferred probe cannot retroactively change the already completed module-registration return. That probe returns the real error, records it in `startup_error`, performs complete cleanup, and leaves the provider unpublished (`driver_init_done=false`, `vcp_fp=NULL`). No success is returned by the failed probe and no automatic retry beyond normal `-EPROBE_DEFER` handling is invented.

### Main probe and resource errors

The probe wrapper records the actual return and calls the same cleanup used by remove/exit for every nonzero result, including `-EPROBE_DEFER`.

- Mailbox DT shape/count errors return `-ENODEV`; mailbox-table OF read failures return their actual negative error.
- Mailbox info/send/receive/legacy-message allocation failures return `-ENOMEM`.
- `mtk_mbox_probe()` failures return its actual error; a missing valid mailbox IRQ returns `-ENODEV` when the provider supplied no error.
- `mtk_ipi_device_register()` failures return their actual error. Its own partial channel/endpoint/rpmsg allocations are now unwound.
- Reserved-memory OF reads return their actual error; DMA/ioremap allocation failures return `-ENOMEM`; DMA configuration errors are preserved.
- Clock errors return `PTR_ERR()`, preserving `-EPROBE_DEFER` and supplier errors.
- VCP, logger, and recovery workqueue allocation failures return `-ENOMEM`.
- Exception and logger buffer allocation failures return `-ENOMEM`.
- READY/error/logger IPI callback registration returns its real negative error; an unexpected positive IPI error is normalized to `-EIO`, never returned as probe success.
- PM-notifier and misc/sysfs registration failures return their actual errors rather than being logged and overwritten.
- A positive `params_to_vcp()` result is normalized to `-EIO`; a negative result is preserved.

Recovery ioremap failures are checked only when the corresponding map size is nonzero. This preserves the native configuration's existing zero-sized maps while still exposing real allocation failures.

## Cleanup and callback ownership

Initialization state bits unwind only resources actually acquired. Failure and normal remove/exit share the same reverse cleanup:

1. Stop READY timers and unpublish the provider.
2. Destroy recovery work and unmap recovery mappings.
3. Unregister the logger IPI callback, free logger storage, and destroy logger work.
4. Remove the misc device/sysfs files and unregister the PM notifier.
5. Unregister every successfully registered READY/error IPI callback.
6. Free all exception buffers and destroy VCP work.
7. Disable/free every successfully acquired non-devm mailbox IRQ and destroy the rpmsg/IPI device, endpoints, channels, and table.
8. Free legacy buffers and mailbox tables with `vfree()`, clear all aliases/counts, and free reserved DMA/memory mappings.
9. Clear I/O-device pointers and disable wake state for the devm WDT/reserved IRQs. Those two IRQs remain devm-owned and are not manually freed.

The new `mtk_ipi_device_unregister()` is required for safe real error returns after `mtk_ipi_device_register()`: the existing API otherwise leaves the rpmsg device, endpoints, channel information, and IPI table resident. Its registration error paths now use the same teardown. Native VCP quiesces callbacks and mailbox IRQs before freeing the underlying mailbox tables. Successful IPI registration behavior and the native GPUEB/VCP/SSPM profile are unchanged; no other provider is switched to the new teardown.

## Deliberately preserved 7.3/native behavior

- `vcp_mbox_info[i].enable = 0` remains before `mtk_mbox_probe()`; the 7.3 mailbox provider sets ownership only after successful IRQ setup.
- The 7.3 devm WDT/reserved IRQ conversion and void platform-remove callbacks remain.
- Native board-profile send/receive/memory tables, including `VENC_MEM_ID=0x8000`, are untouched.
- Hyphenated native DT property reads are untouched; DT-spelling compatibility belongs to a separate change.
- READY image-size validation and the existing READY/workqueue handshake are retained.
- No GPUEB/VCP/SSPM firmware, DTS, reserved-memory profile, codec state machine, codec Kbuild, or codec UAPI file is changed.

## Remaining validation / blockers

Source applicability and structural checks are complete, but compilation and runtime correctness are not claimed. The following remain required:

1. Build the IPI core and the native profile's `vcp.ko`; run modpost and verify `mtk_ipi_device_unregister` is exported and resolved, with no new undefined symbols.
2. Force main-probe deferral through a real clock/mailbox supplier. Confirm module registration does not generate the old false `-ENODEV`, no provider is published early, and the later probe performs feature initialization exactly once.
3. Fault-inject mailbox/rpmsg/IPI/workqueue/buffer/PM/sysfs failures at each stage. Verify the exact error, absence of `/dev/vcp` after teardown, no rpmsg child/endpoints, no registered PM/IPI callbacks, no pending timers/work, and no mailbox IRQ or DMA leaks.
4. Repeat failure injection during the later deferred probe and verify the probe returns the error, `startup_error` records it, and native feature callbacks remain unavailable.
5. Exercise decoder/encoder IPI and READY handshake, IOMMU mappings, suspend/resume, reset/recovery, and module removal after all consumers are stopped. Codec state/UAPI behavior is owned by the separate corrective series.
6. Check KASAN/KCSAN/lockdep and IRQ/rpmsg teardown during unbind/rebind and module removal. No hardware result is asserted by this source-only patch.

The only current blockers are the deliberately unrun build, modpost, fault-injection, and hardware validations above; there is no known source-merge blocker in the patch.
