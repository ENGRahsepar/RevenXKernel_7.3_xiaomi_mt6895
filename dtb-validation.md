# xaga DTB build evidence (2026-12-06)

`JOBS=8 ./build.sh check` passed before `JOBS=8 ./build.sh dtbs` (`dtbs-001.log`). The flattened native `arch/arm64/boot/dts/mediatek/xaga.dts` compiled directly with `dtc`.

- Output: `out/dtb/xaga.dtb`
- Size: **401,390 bytes**
- SHA-256: `1743f1a6ff3cf3ee024ab5c5a8d695ca01317650f912050bc0f6f504fffc0f18`

The binary was decompiled and checked rather than accepted solely because `dtc` returned success. It contains:

- `xaga,dt-ver = <1>`;
- coherent GPUEB reservation at `0x7c600000`, size `0x200000`, with `no-map` and `gpueb-support = <1>`;
- PMA reservation at `0x78c00000`, size `0x1400000`, with `no-map`;
- VCP reservation size `0x201000` and `vcp-mem-key = "mediatek,reserve-memory-vcp_share"`;
- both L16 panel compatibles, `l16_36_02_0b_dsc_vdo,lcm` and `l16_42_02_0a_dsc_vdo,lcm`.

The log contains extensive `dtc` warnings for phandle-shaped numeric references, power domains, GPIOs, mailbox/PHY references, one graph direction, and other flattened-DT constructs. These warnings are **not** suppressed and the DTB is not yet marked runtime-validated. Review them against the R54 flattened source and provider bindings; generation alone does not establish valid probe references.

The DT still carries the documented native-profile discrepancy in its VCP send/recv and memory tables (including VENC `0x12000`). The native board profile supplies the R54 runtime values (including VENC `0x8000`), so source/DT/profile consistency and dual underscore/hyphen property handling still require a separate correction and runtime verification.

No DTBO merge, package rehearsal, device boot, or hardware result is claimed.
