# Android 7.3 `shmem_file_setup()` VMA-flags migration

Remote source was inspected read-only at `/home/akali/Documents/RevenX-android18-7.3`.

## Required mt6895 fix

In `vendor/mediatek/kernel_modules/platform/mt6895/mali-kbase/csf/mali_kbase_csf.c`, change the third argument at both call sites:

- line 4269, `kbase_csf_doorbell_mapping_init()` (`"mali csf db"`)
- line 4334, `kbase_csf_setup_dummy_user_reg_page()` (`"mali csf user_reg"`)

Use exactly:

```c
mk_vma_flags(VMA_NORESERVE_BIT)
```

Thus, for example:

```c
filp = shmem_file_setup("mali csf db", MAX_LFS_FILESIZE,
			mk_vma_flags(VMA_NORESERVE_BIT));
```

Apply the same replacement to the `"mali csf user_reg"` call. A ready-to-apply two-site diff is in `mt6895-mali-kbase-shmem-vma-flags.patch`. No additional include is needed: `mk_vma_flags()` and `VMA_NORESERVE_BIT` are provided by the same MM header machinery that already made `VM_NORESERVE` visible.

## Why this preserves reservation semantics

`include/linux/shmem_fs.h:106` now takes `vma_flags_t`. `mm/shmem.c` tests `VMA_NORESERVE_BIT` with `vma_flags_test()` and then selects `SHMEM_F_NORESERVE`. The constructor above sets precisely that bit in the opaque VMA-flag bitmap, so it continues to suppress pre-accounting of the entire `MAX_LFS_FILESIZE` object. The same form is used by migrated in-tree callers, including `arch/x86/kernel/cpu/sgx/ioctl.c` and `mm/memfd.c`.

Do **not** replace the argument with `EMPTY_VMA_FLAGS`: that would re-enable whole-object reservation accounting and can turn these calls into `-ENOMEM`. Do not cast the old integer to `vma_flags_t`. `legacy_to_vma_flags(VM_NORESERVE)` would be a semantic bridge, but it is explicitly a temporary conversion helper and is not the preferred new-call syntax.

## Other affected copies

The two calls above are the entire affected set in the named mt6895 file. A complete tracked-tree scan found **32 legacy direct calls in 18 files**: these two plus 30 in alternate/duplicate Mali driver copies. See `legacy-call-sites.txt` for every path and line. Only variants selected by a build need changing for that build.

Notably, `vendor/mediatek/kernel_modules/gpu/gpu_mali/mali_avalon/a16w/drivers/gpu/arm/midgard/csf/mali_kbase_csf.c` is byte-for-byte identical to the named mt6895 file (but is a separate regular file) and has the same two calls at the same line numbers. The supplied patch intentionally touches only the named mt6895 target.
