#!/usr/bin/env python3
from pathlib import Path

base = Path(__file__).resolve().parents[1]
platform = base / "resolved/vendor/mediatek/kernel_modules/platform/mt6895/wlan-drv-gen4m-6895"
canonical = base / "resolved/vendor/mediatek/kernel_modules/connectivity/wlan/core/gen4m"
header = (base / "original/include/net/cfg80211.h").read_text()
gl = (platform / "os/linux/gl_cfg80211.c").read_text()
p2p = (platform / "os/linux/gl_p2p_cfg80211.c").read_text()
gl_header = (platform / "os/linux/include/gl_cfg80211.h").read_text()
kal = (platform / "os/linux/gl_kal.c").read_text()
init = (platform / "os/linux/gl_init.c").read_text()
msdu = (platform / "include/nic/nic_tx.h").read_text()
hal = (platform / "os/linux/hif/common/hal_pdma.c").read_text()
mgmt_tx_op = header.split("int\t(*mgmt_tx)", 1)[1].split(");", 1)[0]
tx_control_op = header.split("int\t(*tx_control_port)", 1)[1].split(");", 1)[0]

checks = []
def check(name, condition):
    if not condition:
        raise AssertionError(name)
    checks.append(name)

check("7.3 key operations use wireless_dev", "int\t(*add_key)(struct wiphy *wiphy, struct wireless_dev *wdev," in header)
check("7.3 station operations use wireless_dev", "int\t(*add_station)(struct wiphy *wiphy, struct wireless_dev *wdev," in header)
check("7.3 set_wiphy_params radio_idx order", "int\t(*set_wiphy_params)(struct wiphy *wiphy, int radio_idx,\n\t\t\t\t    u32 changed);" in header)
check("7.3 set_tx_power radio_idx order", "struct wireless_dev *wdev,\n\t\t\t\tint radio_idx,\n\t\t\t\tenum nl80211_tx_power_setting type, int mbm);" in header)
check("7.3 get_tx_power radio/link order", "struct wireless_dev *wdev,\n\t\t\t\tint radio_idx, unsigned int link_id, int *dbm);" in header)
check("7.3 ROC keeps pointer cookie and adds rx_addr", "u64 *cookie, const u8 *rx_addr);" in header)
check("7.3 control port takes caller cookie by value", "const bool noencrypt, int link_id" in tx_control_op and "u64 cookie" in tx_control_op and "u64 *cookie" not in tx_control_op)
check("7.3 management TX retains pointer cookie", "struct cfg80211_mgmt_tx_params *params" in mgmt_tx_op and "u64 *cookie" in mgmt_tx_op)
check("outer ROC keeps pointer cookie", "unsigned int duration, u64 *cookie,\n\t\t\t      const u8 *rx_addr)" in gl)
check("STA ROC keeps pointer cookie", "unsigned int duration,\n\t\t   u64 *cookie, const u8 *rx_addr)" in gl or "u64 *cookie, const u8 *rx_addr)" in gl)
check("P2P ROC keeps pointer cookie", "unsigned int duration, u64 *cookie, const u8 *rx_addr)" in p2p)
check("management TX definitions retain pointer cookies", "struct cfg80211_mgmt_tx_params *params, u64 *cookie)" in gl)
check("management TX declarations retain pointer cookies", "struct cfg80211_mgmt_tx_params *params" in gl_header and "u64 *cookie);" in gl_header)
check("control port has 7.3 value and legacy pointer branches", "int link_id,\n#if KERNEL_VERSION(7, 3, 0) <= CFG80211_VERSION_CODE\n\t\t\t\t u64 cookie)\n#else\n\t\t\t\t u64 *cookie)" in gl)
check("full cookie uses allocated 64-bit storage", "*pu8Cookie = u8Cookie;" in kal and "uint64_t *pu8Cookie;" in kal)
check("xarray value encoding cannot discard cookie bit 63", "xa_mk_value" not in kal)
check("cookie zero suppresses TX status", "if (!u8Cookie)\n\t\treturn;" in kal)
check("cookie transfers to 64-bit MSDU storage", "prMsduInfo->u8Cookie = kalControlPortCookieTake(prPacket);" in (platform / "nic/nic_tx.c").read_text())
check("MSDU cookie field enabled for control port", "CFG_SUPPORT_CONTROL_PORT_OVER_NL80211 == 1" in msdu and "uint64_t u8Cookie;" in msdu)
check("failed immediate TX returns an error", "kalControlPortCookieClear(u4TxCookie);\n\t\tret = -EIO;" in gl)
check("module unload drains cookie allocations", "kalControlPortCookieUninit();" in init and "xa_destroy(&rControlPortCookies);" in kal)
check("legacy malformed hrtimer_setup corrected to hrtimer_init", "hrtimer_init(&prHifInfo->rTxDelayTimer, CLOCK_MONOTONIC," in hal)
check("active 7.3 hrtimer_setup retains callback argument two", "hrtimer_setup(&prHifInfo->rTxDelayTimer, halTxDelayTimeout,\n\t\tCLOCK_MONOTONIC, HRTIMER_MODE_REL);" in hal)

relative_files = [
    "os/linux/gl_cfg80211.c", "os/linux/gl_p2p_cfg80211.c",
    "os/linux/gl_init.c", "os/linux/gl_kal.c",
    "os/linux/include/gl_cfg80211.h", "os/linux/include/gl_p2p_ioctl.h",
    "os/linux/include/gl_kal.h", "include/nic/nic_tx.h", "nic/nic_tx.c",
    "os/linux/hif/common/hal_pdma.c",
]
for rel in relative_files:
    check(f"canonical synchronized: {rel}", (platform / rel).read_bytes() == (canonical / rel).read_bytes())

for name in checks:
    print(f"PASS {name}")
print(f"PASS total={len(checks)}")
