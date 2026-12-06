# gen4m Linux 7.3 cfg80211 migration evidence

## Source authority and scope

- API authority: the live `/home/akali/Documents/RevenX-android18-7.3/include/net/cfg80211.h` and current in-tree wireless drivers.
- Hardware/userspace authority: working 5.10.274/R54. The unbooted 6.12 source is used only for API provenance, not behavior.
- Active build path: `vendor/mediatek/kernel_modules/platform/mt6895/wlan-drv-gen4m-6895`.
- The corresponding files under `vendor/mediatek/kernel_modules/connectivity/wlan/core/gen4m` were byte-identical before migration. Final resolved copies and the patch synchronize both paths. `os/none` is not part of the active Linux build and was not changed.
- The incorrect `references/c2cae7e902b5.patch` conversion was not applied: in this tree ROC and management TX still use pointer cookies.

## Exact 7.3 callback contracts checked

```c
add_key/get_key/del_key(wiphy, wdev, link_id, ...);
set_default_mgmt_key(wiphy, wdev, link_id, key_index);
set_default_beacon_key(wiphy, wdev, link_id, key_index);
add_station/change_station/del_station/get_station(wiphy, wdev, ...);

set_wiphy_params(wiphy, int radio_idx, u32 changed);
set_tx_power(wiphy, wdev, int radio_idx, type, mbm);
get_tx_power(wiphy, wdev, int radio_idx, unsigned int link_id, int *dbm);

remain_on_channel(wiphy, wdev, chan, duration,
                  u64 *cookie, const u8 *rx_addr);
start_radar_detection(wiphy, dev, chandef, cac_time_ms, int link_id);
tx_control_port(wiphy, dev, buf, len, dest, proto, noencrypt,
                link_id, u64 cookie);
mgmt_tx(wiphy, wdev, params, u64 *cookie);
```

Current in-tree examples used for these contracts include ath6kl, mwifiex, brcmfmac, and the `net/wireless/nl80211.c` callers. Snapshots are under `references/`.

## Migration decisions

### `wireless_dev`

The cfg80211 wrappers, STA and P2P implementations, and the active Linux declarations now agree. Existing implementation bodies retain their prior `ndev` behavior through `wdev->netdev`. Key `link_id` values and station parameters are preserved. Pre-7.3 wrapper forms remain guarded; the internal helpers consistently pass a `wireless_dev`.

### `radio_idx`

`set_wiphy_params`, `set_txpower`, and `get_txpower` accept and forward `radio_idx` in the exact core order. `get_txpower` places it before `link_id`. Older guarded calls use `-1` for no selected radio and `0` for a legacy link. No per-radio hardware capability is fabricated; the existing single-radio behavior and return values remain unchanged.

### ROC `rx_addr` and pointer cookie

`rx_addr` is threaded through the outer, STA, and P2P functions. gen4m has no RX-address filtering implementation and does not advertise `NL80211_EXT_FEATURE_ROC_ADDR_FILTER`, so a non-NULL address is rejected with `-EOPNOTSUPP`. The current nl80211 caller also rejects such requests before entering a driver that lacks the feature.

ROC continues to use `u64 *cookie`; the R54 driver-owned cookie generation and firmware messages are unchanged. Management TX likewise remains `u64 *cookie` throughout.

### Radar link ID

`link_id` is no longer dropped by the outer radar wrapper. It is passed through the P2P wrapper into the implementation and used by `__mtk_Netdev_To_RoleIdx()` so the role is selected with link awareness. Legacy paths pass `-1`. `kalP2pFuncPreStartRdd()` and its firmware-facing behavior are unchanged.

### AP-settings compile blocker found during validation

The current AP settings moved `ht_required` and `vht_required` into `settings->beacon`; those log reads are migrated. `he_required` and `sae_h2e_required` no longer exist and are logged only in pre-7.3 branches. This affects diagnostics only; no AP policy is changed.

### hrtimer

The pre-6.15 malformed three-argument `hrtimer_setup()` is restored to `hrtimer_init()` plus callback assignment. The 7.3 branch already has the correct four-argument `hrtimer_setup(timer, halTxDelayTimeout, CLOCK_MONOTONIC, HRTIMER_MODE_REL)` and is unchanged. Active xaga currently sets `CFG_SUPPORT_TX_DATA_DELAY=0`; the coverage build also tested it with `1`.
