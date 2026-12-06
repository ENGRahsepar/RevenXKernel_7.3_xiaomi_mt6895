# xaga consumer-I/O port audit

Status: source/build audit in progress; no runtime compatibility claim.

Build evidence: the pinned `st21nfc.ko` and `st54spi.ko` modules now compile successfully with JOBS=8. Their userspace-requested SPI `delay_usecs` is preserved through the 7.3 `spi_delay` structure. The R54 IR source is restored and its pinned build is being validated separately.

Scope added after review: IR blaster, NFC, 3.5 mm headset path, all panel refresh modes including 144 Hz, complete camera/ISP and camera-EEPROM support, fingerprint/FOD, and hardware video encoders/decoders, plus the other device-specific interfaces that must not be lost behind the larger display/GPU/modem work.

## Initial findings

- **NFC:** current `xaga_defconfig` contains `CONFIG_NFC=m`, `CONFIG_NFC_CHIP_SUPPORT=y`, `CONFIG_NFC_ST21NFC=m`, and `CONFIG_NFC_ST54_SPI=m`. Working R54 enables the object rules that were commented out in the current `drivers/misc/mediatek/nfc/Makefile` and `drivers/misc/mediatek/nfc/st21nfc/Makefile`; those two build rules have now been restored for compilation validation, but are not yet a runtime claim. The current `st54spi.c` also dropped `k_tmp->delay_usecs = u_tmp->delay_usecs`, changing userspace-requested SPI timing. Restore that R54 assignment and its matching verbose diagnostic. Other reviewed source deltas are the expected 7.3 I2C/SPI remove/probe/class/no_llseek and log-format migrations.
- **3.5 mm headset:** active MT6368 codec/accessory-detection sources exist in both legacy/reference and pinned vendor paths. The effective vendor modules are `mt6368-accdet`, `mt6895-mt6368`, and `snd-soc-mt6895-afe`; validate accessory detection, microphone/input, button events, routing, and module ordering against working R54.
- **144 Hz:** active L16 panel sources contain 144 Hz timing and mode-duplication paths. The separate R54 display-handoff patch restores panel prepared/enabled/EoT state but does not validate refresh switching. Check every advertised timing and dynamic refresh path after the base display candidate builds.
- **IR blaster:** the actual interface is MediaTek's `mtk_irtx_pwm` driver with the `mediatek,irtx-pwm` DT node and GPIO120 pinctrl. The current tree replaced R54's `mt_irtx` character-device/ioctl implementation with a different RC-core driver. That is not an ABI-compatible substitution. Restore the R54 source and `mtk_irtx.h` and build stock `mtk_irtx_pwm.ko` through the pinned xaga module path. The module name is already present in `modules.xaga` and in Infinity's vendor_dlkm, but the active pinned Kbuild omitted it.

## Required completion evidence

1. Effective source/Kbuild/module inventory comparison with working R54 for each interface.
2. Correct DT properties, firmware, pin control, and userspace-visible device/module names.
3. Build, depmod, and package-content inspection; no missing first-stage or deferred modules.
4. Read-only device validation of NFC, IR transmit, 3.5 mm output/input/jack/buttons, 144 Hz and refresh switching, and accessory behaviors.

Compilation alone cannot prove these interfaces work or establish a bug-free kernel.
