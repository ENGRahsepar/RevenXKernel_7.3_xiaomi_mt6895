# CCMNI NAPI/GRO port for Android 18 / Linux 7.3

## Files

- `ccmni.c`: resolved copy of `vendor/mediatek/kernel_modules/platform/mt6895/ccmni/ccmni.c`.
- `ccmni.c.orig`: unmodified source retrieved read-only from `akali@engrahsepar:/home/akali/Documents/RevenX-android18-7.3`.
- `ccmni-gro-7.3.patch`: minimal patch relative to the kernel repository root.

Original CCMNI SHA-256: `f2375fe37ef9c12fa78ef5567b60641e7556f9e771ab6ea78abcceca560b049a`.

## Required change

1. Include `<net/gro.h>`. In 7.3, `napi_gro_flush()` is a static inline wrapper in that header; including only `<linux/netdevice.h>` no longer declares it.
2. Move the driver's `rx_count` and `rx_list` accesses from `struct napi_struct` to its nested `struct gro_node`:
   - `napi->rx_count` -> `napi->gro.rx_count`
   - `napi->rx_list` -> `napi->gro.rx_list`
3. Keep the actual flush and delivery operations. This is not a stub or a GRO disablement.

The resulting helper still does the following, in the original order:

1. Snapshot `rx_count` before flushing, preserving the helper's existing return value.
2. Call `napi_gro_flush(napi, false)` to complete all held GRO flows, not only old flows.
3. Deliver all queued `GRO_NORMAL` SKBs with `netif_receive_skb_list()`.
4. Reinitialize the list and clear its count.

## Source comparison

### Working 5.10.274 behavior

The 5.10 implementation in `drivers/misc/mediatek/ccmni/ccmni.c` calls `napi_gro_flush(napi, false)`, then drains `napi->rx_list` with `netif_receive_skb_list()`, reinitializes the list, and clears `napi->rx_count`. In 5.10 `net/core/dev.c`, flushing completes held GRO packets into the normal-SKB list; draining that list is therefore required to pass packets to the network stack.

The RevenX 6.12-imported CCMNI additionally returns the pre-flush `rx_count`. The resolved helper preserves that behavior exactly rather than changing it to a post-flush count or a constant.

### Linux 7.3 API

- `include/linux/netdevice.h`: `struct napi_struct` now contains `struct gro_node gro`; `gro_node` owns `rx_list` and `rx_count`.
- `include/net/gro.h`: `napi_gro_flush()` remains available and wraps `gro_flush(&napi->gro, flush_old)`.
- `net/core/gro.c`: `__gro_flush()` is exported, so the inline flush wrapper is usable by CCMNI as a module.
- `net/core/dev.c`: `netif_receive_skb_list()` remains exported.
- Current in-tree users such as `drivers/net/wwan/t7xx/t7xx_hif_dpmaif_rx.c`, `drivers/net/ethernet/brocade/bna/bnad.c`, and `drivers/net/ethernet/hisilicon/hns3/hns3_enet.c` confirm that `napi_gro_flush()` is still a supported driver API.
- The 7.3 MediaTek WLAN implementation in `vendor/mediatek/kernel_modules/platform/mt6895/wlan-drv-gen4m-6895/os/linux/gl_kal.c` uses this same post-6.15 pattern: `napi->gro.rx_count`, `napi->gro.rx_list`, `napi_gro_flush()`, and `netif_receive_skb_list()`.

### Why not `gro_flush_normal()`?

For core built-in code, `gro_flush_normal(&napi->gro, false)` is the compact equivalent of the flush plus normal-list drain. It is not suitable for this vendor module: the inline helper calls `netif_receive_skb_list_internal()`, which has no `EXPORT_SYMBOL` in this 7.3 tree. CCMNI is configured with `obj-m`, so using that helper would introduce a module-link failure. The resolved patch deliberately retains exported `netif_receive_skb_list()`, matching both the old CCMNI behavior and the current MediaTek WLAN module pattern.

## Validation

`ccmni-gro-7.3.patch` passes a local `patch --dry-run` against `ccmni.c.orig`. No build was run, and no remote source or git state was changed, as requested.

To apply from the kernel repository root after review:

```sh
patch -p1 < /home/ubuntu/Projects/RevenX-android18-port/ccmni-gro-fixes/ccmni-gro-7.3.patch
```
