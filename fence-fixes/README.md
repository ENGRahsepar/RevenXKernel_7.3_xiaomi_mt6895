# RevenX Android 7.3 GED dma-fence fixes

Source was inspected read-only on `akali@engrahsepar` in
`/home/akali/Documents/RevenX-android18-7.3`, branch
`revenx-android18-7.3`, HEAD `eaac4876147cd96c7f718da066afee23c4ed3402`.
The target working-tree file was byte-identical to its HEAD blob.

The authoritative working 5.10 comparison was branch `17.0-r54` (Linux
5.10.274), commit `9598a04349e616806c487bc772b9ec61ebac25f7`. The Android
7.3 target is byte-identical to that branch's
`drivers/gpu/mediatek/ged612/src/ged_sync.c`; both have SHA-256
`28accdf2e53fc86db15d12ed0958cd7fe9bfde5965cf4bc34a60852c0291e1fa`.
Thus this is a narrow API migration of the working GED612 implementation,
not a replacement with the different legacy `ged` implementation.

## Delivered files

- `android18-7.3-ged-sync-dma-fence-fixes.patch` — unified diff against the
  pristine target; apply from the kernel root with `patch -p1` or `git apply`.
- `vendor/mediatek/kernel_modules/platform/mt6895/ged/src/ged_sync.c` —
  complete resolved copy.

## Exact 7.3 API changes and fixes

The conversions match the already-migrated 7.3 implementation in
`drivers/dma-buf/sw_sync.c` and `drivers/dma-buf/sync_debug.h`.

### 1. Recover the timeline from the external fence lock

The old 5.10 `struct dma_fence` had `spinlock_t *lock`. The exact 7.3
`include/linux/dma-fence.h` instead has a union of `extern_lock` and
`inline_lock`. Change `fence_parent()` to:

```c
return container_of(fence->extern_lock, struct sync_timeline, lock);
```

This is valid because every `sync_pt` is still initialized with
`dma_fence_init(..., &obj->lock, ...)`. The 7.3 core stores that non-NULL
pointer in `fence->extern_lock`. It is also exactly how the current 7.3
`dma_fence_parent()` in `drivers/dma-buf/sync_debug.h` recovers its timeline.

Do not pass `NULL` to `dma_fence_init()`, add a dummy `lock` member, or use an
unrelated per-fence lock. `obj->lock` really protects the timeline value,
RB-tree, and active-point list, and the parent recovery depends on this shared
lock pointer.

### 2. Lock through the 7.3 fence accessors

In `timeline_fence_release()`, replace the two removed-member accesses with:

```c
dma_fence_lock_irqsave(fence, flags);
/* existing list/tree removal, unchanged */
dma_fence_unlock_irqrestore(fence, flags);
```

The macros resolve `dma_fence_spinlock(fence)` to `extern_lock` for these
fences, so this performs the same IRQ-save locking on `obj->lock`; it is not a
stub or a new locking scheme.

### 3. Pass the fence to `__dma_fence_is_later()`

The 5.10 signature was:

```c
__dma_fence_is_later(u64 f1, u64 f2, const struct dma_fence_ops *ops)
```

The exact 7.3 signature is:

```c
__dma_fence_is_later(struct dma_fence *fence, u64 f1, u64 f2)
```

Accordingly, `timeline_fence_signaled()` now uses:

```c
return !__dma_fence_is_later(fence, fence->seqno, parent->value);
```

This preserves the old 32-bit wraparound comparison. The old GED ops did not
set `use_64bit_seqno`; the resolved code still calls `dma_fence_init()`, not
`dma_fence_init64()`, so `DMA_FENCE_FLAG_SEQNO64_BIT` remains clear. Replacing
this helper with a plain integer comparison would not be equivalent.

### 4. Remove the deleted debug-format operations

Delete `timeline_fence_value_str()`,
`timeline_fence_timeline_value_str()`, and their `.fence_value_str` /
`.timeline_value_str` initializers. Those members no longer exist in the exact
7.3 `struct dma_fence_ops`, and there are no remaining consumers under
`drivers/dma-buf` or `include/linux`. These callbacks only formatted debug
values; removing them does not change fence signaling, waiting, timeline
increments, or ioctl results. Do not add no-op callbacks or alter the shared
header to recreate the removed API.

## Deliberately unchanged behavior

The existing `.enable_signaling` and `.wait = dma_fence_default_wait` entries
remain valid in the exact 7.3 header and are retained to keep this port narrow.
The patch does not import unrelated `sw_sync` deadline, debug, allocation, or
signaling-list changes. Timeline ownership/refcounting, sequence-number
comparison, list/tree operations, error signaling with `-ENOENT`, duplicate
point handling, and all ioctl return paths remain unchanged.

## Validation

- The patch applies to the pristine target with
  `git apply --check --whitespace=error-all`.
- Applying it locally reproduces the complete resolved copy byte-for-byte.
- No `fence->lock`, old three-argument `__dma_fence_is_later()` call, or
  removed value-string operation remains in the resolved file.
- Only the required API conversions above differ from the pristine working
  5.10/7.3 source.
- No remote build was run, and no remote files or git state were modified.
