/* SPDX-License-Identifier: GPL-2.0 */
#ifndef __XAGA_HWC_ABI_H__
#define __XAGA_HWC_ABI_H__

#include <linux/build_bug.h>
#include <linux/stddef.h>
#include <linux/types.h>

struct drm_device;
struct drm_file;

/* The vendor HyperOS HWC uses the 4.14 layering ABI: ioctl 0xc0806445
 * (DRM_IOWR(0x45, 128 bytes)), 3 displays and 60-byte layer entries.
 * The 6.12 driver uses 4 displays and 72-byte entries, so the request has
 * to be translated or HRT reads garbage (invalid layer num -1).
 */
#define XAGA_HWC_DISPLAYS 3
#define XAGA_HWC_MAX_LAYERS 64

struct xaga_hwc_layer {
	__u32 ovl_id;
	__u32 src_fmt;
	__s32 dataspace;
	__u32 dst_offset_x, dst_offset_y;
	__u32 dst_width, dst_height;
	__s32 ext_sel_layer;
	__u32 src_offset_x, src_offset_y;
	__u32 src_width, src_height;
	__u32 layer_caps;
	__u32 clip;
	__u8 compress;
	__u8 secure;
};

struct xaga_hwc_layering {
	__u64 input_config[XAGA_HWC_DISPLAYS];
	__s32 disp_mode[XAGA_HWC_DISPLAYS];
	__s32 disp_mode_idx[XAGA_HWC_DISPLAYS];
	__s32 layer_num[XAGA_HWC_DISPLAYS];
	__s32 gles_head[XAGA_HWC_DISPLAYS];
	__s32 gles_tail[XAGA_HWC_DISPLAYS];
	__s32 hrt_num;
	__s32 res_idx;
	__u32 hrt_weight;
	__u32 hrt_idx;
	__u64 mml_cfg[XAGA_HWC_DISPLAYS];
};

static_assert(sizeof(struct xaga_hwc_layer) == 60);
static_assert(offsetof(struct xaga_hwc_layer, compress) == 56);
static_assert(offsetof(struct xaga_hwc_layer, secure) == 57);
static_assert(sizeof(struct xaga_hwc_layering) == 128);
static_assert(offsetof(struct xaga_hwc_layering, mml_cfg) == 104);

/* R54/HyperOS MML UAPI. Keep these definitions independent of the native
 * mtk-mml.h structures: the native layout has inserted fields at several
 * nesting levels and renumbered modes after MML_MODE_MML_DECOUPLE.
 */
#define XAGA_R54_MML_MAX_OUTPUTS 2
#define XAGA_R54_MML_MAX_PLANES 3

enum xaga_r54_mml_mode {
	XAGA_R54_MML_MODE_NOT_SUPPORT = -1,
	XAGA_R54_MML_MODE_UNKNOWN = 0,
	XAGA_R54_MML_MODE_DIRECT_LINK,
	XAGA_R54_MML_MODE_RACING,
	XAGA_R54_MML_MODE_MML_DECOUPLE,
	XAGA_R54_MML_MODE_MDP_DECOUPLE,
	XAGA_R54_MML_MODE_DDP_ADDON,
	XAGA_R54_MML_MODE_SRAM_READ,
};

struct xaga_r54_mml_job {
	__u32 jobid;
	__s32 fence;
};

struct xaga_r54_mml_pq_video_param {
	__u32 video_id;
	__u32 time_stamp;
	bool ishdr2sdr:1;
	__u32 param_table;
	__s32 xml_mode_id;
	__s32 buffer_fd;
	__s32 qpsum;
};

struct xaga_r54_mml_pq_param {
	__u32 enable;
	__u32 time_stamp;
	__u32 scenario;
	__u32 layer_id;
	__u32 disp_id;
	__u32 src_gamut;
	__u32 dst_gamut;
	__u32 src_hdr_video_mode;
	__u32 metadata_mem_id;
	struct xaga_r54_mml_pq_video_param video_param;
	__u32 user_info;
};

struct xaga_r54_mml_pq_config {
	bool en:1;
	bool en_sharp:1;
	bool en_ur:1;
	bool en_dc:1;
	bool en_color:1;
	bool en_hdr:1;
	bool en_ccorr:1;
	bool en_dre:1;
	bool hfg_en:1;
};

struct xaga_r54_mml_frame_data {
	__u32 width;
	__u32 height;
	__u32 y_stride;
	__u32 uv_stride;
	__u32 vert_stride;
	__u32 format;
	__u64 modifier;
	__u16 profile;
	__u32 plane_offset[XAGA_R54_MML_MAX_PLANES];
	__u8 plane_cnt;
	bool secure;
};

struct xaga_r54_mml_rect {
	__u32 left;
	__u32 top;
	__u32 width;
	__u32 height;
};

struct xaga_r54_mml_crop {
	struct xaga_r54_mml_rect r;
	__u32 x_sub_px;
	__u32 y_sub_px;
	__u32 w_sub_px;
	__u32 h_sub_px;
};

struct xaga_r54_mml_frame_dest {
	struct xaga_r54_mml_frame_data data;
	struct xaga_r54_mml_crop crop;
	struct xaga_r54_mml_rect compose;
	__u16 rotate;
	bool flip:1;
	struct xaga_r54_mml_pq_config pq_config;
};

struct xaga_r54_mml_frame_info {
	struct xaga_r54_mml_frame_data src;
	struct xaga_r54_mml_frame_dest dest[XAGA_R54_MML_MAX_OUTPUTS];
	__u32 act_time;
	__u8 dest_cnt;
	__s8 mode;
	__u8 layer_id;
	bool alpha;
};

struct xaga_r54_mml_buffer {
	__s32 fd[XAGA_R54_MML_MAX_PLANES];
	void *dmabuf[XAGA_R54_MML_MAX_PLANES];
	__u32 size[XAGA_R54_MML_MAX_PLANES];
	__u8 cnt;
	__s32 fence;
	bool use_dma:1;
	bool flush:1;
	bool invalid:1;
};

struct xaga_r54_mml_frame_buffer {
	struct xaga_r54_mml_buffer src;
	struct xaga_r54_mml_buffer dest[XAGA_R54_MML_MAX_OUTPUTS];
	__u8 dest_cnt;
};

struct xaga_r54_mml_submit {
	struct xaga_r54_mml_job *job;
	struct xaga_r54_mml_frame_info info;
	struct xaga_r54_mml_frame_buffer buffer;
	__u16 layer_width;
	__u16 layer_height;
	struct {
		__u64 sec;
		__u64 nsec;
	} end;
	struct xaga_r54_mml_pq_param *pq_param[XAGA_R54_MML_MAX_OUTPUTS];
	bool update;
};

static_assert(sizeof(struct xaga_r54_mml_job) == 8);
static_assert(sizeof(struct xaga_r54_mml_pq_video_param) == 28);
static_assert(offsetof(struct xaga_r54_mml_pq_video_param, param_table) == 12);
static_assert(sizeof(struct xaga_r54_mml_pq_param) == 68);
static_assert(offsetof(struct xaga_r54_mml_pq_param, video_param) == 36);
static_assert(sizeof(struct xaga_r54_mml_pq_config) == 2);
static_assert(sizeof(struct xaga_r54_mml_frame_data) == 56);
static_assert(offsetof(struct xaga_r54_mml_frame_data, plane_offset) == 36);
static_assert(offsetof(struct xaga_r54_mml_frame_data, plane_cnt) == 48);
static_assert(sizeof(struct xaga_r54_mml_frame_dest) == 112);
static_assert(sizeof(struct xaga_r54_mml_frame_info) == 288);
static_assert(offsetof(struct xaga_r54_mml_frame_info, dest) == 56);
static_assert(offsetof(struct xaga_r54_mml_frame_info, act_time) == 280);
static_assert(offsetof(struct xaga_r54_mml_frame_info, mode) == 285);
static_assert(sizeof(struct xaga_r54_mml_buffer) == 64);
static_assert(offsetof(struct xaga_r54_mml_buffer, size) == 40);
static_assert(offsetof(struct xaga_r54_mml_buffer, fence) == 56);
static_assert(sizeof(struct xaga_r54_mml_frame_buffer) == 200);
static_assert(offsetof(struct xaga_r54_mml_frame_buffer, dest_cnt) == 192);
static_assert(sizeof(struct xaga_r54_mml_submit) == 544);
static_assert(offsetof(struct xaga_r54_mml_submit, info) == 8);
static_assert(offsetof(struct xaga_r54_mml_submit, buffer) == 296);
static_assert(offsetof(struct xaga_r54_mml_submit, layer_width) == 496);
static_assert(offsetof(struct xaga_r54_mml_submit, end) == 504);
static_assert(offsetof(struct xaga_r54_mml_submit, pq_param) == 520);
static_assert(offsetof(struct xaga_r54_mml_submit, update) == 536);

/* R54 GET_CHIST_CAPS has no lcm_width/lcm_height between support_color and
 * the seven 40-byte channel entries. Its complete request is 288 bytes.
 */
#define XAGA_R54_CHIST_CHANNEL_COUNT 7

struct xaga_r54_chist_channel_config {
	bool enabled;
	__s32 color_format;
	__u32 bin_count;
	__u32 channel_id;
	__u32 blk_width;
	__u32 blk_height;
	__u32 roi_start_x;
	__u32 roi_start_y;
	__u32 roi_end_x;
	__u32 roi_end_y;
};

struct xaga_r54_chist_caps {
	__u32 device_id;
	__u32 support_color;
	struct xaga_r54_chist_channel_config
		chist_config[XAGA_R54_CHIST_CHANNEL_COUNT];
};

static_assert(sizeof(struct xaga_r54_chist_channel_config) == 40);
static_assert(sizeof(struct xaga_r54_chist_caps) == 288);
static_assert(offsetof(struct xaga_r54_chist_caps, chist_config) == 8);

int xaga_layering_rule_ioctl(struct drm_device *dev, void *data,
			     struct drm_file *file_priv);
int xaga_r54_mml_gem_submit_ioctl(struct drm_device *dev, void *data,
				  struct drm_file *file_priv);

#endif
