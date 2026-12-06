# MT6895 R54 GPU PM restoration with bounded bus-idle validation

This is the separately reviewed replacement for `gpu-r54-corrective/patches/0002-restore-r54-mt6895-pm-timestamp-bus-idle.patch`.

It preserves the R54 normal power-on `GPU_STATE_INTACT` result, MFG timestamp programming, pre-power-off bus-idle register sequence, and power footprints. It deliberately does **not** restore R54's unbounded bus-idle loop:

- `__gpufreq_check_bus_idle()` uses `readl_poll_timeout_atomic()` with a 10 us poll interval and a 100 ms timeout.
- The MT6895 callback, wrapper, and appended platform callback return an error instead of `void`.
- A missing callback returns `-ENODEV`; a timeout returns the poll error and logs it.
- Mali leaves the GPU powered and skips the power-off sequence when the idle check fails instead of hanging or powering off a busy bus.

The wrapper, MT6895 platform, headers, and Mali consumer are one internal module interface and must be deployed together. Native GPUEB firmware/shared-memory layouts and R54 UK 1.38 are unchanged.

## Artifact and checks

- `patches/0002-restore-r54-mt6895-pm-with-bounded-bus-idle.patch` contains exactly the five original PM target files.
- `pristine/` and `resolved/` contain the before/after sources.
- The patch passed `patch --dry-run`, actual application to `validation/`, byte comparison with `resolved/`, and `git apply --check --whitespace=error-all` against `pristine/`.

Compilation, modpost, repeated suspend/resume, bus-idle timeout behavior, and runtime GPUEB/DVFS validation remain required. This patch is not evidence of GPU or Vulkan runtime support.
