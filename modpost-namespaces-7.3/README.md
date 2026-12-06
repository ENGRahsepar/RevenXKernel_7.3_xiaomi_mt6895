# 7.3 modpost namespace imports

Local-only fix for the namespace diagnostics in `evidence/vendor-modules-085.log`.

- Patch: `patches/0001-import-iio-and-dma-buf-heap-namespaces.patch`
- Live-source snapshots: `pristine/` and `resolved/`
- Module/source mapping: `module-map.tsv`
- Coverage and dry-run results: `evidence/validation.txt` and `evidence/patch-dry-run.txt`

The patch covers all 38 namespace errors in all 16 affected modules with exactly 16 one-line additions: 14 `IIO_CONSUMER` imports and 2 `DMA_BUF_HEAP` imports. It does not address unrelated duplicate-export or undefined-symbol diagnostics.

The 7.3 tree defines `MODULE_IMPORT_NS(ns)` as `MODULE_INFO(import_ns, ns)`, whose `info` argument must be a string expression. Consequently the source spelling is `MODULE_IMPORT_NS("IIO_CONSUMER");` and `MODULE_IMPORT_NS("DMA_BUF_HEAP");`, matching the tree's existing quoted `DMA_BUF` imports.

Composite mappings are deliberately singular. `mtk_charger_framework.ko` imports in `mtk_charger.c` (its IIO consumer is auxiliary `step_jeita_charge.o`), `mt6375-battery.ko` imports in `mt6375-gauge.c` (consumer and module entry/metadata owner), and `connfem.ko` imports in `connfem_module.c` (its IIO consumer is auxiliary `connfem_dt_parser.o`). The two heap composites import only in their respective main sources. No auxiliary object receives a duplicate import.

`pristine/` was copied from the live 7.3 source, not from a clean checkout. Its hashes were rechecked against the live remote files after generating the patch, so existing uncommitted edits are preserved. No remote files or git state were changed, and no build was run. `patch --dry-run -p1` succeeds against `pristine/`.
