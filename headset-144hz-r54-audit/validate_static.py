#!/usr/bin/env python3
"""Read-only source checks for the R54 headset/L16 audit; not a build."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
R54 = ROOT / "evidence/r54"
CURRENT = ROOT / "evidence/current"
RESOLVED = ROOT / "resolved"
VENDOR = "vendor/mediatek/kernel_modules/platform/mt6895"
PANELS = ("panel-l16-36-02-0b-dsc-vdo", "panel-l16-42-02-0a-dsc-vdo")
MODES = ("mode_30hz", "mode_48hz", "mode_50hz", "default_mode",
         "mode_90hz", "mode_120hz", "mode_144hz")
PARAMS = ("ext_params_30hz", "ext_params_48hz", "ext_params_50hz",
          "ext_params", "ext_params_90hz", "ext_params_120hz",
          "ext_params_144hz")
FUNCTIONS = ("static int mtk_panel_ext_param_set(",
             "static void mode_switch_to_144(",
             "static void mode_switch_to_120(",
             "static void mode_switch_to_90(",
             "static int mode_switch(",
             "static int lcm_get_modes(")


def text(path):
    return path.read_text()


def block(source, signature):
    start = source.index(signature)
    opening = source.index("{", start)
    depth = 0
    for index in range(opening, len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                return source[start:index + 1]
    raise ValueError(f"unterminated block: {signature}")


def normalized(source):
    return re.sub(r"pr_(?:debug|info)", "pr_LOG", source)


def number(source, field):
    value = re.search(rf"\.{field}\s*=\s*([^,]+),", source).group(1)
    if not re.fullmatch(r"[0-9+() \t]+", value):
        raise ValueError(f"unsupported expression for {field}: {value}")
    return eval(value, {"__builtins__": {}}, {})


lines = [
    "Static source validation only; no compilation or runtime claim.",
    "",
    "Refresh table (clock is kHz; refresh = clock * 1000 / (htotal * vtotal)):",
    "",
    "| Panel | Mode | Clock | H total | V total | Calculated Hz | DRM rounded | R54/current match |",
    "|---|---:|---:|---:|---:|---:|---:|---|",
]

for panel in PANELS:
    filename = panel + ".c"
    baseline = text(R54 / "drivers/gpu/drm/panel" / filename)
    current_path = CURRENT / VENDOR / panel / filename
    current = text(current_path)
    resolved = text(RESOLVED / VENDOR / panel / filename)
    for mode in MODES:
        signature = f"static const struct drm_display_mode {mode} ="
        old = block(baseline, signature)
        new = block(current, signature)
        assert old == new, f"timing delta: {panel}/{mode}"
        clock = number(new, "clock")
        htotal = number(new, "htotal")
        vtotal = number(new, "vtotal")
        refresh = clock * 1000 / (htotal * vtotal)
        advertised = 60 if mode == "default_mode" else int(mode.split("_")[1][:-2])
        assert int(refresh + 0.5) == advertised, (panel, mode, refresh)
        lines.append(f"| {panel} | {advertised} | {clock} | {htotal} | {vtotal} | {refresh:.6f} | {int(refresh + 0.5)} | exact |")
    for param in PARAMS:
        signature = f"static struct mtk_panel_params {param} ="
        assert block(baseline, signature) == block(current, signature), f"parameter delta: {panel}/{param}"
    for function in FUNCTIONS:
        assert normalized(block(baseline, function)) == normalized(block(current, function)), f"switch logic delta: {panel}/{function}"
    assert "0x18, 0x20" in block(current, "static void mode_switch_to_144(")
    assert "ext->params = &ext_params_144hz" in block(current, "static int mtk_panel_ext_param_set(")
    assert "MIPI_DSI_MODE_NO_EOT_PACKET" not in current
    assert "MIPI_DSI_MODE_NO_EOT_PACKET" in resolved

lines += [
    "",
    "All seven modes (30/48/50/60/90/120/144), all ext_params blocks, mode advertisement,",
    "parameter selection, and 90/120/144 DCS switching are unchanged from R54 in both panels.",
    "The resolved copies only restore the R54 no-EoT bit using the 7.3 NO_EOT_PACKET name.",
    "",
]

machine_rel = f"{VENDOR}/mt6895-mt6368/mt6895-mt6368.c"
machine = text(CURRENT / machine_rel)
machine_fixed = text(RESOLVED / machine_rel)
duplex_pair = re.compile(r"\t\t\.playback_only = 1,\n\t\t\.capture_only = 1,\n")
assert len(duplex_pair.findall(machine)) == 16
assert not duplex_pair.search(machine_fixed)
assert machine_fixed.count(".playback_only = 1") == machine.count(".playback_only = 1") - 16
assert machine_fixed.count(".capture_only = 1") == machine.count(".capture_only = 1") - 16
lines.append("PASS: removed both contradictory direction overrides from all 16 R54-duplex links.")

accdet_rel = f"{VENDOR}/mt6368-accdet/mt6368-accdet.c"
accdet = text(CURRENT / accdet_rel)
accdet_fixed = text(RESOLVED / accdet_rel)
accdet_old = text(R54 / "sound/soc/codecs/mt6368-accdet.c")
assert "vol -= accdet->auxadc_offset" not in accdet
assert "vol -= accdet->auxadc_offset" in accdet_fixed
assert block(accdet_old, "static u32 accdet_get_auxadc(") == block(accdet_fixed, "static u32 accdet_get_auxadc(")
for key in ("KEY_MEDIA", "MEDIA_NEXT_SCAN_CODE", "MEDIA_PREVIOUS_SCAN_CODE"):
    assert key in accdet_fixed
assert "analog_usb_typec_event_setup" not in accdet
assert "analog_usb_typec_event_setup" in accdet_fixed
assert '"USB_3_5 Jack"' in accdet_fixed
assert "-DCONFIG_TARGET_PRODUCT_XAGA=1" in text(RESOLVED / f"{VENDOR}/mt6368-accdet/Kbuild")
lines.append("PASS: restored ACCDET efuse offset correction, R54 headset key codes, and the XAGA Type-C analog-audio jack/notifier with the 7.3 four-argument jack API.")

tfa = text(CURRENT / f"{VENDOR}/snd-soc-tfa98xx/src/tfa98xx.c")
tfa_fixed = text(RESOLVED / f"{VENDOR}/snd-soc-tfa98xx/src/tfa98xx.c")
assert ".no_capture_mute" not in tfa
assert ".no_capture_mute = 1" in tfa_fixed
assert "-DCONFIG_TARGET_PRODUCT_XAGA=1" in text(RESOLVED / f"{VENDOR}/snd-soc-tfa98xx/Kbuild")
lines.append("PASS: restored TFA no_capture_mute and enabled the XAGA profile/speaker-switch/calibration-address branches in the pinned module Kbuild.")

modules = text(CURRENT / "modules.xaga").splitlines()
for module in ("mt6368-accdet.ko", "mt6895-mt6368.ko", "snd-soc-mt6895-afe.ko",
               "snd-soc-tfa98xx.ko", "snd-soc-mt6368.ko") + tuple(p + ".ko" for p in PANELS):
    assert module in modules, module
lines.append("PASS: modules.xaga advertises all checked codec/AFE/machine/headset/TFA/L16 modules.")

baseline_display = text(R54 / "arch/arm64/boot/dts/vendor/mediatek/xiaomi-mt6895-xaga-display.dtsi").strip()
current_display = text(CURRENT / "arch/arm64/boot/dts/mediatek/xiaomi-mt6895-xaga-display.dtsi").strip()
assert baseline_display == current_display
xaga = text(CURRENT / "arch/arm64/boot/dts/mediatek/xaga.dts")
for node, compatible, reg in (("panel1@0 {", "l16_42_02_0a_dsc_vdo,lcm", "<0x00>"),
                             ("panel2@0 {", "l16_36_02_0b_dsc_vdo,lcm", "<0x01>")):
    panel_node = block(xaga, node)
    assert f'compatible = "{compatible}"' in panel_node
    assert f"reg = {reg}" in panel_node
    for property_name in ("reset-gpios", "dvdd-gpios", "cam-gpios", "leden-gpios", "vrf18-supply"):
        assert property_name in panel_node
assert 'compatible = "mediatek,mt6368-accdet"' in block(xaga, "accdet: accdet {")
assert "mediatek,headset-codec = <0x12d>" in xaga
assert "phandle = <0x12d>" in block(xaga, "accdet: accdet {")
assert "reg = <0x34>" in block(xaga, "spk1: speaker_amp@34 {")
assert "reg = <0x35>" in block(xaga, "spk2: speaker_amp@35 {")
lines.append("PASS: the xaga display DT fragment is text-equivalent to R54; the flattened xaga.dts retains both panel bindings, ACCDET phandle linkage, and TFA 0x34/0x35 addresses.")

config_evidence = text(ROOT / "evidence/current-config-and-api.txt")
assert "CONFIG_TARGET_PRODUCT_XAGA=" not in config_evidence
lines.append("PASS: confirmed that neither checked current defconfig supplies CONFIG_TARGET_PRODUCT_XAGA to the pinned audio modules.")

output = ROOT / "evidence/static-validation.txt"
output.write_text("\n".join(lines) + "\n")
print("\n".join(lines))
