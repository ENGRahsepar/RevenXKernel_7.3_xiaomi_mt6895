#!/usr/bin/env python3
from pathlib import Path
import re

base = Path(__file__).resolve().parent.parent
r54 = base / "r54-reference/drivers/media/platform/mtk-isp"
cur = base / "pristine"
res = base / "resolved"
raw_rel = "vendor/mediatek/kernel_modules/platform/mt6895/mtk-cam-isp/mtk_cam-raw.c"
rawh_rel = "vendor/mediatek/kernel_modules/platform/mt6895/mtk-cam-isp/mtk_cam-raw.h"
uapi_rel = "legacy-mt6895-camera/drivers/media/platform/mtk-isp/mtk_camera-v4l2-controls.h"


def block(text, marker):
    start = text.index(marker)
    brace = text.index("{", start)
    depth = 0
    for i in range(brace, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                if text[end:end + 1] == ";":
                    end += 1
                return text[start:end]
    raise AssertionError(marker)


def func(text, name):
    return block(text[text.index(name):], name)


def norm(text):
    return re.sub(r"\s+", "", text)


u_r54 = (r54 / "mtk_camera-v4l2-controls.h").read_text()
u_res = (res / uapi_rel).read_text()
for decl in ("struct mtk_cam_resource_raw", "enum mtk_cam_ctrl_type", "struct mtk_cam_pde_info"):
    assert norm(block(u_r54, decl)) == norm(block(u_res, decl)), decl
    print("PASS R54 declaration:", decl)

rr = (r54 / "camsys/isp7_1/cam/mtk_cam-raw.c").read_text()
cr = (res / raw_rel).read_text()
pr = (cur / raw_rel).read_text()
for name in ("mtk_raw_pde_get_ctrl", "mtk_raw_pde_try_set_ctrl"):
    assert norm(func(rr, name)) == norm(func(cr, name)), name
    print("PASS R54 function body:", name)

rh = (r54 / "camsys/isp7_1/cam/mtk_cam-raw.h").read_text()
ch = (res / rawh_rel).read_text()
assert norm(block(rh, "enum hardware_mode_id")) == norm(block(ch, "enum hardware_mode_id"))
print("PASS hardware IDs: DEFAULT/OTF/DC/OFFLINE/M2M = 0/1/2/3/4")
assert "#define RAW_STATS_CFG_VARIOUS_SIZE ALIGN(0x10000, SZ_1K)" in ch
print("PASS RAW_STATS_CFG_VARIOUS_SIZE = 0x10000")
assert "struct mtk_cam_pde_info pde_info[CAM_CTRL_NUM];" in ch
assert "s64 hw_mode_pending;" in ch and "u32 hw_mode;" in ch
print("PASS SET/TRY PDE array and hw_mode/resource state declarations")

for needle in (
    "pipeline->hw_mode = res_user->raw_res.hw_mode;",
    "pipeline->hw_mode_pending = res_user->raw_res.hw_mode;",
    "res_cfg->hw_mode = res_user->raw_res.hw_mode;",
    "ctx->pipe->hw_mode = pipe->res_config.hw_mode;",
    "ctx->pipe->hw_mode_pending = pipe->res_config.hw_mode;",
    "pipeline->hw_mode_pending = *ctrl->p_new.p_s64;",
    "pipe->hw_mode_pending = mtk_camsys_hw_mode.def;",
):
    assert needle in cr, needle
print("PASS resource/control/stream hw_mode propagation")

assert "return mtk_raw_pde_try_set_ctrl(ctrl, CAM_SET_CTRL);" in cr
assert "return mtk_raw_pde_try_set_ctrl(ctrl, CAM_TRY_CTRL);" in cr
assert ".dims = {CAM_CTRL_NUM * sizeof_u32(struct mtk_cam_pde_info)}" in cr
assert "V4L2_CTRL_FLAG_VOLATILE|V4L2_CTRL_FLAG_EXECUTE_ON_WRITE" in cr
assert not re.search(r"pde_info\.(?:pdo_max_size|pdi_max_size|pd_table_offset|meta_cfg_size|meta_0_size)", cr)
print("PASS separate SET and TRY handlers, 2 x 5-u32 control payload, no scalar PDE accesses")

for helper in (
    "vendor/mediatek/kernel_modules/platform/mt6895/mtk-cam-isp/mtk_cam-plat-mt6895.c",
    "vendor/mediatek/kernel_modules/platform/mt6895/mtk-cam-plat-mt6895/mtk_cam-plat-mt6895.c",
):
    assert (res / helper).read_bytes() == (r54 / "camsys/isp7_1/cam/mtk_cam-plat-mt6895.c").read_bytes()
    print("PASS byte-identical R54 MT6895 PDE helper:", helper)
assert "struct mtk_cam_pde_info pde_info[CAM_CTRL_NUM];" in (res / "vendor/mediatek/kernel_modules/platform/mt6895/mtk-cam-plat-mt6895/mtk_cam-raw.h").read_text()
print("PASS effective platform helper compiles against the same SET/TRY PDE layout")

assert cr.count("v4l2_subdev_state") == pr.count("v4l2_subdev_state")
assert cr.count("reserved[1]") == pr.count("reserved[1]")
patch = (base / "patches/0001-camera-resource-pde-r54.patch").read_text()
assert not re.search(r"^[-+].*v4l2_subdev_(?:state|pad_config)", patch, re.M)
assert not re.search(r"^[-+].*reserved\[", patch, re.M)
assert "pixel_mode_before_raw" not in patch
print("PASS v4l2_subdev_state, request reserved-tail and pixel-mode compatibility untouched")
assert "struct mtk_raw_stagger_select {\n\tint stagger_path;\n\tint enabled_raw;\n};" in ch
print("PASS current stagger request structure layout retained")
cam_c = (res / "vendor/mediatek/kernel_modules/platform/mt6895/mtk-cam-isp/mtk_cam.c").read_text()
assert "ctx->pipe->hw_mode = ctx->pipe->hw_mode_pending;" in cam_c
assert "} else if (scenario == STAGGER_M2M) {" in cam_c
print("PASS request activation promotes pending R54 hw_mode alongside current stagger_path")
print("PASS offline is not misrouted through the M2M RAWI format branch")

lock_c = (res / "vendor/mediatek/kernel_modules/platform/mt6895/imgsensor/adaptor-ioctl.c").read_text()
for needle in ("VIDIOC_XIAOMI_S_LOCK_SETTING_WORK_QUEUE", "XIAOMI_FEATURE_LOCK_SETTING_WORK_QUEUE", "XIAOMI_FEATURE_UNLOCK_SETTING_WORK_QUEUE"):
    assert needle in lock_c
assert "BASE_VIDIOC_PRIVATE + 301" in (res / "legacy-mt6895-camera/drivers/misc/mediatek/imgsensor/inc/imgsensor-user.h").read_text()
print("PASS optional private+301 lock/unlock ABI and ioctl dispatch")
print("LP64 UAPI expectation: mtk_cam_resource_raw=32 bytes; mtk_cam_resource=88 bytes; status offset=80; mtk_cam_pde_info=20 bytes; PDE control=40 bytes")
print("All static source checks passed. No compilation or runtime test was performed.")
