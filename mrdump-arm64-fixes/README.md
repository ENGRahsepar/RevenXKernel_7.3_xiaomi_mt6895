# MT6895 mrdump arm64 fixes for Android 18 / Linux 7.3

Read-only analysis and locally prepared replacements for:

- `vendor/mediatek/kernel_modules/platform/mt6895/mrdump/mrdump_arm64.c`
- `vendor/mediatek/kernel_modules/platform/mt6895/mrdump/mrdump_mini.c`

The resolved copies and patches are based on remote `HEAD` commit
`34544faf82043ffb7c5cd33bc25146008f38770a`. They do not include unrelated
working-tree changes.

## Files

- `mrdump_arm64.c`: complete resolved source file.
- `mrdump_arm64.patch`: only the arm64 register/API fixes.
- `mrdump_mini.c`: complete resolved source file, with only the reserved-memory
  registration fix relative to the base commit.
- `mrdump_mini_reserved_mem.patch`: only the reserved-memory registration fix.
- `mrdump-fixes.patch`: both patches concatenated for a pristine base.

## `mrdump_arm64.c`: exact replacements

| Legacy expression | Linux 7.3 replacement | Preserved meaning |
| --- | --- | --- |
| `TTBR_ASID_MASK` | `TTBRx_EL1_ASID_MASK` | TTBR EL1 ASID, bits 63:48 |
| `TTBR_CNP_BIT` | `TTBRx_EL1_CnP` | TTBR EL1 CnP, bit 0 |
| `TCR_T1SZ_MASK` | `TCR_EL1_T1SZ_MASK` | TCR EL1 T1SZ, bits 21:16 |
| `TCR_T1SZ_OFFSET` | `TCR_EL1_T1SZ_SHIFT` | T1SZ shift, 16 |
| `regs->pmr_save` | `regs->pmr` | PMR saved in the exception register frame |
| `"pmr_save: %08llx\n"` | `"pmr: %08x\n"` | Current `pmr` is `u32`; matches the current arm64 `__show_regs()` output |

The resulting machine-descriptor operations are:

```c
machdesc_p->master_page_table = read_sysreg(ttbr1_el1) &
	~(TTBRx_EL1_ASID_MASK | TTBRx_EL1_CnP);
machdesc_p->tcr_el1_t1sz = (uint64_t)(read_sysreg(tcr_el1) & TCR_EL1_T1SZ_MASK)
	>> TCR_EL1_T1SZ_SHIFT;
```

This retains the R54 behavior: capture the active TTBR1 translation-table base,
remove only the ASID and CnP metadata, and export the encoded T1SZ value. It
does not replace the captured base with `swapper_pg_dir`, `virt_to_phys()`, or a
compile-time VA-bits calculation.

The crash register dump must use the saved frame value:

```c
if (system_uses_irq_prio_masking())
	pr_info("pmr: %08x\n", regs->pmr);
```

Do not substitute a live `ICC_PMR_EL1` read, print zero, or remove the report.
`arch/arm64/kernel/entry.S` saves `ICC_PMR_EL1` into `pt_regs.pmr` on exception
entry, and `arch/arm64/include/asm/daifflags.h` later restores that same field.
Using `regs->pmr` therefore reports the interrupted context rather than the PMR
state of the crash-dump path.

No compatibility macro redefinitions or additional includes are needed. The
new field constants are supplied by the current generated arm64 sysreg header
already reached through the existing includes.

## Evidence checked

- Working R54 core definitions:
  - `arch/arm64/include/asm/mmu.h`: `TTBR_ASID_MASK = UL(0xffff) << 48`.
  - `arch/arm64/include/asm/pgtable-hwdef.h`: `TTBR_CNP_BIT = UL(1) << 0`,
    `TCR_T1SZ_OFFSET = 16`, and T1SZ mask at bits 21:16.
  - `arch/arm64/kernel/crash_core.c`: extracts T1SZ with that mask and shift.
- Unbooted 6.12 reference retains `u64 pmr_save` and the legacy names, so it is
  useful only for identifying the old API, not as the implementation target.
- Current 7.3 generated `asm/sysreg-defs.h` defines
  `TTBRx_EL1_ASID_MASK = GENMASK(63, 48)`, `TTBRx_EL1_CnP = GENMASK(0, 0)`,
  `TCR_EL1_T1SZ_MASK = GENMASK(21, 16)`, and `TCR_EL1_T1SZ_SHIFT = 16`.
- Current `arch/arm64/kernel/vmcore_info.c` uses the same new T1SZ mask/shift.
- Current `arch/arm64/include/asm/ptrace.h` has `u32 pmr`; current
  `arch/arm64/kernel/process.c` prints `pmr: %08x` from `regs->pmr`.

These are API/name and structure-layout migrations only; no unvalidated 6.12
hardware behavior is imported.

## `mrdump_mini.c`: reserved-memory ops wrapper

Linux 7.3 `RESERVEDMEM_OF_DECLARE()` expects a `struct reserved_mem_ops *`, not
the legacy callback directly. The resolved file adds a real `node_init` adapter
that ignores only the previously unavailable FDT-node argument and forwards to
the unchanged `mini_rdump_reserve_memory(rmem)` implementation. Registration
uses `&mini_rdump_reserve_memory_ops`.

This preserves the existing reservation log, return value, and callback symbol;
it is not a no-op registration stub. The original callback remains global
because the patch does not establish that making it static is safe.

During analysis, the remote working tree independently acquired the same
reserved-memory wrapper plus an unrelated `fill_note()` string-copy change.
The mini patch here applies to the stated base commit and deliberately excludes
that unrelated change. If the wrapper is already present, do not apply the mini
patch a second time.

## Validation

- Both patches passed a local `patch --dry-run` against pristine base copies.
- A local patch application round-trip matched both resolved files byte for byte.
- No build was run, as requested.
- No remote files, remote output, or git state were modified by this analysis.
- Hardware behavior has not been retested; the changes intentionally preserve
  the working R54 crash-capture and memory-reservation semantics.
