# Validation record

## Performed locally (source-only)

- Read the complete native/R54 main probe, module init, remove, and exit paths.
- Inspected all native VCP exception, logger, notifier, workqueue, timer, mailbox, IPI, IRQ, and reserved-memory registrations used by those paths.
- Inspected the 7.3 `mtk_mbox_probe()`, `mtk_ipi_device_register()`, pin unregister, and rpmsg-mbox ownership implementations. This established that mailbox IRQs are non-devm, WDT/reserved IRQs are devm, and IPI-device teardown was previously absent.
- Confirmed `timer_delete_sync()` exists in the 7.3 API.
- `git diff --no-index --check pristine resolved`: no whitespace errors.
- `git apply --check` on a second pristine copy: passed.
- Applied the patch to that copy: passed.
- `diff -qr resolved validation/applied`: no differences.
- Static assertions passed for:
  - exactly six intended changed source files;
  - removal of `native_probe_ready`, the self-module-reference, and the retained-failed-owner path;
  - probe-owned late initialization and cleanup on every nonzero probe return;
  - main-driver registration after all five I/O drivers;
  - explicit `-EPROBE_DEFER` handoff and synchronous `startup_error` propagation;
  - success-only callback publication and teardown clearing;
  - preserved mailbox ownership initialization and devm WDT/reserved IRQ handling;
  - explicit non-devm mailbox IRQ teardown;
  - IPI/rpmsg teardown and registration-error unwinding;
  - `vfree()` for mailbox vmalloc allocations;
  - byte-identical `native_board_profile.h`;
  - no codec, UAPI, DTS, profile, or firmware changes in the patch.

The assertion output is in `validation/static-checks.txt`.

## Not performed (required by task constraints)

- No local or remote build.
- No modpost/linker execution.
- No remote file or git-state modification.
- No commit or push.
- No device boot, probe, fault injection, codec, suspend/resume, or hardware test.

Consequently, compiler diagnostics, symbol closure, deferred-probe timing, allocation-failure cleanup under fault injection, and runtime READY/IPI/IOMMU behavior remain validation blockers. See `README.md` for the exact required test matrix.
