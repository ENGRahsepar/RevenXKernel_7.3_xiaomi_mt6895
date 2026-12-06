# Android 7.3 offload ASoC fixes

Inspected read-only at `/home/akali/Documents/RevenX-android18-7.3` on
`revenx-android18-7.3`, HEAD `d397ea988540` during this analysis.

## Delivered files

- `mtk-soc-offload-common.c` — complete resolved copy.
- `android18-7.3-offload-asoc-fixes.patch` — two-line patch against
  `vendor/mediatek/kernel_modules/platform/mt6895/mtk-soc-offload-common/mtk-soc-offload-common.c`.
  Apply from the kernel root with `patch -p1` or `git apply`.

## Required replacements

### Compressed-audio timestamp

Change only the callback parameter type:

```diff
-				     struct snd_compr_tstamp *tstamp)
+				     struct snd_compr_tstamp64 *tstamp)
```

The exact 7.3 callback types are visible in:

- `include/sound/compress_driver.h:163-164` for `struct snd_compr_ops`;
- `include/sound/soc-component.h:50-52` for the component-aware operations
  used by this driver;
- `include/sound/soc-component.h:417-418` for
  `snd_soc_component_compr_pointer()`;
- `sound/soc/soc-compress.c:459-460` for the ASoC caller.

`snd_compr_tstamp64` retains the field names used by this function. Its
`copied_total`, `pcm_frames`, and `pcm_io_frames` members are 64-bit, while
`sampling_rate` remains 32-bit (`include/uapi/sound/compress_offload.h:69-75`).
The existing assignments therefore require no conversion or casts. No
counter masking or timestamp arithmetic was changed.

### Component PCM-construction callback

Change:

```diff
-	.pcm_construct    = mtk_asoc_dloffload_new,
+	.pcm_new    = mtk_asoc_dloffload_new,
```

The exact 7.3 `struct snd_soc_component_driver` has `pcm_new` and `pcm_free`
at `include/sound/soc-component.h:91-95`; `pcm_construct` and `pcm_destruct`
were removed. `pcm_new` has the same `(component, rtd)` arguments and return
type as the old callback, so `mtk_asoc_dloffload_new()` itself needs no
change. `sound/soc/soc-component.c` invokes it from
`snd_soc_pcm_component_new()` just as it previously invoked `pcm_construct`.
There is no destructor in this driver, so no `pcm_free` addition is needed.

## Shared `mtk-sp-spk-amp.h`

Yes,
`legacy-mt6895-audio/sound/soc/mediatek/common/mtk-sp-spk-amp.h` should include
`<linux/i2c.h>` directly after its include guard. The header itself exposes
`struct i2c_client` and `struct i2c_device_id` in its public callback
prototypes, so requiring every consumer to include I2C headers first is
fragile. `<linux/i2c.h>` supplies the I2C declarations and the device-ID type.

At inspection time the remote worktree already contained that exact two-line
addition as a pre-existing uncommitted change. It is correct and can replace
the earlier per-translation-unit workaround. Keeping both the header include
and a consumer's explicit `<linux/i2c.h>` is harmless because of include
guards, but only the header-side include is necessary for these types.

For completeness, the header also mentions `struct snd_soc_card` and
`struct platform_device` in `mtk_spk_update_info()`. Forward declarations for
those two types would be optional if the goal is a fully standalone header;
additional ASoC/platform headers are not required for pointer-only
prototypes. That is separate from the reported I2C diagnostic and is not part
of the offload patch.

## Validation and preservation

- The patch passes `git apply --check --whitespace=error-all`.
- Applying it to the pristine HEAD file reproduces the resolved copy exactly.
- No old `snd_compr_tstamp` callback parameter or `.pcm_construct` member
  remains in the resolved file.
- Probe/defer logic, compressed-offload state handling, timestamp
  calculations, component registration, and all other code are unchanged.
- No remote build was run and no remote files or git state were modified.
