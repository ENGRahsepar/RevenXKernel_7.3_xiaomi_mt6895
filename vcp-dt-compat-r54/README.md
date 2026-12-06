# Native VCP DT spelling compatibility

Local-only patch for the P1 finding in `../camera-fingerprint-codec-audit.md`.

- Live source: `/home/akali/Documents/RevenX-android18-7.3`
- Source file: `vendor/mediatek/kernel_modules/platform/mt6895/vcp-native/vcp_helper.c`
- Patch: `patches/0001-vcp-dt-spelling-compatibility.patch`
- Apply the patch from the repository top level with `patch -p1` or `git apply`.
- `pristine/` is the unmodified live source copied over read-only SSH; `resolved/` is the patched result. `validation/applied/` is an independent patch-application check.

No remote file or git state was changed. No DT, firmware, build, commit, push, or device test was performed.

## Compatibility behavior

`vcp_dt_property_name()` selects the native hyphenated name whenever that property is present. It selects the R54 underscore name only when the native property is absent:

| Native, preferred | R54 fallback | Read type |
|---|---|---|
| `vcp-mem-key` | `vcp_mem_key` | string (non-IOMMU section) |
| `mbox-count` | `mbox_count` | u32 |
| `core-0` | `core_0` | string |
| `legacy-table` | `legacy_table` | property presence and six indexed u32 reads |

Selection is based on property presence, not on retrying after an arbitrary read error. Consequently a valid native property behaves exactly as before, and a malformed native property cannot be hidden by a valid underscore alias. The original OF read calls and all call-site return handling remain unchanged.

The legacy-table spelling is selected once and reused for its presence test and all six element reads, so a table cannot be split across the two spellings. If both spellings exist, only `legacy-table` is read.

## Exact legacy-table semantics retained

This patch does not add table validation or change the existing parser:

1. If `of_get_property()` returns NULL for the selected name, the driver logs that wrapper IPI does not exist and returns success without allocating legacy message buffers.
2. Indices 0 through 5 are read into `out_id_0`, `out_id_1`, `in_id_0`, `in_id_1`, `out_size`, and `in_size`, respectively.
3. An indexed-read error is logged but is **not returned**; parsing continues. This is the pre-existing native behavior and matches the R54 six-read sequence, so this patch deliberately does not invent a new fatal-error contract.
4. Both `msg_0` and `msg_1` allocations use `in_size * MBOX_SLOT_SIZE`. Allocation failure returns `-ENOMEM`; otherwise the function returns success.

## Deliberately unchanged

Only `vcp_helper.c` is patched. `native_board_profile.h`, its R54 send/receive/memory values (including `VENC_MEM_ID=0x8000`), and all DT tables remain untouched. The 7.3 mailbox ownership initialization (`vcp_mbox_info[i].enable = 0`), READY/IPI setup and cleanup, deferred-probe/error propagation, native module selections, codec state/UAPI, and firmware behavior are unchanged.

See `VALIDATION.md` for completed source checks and remaining build/runtime validation.
