# RevenX Android 7.3 ASoC API fixes

Source inspected read-only on `akali@engrahsepar` in
`/home/akali/Documents/RevenX-android18-7.3`, at branch
`revenx-android18-7.3`, commit `8194b6eb030f`.

## Delivered files

- `android18-7.3-asoc-api-fixes.patch` — unified diff against the two pristine
  source files; apply from the kernel root with `patch -p1` or `git apply`.
- `vendor/mediatek/kernel_modules/platform/mt6895/mt6895-mt6368/mt6895-mt6368.c`
- `vendor/mediatek/kernel_modules/platform/mt6895/snd-soc-audiodsp-common/mtk-dsp-dai.c`

The two C files are complete resolved copies, not fragments.

## 1. `mt6895-mt6368/mt6895-mt6368.c`

### Include and I2C declaration visibility

Add:

```c
#include <linux/i2c.h>
```

before the legacy `mtk-sp-spk-amp.h` consumer. That header exposes
`struct i2c_client *` and `const struct i2c_device_id *` in callback
prototypes without declaring the types itself. Including the normal I2C
header in this translation unit makes those types visible and avoids changing
the shared legacy header.

No additional ASoC include is needed: the exact 7.3 `include/sound/soc.h`
includes `soc-dapm.h` at line 427 and `soc-dai.h` at line 1405.

### DAPM context is now opaque

Replace:

```c
struct snd_soc_card *card = dapm->card;
```

with:

```c
struct snd_soc_card *card = snd_soc_dapm_to_card(dapm);
```

In this 7.3 tree, `struct snd_soc_dapm_context` is defined privately in
`sound/soc/soc-dapm.c` (line 46), so machine drivers cannot dereference it.
The public accessor is declared in `include/sound/soc-dapm.h` (line 645).

### Card DAPM is a pointer

Replace:

```c
struct snd_soc_dapm_context *dapm = &rtd->card->dapm;
```

with:

```c
struct snd_soc_dapm_context *dapm = snd_soc_card_to_dapm(rtd->card);
```

`include/sound/soc.h` line 1078 declares `card->dapm` as a pointer, and the
new inline accessor at line 1133 returns it. Taking its address was therefore
wrong. The accessor is also the form used by the `xaga-mainline/7.3` reference.

Both DAPM replacements match the reference file
`sound/soc/mediatek/mt6895/mt6895-mt6368.c` on `xaga-mainline/7.3`.

### DAI clock-format flag mapping

Replace all five occurrences (I2S0, I2S1, I2S2, I2S3, and I2S5):

```c
SND_SOC_DAIFMT_CBS_CFS
```

with:

```c
SND_SOC_DAIFMT_CBC_CFC
```

The 7.3 header removed the old master/slave compatibility aliases.
`CBC_CFC` is the exact provider/consumer terminology replacement: codec clock
consumer and frame consumer. It has the same `(4 << 12)` value as the old
alias, so the DAI clocking semantics do not change. The same replacement is
present in the `xaga-mainline/7.3` machine driver.

### `struct snd_soc_dai_link[]` completeness

Do **not** add a speculative `sound/soc-dai-link.h` include or a forward
declaration. In the exact 7.3 worktree:

- `struct snd_soc_dai_link_component` is fully defined in
  `include/sound/soc.h` at line 645.
- `struct snd_soc_dai_link` is fully defined in the same header at line 706.
- The machine driver already includes `<sound/soc.h>` before its
  `SND_SOC_DAILINK_DEFS` and link array.
- There is no `include/sound/soc-dai-link.h` in this tree.

Thus there is no independent DAI-link source replacement indicated by these
headers. Re-evaluate an incomplete-array diagnostic after fixing the invalid
DAI format initializers and the earlier hard errors. If it remains the first
error, capture the full compiler diagnostic and include path; that would
indicate that the build is not using this exact `include/sound/soc.h`, rather
than a need for another public header.

## 2. `snd-soc-audiodsp-common/mtk-dsp-dai.c`

Change the callback and call to:

```c
static int mtk_dai_stub_compress_new(struct snd_soc_pcm_runtime *rtd)
{
#if IS_ENABLED(CONFIG_SND_SOC_COMPRESS)
	snd_soc_new_compress(rtd);
#endif
	return 0;
}
```

The exact 7.3 APIs are:

- `int (*compress_new)(struct snd_soc_pcm_runtime *rtd)` in
  `include/sound/soc-dai.h` line 287.
- `int snd_soc_new_compress(struct snd_soc_pcm_runtime *rtd)` in
  `include/sound/soc.h` line 474.

The old callback's `num` was only passed through to `snd_soc_new_compress`.
The new implementation uses `rtd->id` internally for PCM/compress device
creation (`sound/soc/soc-compress.c`, including the `snd_compress_new` call at
line 654). Do not pass `rtd->id` explicitly and do not retain a dummy `num`.

The wrapper still ignores the creation result and returns zero, exactly as
before. Its `CONFIG_SND_SOC_COMPRESS` guard is retained. This avoids an
unrelated error-propagation change or a broader conversion to assigning
`snd_soc_new_compress` directly to `.compress_new`.

## Preservation and validation

Only the include and API conversions above are present in the patch. In
particular, it leaves unchanged:

- component lookup and codec operations;
- per-probe DAI-link/component copies and devres cleanup;
- codec parsing return values, including `-EPROBE_DEFER` propagation;
- card registration and all DAI-link routing/configuration fields.

No routing, accdet-readiness, or probe-behavior changes were imported from
the xaga reference.

The patch was generated directly against the pristine remote file contents.
Remote compilation was intentionally not attempted, to keep the remote
worktree read-only. Local validation consists of patch application, exact
resolved-copy comparison, whitespace checks, and symbol/signature checks.
