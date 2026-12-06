# Control-port 64-bit cookie design and lifetime review

## Constraint

Linux 7.3 passes the control-port cookie **by value**. Zero means no requested TX-status report. The driver must return the same full 64-bit value to `cfg80211_control_port_tx_status()`.

The old gen4m code generated its own cookie, wrote it through a pointer, and cast it into the 32-bit `PACKET_PRIVATE_TX_DATA::u4Cookie`. Simply changing that member to `uint64_t` is not safe: the existing TX/RX union and `PACKET_PRIVATE_DATA` already consume the 48-byte `sk_buff::cb` budget and also carry arrival/RX metadata.

## Preserved representation

- The 32-bit skb field now holds only an **xarray lookup token**, not any cookie bits.
- Each xarray entry points to an allocated `uint64_t` containing the caller's exact value. `xa_mk_value()` is deliberately not used because value encoding would not preserve every possible bit on all supported word sizes.
- `nicTxFillMsduInfo()` removes the token entry and moves the full value into `MSDU_INFO::u8Cookie`.
- `include/nic/nic_tx.h` exposes that existing 64-bit field when either management-data-Q or 7.3 control-port support needs it.
- TX status uses the MSDU value. A zero value returns without reporting, matching the 7.3 caller contract.

Thus the caller's cookie is neither generated nor truncated. The separate ROC and management-TX paths are untouched.

## Lifetime and error paths

| Stage | Handling |
|---|---|
| Allocation | A nonzero cookie gets an allocated 64-bit object and a unique nonzero token from `xa_alloc()` in sleepable cfg80211 context. |
| Allocation failure | The skb is freed and the negative error is returned; no map entry is leaked. |
| Existing skb destructor | Rejected rather than overwritten; these skbs are locally allocated and expected to have none. |
| Free before MSDU creation | The skb destructor erases and frees the token entry. |
| Immediate `kalHardStartXmit()` failure | Cleanup by the saved token is idempotent with the destructor, and `-EIO` prevents cfg80211 from presenting the request as successful. |
| MSDU creation | `kalControlPortCookieTake()` clears the destructor, erases/frees the map entry, clears the token, and transfers the full value to the MSDU. |
| Missing mapping | An error is logged and status is suppressed rather than reporting a truncated or fabricated value. |
| TX completion | `kalIndicateControlPortTxStatus()` uses the full MSDU cookie and existing frame/status semantics. |
| Module unload | After `glUnregisterBus(wlanRemove)` has stopped/removed bus devices, `kalControlPortCookieUninit()` repeatedly finds, erases, and frees residual entries, then calls `xa_destroy()`. Cleanup is after all devices, so the module-global token space does not race another active device. |

Normal queued transmission takes the MSDU handoff. An `skb_orphan()` can remove the destructor before that handoff, but the ordinary path still reaches `nicTxFillMsduInfo()`; the unload drain covers abnormal residuals. Unexpected skb replacement or an already-missing token fails closed with a log and no false TX-status cookie. No device/runtime claim is made.

## Compile coverage

The active configuration has `CFG_SUPPORT_CONTROL_PORT_OVER_NL80211=0`, so a disposable coverage build changed it to `1`. All modified target objects, including `gl_cfg80211.o`, `gl_kal.o`, `gl_init.o`, and `nic_tx.o`, compiled in that coverage configuration. See `build-validation.md` and the build logs for the exact limitations and validation-only `strncpy` declaration shim.
